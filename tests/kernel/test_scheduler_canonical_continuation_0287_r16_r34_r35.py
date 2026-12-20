from __future__ import annotations

import asyncio
from dataclasses import dataclass

import pytest

from kernel.scheduler_canonical_continuation import (
    SchedulerCanonicalBoundedCycle,
    SchedulerCanonicalContinuationError,
    SchedulerCanonicalCycleBound,
    SchedulerCanonicalTaskAdmissionSelection,
    SchedulerContinuationStatus,
    SchedulerDurableContinuationPlanner,
    SchedulerDurableGraphSnapshot,
)
from kernel.scheduler_task_graph import SchedulerTaskGraph
from kernel.scheduler_task_model import (
    SchedulerTask,
    SchedulerTaskResult,
    SchedulerTaskState,
)

TIMES = iter(
    (
        "2026-07-19T20:00:00Z",
        "2026-07-19T20:00:01Z",
        "2026-07-19T20:00:02Z",
        "2026-07-19T20:00:03Z",
        "2026-07-19T20:00:04Z",
        "2026-07-19T20:00:05Z",
        "2026-07-19T20:00:06Z",
        "2026-07-19T20:00:07Z",
    )
)


def _task() -> SchedulerTask:
    return SchedulerTask.plan(
        task_ref="scheduler-task:root",
        command_ref="scheduler-command:test",
        task_kind_ref="task-kind:test",
        capability_ref="capability:test",
        contract_version=1,
        priority=60,
        max_attempts=2,
        created_at="2026-07-19T19:59:00Z",
    )


def _graph(task: SchedulerTask | None = None) -> SchedulerTaskGraph:
    return SchedulerTaskGraph.create(
        graph_ref="scheduler-task-graph:test",
        command_ref="scheduler-command:test",
        created_at="2026-07-19T19:59:00Z",
        tasks=(task or _task(),),
    )


def _snapshot(graph: SchedulerTaskGraph, *, revision: int = 1, loaded_at: str = "2026-07-19T20:00:00Z") -> SchedulerDurableGraphSnapshot:
    return SchedulerDurableGraphSnapshot.create(
        command_ref="scheduler-command:test",
        scheduler_ref="scheduler:canonical",
        durable_revision=revision,
        loaded_at=loaded_at,
        graph=graph,
    )


def test_planner_promotes_root_task_and_exposes_ready_order() -> None:
    decision = SchedulerDurableContinuationPlanner().plan(
        snapshot=_snapshot(_graph()),
        occurred_at="2026-07-19T20:00:01Z",
        actor_ref="actor:scheduler",
        cause_ref="cause:durable-continuation",
    )

    assert decision.status is SchedulerContinuationStatus.READY
    assert decision.promotion.changed is True
    assert decision.ready_task_refs == ("scheduler-task:root",)
    assert decision.next_ready_task_ref == "scheduler-task:root"


@dataclass(frozen=True)
class _Outcome:
    outcome_ref: str


class _Store:
    def __init__(self, snapshot: SchedulerDurableGraphSnapshot) -> None:
        self.snapshot = snapshot
        self.commits = 0
        self.loads = 0

    def load_snapshot(self, *, command_ref: str, scheduler_ref: str, loaded_at: str) -> SchedulerDurableGraphSnapshot:
        self.loads += 1
        return SchedulerDurableGraphSnapshot.create(
            command_ref=command_ref,
            scheduler_ref=scheduler_ref,
            durable_revision=self.snapshot.durable_revision,
            loaded_at=loaded_at,
            graph=self.snapshot.graph,
            source_transaction_ref=self.snapshot.source_transaction_ref,
        )

    def commit_promotion(self, *, snapshot, promotion, committed_at, actor_ref, cause_ref):
        self.commits += 1
        self.snapshot = SchedulerDurableGraphSnapshot.create(
            command_ref=snapshot.command_ref,
            scheduler_ref=snapshot.scheduler_ref,
            durable_revision=snapshot.durable_revision + 1,
            loaded_at=committed_at,
            graph=promotion.graph,
            source_transaction_ref="scheduler-transaction:promotion",
        )
        return self.snapshot


class _AsyncStore(_Store):
    async def load_snapshot(self, *, command_ref, scheduler_ref, loaded_at):
        return super().load_snapshot(
            command_ref=command_ref,
            scheduler_ref=scheduler_ref,
            loaded_at=loaded_at,
        )

    async def commit_promotion(
        self, *, snapshot, promotion, committed_at, actor_ref, cause_ref
    ):
        return super().commit_promotion(
            snapshot=snapshot,
            promotion=promotion,
            committed_at=committed_at,
            actor_ref=actor_ref,
            cause_ref=cause_ref,
        )


class _Runner:
    def __init__(self, store: _Store) -> None:
        self.store = store
        self.calls: list[str] = []

    async def select_ready_task_admission(
        self, *, snapshot, ready_task_refs, occurred_at
    ):
        _ = snapshot, occurred_at
        return SchedulerCanonicalTaskAdmissionSelection(
            task_ref=ready_task_refs[0],
            admission=object(),
            plan_digest="sha256:" + "a" * 64,
            reason="admitted",
        )

    async def run_ready_task(
        self, *, snapshot, task_ref, admission_selection
    ):
        assert admission_selection.task_ref == task_ref
        assert admission_selection.admission is not None
        self.calls.append(task_ref)
        ready = snapshot.graph.task(task_ref)
        started = ready.start_attempt(
            handler_ref="handler:test",
            contract_version=1,
            started_at="2026-07-19T20:00:02Z",
            deadline_at="2026-07-19T20:10:00Z",
            actor_ref="actor:scheduler",
            cause_ref="cause:test-run",
        )
        result = SchedulerTaskResult.create(
            task_ref=task_ref,
            attempt_ref=started.attempt.attempt_ref,
            result_type_ref="result-type:test",
            completed_at="2026-07-19T20:00:03Z",
        )
        completion = started.task.complete_attempt(
            attempt=started.attempt,
            result=result,
            occurred_at="2026-07-19T20:00:03Z",
            actor_ref="actor:scheduler",
            cause_ref="cause:test-complete",
        )
        graph = SchedulerTaskGraph.create(
            graph_ref=snapshot.graph.graph_ref,
            command_ref=snapshot.command_ref,
            created_at=snapshot.graph.created_at,
            tasks=(
                completion.task,
                *(
                    item
                    for item in snapshot.graph.tasks
                    if item.task_ref != task_ref
                ),
            ),
        )
        self.store.snapshot = SchedulerDurableGraphSnapshot.create(
            command_ref=snapshot.command_ref,
            scheduler_ref=snapshot.scheduler_ref,
            durable_revision=snapshot.durable_revision + 1,
            loaded_at="2026-07-19T20:00:03Z",
            graph=graph,
            source_transaction_ref="scheduler-handler-execution-transaction:test",
        )
        return _Outcome("handler-outcome:test")


def test_bounded_cycle_promotes_executes_reloads_and_stops_on_completion() -> None:
    global TIMES
    TIMES = iter(
        (
            "2026-07-19T20:00:00Z",
            "2026-07-19T20:00:01Z",
            "2026-07-19T20:00:04Z",
            "2026-07-19T20:00:05Z",
            "2026-07-19T20:00:06Z",
        )
    )
    store = _Store(_snapshot(_graph()))
    runner = _Runner(store)
    cycle = SchedulerCanonicalBoundedCycle(
        store=store,
        step_runner=runner,
        clock=lambda: next(TIMES),
        running_probe=lambda: True,
    )

    report = asyncio.run(
        cycle.run(
            command_ref="scheduler-command:test",
            scheduler_ref="scheduler:canonical",
            actor_ref="actor:scheduler",
            cause_ref="cause:bounded-cycle",
            bound=SchedulerCanonicalCycleBound(max_task_steps=4),
        )
    )

    assert report.completed_task_steps == 1
    assert report.final_status is SchedulerContinuationStatus.COMPLETED
    assert report.bound_exhausted is False
    assert report.stopped_cooperatively is False
    assert runner.calls == ["scheduler-task:root"]
    assert store.commits == 1


def test_bounded_cycle_awaits_cellular_continuation_operations() -> None:
    global TIMES
    TIMES = iter(
        (
            "2026-07-19T20:00:00Z",
            "2026-07-19T20:00:01Z",
            "2026-07-19T20:00:04Z",
            "2026-07-19T20:00:05Z",
            "2026-07-19T20:00:06Z",
        )
    )
    store = _AsyncStore(_snapshot(_graph()))
    runner = _Runner(store)
    cycle = SchedulerCanonicalBoundedCycle(
        store=store,
        step_runner=runner,
        clock=lambda: next(TIMES),
        running_probe=lambda: True,
    )

    report = asyncio.run(
        cycle.run(
            command_ref="scheduler-command:test",
            scheduler_ref="scheduler:canonical",
            actor_ref="actor:scheduler",
            cause_ref="cause:bounded-cycle",
            bound=SchedulerCanonicalCycleBound(max_task_steps=4),
        )
    )

    assert report.completed_task_steps == 1
    assert report.final_status is SchedulerContinuationStatus.COMPLETED
    assert runner.calls == ["scheduler-task:root"]
    assert store.commits == 1


def test_cycle_refuses_to_start_a_scheduler_it_does_not_own() -> None:
    store = _Store(_snapshot(_graph()))
    cycle = SchedulerCanonicalBoundedCycle(
        store=store,
        step_runner=_Runner(store),
        clock=lambda: "2026-07-19T20:00:00Z",
        running_probe=lambda: False,
    )

    with pytest.raises(
        SchedulerCanonicalContinuationError,
        match="doit déjà être actif",
    ):
        asyncio.run(
            cycle.run(
                command_ref="scheduler-command:test",
                scheduler_ref="scheduler:canonical",
                actor_ref="actor:scheduler",
                cause_ref="cause:bounded-cycle",
                bound=SchedulerCanonicalCycleBound(max_task_steps=1),
            )
        )


def test_cycle_uses_the_admitted_candidate_and_stops_after_one_admission() -> None:
    global TIMES
    TIMES = iter(
        (
            "2026-07-19T20:00:00Z",
            "2026-07-19T20:00:01Z",
            "2026-07-19T20:00:04Z",
            "2026-07-19T20:00:05Z",
            "2026-07-19T20:00:06Z",
        )
    )
    first = _task()
    second = SchedulerTask.plan(
        task_ref="scheduler-task:second",
        command_ref="scheduler-command:test",
        task_kind_ref="task-kind:test",
        capability_ref="capability:test",
        contract_version=1,
        priority=60,
        max_attempts=2,
        created_at="2026-07-19T19:59:00Z",
    )
    graph = SchedulerTaskGraph.create(
        graph_ref="scheduler-task-graph:test",
        command_ref="scheduler-command:test",
        created_at="2026-07-19T19:59:00Z",
        tasks=(first, second),
    )
    store = _Store(_snapshot(graph))

    class SelectSecondRunner(_Runner):
        async def select_ready_task_admission(
            self, *, snapshot, ready_task_refs, occurred_at
        ):
            _ = snapshot, occurred_at
            assert len(ready_task_refs) == 2
            return SchedulerCanonicalTaskAdmissionSelection(
                task_ref=ready_task_refs[1],
                admission=object(),
                plan_digest="sha256:" + "b" * 64,
                reason="admitted",
            )

    runner = SelectSecondRunner(store)
    report = asyncio.run(
        SchedulerCanonicalBoundedCycle(
            store=store,
            step_runner=runner,
            clock=lambda: next(TIMES),
            running_probe=lambda: True,
        ).run(
            command_ref="scheduler-command:test",
            scheduler_ref="scheduler:canonical",
            actor_ref="actor:scheduler",
            cause_ref="cause:bounded-cycle",
            bound=SchedulerCanonicalCycleBound(max_task_steps=4),
        )
    )

    assert runner.calls == ["scheduler-task:second"]
    assert report.completed_task_steps == 1
    assert report.max_admissions_per_cycle == 1
    assert report.admission_plan_digests == ("sha256:" + "b" * 64,)
    assert report.admission_reasons == ("admitted",)
    assert report.final_status is SchedulerContinuationStatus.READY
    assert store.snapshot.graph.task("scheduler-task:root").state is SchedulerTaskState.READY


def test_cycle_stays_idle_when_all_ready_candidates_are_deferred() -> None:
    global TIMES
    TIMES = iter(
        (
            "2026-07-19T20:00:00Z",
            "2026-07-19T20:00:01Z",
            "2026-07-19T20:00:02Z",
        )
    )
    store = _Store(_snapshot(_graph()))

    class DeferredRunner(_Runner):
        async def select_ready_task_admission(
            self, *, snapshot, ready_task_refs, occurred_at
        ):
            _ = snapshot, ready_task_refs, occurred_at
            return SchedulerCanonicalTaskAdmissionSelection(
                task_ref=None,
                admission=None,
                plan_digest="sha256:" + "c" * 64,
                reason="resource-unavailable",
            )

    runner = DeferredRunner(store)
    report = asyncio.run(
        SchedulerCanonicalBoundedCycle(
            store=store,
            step_runner=runner,
            clock=lambda: next(TIMES),
            running_probe=lambda: True,
        ).run(
            command_ref="scheduler-command:test",
            scheduler_ref="scheduler:canonical",
            actor_ref="actor:scheduler",
            cause_ref="cause:bounded-cycle",
            bound=SchedulerCanonicalCycleBound(max_task_steps=4),
        )
    )

    assert runner.calls == []
    assert report.completed_task_steps == 0
    assert report.final_status is SchedulerContinuationStatus.READY
    assert report.admission_plan_digests == ("sha256:" + "c" * 64,)
    assert report.admission_reasons == ("resource-unavailable",)


def test_cycle_bound_rejects_multiple_admissions() -> None:
    with pytest.raises(
        SchedulerCanonicalContinuationError,
        match="une seule admission",
    ):
        SchedulerCanonicalCycleBound(
            max_task_steps=4,
            max_admissions_per_cycle=2,
        )





def test_cycle_reuses_the_committed_snapshot_on_the_next_tick() -> None:
    global TIMES
    TIMES = iter(
        (
            "2026-07-19T20:00:00Z",
            "2026-07-19T20:00:01Z",
            "2026-07-19T20:00:04Z",
            "2026-07-19T20:00:05Z",
            "2026-07-19T20:00:06Z",
            "2026-07-19T20:00:07Z",
            "2026-07-19T20:00:08Z",
            "2026-07-19T20:00:09Z",
            "2026-07-19T20:00:10Z",
            "2026-07-19T20:00:11Z",
        )
    )
    store = _Store(_snapshot(_graph()))
    runner = _Runner(store)
    running = {"value": True}
    cycle = SchedulerCanonicalBoundedCycle(
        store=store,
        step_runner=runner,
        clock=lambda: next(TIMES),
        running_probe=lambda: running["value"],
    )
    arguments = {
        "command_ref": "scheduler-command:test",
        "scheduler_ref": "scheduler:canonical",
        "actor_ref": "actor:scheduler",
        "cause_ref": "cause:bounded-cycle",
        "bound": SchedulerCanonicalCycleBound(max_task_steps=4),
    }

    first_report = asyncio.run(cycle.run(**arguments))
    assert first_report.final_status is SchedulerContinuationStatus.COMPLETED
    assert first_report.completed_task_steps == 1
    assert store.loads == 2

    next_tick = asyncio.run(cycle.run(**arguments))
    assert next_tick.final_status is SchedulerContinuationStatus.COMPLETED
    assert next_tick.completed_task_steps == 0
    assert store.loads == 2
    assert runner.calls == ["scheduler-task:root"]

    running["value"] = False
    with pytest.raises(
        SchedulerCanonicalContinuationError,
        match="doit déjà être actif",
    ):
        asyncio.run(cycle.run(**arguments))

    running["value"] = True
    resumed_tick = asyncio.run(cycle.run(**arguments))
    assert resumed_tick.final_status is SchedulerContinuationStatus.COMPLETED
    assert resumed_tick.completed_task_steps == 0
    assert store.loads == 3


def test_cycle_reconciles_running_attempts_before_planning_new_work() -> None:
    global TIMES
    TIMES = iter(
        (
            "2026-07-19T20:00:00Z",
            "2026-07-19T20:00:01Z",
            "2026-07-19T20:00:02Z",
        )
    )
    ready = _task().mark_ready(
        dependency_states={},
        occurred_at="2026-07-19T19:59:30Z",
        actor_ref="actor:scheduler",
        cause_ref="cause:ready",
    ).task
    started = ready.start_attempt(
        handler_ref="handler:test",
        contract_version=1,
        started_at="2026-07-19T19:59:40Z",
        deadline_at="2026-07-19T20:10:00Z",
        actor_ref="actor:scheduler",
        cause_ref="cause:launch",
        provider_ref="provider:worker",
        execution_boundary=__import__(
            "kernel.scheduler_task_model", fromlist=["SchedulerExecutionBoundary"]
        ).SchedulerExecutionBoundary.REMOTE_SERVICE,
    )
    store = _Store(_snapshot(_graph(started.task)))

    class ReconciledRunner(_Runner):
        def __init__(self, value: _Store) -> None:
            super().__init__(value)
            self.reconciliation_calls = 0

        async def reconcile_running_attempts(
            self, *, snapshot, occurred_at, actor_ref
        ):
            self.reconciliation_calls += 1
            mutation = snapshot.graph.task("scheduler-task:root").interrupt_attempt(
                attempt=started.attempt,
                occurred_at=occurred_at,
                actor_ref=actor_ref,
                cause_ref="provider-closure:proof-1",
            )
            recovered_graph = SchedulerTaskGraph.create(
                graph_ref=snapshot.graph.graph_ref,
                command_ref=snapshot.command_ref,
                created_at=snapshot.graph.created_at,
                tasks=(mutation.task,),
            )
            self.store.snapshot = _snapshot(
                recovered_graph,
                revision=snapshot.durable_revision + 1,
                loaded_at=occurred_at,
            )
            return self.store.snapshot

    runner = ReconciledRunner(store)
    report = asyncio.run(
        SchedulerCanonicalBoundedCycle(
            store=store,
            step_runner=runner,
            clock=lambda: next(TIMES),
            running_probe=lambda: True,
        ).run(
            command_ref="scheduler-command:test",
            scheduler_ref="scheduler:canonical",
            actor_ref="actor:scheduler",
            cause_ref="cause:bounded-cycle",
            bound=SchedulerCanonicalCycleBound(max_task_steps=4),
        )
    )

    assert runner.reconciliation_calls == 1
    assert runner.calls == []
    assert report.completed_task_steps == 0
    assert report.final_status is SchedulerContinuationStatus.BLOCKED
    assert store.snapshot.graph.task("scheduler-task:root").state is SchedulerTaskState.INTERRUPTED
