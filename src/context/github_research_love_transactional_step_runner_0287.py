"""Pipeline transactionnel d'une tâche ``ready`` du Scheduler canonique.

Le runner ne choisit ni la tâche, ni le handler, ni une politique de reprise.
Un fournisseur typé réhydrate la commande, le candidat, le plan d'admission et
les ports métier déjà préparés. Le runner applique ensuite la chaîne canonique
existante : lancement SQL, création/armement du handler, exécution bornée et
commit terminal SQL.

Les transactions de lancement et de fin sont injectées par la fondation r16-r64
et ne peuvent pas être remplacées par le fournisseur métier.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from inspect import isawaitable
from typing import Any, Protocol, runtime_checkable

from contracts.research_task_context import ResearchTaskContextManifest
from context.github_research_love_grouped_specialist_pipeline_0287 import (
    EXECUTE_FIRST_CAPABILITY_REF,
    EXECUTE_FIRST_HANDLER_REF,
)
from context.github_research_love_intermediate_result_persistence_0291 import (
    love_first_visit_result_artifact_ref,
    persist_github_research_love_first_visit_result,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from kernel.linux_process_identity import LinuxProcessIdentity
from kernel.scheduler_canonical_continuation import (
    SchedulerCanonicalTaskAdmissionSelection,
    SchedulerDurableGraphSnapshot,
)
from kernel.scheduler_handler_catalog import SchedulerHandlerCatalog
from kernel.scheduler_handler_contract import HandlerInformationSink
from kernel.scheduler_handler_execution import (
    SchedulerCancellationSignal,
    SchedulerHandlerCloser,
    SchedulerHandlerExecutionOutcome,
    SchedulerHandlerExecutionService,
    SchedulerHandlerFailureClassifier,
    SchedulerHandlerRecoveryCandidate,
    SchedulerHandlerRecoveryReconciliation,
    SchedulerHandlerRecoveryStatus,
    SchedulerHandlerResultProjection,
    SchedulerHandlerResultProjector,
)
from kernel.scheduler_handler_execution_completion import (
    SchedulerHandlerExecutionCommit,
    SchedulerHandlerExecutionTransaction,
)
from kernel.scheduler_handler_instance_lifecycle import (
    SchedulerHandlerExecutionLease,
    SchedulerHandlerFactory,
    SchedulerHandlerInstanceLifecycleService,
)
from kernel.scheduler_task_admission import (
    SchedulerTaskAdmissionCandidate,
    SchedulerTaskAdmissionPlan,
)
from kernel.scheduler_task_launch_preparation import (
    SchedulerTaskLaunchPreparationService,
    SchedulerTaskLaunchTransaction,
)
from kernel.scheduler_task_model import SchedulerTaskState
from runtime.linux_process_identity import capture_linux_process_identity

TRANSACTIONAL_STEP_RUNNER_VERSION = "0287.r16.r65"


class GitHubResearchLoveTransactionalStepRunnerError(RuntimeError):
    """Échec fermé du pipeline transactionnel d'une étape."""


@dataclass(frozen=True, slots=True)
class _LoveFirstVisitResultProjector:
    """Adds the deterministic durable artifact reference to Scheduler evidence."""

    delegate: SchedulerHandlerResultProjector[Any]
    artifact_ref: str

    def project(
        self,
        *,
        result: Any,
        lease: SchedulerHandlerExecutionLease[Any],
    ) -> SchedulerHandlerResultProjection:
        projection = self.delegate.project(result=result, lease=lease)
        if not isinstance(projection, SchedulerHandlerResultProjection):
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "le projecteur métier doit retourner SchedulerHandlerResultProjection"
            )
        return SchedulerHandlerResultProjection(
            result_type_ref=projection.result_type_ref,
            evidence_refs=tuple(
                dict.fromkeys((*projection.evidence_refs, self.artifact_ref))
            ),
        )


@dataclass(frozen=True, slots=True)
class GitHubResearchLoveReadyTaskExecutionInput:
    """Entrées déjà décidées et réhydratées pour une tâche précise."""

    command: object = field(repr=False, compare=False)
    candidate: SchedulerTaskAdmissionCandidate = field(repr=False)
    plan: SchedulerTaskAdmissionPlan = field(repr=False)
    catalog: SchedulerHandlerCatalog = field(repr=False, compare=False)
    handler_factory: SchedulerHandlerFactory = field(repr=False, compare=False)
    information_sink: HandlerInformationSink = field(repr=False, compare=False)
    result_projector: SchedulerHandlerResultProjector[Any] = field(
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
    research_context_manifest: ResearchTaskContextManifest | None = field(
        default=None, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        if not callable(self.utc_now):
            raise TypeError("utc_now doit être callable")
        command_ref = getattr(self.command, "command_ref", "")
        if command_ref != self.candidate.task.command_ref:
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "la commande et le candidat ne sont pas corrélés"
            )
        if self.research_context_manifest is not None:
            if not isinstance(
                self.research_context_manifest, ResearchTaskContextManifest
            ):
                raise TypeError(
                    "research_context_manifest doit être un manifeste typé"
                )
            if (
                self.research_context_manifest.task_ref != self.candidate.task.task_ref
                or self.research_context_manifest.attempt_ref is not None
            ):
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "le manifeste pré-lancement doit correspondre à la tâche sans anticiper sa tentative"
                )
        if not isinstance(self.catalog, SchedulerHandlerCatalog):
            raise TypeError("catalog doit être SchedulerHandlerCatalog")
        if not isinstance(self.handler_factory, SchedulerHandlerFactory):
            raise TypeError("handler_factory doit implémenter le port attendu")
        if not callable(getattr(self.information_sink, "publish", None)):
            raise TypeError("information_sink doit exposer publish")
        if not isinstance(self.result_projector, SchedulerHandlerResultProjector):
            raise TypeError("result_projector doit implémenter le port attendu")
        if not isinstance(self.failure_classifier, SchedulerHandlerFailureClassifier):
            raise TypeError("failure_classifier doit implémenter le port attendu")
        if not isinstance(self.closer, SchedulerHandlerCloser):
            raise TypeError("closer doit implémenter le port attendu")
        if self.cancellation_signal is not None and not isinstance(
            self.cancellation_signal,
            SchedulerCancellationSignal,
        ):
            raise TypeError("cancellation_signal doit implémenter le port attendu")


@runtime_checkable
class GitHubResearchLoveReadyTaskExecutionInputProvider(Protocol):
    """Arbitre les READY puis réhydrate l'entrée de la tâche admise."""

    async def select_ready_task_admission(
        self,
        *,
        snapshot: SchedulerDurableGraphSnapshot,
        ready_task_refs: tuple[str, ...],
        occurred_at: str,
    ) -> SchedulerCanonicalTaskAdmissionSelection: ...

    async def load_ready_task_execution_input(
        self,
        *,
        snapshot: SchedulerDurableGraphSnapshot,
        task_ref: str,
        admission_selection: SchedulerCanonicalTaskAdmissionSelection | None = None,
    ) -> GitHubResearchLoveReadyTaskExecutionInput: ...


@dataclass(frozen=True, slots=True)
class GitHubResearchLoveTransactionalStepCommit:
    """Trace locale reliant le lancement, l'outcome et la clôture durable."""

    task_ref: str
    launch_transaction_ref: str
    outcome_ref: str
    completion_transaction_ref: str
    released_at: str

    def __post_init__(self) -> None:
        _typed_ref("task_ref", self.task_ref, "scheduler-task:")
        _typed_ref(
            "launch_transaction_ref",
            self.launch_transaction_ref,
            "scheduler-launch-transaction:",
        )
        _typed_ref("outcome_ref", self.outcome_ref, "handler-outcome:")
        _typed_ref(
            "completion_transaction_ref",
            self.completion_transaction_ref,
            "scheduler-execution-transaction:",
        )
        _utc("released_at", self.released_at)


class GitHubResearchLoveTransactionalStepRunner:
    """Délègue l'arbitrage au provider puis exécute le plan admis."""

    def __init__(
        self,
        *,
        scheduler_ref: str,
        continuation_store: object,
        task_launch_transaction: SchedulerTaskLaunchTransaction,
        handler_execution_transaction: SchedulerHandlerExecutionTransaction,
        ready_task_input_provider: GitHubResearchLoveReadyTaskExecutionInputProvider,
        scheduler_process_identity: LinuxProcessIdentity | None = None,
        launch_service: SchedulerTaskLaunchPreparationService | None = None,
        lifecycle_service: SchedulerHandlerInstanceLifecycleService | None = None,
        execution_service: SchedulerHandlerExecutionService | None = None,
        postgresql_client: PostgreSqlCellClient | None = None,
        base_revision_ref: str | None = None,
        **_unused: object,
    ) -> None:
        _typed_ref("scheduler_ref", scheduler_ref, "scheduler:")
        if not callable(getattr(continuation_store, "load_snapshot", None)):
            raise TypeError("continuation_store doit exposer load_snapshot")
        if not callable(getattr(task_launch_transaction, "commit_launch", None)):
            raise TypeError(
                "task_launch_transaction doit exposer commit_launch"
            )
        if not callable(
            getattr(handler_execution_transaction, "commit_outcome", None)
        ):
            raise TypeError(
                "handler_execution_transaction doit exposer commit_outcome"
            )
        if not callable(
            getattr(
                ready_task_input_provider,
                "load_ready_task_execution_input",
                None,
            )
        ):
            raise TypeError(
                "ready_task_input_provider doit exposer "
                "load_ready_task_execution_input"
            )
        self._scheduler_ref = scheduler_ref
        self._continuation_store = continuation_store
        self._task_launch_transaction = task_launch_transaction
        self._handler_execution_transaction = handler_execution_transaction
        self._ready_task_input_provider = ready_task_input_provider
        if postgresql_client is not None and not isinstance(
            postgresql_client, PostgreSqlCellClient
        ):
            raise TypeError("postgresql_client doit être PostgreSqlCellClient")
        if base_revision_ref is not None:
            _typed_ref(
                "base_revision_ref",
                base_revision_ref,
                "context-revision:",
            )
        self._postgresql_client = postgresql_client
        self._base_revision_ref = base_revision_ref
        if scheduler_process_identity is None:
            scheduler_process_identity = capture_linux_process_identity()
        if not isinstance(scheduler_process_identity, LinuxProcessIdentity):
            raise TypeError("scheduler_process_identity doit être LinuxProcessIdentity")
        self._scheduler_process_identity = scheduler_process_identity
        self._launch_service = launch_service or SchedulerTaskLaunchPreparationService()
        self._lifecycle_service = (
            lifecycle_service or SchedulerHandlerInstanceLifecycleService()
        )
        self._execution_service = execution_service or SchedulerHandlerExecutionService()
        self._last_commit: GitHubResearchLoveTransactionalStepCommit | None = None
        self._recovery_command_ref = ""
        self._recovery_candidates: tuple[SchedulerHandlerRecoveryCandidate, ...] = ()
        self._recovery_scan_loaded = False

    @property
    def last_commit(self) -> GitHubResearchLoveTransactionalStepCommit | None:
        return self._last_commit

    def invalidate_recovery_scan(self) -> None:
        """Force a new SQL inventory after the active cycle loses its snapshot."""
        self._recovery_command_ref = ""
        self._recovery_candidates = ()
        self._recovery_scan_loaded = False

    async def reconcile_running_attempts(
        self,
        *,
        snapshot: SchedulerDurableGraphSnapshot,
        occurred_at: str,
        actor_ref: str,
    ) -> SchedulerDurableGraphSnapshot:
        """Reconcile this command's RUNNING attempts before ordinary planning."""
        if snapshot.scheduler_ref != self._scheduler_ref:
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "le snapshot de reprise appartient à un autre Scheduler"
            )
        scanner = getattr(
            self._handler_execution_transaction,
            "scan_running_attempts",
            None,
        )
        committer = getattr(
            self._handler_execution_transaction,
            "commit_reconciled_interruption",
            None,
        )
        reconciler = getattr(
            self._ready_task_input_provider,
            "reconcile_running_attempt",
            None,
        )
        if not callable(scanner) or not callable(committer):
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "la transaction SQL doit exposer le scan et le commit de réconciliation"
            )
        if not callable(reconciler):
            return snapshot
        if (
            self._recovery_scan_loaded
            and self._recovery_command_ref == snapshot.command_ref
        ):
            candidates = self._recovery_candidates
        else:
            scan_result = scanner(
                scheduler_ref=self._scheduler_ref,
                command_ref=snapshot.command_ref,
            )
            candidates = (
                await scan_result if isawaitable(scan_result) else scan_result
            )
            if not isinstance(candidates, tuple):
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "le scan SQL doit retourner un tuple de candidates"
                )
            self._recovery_command_ref = snapshot.command_ref
            self._recovery_candidates = candidates
            self._recovery_scan_loaded = True
        seen_attempts: set[str] = set()
        recovered: list[SchedulerHandlerRecoveryCandidate] = []
        pending: list[SchedulerHandlerRecoveryCandidate] = []
        for candidate in candidates:
            if not isinstance(candidate, SchedulerHandlerRecoveryCandidate):
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "le scan SQL contient une candidate non typée"
                )
            if candidate.attempt_ref in seen_attempts:
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "le scan SQL contient une tentative dupliquée"
                )
            seen_attempts.add(candidate.attempt_ref)
            if (
                candidate.scheduler_ref != self._scheduler_ref
                or candidate.command_ref != snapshot.command_ref
            ):
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "la candidate RUNNING appartient à une autre commande "
                    "ou au mauvais Scheduler"
                )
            try:
                task = snapshot.graph.task(candidate.task_ref)
            except ValueError as exc:
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "la tâche RUNNING SQL est absente du snapshot Scheduler"
                ) from exc
            if (
                task.state is not SchedulerTaskState.RUNNING
                or task.state_version != candidate.task_state_version
                or task.task_digest != candidate.task_digest
                or task.attempt_count != candidate.attempt_number
                or task.capability_ref != candidate.capability_ref
                or task.contract_version != candidate.contract_version
            ):
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "la candidate RUNNING diverge du snapshot Scheduler"
                )
            reconciliation_result = reconciler(candidate=candidate)
            reconciliation = (
                await reconciliation_result
                if isawaitable(reconciliation_result)
                else reconciliation_result
            )
            if not isinstance(reconciliation, SchedulerHandlerRecoveryReconciliation):
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "le provider doit retourner SchedulerHandlerRecoveryReconciliation"
                )
            if (
                reconciliation.attempt_ref != candidate.attempt_ref
                or reconciliation.provider_ref != candidate.provider_ref
                or reconciliation.execution_boundary != candidate.execution_boundary
            ):
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "la réconciliation provider diverge de la candidate SQL"
                )
            if reconciliation.status is not SchedulerHandlerRecoveryStatus.CLOSED:
                pending.append(candidate)
                continue
            commit_result = committer(
                candidate=candidate,
                reconciliation=reconciliation,
                task_before=task,
                occurred_at=occurred_at,
                actor_ref=actor_ref,
            )
            commit = (
                await commit_result
                if isawaitable(commit_result)
                else commit_result
            )
            if not isinstance(commit, SchedulerHandlerExecutionCommit):
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "la réconciliation SQL doit retourner un reçu terminal typé"
                )
            if (
                commit.scheduler_ref != self._scheduler_ref
                or commit.command_ref != snapshot.command_ref
                or commit.task_ref != candidate.task_ref
                or commit.attempt_ref != candidate.attempt_ref
                or commit.reservation_ref != candidate.reservation_ref
                or commit.task_state != "interrupted"
                or commit.task_state_version != candidate.task_state_version + 1
                or commit.released_at != occurred_at
                or commit.close_succeeded is not True
                or commit.provider_ref != candidate.provider_ref
                or commit.execution_boundary != candidate.execution_boundary
                or commit.close_execution_ref != ""
                or commit.provider_proof_ref != reconciliation.provider_proof_ref
                or commit.provider_proof_digest != reconciliation.provider_proof_digest
            ):
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "le reçu SQL ne confirme pas la transition et la preuve "
                    "de réconciliation"
                )
            recovered.append(candidate)
        self._recovery_candidates = tuple(pending)
        if not recovered:
            return snapshot
        refreshed_result = self._continuation_store.load_snapshot(
            command_ref=snapshot.command_ref,
            scheduler_ref=self._scheduler_ref,
            loaded_at=occurred_at,
        )
        refreshed = (
            await refreshed_result
            if isawaitable(refreshed_result)
            else refreshed_result
        )
        if not isinstance(refreshed, SchedulerDurableGraphSnapshot):
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "la réconciliation doit recharger un snapshot durable typé"
            )
        if (
            refreshed.command_ref != snapshot.command_ref
            or refreshed.scheduler_ref != self._scheduler_ref
        ):
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "le snapshot rechargé appartient à une autre commande "
                "ou au mauvais Scheduler"
            )
        for candidate in recovered:
            task = refreshed.graph.task(candidate.task_ref)
            if (
                task.state is not SchedulerTaskState.INTERRUPTED
                or task.state_version != candidate.task_state_version + 1
            ):
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "le snapshot SQL rechargé ne confirme pas "
                    "l'interruption réconciliée"
                )
        return refreshed

    async def select_ready_task_admission(
        self,
        *,
        snapshot: SchedulerDurableGraphSnapshot,
        ready_task_refs: tuple[str, ...],
        occurred_at: str,
    ) -> SchedulerCanonicalTaskAdmissionSelection:
        selector = getattr(
            self._ready_task_input_provider,
            "select_ready_task_admission",
            None,
        )
        if not callable(selector):
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "le provider doit exposer select_ready_task_admission"
            )
        selection_result = selector(
            snapshot=snapshot,
            ready_task_refs=ready_task_refs,
            occurred_at=occurred_at,
        )
        selection = (
            await selection_result
            if isawaitable(selection_result)
            else selection_result
        )
        if not isinstance(selection, SchedulerCanonicalTaskAdmissionSelection):
            raise TypeError(
                "le provider doit retourner SchedulerCanonicalTaskAdmissionSelection"
            )
        if selection.task_ref is not None and selection.task_ref not in ready_task_refs:
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "la sélection ne fait pas partie des tâches READY proposées"
            )
        return selection

    async def run_ready_task(
        self,
        *,
        snapshot: SchedulerDurableGraphSnapshot,
        task_ref: str,
        admission_selection: SchedulerCanonicalTaskAdmissionSelection | None = None,
    ) -> SchedulerHandlerExecutionOutcome[Any]:
        if snapshot.scheduler_ref != self._scheduler_ref:
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "le snapshot appartient à un autre Scheduler"
            )
        task = snapshot.graph.task(task_ref)
        if task.state is not SchedulerTaskState.READY:
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "le runner n'accepte qu'une tâche ready"
            )
        provider = self._ready_task_input_provider
        if admission_selection is not None:
            if (
                admission_selection.task_ref != task_ref
                or admission_selection.admission is None
            ):
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "la sélection admise ne correspond pas à la tâche exécutée"
                )
            provider_result = provider.load_ready_task_execution_input(
                snapshot=snapshot,
                task_ref=task_ref,
                admission_selection=admission_selection,
            )
        else:
            provider_result = provider.load_ready_task_execution_input(
                snapshot=snapshot,
                task_ref=task_ref,
            )
        runtime_input = (
            await provider_result if isawaitable(provider_result) else provider_result
        )
        if not isinstance(runtime_input, GitHubResearchLoveReadyTaskExecutionInput):
            raise TypeError("le provider doit retourner le contrat typé r16-r65")
        if runtime_input.candidate.task != task:
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "le candidat réhydraté diverge de la tâche durable"
            )

        is_first_love_visit = (
            runtime_input.candidate.task.capability_ref
            == EXECUTE_FIRST_CAPABILITY_REF
        )
        if is_first_love_visit:
            first_binding = runtime_input.catalog.resolve_for(
                runtime_input.command,
                capability_ref=EXECUTE_FIRST_CAPABILITY_REF,
                contract_version=runtime_input.candidate.task.contract_version,
            )
            if first_binding.handler_ref != EXECUTE_FIRST_HANDLER_REF:
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "la capacité de première visite est liée à un autre handler"
                )
        if is_first_love_visit and (
            self._postgresql_client is None
            or self._base_revision_ref is None
        ):
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "la première visite Love exige le port PostgreSQL cellulaire "
                "et la révision racine avant son lancement"
            )

        applied_at = runtime_input.utc_now()
        ticket = await self._launch_service.apply_async(
            scheduler_ref=self._scheduler_ref,
            command=runtime_input.command,
            candidate=runtime_input.candidate,
            plan=runtime_input.plan,
            catalog=runtime_input.catalog,
            transaction=self._task_launch_transaction,
            applied_at=applied_at,
            scheduler_process_identity=self._scheduler_process_identity,
        )
        if is_first_love_visit and (
            ticket.handler_binding.handler_ref != EXECUTE_FIRST_HANDLER_REF
        ):
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "la capacité de première visite est liée à un autre handler"
            )
        artifact_ref = (
            love_first_visit_result_artifact_ref(ticket.attempt.attempt_ref)
            if is_first_love_visit
            else None
        )
        created = self._lifecycle_service.create(
            ticket=ticket,
            factory=runtime_input.handler_factory,
            information_sink=runtime_input.information_sink,
            created_at=runtime_input.utc_now(),
        )
        research_task_context = None
        if runtime_input.research_context_manifest is not None:
            bound_manifest = replace(
                runtime_input.research_context_manifest,
                attempt_ref=ticket.attempt.attempt_ref,
            )
            research_task_context = bound_manifest.to_mapping()
        lease = self._lifecycle_service.start(
            created=created,
            information_sink=runtime_input.information_sink,
            started_at=runtime_input.utc_now(),
            research_task_context=research_task_context,
        )
        result_projector = runtime_input.result_projector
        if artifact_ref is not None:
            result_projector = _LoveFirstVisitResultProjector(
                delegate=result_projector,
                artifact_ref=artifact_ref,
            )
        outcome = await self._execution_service.execute(
            lease=lease,
            result_projector=result_projector,
            failure_classifier=runtime_input.failure_classifier,
            closer=runtime_input.closer,
            information_sink=runtime_input.information_sink,
            utc_now=runtime_input.utc_now,
            cancellation_signal=runtime_input.cancellation_signal,
        )
        if (
            artifact_ref is not None
            and getattr(outcome.status, "value", None) == "succeeded"
        ):
            if outcome.completion is None or outcome.handler_result is None:
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "le succès du premier spécialiste ne porte pas "
                    "de résultat à archiver"
                )
            scheduler_result = outcome.completion.result
            if artifact_ref not in scheduler_result.evidence_refs:
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "le résultat Scheduler ne référence pas "
                    "l'artefact intermédiaire attendu"
                )
            client = self._postgresql_client
            base_revision_ref = self._base_revision_ref
            if client is None or base_revision_ref is None:
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "le port PostgreSQL ou sa révision racine est indisponible"
                )
            try:
                await persist_github_research_love_first_visit_result(
                    client=client,
                    handler_result=outcome.handler_result,
                    scheduler_ref=lease.context.scheduler_ref,
                    command_ref=lease.context.command_ref,
                    scheduler_task_ref=lease.context.task_ref,
                    attempt_ref=lease.context.attempt_ref,
                    reservation_ref=lease.context.reservation_ref,
                    scheduler_result_ref=scheduler_result.result_ref,
                    base_revision_ref=base_revision_ref,
                    created_at=scheduler_result.completed_at,
                )
            except Exception as exc:  # noqa: BLE001
                # Never commit a successful outcome without durable readback.
                raise GitHubResearchLoveTransactionalStepRunnerError(
                    "la première visite ne peut pas être clôturée avant "
                    "l'archivage et le readback PostgreSQL/CAS"
                ) from exc
        released_at = runtime_input.utc_now()
        completion_result = self._handler_execution_transaction.commit_outcome(
            outcome=outcome,
            released_at=released_at,
        )
        completion = (
            await completion_result
            if isawaitable(completion_result)
            else completion_result
        )
        self._validate_completion(outcome, completion, task_ref)
        self._last_commit = GitHubResearchLoveTransactionalStepCommit(
            task_ref=task_ref,
            launch_transaction_ref=ticket.launch_commit.transaction_ref,
            outcome_ref=outcome.outcome_ref,
            completion_transaction_ref=completion.transaction_ref,
            released_at=completion.released_at,
        )
        return outcome

    def _validate_completion(
        self,
        outcome: SchedulerHandlerExecutionOutcome[Any],
        completion: SchedulerHandlerExecutionCommit,
        task_ref: str,
    ) -> None:
        if not isinstance(completion, SchedulerHandlerExecutionCommit):
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "la transaction terminale doit retourner le reçu typé"
            )
        if completion.scheduler_ref != self._scheduler_ref:
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "le reçu terminal appartient à un autre Scheduler"
            )
        if completion.task_ref != task_ref:
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "le reçu terminal appartient à une autre tâche"
            )
        if completion.outcome_ref != outcome.outcome_ref:
            raise GitHubResearchLoveTransactionalStepRunnerError(
                "le reçu terminal diverge de l'outcome exécuté"
            )


def build_github_research_love_transactional_step_runner(
    *,
    scheduler_ref: str,
    continuation_store: object,
    task_launch_transaction: SchedulerTaskLaunchTransaction,
    handler_execution_transaction: SchedulerHandlerExecutionTransaction,
    ready_task_input_provider: GitHubResearchLoveReadyTaskExecutionInputProvider,
    scheduler_process_identity: LinuxProcessIdentity | None = None,
    launch_service: SchedulerTaskLaunchPreparationService | None = None,
    lifecycle_service: SchedulerHandlerInstanceLifecycleService | None = None,
    execution_service: SchedulerHandlerExecutionService | None = None,
    postgresql_client: PostgreSqlCellClient | None = None,
    base_revision_ref: str | None = None,
    **_unused: object,
) -> GitHubResearchLoveTransactionalStepRunner:
    """Fabrique configurée r16-r65, liée aux transactions injectées r31/r33."""

    return GitHubResearchLoveTransactionalStepRunner(
        scheduler_ref=scheduler_ref,
        continuation_store=continuation_store,
        task_launch_transaction=task_launch_transaction,
        handler_execution_transaction=handler_execution_transaction,
        ready_task_input_provider=ready_task_input_provider,
        scheduler_process_identity=scheduler_process_identity,
        launch_service=launch_service,
        lifecycle_service=lifecycle_service,
        execution_service=execution_service,
        postgresql_client=postgresql_client,
        base_revision_ref=base_revision_ref,
    )


def _typed_ref(name: str, value: object, prefix: str = "") -> None:
    if (
        not isinstance(value, str)
        or ":" not in value
        or any(character.isspace() for character in value)
    ):
        raise GitHubResearchLoveTransactionalStepRunnerError(
            f"{name} doit être une référence typée"
        )
    if prefix and not value.startswith(prefix):
        raise GitHubResearchLoveTransactionalStepRunnerError(
            f"{name} doit commencer par {prefix}"
        )


def _utc(name: str, value: object) -> None:
    if not isinstance(value, str) or "T" not in value or not value.endswith("Z"):
        raise GitHubResearchLoveTransactionalStepRunnerError(
            f"{name} doit être un horodatage UTC finissant par Z"
        )


__all__ = (
    "TRANSACTIONAL_STEP_RUNNER_VERSION",
    "GitHubResearchLoveReadyTaskExecutionInput",
    "GitHubResearchLoveReadyTaskExecutionInputProvider",
    "GitHubResearchLoveTransactionalStepCommit",
    "GitHubResearchLoveTransactionalStepRunner",
    "GitHubResearchLoveTransactionalStepRunnerError",
    "build_github_research_love_transactional_step_runner",
)
