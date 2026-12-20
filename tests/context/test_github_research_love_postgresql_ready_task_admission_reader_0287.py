from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import cast

import pytest

from context.github_research_love_canonical_ready_task_binding_0287 import (
    GitHubResearchLoveReadyTaskAdmission,
)
from context.github_research_love_postgresql_ready_task_admission_reader_0287 import (
    GitHubResearchLovePostgreSqlReadyTaskAdmissionReader,
    SchedulerPostgreSqlReadyTaskAdmissionReaderError,
)
from context.github_research_scheduler_command_0287 import (
    GitHubResearchSchedulerCommand,
    ResearchExecutionBudget,
)
from context.scheduler_handler_admission_manifest_0287 import (
    load_scheduler_handler_admission_manifest,
)
from context.scheduler_handler_admission_policy_resolver_0287 import (
    resolve_scheduler_handler_admission_policies,
)
from context.scheduler_task_launch_sql_authority_0287 import (
    SCHEDULER_TASK_ADMISSION_SQL_SNAPSHOT_SCHEMA,
    SchedulerTaskAdmissionSqlSnapshot,
)
from kernel.scheduler_canonical_continuation import (
    SchedulerCanonicalTaskAdmissionSelection,
    SchedulerDurableGraphSnapshot,
)
from kernel.scheduler_task_admission import (
    SchedulerAdmissionStatus,
    SchedulerFairnessPolicy,
    SchedulerResourceInventoryItem,
)
from kernel.scheduler_task_graph import SchedulerTaskGraph
from kernel.scheduler_task_model import SchedulerTask

COMMAND_REF = "scheduler-command:reader"
SCHEDULER_REF = "scheduler:main"
STARTED_AT = "2026-07-19T10:00:00Z"
NOW = "2026-07-19T11:00:00Z"
HANDLER_REF = "handler:github-research-love-prepare-first-visit-v1"


@dataclass(frozen=True, slots=True)
class _Command:
    command_ref: str
    execution_budget: ResearchExecutionBudget


@dataclass(frozen=True, slots=True)
class _SqlPolicy:
    timeout_policy_ref: str
    retry_policy_ref: str
    resource_profile_ref: str


@dataclass(frozen=True, slots=True)
class _Descriptor:
    execution_policy: _SqlPolicy


@dataclass(frozen=True, slots=True)
class _Binding:
    handler_ref: str
    descriptor: _Descriptor


class _Catalog:
    def __init__(
        self,
        *,
        selected_handler_ref: str = HANDLER_REF,
        declared_retry_ref: str | None = None,
    ) -> None:
        self.selected_handler_ref = selected_handler_ref
        self.bindings: list[_Binding] = []
        for refs in load_scheduler_handler_admission_manifest():
            retry_ref = (
                declared_retry_ref
                if refs.handler_ref == selected_handler_ref
                and declared_retry_ref is not None
                else refs.retry_policy_ref
            )
            binding = _Binding(
                handler_ref=refs.handler_ref,
                descriptor=_Descriptor(
                    execution_policy=_SqlPolicy(
                        timeout_policy_ref=refs.timeout_policy_ref,
                        retry_policy_ref=retry_ref,
                        resource_profile_ref=refs.resource_profile_ref,
                    )
                ),
            )
            self.bindings.append(binding)

    def snapshot(self) -> tuple[_Binding, ...]:
        return tuple(self.bindings)

    def resolve_for(
        self,
        command: object,
        *,
        capability_ref: str,
        contract_version: int,
    ) -> _Binding:
        assert command.command_ref == COMMAND_REF
        assert capability_ref == "capability:reader-test"
        assert contract_version == 1
        return next(
            item
            for item in self.bindings
            if item.handler_ref == self.selected_handler_ref
        )


class _SqlClient:
    def __init__(self, snapshot: SchedulerTaskAdmissionSqlSnapshot) -> None:
        self.snapshot = snapshot
        self.calls: list[tuple[str, str]] = []

    async def load_task_admission_inputs(
        self,
        *,
        command_ref: str,
        scheduler_ref: str,
    ) -> SchedulerTaskAdmissionSqlSnapshot:
        self.calls.append((command_ref, scheduler_ref))
        return self.snapshot


def _command(command_ref: str = COMMAND_REF) -> _Command:
    return _Command(
        command_ref=command_ref,
        execution_budget=ResearchExecutionBudget(
            max_scheduler_steps=16,
            max_specialist_visits=2,
            max_wall_time_s=7200.0,
        ),
    )


def _resolved_policies():
    manifest = load_scheduler_handler_admission_manifest()
    handlers: dict[str, dict[str, object]] = {}
    profiles: dict[str, dict[str, dict[str, object]]] = {}
    for index, refs in enumerate(manifest, start=1):
        handlers[refs.handler_ref] = {
            "timeout_policy_ref": refs.timeout_policy_ref,
            "timeout_seconds": 50 + index,
            "retry_policy_ref": refs.retry_policy_ref,
            "retry_base_delay_seconds": 2,
            "retry_multiplier": 2,
            "retry_max_delay_seconds": 120,
            "resource_profile_ref": refs.resource_profile_ref,
            "budget_scheduler_steps": 1,
            "budget_specialist_visits": (
                1 if "specialist" in refs.handler_ref else 0
            ),
        }
        profiles.setdefault(
            refs.resource_profile_ref,
            {
                "resource:reader-slot": {
                    "amount": 1,
                    "exclusive": False,
                }
            },
        )
    return resolve_scheduler_handler_admission_policies(
        handler_settings=handlers,
        resource_profile_settings=profiles,
    )


def _task(
    *,
    command_ref: str = COMMAND_REF,
    task_ref: str = "scheduler-task:reader",
    priority: int = 45,
) -> SchedulerTask:
    planned = SchedulerTask.plan(
        task_ref=task_ref,
        command_ref=command_ref,
        task_kind_ref="task-kind:reader-test",
        capability_ref="capability:reader-test",
        contract_version=1,
        priority=priority,
        max_attempts=3,
        created_at=STARTED_AT,
    )
    return planned.mark_ready(
        dependency_states={},
        occurred_at=NOW,
        actor_ref="scheduler:main",
        cause_ref="scheduler-cause:ready",
    ).task


def _graph_snapshot(
    task: SchedulerTask | tuple[SchedulerTask, ...],
) -> SchedulerDurableGraphSnapshot:
    tasks = (task,) if isinstance(task, SchedulerTask) else task
    graph = SchedulerTaskGraph.create(
        graph_ref="scheduler-task-graph:reader",
        command_ref=tasks[0].command_ref,
        created_at=STARTED_AT,
        tasks=tasks,
    )
    return SchedulerDurableGraphSnapshot.create(
        command_ref=tasks[0].command_ref,
        scheduler_ref=SCHEDULER_REF,
        durable_revision=1,
        loaded_at=NOW,
        graph=graph,
        source_transaction_ref="scheduler-transaction:reader",
    )


def _sql_snapshot(
    *,
    command_ref: str = COMMAND_REF,
    scheduler_ref: str = SCHEDULER_REF,
    inventory: tuple[SchedulerResourceInventoryItem, ...] | None = None,
    max_wall_time_seconds: float = 7200.0,
) -> SchedulerTaskAdmissionSqlSnapshot:
    return SchedulerTaskAdmissionSqlSnapshot(
        schema=SCHEDULER_TASK_ADMISSION_SQL_SNAPSHOT_SCHEMA,
        command_ref=command_ref,
        scheduler_ref=scheduler_ref,
        budget_ref="scheduler-command-budget:reader",
        max_scheduler_steps=16,
        consumed_scheduler_steps=2,
        max_specialist_visits=2,
        consumed_specialist_visits=0,
        max_wall_time_seconds=max_wall_time_seconds,
        started_at=STARTED_AT,
        resource_inventory=(
            inventory
            if inventory is not None
            else (SchedulerResourceInventoryItem("resource:reader-slot", 2, 0),)
        ),
    )


def _reader(
    client: _SqlClient,
    *,
    catalog: _Catalog | None = None,
):
    return GitHubResearchLovePostgreSqlReadyTaskAdmissionReader(
        postgresql_client=client,
        catalog=catalog or _Catalog(),
        handler_admission_policies=_resolved_policies(),
        fairness_policy=SchedulerFairnessPolicy(
            policy_ref="fairness-policy:initial-aging",
            aging_interval_seconds=60,
            aging_priority_points=1,
            maximum_priority=100,
            deadline_boost_window_seconds=0,
            deadline_boost_points=0,
        ),
        scheduler_ref=SCHEDULER_REF,
        utc_now=lambda: NOW,
    )


def test_reader_rehydrates_sql_facts_and_builds_the_existing_typed_admission() -> None:
    task = _task()
    client = _SqlClient(_sql_snapshot())
    reader = _reader(client)

    admission = asyncio.run(
        reader.load_ready_task_admission(
            snapshot=_graph_snapshot(task),
            task_ref=task.task_ref,
            command=cast(GitHubResearchSchedulerCommand, _command()),
        )
    )

    assert admission.candidate.task == task
    assert admission.candidate.command_budget.budget_ref == (
        "scheduler-command-budget:reader"
    )
    assert admission.candidate.command_budget.deadline_at == (
        "2026-07-19T12:00:00Z"
    )
    assert admission.candidate.task_budget.timeout_seconds == 51
    assert admission.candidate.retry_policy.policy_ref == (
        "retry-policy:github-research-love-prepare-first-visit-v1"
    )
    assert admission.candidate.resource_profile.profile_ref == (
        "resource-profile:love-first-visit-preparation-v1"
    )
    assert admission.plan.decisions[0].status is SchedulerAdmissionStatus.ADMITTED
    assert admission.plan.decisions[0].reservation is not None
    assert client.calls == [(COMMAND_REF, SCHEDULER_REF)]


def test_reader_refuses_resource_deferral_without_creating_a_reservation() -> None:
    task = _task()
    client = _SqlClient(_sql_snapshot(inventory=()))
    reader = _reader(client)

    with pytest.raises(
        SchedulerPostgreSqlReadyTaskAdmissionReaderError,
        match="resource-unavailable",
    ):
        asyncio.run(
            reader.load_ready_task_admission(
                snapshot=_graph_snapshot(task),
                task_ref=task.task_ref,
                command=cast(GitHubResearchSchedulerCommand, _command()),
            )
        )

    assert client.calls == [(COMMAND_REF, SCHEDULER_REF)]


def test_reader_refuses_a_mismatched_command_before_cellular_read() -> None:
    task = _task()
    client = _SqlClient(_sql_snapshot())
    reader = _reader(client)

    with pytest.raises(
        SchedulerPostgreSqlReadyTaskAdmissionReaderError,
        match="ne correspond pas",
    ):
        asyncio.run(
            reader.load_ready_task_admission(
                snapshot=_graph_snapshot(task),
                task_ref=task.task_ref,
                command=cast(
                    GitHubResearchSchedulerCommand,
                    _command("scheduler-command:other"),
                ),
            )
        )

    assert client.calls == []


def test_reader_refuses_sql_budget_drift_from_the_signed_command() -> None:
    task = _task()
    client = _SqlClient(_sql_snapshot(max_wall_time_seconds=3600.0))
    reader = _reader(client)

    with pytest.raises(
        SchedulerPostgreSqlReadyTaskAdmissionReaderError,
        match="budget durable SQL diverge",
    ):
        asyncio.run(
            reader.load_ready_task_admission(
                snapshot=_graph_snapshot(task),
                task_ref=task.task_ref,
                command=cast(GitHubResearchSchedulerCommand, _command()),
            )
        )

    assert client.calls == [(COMMAND_REF, SCHEDULER_REF)]


def test_reader_refuses_handler_policy_drift_before_cellular_read() -> None:
    task = _task()
    client = _SqlClient(_sql_snapshot())
    catalog = _Catalog(declared_retry_ref="retry-policy:initial-exponential")
    reader = _reader(client, catalog=catalog)

    with pytest.raises(
        SchedulerPostgreSqlReadyTaskAdmissionReaderError,
        match="diverge du descripteur",
    ):
        asyncio.run(
            reader.load_ready_task_admission(
                snapshot=_graph_snapshot(task),
                task_ref=task.task_ref,
                command=cast(GitHubResearchSchedulerCommand, _command()),
            )
        )

    assert client.calls == []


def test_reader_arbitrates_all_ready_candidates_with_one_sql_snapshot() -> None:
    lower = _task(task_ref="scheduler-task:lower-priority", priority=20)
    higher = _task(task_ref="scheduler-task:higher-priority", priority=90)
    client = _SqlClient(_sql_snapshot())
    reader = _reader(client)

    selection = asyncio.run(
        reader.load_ready_task_admission_selection_for_candidates(
            snapshot=_graph_snapshot((lower, higher)),
            ready_task_refs=(lower.task_ref, higher.task_ref),
            command=cast(GitHubResearchSchedulerCommand, _command()),
            occurred_at=NOW,
        )
    )

    assert isinstance(selection, SchedulerCanonicalTaskAdmissionSelection)
    assert selection.task_ref == higher.task_ref
    assert isinstance(
        selection.admission, GitHubResearchLoveReadyTaskAdmission
    )
    assert selection.admission.candidate.task == higher
    assert len(selection.admission.plan.decisions) == 2
    assert sum(
        item.status is SchedulerAdmissionStatus.ADMITTED
        for item in selection.admission.plan.decisions
    ) == 1
    assert client.calls == [(COMMAND_REF, SCHEDULER_REF)]


def test_reader_returns_idle_selection_when_no_ready_candidate_is_admissible() -> None:
    task = _task()
    client = _SqlClient(_sql_snapshot(inventory=()))
    reader = _reader(client)

    selection = asyncio.run(
        reader.load_ready_task_admission_selection_for_candidates(
            snapshot=_graph_snapshot(task),
            ready_task_refs=(task.task_ref,),
            command=cast(GitHubResearchSchedulerCommand, _command()),
            occurred_at=NOW,
        )
    )

    assert selection.task_ref is None
    assert selection.admission is None
    assert selection.reason == "resource-unavailable"
    assert selection.plan_digest.startswith("sha256:")
    assert client.calls == [(COMMAND_REF, SCHEDULER_REF)]


def test_reader_rejects_a_partial_ready_candidate_set_before_sql_read() -> None:
    first = _task(task_ref="scheduler-task:first-ready", priority=70)
    second = _task(task_ref="scheduler-task:second-ready", priority=60)
    client = _SqlClient(_sql_snapshot())
    reader = _reader(client)

    with pytest.raises(
        SchedulerPostgreSqlReadyTaskAdmissionReaderError,
        match="toutes les tâches READY",
    ):
        asyncio.run(
            reader.load_ready_task_admission_selection_for_candidates(
                snapshot=_graph_snapshot((first, second)),
                ready_task_refs=(first.task_ref,),
                command=cast(GitHubResearchSchedulerCommand, _command()),
                occurred_at=NOW,
            )
        )

    assert client.calls == []

