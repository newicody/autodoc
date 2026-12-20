"""Réhydrate une tâche déjà décidée sans créer de routeur parallèle.

Le Scheduler canonique choisit la tâche ``ready``. Son service de lancement résout
ensuite le ``SchedulerHandlerBinding`` dans le catalogue des dix handlers. Cette
frontière ne reproduit aucune de ces décisions : elle relit uniquement la
commande et l'admission durable de la tâche reçue, puis injecte le bootstrap déjà
assemblé dans le runner transactionnel r16-r65.

Aucun Scheduler, Dispatcher, EventBus, registre de capacités, backend, thread,
processus, stockage JSON ou file JSONL n'est créé ici.
"""

from __future__ import annotations

import hashlib
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from inspect import isawaitable
from types import MappingProxyType
from typing import Protocol, cast, runtime_checkable

from context.github_research_love_grouped_publication_closure_0287 import (
    GitHubResearchLoveFullGroupedSchedulerBootstrap,
)
from context.github_research_love_transactional_step_runner_0287 import (
    GitHubResearchLoveReadyTaskExecutionInput,
)
from context.github_research_scheduler_command_0287 import (
    GitHubResearchSchedulerCommand,
    GitHubResearchSchedulerCommandReader,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from context.research_task_context_resolver_0287 import (
    LaboratoryContextReference,
    ResearchTaskContextPostgreSqlCellClient,
    ResearchTaskContextResolutionError,
    canonical_research_context_digest,
    resolve_research_task_context_cellular,
)
from contracts.research_task_context import (
    LaboratoryAvailability,
    ResearchTaskContextManifest,
)
from kernel.scheduler_canonical_continuation import (
    SchedulerCanonicalTaskAdmissionSelection,
    SchedulerDurableGraphSnapshot,
)
from kernel.linux_process_identity import LinuxProcessIdentity
from kernel.scheduler_handler_contract import HandlerInformationSink
from kernel.scheduler_handler_execution import (
    SchedulerCancellationSignal,
    SchedulerHandlerCloser,
    SchedulerHandlerFailureClassifier,
    SchedulerHandlerRecoveryCandidate,
    SchedulerHandlerRecoveryReconciliation,
    SchedulerHandlerRecoveryStatus,
    SchedulerHandlerResultProjector,
)
from kernel.scheduler_task_admission import (
    SchedulerAdmissionStatus,
    SchedulerTaskAdmissionCandidate,
    SchedulerTaskAdmissionPlan,
)
from kernel.scheduler_task_model import (
    SchedulerExecutionBoundary,
    SchedulerTask,
    SchedulerTaskState,
)
from runtime.linux_process_identity import (
    capture_linux_process_identity,
    linux_process_identity_is_alive,
)


class LaboratoryContextCellAccess(Protocol):
    """Accès au laboratoire via la requête cellulaire du Scheduler canonique."""

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
    ) -> dict[str, object]: ...


@dataclass(frozen=True, slots=True)
class _ResearchTaskContextSources:
    scientist_ref: str
    project_snapshot_ref: str
    campaign_ref: str
    experiment_ref: str
    laboratory_ref: str
    laboratory_component_ref: str
    component_capability_ref: str
    relation_refs: tuple[str, str]
    required_operations: tuple[str, ...]
    qualification_request_ref: str | None
    qualification_assessment_ref: str | None


def _refs_with_prefix(values: tuple[str, ...], prefix: str) -> tuple[str, ...]:
    return tuple(value for value in values if value.startswith(prefix))


def _research_context_sources(
    task: SchedulerTask,
) -> _ResearchTaskContextSources | None:
    """Interprète les références explicites propagées dans SchedulerTask.context_refs."""
    refs = task.context_refs
    prefixes = (
        "research-scientist:",
        "research-project-snapshot:",
        "research-campaign:",
        "research-experiment:",
        "laboratory:",
        "component-capability:",
    )
    selected = {prefix: _refs_with_prefix(refs, prefix) for prefix in prefixes}
    relation_refs = _refs_with_prefix(refs, "context-relation:")
    operation_refs = _refs_with_prefix(refs, "research-operation:")
    qualification_refs = _refs_with_prefix(
        refs, "scientist-qualification:"
    )
    assessment_refs = _refs_with_prefix(
        refs, "scientist-qualification-assessment:"
    )
    laboratory_components = tuple(
        value for value in refs if value.startswith("component:laboratory-")
    )
    recognized = (
        any(selected.values())
        or relation_refs
        or operation_refs
        or qualification_refs
        or assessment_refs
        or laboratory_components
    )
    if not recognized:
        return None
    for prefix, values in selected.items():
        if len(values) != 1:
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                f"le contexte de recherche exige exactement une référence {prefix}"
            )
    if len(relation_refs) != 2:
        raise GitHubResearchLoveCanonicalReadyTaskBindingError(
            "le contexte de recherche exige les deux relations hiérarchiques"
        )
    if len(laboratory_components) != 1:
        raise GitHubResearchLoveCanonicalReadyTaskBindingError(
            "le contexte de recherche exige une cellule de laboratoire explicite"
        )
    if not operation_refs:
        raise GitHubResearchLoveCanonicalReadyTaskBindingError(
            "le contexte de recherche exige au moins une opération"
        )
    if (
        len(qualification_refs) != len(assessment_refs)
        or len(qualification_refs) > 1
    ):
        raise GitHubResearchLoveCanonicalReadyTaskBindingError(
            "les références de qualification doivent former une paire unique"
        )
    operations = tuple(sorted(value.split(":", 1)[1] for value in operation_refs))
    if any(not value for value in operations):
        raise GitHubResearchLoveCanonicalReadyTaskBindingError(
            "une opération de recherche est vide"
        )
    return _ResearchTaskContextSources(
        scientist_ref=selected["research-scientist:"][0],
        project_snapshot_ref=selected["research-project-snapshot:"][0],
        campaign_ref=selected["research-campaign:"][0],
        experiment_ref=selected["research-experiment:"][0],
        laboratory_ref=selected["laboratory:"][0],
        laboratory_component_ref=laboratory_components[0],
        component_capability_ref=selected["component-capability:"][0],
        relation_refs=cast(tuple[str, str], relation_refs),
        required_operations=operations,
        qualification_request_ref=(
            qualification_refs[0] if qualification_refs else None
        ),
        qualification_assessment_ref=assessment_refs[0] if assessment_refs else None,
    )


CANONICAL_READY_TASK_BINDING_SCHEMA = (
    "missipy.github.research_love_canonical_ready_task_binding.v1"
)


class GitHubResearchLoveCanonicalReadyTaskBindingError(RuntimeError):
    """Échec fermé d'une réhydratation divergente de l'autorité durable."""


@dataclass(frozen=True, slots=True)
class GitHubResearchLoveReadyTaskAdmission:
    """Candidat et plan pur calculés pour la tâche READY sélectionnée."""

    candidate: SchedulerTaskAdmissionCandidate = field(repr=False)
    plan: SchedulerTaskAdmissionPlan = field(repr=False)
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.candidate, SchedulerTaskAdmissionCandidate):
            raise TypeError("candidate doit être SchedulerTaskAdmissionCandidate")
        if not isinstance(self.plan, SchedulerTaskAdmissionPlan):
            raise TypeError("plan doit être SchedulerTaskAdmissionPlan")
        task = self.candidate.task
        if task.state is not SchedulerTaskState.READY:
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "le candidat durable doit porter la tâche ready déjà choisie"
            )
        decisions = tuple(
            decision
            for decision in self.plan.decisions
            if decision.task_ref == task.task_ref
        )
        if len(decisions) != 1:
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "le plan doit contenir une décision unique pour la tâche reçue"
            )
        decision = decisions[0]
        if decision.status is not SchedulerAdmissionStatus.ADMITTED:
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "la tâche reçue doit déjà être admise par le Scheduler"
            )
        if decision.reservation is None:
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "l'admission durable doit porter sa réservation"
            )
        if decision.reservation.task_ref != task.task_ref:
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "la réservation appartient à une autre tâche"
            )
        object.__setattr__(
            self,
            "evidence_refs",
            _unique_typed_refs("evidence_refs", self.evidence_refs),
        )


@runtime_checkable
class GitHubResearchLoveReadyTaskAdmissionReader(Protocol):
    """Construit l'admission depuis les faits SQL ; ne réserve aucune ressource.

    Le lecteur peut calculer un candidat et un plan pur en mémoire à partir du
    graphe Scheduler, du budget de commande et de l'inventaire PostgreSQL.
    Seule la transaction atomique de lancement applique le budget et la
    réservation. Une décision différée ou rejetée doit rester hors du runner.
    """

    def load_ready_task_admission(
        self,
        *,
        snapshot: SchedulerDurableGraphSnapshot,
        task_ref: str,
        command: GitHubResearchSchedulerCommand,
    ) -> GitHubResearchLoveReadyTaskAdmission | Awaitable[
        GitHubResearchLoveReadyTaskAdmission
    ]: ...


async def _load_ready_task_admission(
    reader: GitHubResearchLoveReadyTaskAdmissionReader,
    *,
    snapshot: SchedulerDurableGraphSnapshot,
    task_ref: str,
    command: GitHubResearchSchedulerCommand,
) -> GitHubResearchLoveReadyTaskAdmission:
    """Accepte un résolveur mémoire synchrone ou SQL cellulaire asynchrone."""
    result = reader.load_ready_task_admission(
        snapshot=snapshot,
        task_ref=task_ref,
        command=command,
    )
    return await result if isawaitable(result) else result


@dataclass(frozen=True, slots=True)
class GitHubResearchLoveCanonicalReadyTaskExecutionInputProvider:
    """Construit l'entrée r16-r65 depuis une tâche déjà choisie et admise."""

    command_store: GitHubResearchSchedulerCommandReader = field(
        repr=False,
        compare=False,
    )
    admission_reader: GitHubResearchLoveReadyTaskAdmissionReader = field(
        repr=False,
        compare=False,
    )
    bootstrap: GitHubResearchLoveFullGroupedSchedulerBootstrap = field(
        repr=False,
        compare=False,
    )
    information_sink: HandlerInformationSink = field(repr=False, compare=False)
    result_projector: SchedulerHandlerResultProjector[object] = field(
        repr=False,
        compare=False,
    )
    failure_classifier: SchedulerHandlerFailureClassifier = field(
        repr=False,
        compare=False,
    )
    closer: SchedulerHandlerCloser = field(repr=False, compare=False)
    utc_now: Callable[[], str] = field(repr=False, compare=False)
    cancellation_signal: SchedulerCancellationSignal | None = field(
        default=None,
        repr=False,
        compare=False,
    )
    evidence_refs: tuple[str, ...] = ()
    postgresql_client: ResearchTaskContextPostgreSqlCellClient | None = field(
        default=None, repr=False, compare=False
    )
    laboratory_context_access: LaboratoryContextCellAccess | None = field(
        default=None, repr=False, compare=False
    )
    require_research_context: bool = False
    schema: str = CANONICAL_READY_TASK_BINDING_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != CANONICAL_READY_TASK_BINDING_SCHEMA:
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "schéma de binding de tâche ready non pris en charge"
            )
        if not isinstance(self.command_store, GitHubResearchSchedulerCommandReader):
            raise TypeError("command_store doit implémenter le port de lecture PostgreSQL")
        if not isinstance(
            self.admission_reader,
            GitHubResearchLoveReadyTaskAdmissionReader,
        ):
            raise TypeError("admission_reader doit implémenter le port de lecture")
        if not isinstance(
            self.bootstrap,
            GitHubResearchLoveFullGroupedSchedulerBootstrap,
        ):
            raise TypeError("bootstrap doit être le bootstrap groupé complet")
        if len(self.bootstrap.handler_refs) != 10:
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "le bootstrap doit conserver exactement dix handlers"
            )
        if not callable(getattr(self.information_sink, "publish", None)):
            raise TypeError("information_sink doit exposer publish")
        if not isinstance(self.result_projector, SchedulerHandlerResultProjector):
            raise TypeError("result_projector doit implémenter le port attendu")
        if not isinstance(
            self.failure_classifier,
            SchedulerHandlerFailureClassifier,
        ):
            raise TypeError("failure_classifier doit implémenter le port attendu")
        if not isinstance(self.closer, SchedulerHandlerCloser):
            raise TypeError("closer doit implémenter le port attendu")
        if self.cancellation_signal is not None and not isinstance(
            self.cancellation_signal,
            SchedulerCancellationSignal,
        ):
            raise TypeError("cancellation_signal doit implémenter le port attendu")
        if not callable(self.utc_now):
            raise TypeError("utc_now doit être callable")
        if not isinstance(self.require_research_context, bool):
            raise TypeError("require_research_context doit être booléen")
        if self.require_research_context and (
            self.postgresql_client is None or self.laboratory_context_access is None
        ):
            raise TypeError(
                "le contexte obligatoire exige PostgreSQL cellulaire et accès laboratoire"
            )
        object.__setattr__(
            self,
            "evidence_refs",
            _unique_typed_refs("evidence_refs", self.evidence_refs),
        )

    async def select_ready_task_admission(
        self,
        *,
        snapshot: SchedulerDurableGraphSnapshot,
        ready_task_refs: tuple[str, ...],
        occurred_at: str,
    ) -> SchedulerCanonicalTaskAdmissionSelection:
        """Charge une commande et arbitre tous les candidats READY ensemble."""
        if not ready_task_refs:
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "aucune tâche READY n'a été fournie au sélecteur"
            )
        command_result = self.command_store.get_command(snapshot.command_ref)
        command = (
            await command_result if isawaitable(command_result) else command_result
        )
        if not isinstance(command, GitHubResearchSchedulerCommand):
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "la commande typée du graphe est absente de PostgreSQL"
            )
        selector = getattr(
            self.admission_reader,
            "load_ready_task_admission_selection_for_candidates",
            None,
        )
        if callable(selector):
            selection_result = selector(
                snapshot=snapshot,
                ready_task_refs=ready_task_refs,
                command=command,
                occurred_at=occurred_at,
            )
            selection = (
                await selection_result
                if isawaitable(selection_result)
                else selection_result
            )
        elif len(ready_task_refs) == 1:
            admission = await _load_ready_task_admission(
                self.admission_reader,
                snapshot=snapshot,
                task_ref=ready_task_refs[0],
                command=command,
            )
            selection = SchedulerCanonicalTaskAdmissionSelection(
                task_ref=ready_task_refs[0],
                admission=admission,
                plan_digest=admission.plan.plan_digest,
                reason="admitted",
            )
        else:
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "le lecteur doit exposer l'arbitrage de plusieurs candidats READY"
            )
        if not isinstance(selection, SchedulerCanonicalTaskAdmissionSelection):
            raise TypeError(
                "admission_reader doit retourner SchedulerCanonicalTaskAdmissionSelection"
            )
        return selection

    async def reconcile_running_attempt(
        self,
        *,
        candidate: SchedulerHandlerRecoveryCandidate,
    ) -> SchedulerHandlerRecoveryReconciliation:
        """Interroge le propriétaire sans déduire une fermeture de l'échéance."""

        if not isinstance(candidate, SchedulerHandlerRecoveryCandidate):
            raise TypeError("candidate doit être SchedulerHandlerRecoveryCandidate")
        if candidate.execution_boundary == SchedulerExecutionBoundary.IN_PROCESS.value:
            if (
                not candidate.scheduler_process_boot_id
                or candidate.scheduler_process_pid < 1
                or candidate.scheduler_process_start_time_ticks < 1
            ):
                return SchedulerHandlerRecoveryReconciliation(
                    attempt_ref=candidate.attempt_ref,
                    provider_ref=candidate.provider_ref,
                    execution_boundary=candidate.execution_boundary,
                    status=SchedulerHandlerRecoveryStatus.UNKNOWN,
                )
            recorded_identity = LinuxProcessIdentity(
                boot_id=candidate.scheduler_process_boot_id,
                pid=candidate.scheduler_process_pid,
                start_time_ticks=candidate.scheduler_process_start_time_ticks,
            )
            alive = linux_process_identity_is_alive(recorded_identity)
            if alive is True:
                status = SchedulerHandlerRecoveryStatus.ACTIVE
            elif alive is None:
                status = SchedulerHandlerRecoveryStatus.UNKNOWN
            else:
                try:
                    observing_identity = capture_linux_process_identity()
                except RuntimeError:
                    return SchedulerHandlerRecoveryReconciliation(
                        attempt_ref=candidate.attempt_ref,
                        provider_ref=candidate.provider_ref,
                        execution_boundary=candidate.execution_boundary,
                        status=SchedulerHandlerRecoveryStatus.UNKNOWN,
                    )
                observed_at = self.utc_now()
                proof_digest = _scheduler_process_disappearance_proof_digest(
                    candidate=candidate,
                    observing_identity=observing_identity,
                    observed_at=observed_at,
                )
                return SchedulerHandlerRecoveryReconciliation(
                    attempt_ref=candidate.attempt_ref,
                    provider_ref=candidate.provider_ref,
                    execution_boundary=candidate.execution_boundary,
                    status=SchedulerHandlerRecoveryStatus.CLOSED,
                    provider_proof_ref=(
                        "provider-closure:scheduler-process-" + proof_digest[7:31]
                    ),
                    provider_proof_digest=proof_digest,
                )
            return SchedulerHandlerRecoveryReconciliation(
                attempt_ref=candidate.attempt_ref,
                provider_ref=candidate.provider_ref,
                execution_boundary=candidate.execution_boundary,
                status=status,
            )
        reconciler = getattr(self.closer, "reconcile", None)
        if not callable(reconciler):
            return SchedulerHandlerRecoveryReconciliation(
                attempt_ref=candidate.attempt_ref,
                provider_ref=candidate.provider_ref,
                execution_boundary=candidate.execution_boundary,
                status=SchedulerHandlerRecoveryStatus.UNKNOWN,
            )
        result = reconciler(candidate=candidate)
        reconciliation = await result if isawaitable(result) else result
        if not isinstance(reconciliation, SchedulerHandlerRecoveryReconciliation):
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "le propriétaire doit retourner SchedulerHandlerRecoveryReconciliation"
            )
        if (
            reconciliation.attempt_ref != candidate.attempt_ref
            or reconciliation.provider_ref != candidate.provider_ref
            or reconciliation.execution_boundary != candidate.execution_boundary
        ):
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "la réconciliation provider ne correspond pas à la tentative SQL"
            )
        return reconciliation

    async def load_ready_task_execution_input(
        self,
        *,
        snapshot: SchedulerDurableGraphSnapshot,
        task_ref: str,
        admission_selection: SchedulerCanonicalTaskAdmissionSelection | None = None,
    ) -> GitHubResearchLoveReadyTaskExecutionInput:
        """Réhydrate les ports d'une tâche que le cycle a déjà sélectionnée."""

        task = snapshot.graph.task(task_ref)
        if task.state is not SchedulerTaskState.READY:
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "le binding n'accepte qu'une tâche ready déjà sélectionnée"
            )
        command_result = self.command_store.get_command(task.command_ref)
        command = (
            await command_result if isawaitable(command_result) else command_result
        )
        if not isinstance(command, GitHubResearchSchedulerCommand):
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "la commande typée de la tâche est absente de PostgreSQL"
            )
        if admission_selection is None:
            admission = await _load_ready_task_admission(
                self.admission_reader,
                snapshot=snapshot,
                task_ref=task_ref,
                command=command,
            )
        else:
            selected_admission = admission_selection.admission
            if (
                admission_selection.task_ref != task_ref
                or not isinstance(
                    selected_admission,
                    GitHubResearchLoveReadyTaskAdmission,
                )
            ):
                raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                    "la sélection d'admission ne correspond pas à la tâche demandée"
                )
            if (
                admission_selection.plan_digest
                != selected_admission.plan.plan_digest
            ):
                raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                    "le digest du plan transmis diverge de l'admission sélectionnée"
                )
            admission = selected_admission
        if not isinstance(admission, GitHubResearchLoveReadyTaskAdmission):
            raise TypeError(
                "admission_reader doit retourner le contrat typé r16-r66"
            )
        if admission.candidate.task != task:
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "le candidat relu diverge de la tâche durable sélectionnée"
            )
        research_context_manifest = await self._load_research_task_context(task)
        return GitHubResearchLoveReadyTaskExecutionInput(
            command=command,
            research_context_manifest=research_context_manifest,
            candidate=admission.candidate,
            plan=admission.plan,
            catalog=self.bootstrap.catalog,
            handler_factory=self.bootstrap.factory,
            information_sink=self.information_sink,
            result_projector=self.result_projector,
            failure_classifier=self.failure_classifier,
            closer=self.closer,
            utc_now=self.utc_now,
            cancellation_signal=self.cancellation_signal,
        )

    async def _load_research_task_context(
        self, task: SchedulerTask
    ) -> ResearchTaskContextManifest | None:
        sources = _research_context_sources(task)
        if sources is None:
            if self.require_research_context:
                raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                    "les références du contexte scientifique sont absentes de la tâche"
                )
            return None
        if self.postgresql_client is None or self.laboratory_context_access is None:
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "les sources du contexte sont présentes mais leurs accès cellulaires ne sont pas liés"
            )

        response = await self.laboratory_context_access.request_cell(
            sources.laboratory_component_ref,
            {"kind": "laboratory.context.request"},
        )
        raw_context = response.get("context")
        if response.get("ok") is not True or not isinstance(raw_context, Mapping):
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "le laboratoire n'a pas fourni son contexte cellulaire"
            )
        if (
            raw_context.get("schema") != "missipy.configured_laboratory_context.v1"
            or raw_context.get("laboratory_ref") != sources.laboratory_ref
        ):
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "le contexte reçu ne correspond pas au laboratoire demandé"
            )
        observed_at = raw_context.get("observed_at")
        availability = raw_context.get("availability")
        if not isinstance(observed_at, str) or not isinstance(availability, str):
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                "le laboratoire n'a pas fourni fraîcheur et disponibilité explicites"
            )
        laboratory_digest = canonical_research_context_digest(raw_context)
        laboratory = LaboratoryContextReference(
            laboratory_ref=sources.laboratory_ref,
            context_digest=laboratory_digest,
            observed_at=observed_at,
            availability=cast(LaboratoryAvailability, availability),
        )
        last_error: ResearchTaskContextResolutionError | None = None
        first_relation, second_relation = sources.relation_refs
        for campaign_relation_ref, experiment_relation_ref in (
            (first_relation, second_relation),
            (second_relation, first_relation),
        ):
            try:
                return await resolve_research_task_context_cellular(
                    task_ref=task.task_ref,
                    scientist_ref=sources.scientist_ref,
                    project_snapshot_ref=sources.project_snapshot_ref,
                    campaign_ref=sources.campaign_ref,
                    campaign_relation_ref=campaign_relation_ref,
                    experiment_ref=sources.experiment_ref,
                    experiment_relation_ref=experiment_relation_ref,
                    laboratory=laboratory,
                    component_capability_ref=sources.component_capability_ref,
                    required_operations=sources.required_operations,
                    evidence_refs=task.evidence_refs,
                    assembled_at=self.utc_now(),
                    postgresql_client=self.postgresql_client,
                    qualification_request_ref=sources.qualification_request_ref,
                    qualification_assessment_ref=sources.qualification_assessment_ref,
                )
            except ResearchTaskContextResolutionError as exc:
                last_error = exc
        raise GitHubResearchLoveCanonicalReadyTaskBindingError(
            "les références durables du contexte scientifique sont absentes ou incohérentes"
        ) from last_error

    def to_mapping(self) -> Mapping[str, object]:
        """Projection de diagnostic de frontière, jamais état métier interne."""

        return MappingProxyType(
            {
                "schema": self.schema,
                "handler_count": len(self.bootstrap.handler_refs),
                "evidence_refs": self.evidence_refs,
                "ready_task_already_selected": True,
                "admission_already_decided": True,
                "handler_resolution_delegated_to_launch_service": True,
                "bootstrap_catalog_reused": True,
                "bootstrap_factory_reused": True,
                "research_context_resolved_on_demand": (
                    self.postgresql_client is not None
                ),
                "laboratory_context_requested_cellularly": (
                    self.laboratory_context_access is not None
                ),
                "scheduler_created": False,
                "capability_router_created": False,
                "dispatcher_created": False,
                "eventbus_created": False,
                "backend_opened": False,
            }
        )


def build_github_research_love_canonical_ready_task_execution_input_provider(
    *,
    command_store: GitHubResearchSchedulerCommandReader,
    admission_reader: GitHubResearchLoveReadyTaskAdmissionReader,
    bootstrap: GitHubResearchLoveFullGroupedSchedulerBootstrap,
    information_sink: HandlerInformationSink,
    result_projector: SchedulerHandlerResultProjector[object],
    failure_classifier: SchedulerHandlerFailureClassifier,
    closer: SchedulerHandlerCloser,
    utc_now: Callable[[], str],
    cancellation_signal: SchedulerCancellationSignal | None = None,
    scheduler_cell_access: LaboratoryContextCellAccess | None = None,
    postgresql_client: ResearchTaskContextPostgreSqlCellClient | None = None,
    laboratory_context_access: LaboratoryContextCellAccess | None = None,
    require_research_context: bool = False,
    evidence_refs: tuple[str, ...] = (
        "evidence:github-research-love-canonical-ready-task-binding-r16-r67",
        "evidence:ready-task-selected-by-canonical-scheduler",
        "evidence:ten-handler-bootstrap-reused-without-router",
    ),
    **_available: object,
) -> GitHubResearchLoveCanonicalReadyTaskExecutionInputProvider:
    """Fabrique le binding avec le Scheduler B comme accès cellulaire partagé."""
    if scheduler_cell_access is not None:
        if (
            laboratory_context_access is not None
            and laboratory_context_access is not scheduler_cell_access
        ):
            raise TypeError(
                "les requêtes laboratoire et PostgreSQL doivent utiliser le même Scheduler"
            )
        laboratory_context_access = scheduler_cell_access
        if postgresql_client is None:
            postgresql_client = PostgreSqlCellClient(scheduler_cell_access)

    return GitHubResearchLoveCanonicalReadyTaskExecutionInputProvider(
        command_store=command_store,
        admission_reader=admission_reader,
        bootstrap=bootstrap,
        information_sink=information_sink,
        result_projector=result_projector,
        failure_classifier=failure_classifier,
        closer=closer,
        utc_now=utc_now,
        cancellation_signal=cancellation_signal,
        postgresql_client=postgresql_client,
        laboratory_context_access=laboratory_context_access,
        require_research_context=require_research_context,
        evidence_refs=evidence_refs,
    )




def _scheduler_process_disappearance_proof_digest(
    *,
    candidate: SchedulerHandlerRecoveryCandidate,
    observing_identity: LinuxProcessIdentity,
    observed_at: str,
) -> str:
    fields = (
        ("schema", "missipy.scheduler.in_process_disappearance_proof.v1"),
        ("scheduler_ref", candidate.scheduler_ref),
        ("attempt_ref", candidate.attempt_ref),
        ("provider_ref", candidate.provider_ref),
        ("execution_boundary", candidate.execution_boundary),
        ("recorded_boot_id", candidate.scheduler_process_boot_id),
        ("recorded_pid", candidate.scheduler_process_pid),
        (
            "recorded_start_time_ticks",
            candidate.scheduler_process_start_time_ticks,
        ),
        ("observing_boot_id", observing_identity.boot_id),
        ("observing_pid", observing_identity.pid),
        ("observing_start_time_ticks", observing_identity.start_time_ticks),
        ("observed_at", observed_at),
        ("kernel_probe", "previous_incarnation_not_alive"),
    )
    digest = hashlib.sha256()
    for name, value in fields:
        raw = f"{name}={value}".encode("utf-8")
        digest.update(len(raw).to_bytes(8, "big"))
        digest.update(raw)
    return f"sha256:{digest.hexdigest()}"


def _unique_typed_refs(name: str, values: tuple[str, ...]) -> tuple[str, ...]:
    result: list[str] = []
    for value in tuple(values):
        if (
            not isinstance(value, str)
            or ":" not in value
            or any(character.isspace() for character in value)
        ):
            raise GitHubResearchLoveCanonicalReadyTaskBindingError(
                f"{name} doit contenir des références typées"
            )
        if value not in result:
            result.append(value)
    return tuple(result)


__all__ = (
    "CANONICAL_READY_TASK_BINDING_SCHEMA",
    "GitHubResearchLoveCanonicalReadyTaskBindingError",
    "GitHubResearchLoveCanonicalReadyTaskExecutionInputProvider",
    "GitHubResearchLoveReadyTaskAdmission",
    "GitHubResearchLoveReadyTaskAdmissionReader",
    "LaboratoryContextCellAccess",
    "build_github_research_love_canonical_ready_task_execution_input_provider",
)
