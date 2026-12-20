"""Reconstruction cellulaire de l'admission READY depuis les faits SQL.

PostgreSQL fournit le budget durable de commande et l'inventaire. Le candidat
et son plan sont reconstruits en mémoire depuis le graphe Scheduler, le
catalogue Handler et les politiques résolues ; aucune réservation n'est
appliquée ici. Le commit de lancement SQL reste l'autorité atomique.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from types import MappingProxyType
from typing import Protocol, cast

from context.github_research_love_canonical_ready_task_binding_0287 import (
    GitHubResearchLoveReadyTaskAdmission,
)
from context.github_research_scheduler_command_0287 import (
    GitHubResearchSchedulerCommand,
    ResearchExecutionBudget,
)
from context.scheduler_handler_admission_manifest_0287 import (
    load_scheduler_handler_admission_manifest,
)
from context.scheduler_handler_admission_policy_resolver_0287 import (
    SchedulerResolvedHandlerAdmissionPolicy,
)
from context.scheduler_task_launch_sql_authority_0287 import (
    SchedulerTaskAdmissionSqlSnapshot,
)
from kernel.scheduler_canonical_continuation import (
    SchedulerCanonicalTaskAdmissionSelection,
    SchedulerDurableGraphSnapshot,
)
from kernel.scheduler_task_admission import (
    SchedulerAdmissionStatus,
    SchedulerCommandExecutionBudget,
    SchedulerFairnessPolicy,
    SchedulerTaskAdmissionCandidate,
    SchedulerTaskAdmissionPlanner,
    SchedulerTaskExecutionBudget,
)
from kernel.scheduler_task_model import SchedulerTask, SchedulerTaskState


class SchedulerPostgreSqlReadyTaskAdmissionReaderError(RuntimeError):
    """La réhydratation SQL/cellulaire de l'admission READY a échoué."""


class SchedulerHandlerExecutionPolicyView(Protocol):
    timeout_policy_ref: str
    retry_policy_ref: str
    resource_profile_ref: str


class SchedulerHandlerDescriptorView(Protocol):
    execution_policy: SchedulerHandlerExecutionPolicyView


class SchedulerHandlerBindingView(Protocol):
    handler_ref: str
    descriptor: SchedulerHandlerDescriptorView


class SchedulerHandlerBindingResolver(Protocol):
    """Vue lecture seule du catalogue de handlers déjà composé."""

    def snapshot(self) -> tuple[SchedulerHandlerBindingView, ...]: ...

    def resolve_for(
        self,
        command: object,
        *,
        capability_ref: str,
        contract_version: int,
    ) -> SchedulerHandlerBindingView: ...


class SchedulerAdmissionInputsClient(Protocol):
    """Port asynchrone du client cellulaire PostgreSQL existant."""

    async def load_task_admission_inputs(
        self,
        *,
        command_ref: str,
        scheduler_ref: str,
    ) -> SchedulerTaskAdmissionSqlSnapshot: ...


class GitHubResearchLovePostgreSqlReadyTaskAdmissionReader:
    """Construit un candidat READY et un plan pur à partir des entrées SQL."""

    def __init__(
        self,
        *,
        postgresql_client: SchedulerAdmissionInputsClient,
        catalog: SchedulerHandlerBindingResolver,
        handler_admission_policies: Mapping[
            str, SchedulerResolvedHandlerAdmissionPolicy
        ],
        fairness_policy: SchedulerFairnessPolicy,
        scheduler_ref: str,
        utc_now: Callable[[], str],
        planner: SchedulerTaskAdmissionPlanner | None = None,
    ) -> None:
        if not callable(
            getattr(postgresql_client, "load_task_admission_inputs", None)
        ):
            raise TypeError(
                "postgresql_client doit exposer load_task_admission_inputs"
            )
        if not callable(getattr(catalog, "snapshot", None)) or not callable(
            getattr(catalog, "resolve_for", None)
        ):
            raise TypeError("catalog doit exposer snapshot et resolve_for")
        if not isinstance(fairness_policy, SchedulerFairnessPolicy):
            raise TypeError("fairness_policy doit être SchedulerFairnessPolicy")
        _require_typed_ref("scheduler_ref", scheduler_ref, "scheduler:")
        if not callable(utc_now):
            raise TypeError("utc_now doit être callable")
        if planner is not None and not isinstance(
            planner, SchedulerTaskAdmissionPlanner
        ):
            raise TypeError("planner doit être SchedulerTaskAdmissionPlanner")

        manifest = load_scheduler_handler_admission_manifest()
        expected_refs = {entry.handler_ref for entry in manifest}
        if not isinstance(handler_admission_policies, Mapping):
            raise TypeError("handler_admission_policies doit être un mapping")
        if set(handler_admission_policies) != expected_refs:
            raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                "les politiques résolues ne couvrent pas exactement les dix handlers"
            )
        for refs in manifest:
            resolved = handler_admission_policies[refs.handler_ref]
            if not isinstance(resolved, SchedulerResolvedHandlerAdmissionPolicy):
                raise TypeError(
                    "chaque politique doit être SchedulerResolvedHandlerAdmissionPolicy"
                )
            if resolved.refs != refs:
                raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                    "les références résolues divergent du manifeste: "
                    f"{refs.handler_ref}"
                )

        bindings = catalog.snapshot()
        binding_refs = {binding.handler_ref for binding in bindings}
        if len(bindings) != 10 or binding_refs != expected_refs:
            raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                "le catalogue doit exposer exactement les dix handlers du manifeste"
            )

        self._postgresql_client = postgresql_client
        self._catalog = catalog
        self._policies = MappingProxyType(dict(handler_admission_policies))
        self._fairness_policy = fairness_policy
        self._scheduler_ref = scheduler_ref
        self._utc_now = utc_now
        self._planner = planner or SchedulerTaskAdmissionPlanner()

    async def load_ready_task_admission(
        self,
        *,
        snapshot: SchedulerDurableGraphSnapshot,
        task_ref: str,
        command: GitHubResearchSchedulerCommand,
    ) -> GitHubResearchLoveReadyTaskAdmission:
        """Compatibilité unitaire pour les appels ciblant une seule tâche."""
        selection = await self.load_ready_task_admission_selection_for_candidates(
            snapshot=snapshot,
            ready_task_refs=(task_ref,),
            command=command,
            occurred_at=self._utc_now(),
        )
        if selection.task_ref != task_ref or not isinstance(
            selection.admission, GitHubResearchLoveReadyTaskAdmission
        ):
            raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                "la tâche READY n'est pas admise: " + selection.reason
            )
        return selection.admission

    async def load_ready_task_admission_selection_for_candidates(
        self,
        *,
        snapshot: SchedulerDurableGraphSnapshot,
        ready_task_refs: tuple[str, ...],
        command: GitHubResearchSchedulerCommand,
        occurred_at: str,
    ) -> SchedulerCanonicalTaskAdmissionSelection:
        """Arbitre les READY d'une commande en un seul plan et une admission.

        Le budget et l'inventaire SQL sont lus une seule fois. Le planner
        compare tous les candidats READY avec la fairness réelle, mais son
        plafond reste strictement un lancement pour ce cycle.
        """
        if not isinstance(snapshot, SchedulerDurableGraphSnapshot):
            raise TypeError("snapshot doit être SchedulerDurableGraphSnapshot")
        command_ref = getattr(command, "command_ref", None)
        if not isinstance(command_ref, str) or not command_ref.strip():
            raise TypeError("command doit exposer un command_ref typé")
        if snapshot.scheduler_ref != self._scheduler_ref:
            raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                "le snapshot appartient à un autre Scheduler"
            )
        if command_ref != snapshot.command_ref:
            raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                "la commande ne correspond pas au snapshot durable"
            )
        task_refs = tuple(ready_task_refs)
        if not task_refs or len(set(task_refs)) != len(task_refs):
            raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                "les références READY doivent être non vides et uniques"
            )
        snapshot_ready_refs = {
            task.task_ref
            for task in snapshot.graph.tasks
            if task.state is SchedulerTaskState.READY
        }
        if set(task_refs) != snapshot_ready_refs:
            raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                "le sélecteur doit recevoir toutes les tâches READY du snapshot"
            )

        candidate_inputs: list[
            tuple[SchedulerTask, SchedulerResolvedHandlerAdmissionPolicy]
        ] = []
        for task_ref in task_refs:
            try:
                task = snapshot.graph.task(task_ref)
            except KeyError as exc:
                raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                    "une tâche READY proposée est absente du graphe durable"
                ) from exc
            if task.state is not SchedulerTaskState.READY:
                raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                    "toutes les tâches proposées doivent être READY"
                )
            if task.command_ref != command_ref:
                raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                    "une tâche READY appartient à une autre commande"
                )
            try:
                binding = self._catalog.resolve_for(
                    command,
                    capability_ref=task.capability_ref,
                    contract_version=task.contract_version,
                )
            except LookupError as exc:
                raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                    "aucun handler du catalogue ne correspond à une capacité READY"
                ) from exc
            resolved = self._policies.get(binding.handler_ref)
            if resolved is None:
                raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                    "le handler résolu ne possède aucune politique d'admission"
                )
            declared = binding.descriptor.execution_policy
            if (
                declared.timeout_policy_ref != resolved.refs.timeout_policy_ref
                or declared.retry_policy_ref != resolved.refs.retry_policy_ref
                or declared.resource_profile_ref
                != resolved.refs.resource_profile_ref
            ):
                raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                    "la politique résolue diverge du descripteur Handler"
                )
            candidate_inputs.append((task, resolved))

        sql_snapshot = await self._postgresql_client.load_task_admission_inputs(
            command_ref=command_ref,
            scheduler_ref=self._scheduler_ref,
        )
        if not isinstance(sql_snapshot, SchedulerTaskAdmissionSqlSnapshot):
            raise TypeError(
                "PostgreSQL doit retourner SchedulerTaskAdmissionSqlSnapshot"
            )
        if (
            sql_snapshot.command_ref != command_ref
            or sql_snapshot.scheduler_ref != self._scheduler_ref
        ):
            raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                "les faits SQL appartiennent à une autre commande "
                "ou au mauvais Scheduler"
            )

        execution_budget = getattr(command, "execution_budget", None)
        if not isinstance(execution_budget, ResearchExecutionBudget):
            raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                "la commande ne porte pas de budget d'exécution typé"
            )
        if (
            execution_budget.max_scheduler_steps
            != sql_snapshot.max_scheduler_steps
            or execution_budget.max_specialist_visits
            != sql_snapshot.max_specialist_visits
            or execution_budget.max_wall_time_s
            != sql_snapshot.max_wall_time_seconds
        ):
            raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                "le budget durable SQL diverge du budget signé de la commande"
            )

        command_budget = SchedulerCommandExecutionBudget(
            budget_ref=sql_snapshot.budget_ref,
            command_ref=sql_snapshot.command_ref,
            max_scheduler_steps=sql_snapshot.max_scheduler_steps,
            consumed_scheduler_steps=sql_snapshot.consumed_scheduler_steps,
            max_specialist_visits=sql_snapshot.max_specialist_visits,
            consumed_specialist_visits=sql_snapshot.consumed_specialist_visits,
            started_at=sql_snapshot.started_at,
            deadline_at=_command_deadline_at(sql_snapshot),
        )
        candidates = tuple(
            SchedulerTaskAdmissionCandidate(
                task=task,
                command_budget=command_budget,
                task_budget=SchedulerTaskExecutionBudget(
                    budget_ref=_task_budget_ref(task.task_ref),
                    task_ref=task.task_ref,
                    max_attempts=task.max_attempts,
                    timeout_seconds=resolved.timeout_seconds,
                ),
                budget_charge=resolved.budget_charge,
                resource_profile=resolved.resource_profile,
                fairness_policy=self._fairness_policy,
                retry_policy=resolved.retry_policy,
                retry_not_before=task.retry_not_before,
            )
            for task, resolved in candidate_inputs
        )
        plan = self._planner.plan(
            candidates=candidates,
            inventory=sql_snapshot.resource_inventory,
            now=occurred_at,
            max_admissions=1,
        )
        admitted = tuple(
            decision
            for decision in plan.decisions
            if decision.status is SchedulerAdmissionStatus.ADMITTED
        )
        if len(admitted) > 1:
            raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
                "le planner a dépassé la limite d'une admission"
            )
        if not admitted:
            reason = (
                plan.decisions[0].reason.value
                if len(plan.decisions) == 1
                else ",".join(sorted({item.reason.value for item in plan.decisions}))
            )
            return SchedulerCanonicalTaskAdmissionSelection(
                task_ref=None,
                admission=None,
                plan_digest=plan.plan_digest,
                reason=reason,
            )
        selected_ref = admitted[0].task_ref
        selected_candidate = next(
            item for item in candidates if item.task.task_ref == selected_ref
        )
        admission = GitHubResearchLoveReadyTaskAdmission(
            candidate=selected_candidate,
            plan=plan,
        )
        return SchedulerCanonicalTaskAdmissionSelection(
            task_ref=selected_ref,
            admission=admission,
            plan_digest=plan.plan_digest,
            reason=admitted[0].reason.value,
        )


def _command_deadline_at(snapshot: SchedulerTaskAdmissionSqlSnapshot) -> str:
    try:
        started_at = datetime.fromisoformat(
            snapshot.started_at
        )
    except ValueError as exc:
        raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
            "started_at SQL n'est pas un horodatage ISO valide"
        ) from exc
    if started_at.tzinfo is None or started_at.utcoffset() is None:
        raise SchedulerPostgreSqlReadyTaskAdmissionReaderError(
            "started_at SQL doit être timezone-aware"
        )
    deadline = started_at.astimezone(UTC) + timedelta(
        seconds=snapshot.max_wall_time_seconds
    )
    return deadline.isoformat().replace("+00:00", "Z")


def _task_budget_ref(task_ref: str) -> str:
    digest = hashlib.sha256(task_ref.encode("utf-8")).hexdigest()[:24]
    return f"scheduler-task-budget:{digest}"


def _require_typed_ref(name: str, value: object, prefix: str) -> None:
    if (
        not isinstance(value, str)
        or not value.startswith(prefix)
        or not value[len(prefix) :].strip()
        or any(character.isspace() for character in value)
    ):
        raise ValueError(f"{name} doit commencer par {prefix}")


__all__ = (
    "GitHubResearchLovePostgreSqlReadyTaskAdmissionReader",
    "SchedulerPostgreSqlReadyTaskAdmissionReaderError",
)
