from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import cast

import pytest

from context.github_research_love_transactional_step_runner_0287 import (
    GitHubResearchLoveTransactionalStepRunner,
    build_github_research_love_transactional_step_runner,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from kernel.scheduler_canonical_continuation import (
    SchedulerCanonicalTaskAdmissionSelection,
    SchedulerDurableGraphSnapshot,
)
from kernel.scheduler_handler_execution import (
    SchedulerExecutionBoundary,
    SchedulerHandlerCloseReceipt,
    SchedulerHandlerExecutionService,
    SchedulerHandlerRecoveryCandidate,
    SchedulerHandlerRecoveryReconciliation,
    SchedulerHandlerRecoveryStatus,
)
from kernel.scheduler_handler_execution_completion import (
    SchedulerHandlerExecutionCommit,
)
from kernel.scheduler_handler_instance_lifecycle import (
    SchedulerHandlerInstanceLifecycleService,
)
from kernel.scheduler_task_graph import SchedulerTaskGraph
from kernel.scheduler_task_launch_preparation import (
    SchedulerTaskLaunchPreparationService,
)
from kernel.scheduler_task_model import SchedulerTask, SchedulerTaskState


class ContinuationStore:
    def load_snapshot(self, **_kwargs):
        raise AssertionError("not called")


class LaunchTransaction:
    def commit_launch(self, **_kwargs):
        raise AssertionError("not called")


class CompletionTransaction:
    def commit_outcome(self, **_kwargs):
        raise AssertionError("not called")


class SchedulerCellAccess:
    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
        data_payload: bytes | None = None,
        data_handle_id: str | None = None,
        data_content_schema: str | None = None,
        data_zone: str = "scheduler-input",
    ) -> dict[str, object]:
        raise AssertionError("not called")


class InputProvider:
    def __init__(self) -> None:
        self.selection = SchedulerCanonicalTaskAdmissionSelection(
            task_ref="scheduler-task:selected",
            admission=object(),
            plan_digest="sha256:" + "d" * 64,
            reason="admitted",
        )
        self.selection_request: dict[str, object] | None = None

    def select_ready_task_admission(self, **kwargs: object):
        self.selection_request = kwargs
        return self.selection

    def load_ready_task_execution_input(self, **_kwargs):
        raise AssertionError("not called")


def test_factory_keeps_installed_transaction_identities() -> None:
    continuation = ContinuationStore()
    launch = LaunchTransaction()
    completion = CompletionTransaction()
    provider = InputProvider()
    runner = build_github_research_love_transactional_step_runner(
        scheduler_ref="scheduler:canonical",
        continuation_store=continuation,
        task_launch_transaction=launch,
        handler_execution_transaction=completion,
        ready_task_input_provider=provider,
    )
    assert isinstance(runner, GitHubResearchLoveTransactionalStepRunner)
    assert runner._continuation_store is continuation
    assert runner._task_launch_transaction is launch
    assert runner._handler_execution_transaction is completion
    assert runner._ready_task_input_provider is provider


def test_factory_fails_closed_without_ready_task_provider() -> None:
    with pytest.raises(TypeError):
        factory = cast(Callable[..., object], build_github_research_love_transactional_step_runner)
        factory(
            scheduler_ref="scheduler:canonical",
            continuation_store=ContinuationStore(),
            task_launch_transaction=LaunchTransaction(),
            handler_execution_transaction=CompletionTransaction(),
        )


def test_factory_preserves_injected_canonical_execution_service_identities() -> None:
    launch = SchedulerTaskLaunchPreparationService()
    lifecycle = SchedulerHandlerInstanceLifecycleService()
    execution = SchedulerHandlerExecutionService()
    postgresql_client = PostgreSqlCellClient(SchedulerCellAccess())
    base_revision_ref = "context-revision:love-base"

    runner = build_github_research_love_transactional_step_runner(
        scheduler_ref="scheduler:canonical",
        continuation_store=ContinuationStore(),
        task_launch_transaction=LaunchTransaction(),
        handler_execution_transaction=CompletionTransaction(),
        ready_task_input_provider=InputProvider(),
        launch_service=launch,
        lifecycle_service=lifecycle,
        execution_service=execution,
        postgresql_client=postgresql_client,
        base_revision_ref=base_revision_ref,
    )

    assert runner._launch_service is launch
    assert runner._lifecycle_service is lifecycle
    assert runner._execution_service is execution
    assert runner._postgresql_client is postgresql_client
    assert runner._base_revision_ref == base_revision_ref


def test_runner_delegates_ready_candidate_arbitration_to_its_input_provider() -> None:
    provider = InputProvider()
    runner = build_github_research_love_transactional_step_runner(
        scheduler_ref="scheduler:canonical",
        continuation_store=ContinuationStore(),
        task_launch_transaction=LaunchTransaction(),
        handler_execution_transaction=CompletionTransaction(),
        ready_task_input_provider=provider,
    )

    snapshot = cast(SchedulerDurableGraphSnapshot, object())
    selection = asyncio.run(
        runner.select_ready_task_admission(
            snapshot=snapshot,
            ready_task_refs=("scheduler-task:first", "scheduler-task:selected"),
            occurred_at="2026-07-19T20:00:00Z",
        )
    )

    assert selection is provider.selection
    assert provider.selection_request is not None
    assert provider.selection_request["snapshot"] is snapshot
    assert provider.selection_request["ready_task_refs"] == (
        "scheduler-task:first",
        "scheduler-task:selected",
    )
    assert provider.selection_request["occurred_at"] == "2026-07-19T20:00:00Z"


def _running_recovery_snapshot():
    planned = SchedulerTask.plan(
        task_ref="scheduler-task:recovery",
        command_ref="scheduler-command:recovery",
        task_kind_ref="task-kind:recovery",
        capability_ref="capability:recovery",
        contract_version=1,
        priority=60,
        max_attempts=2,
        created_at="2026-07-19T19:59:00Z",
    )
    ready = planned.mark_ready(
        dependency_states={},
        occurred_at="2026-07-19T19:59:30Z",
        actor_ref="actor:scheduler",
        cause_ref="cause:ready",
    ).task
    started = ready.start_attempt(
        handler_ref="handler:recovery",
        contract_version=1,
        started_at="2026-07-19T19:59:40Z",
        deadline_at="2026-07-19T20:10:00Z",
        actor_ref="actor:scheduler",
        cause_ref="cause:launch",
        provider_ref="provider:worker",
        execution_boundary=SchedulerExecutionBoundary.REMOTE_SERVICE,
    )
    graph = SchedulerTaskGraph.create(
        graph_ref="scheduler-task-graph:recovery",
        command_ref=started.task.command_ref,
        created_at=started.task.created_at,
        tasks=(started.task,),
    )
    snapshot = SchedulerDurableGraphSnapshot.create(
        command_ref=graph.command_ref,
        scheduler_ref="scheduler:canonical",
        durable_revision=4,
        loaded_at="2026-07-19T20:00:00Z",
        graph=graph,
    )
    candidate = SchedulerHandlerRecoveryCandidate(
        launch_transaction_ref="scheduler-launch-transaction:recovery",
        scheduler_ref="scheduler:canonical",
        command_ref=graph.command_ref,
        task_ref=started.task.task_ref,
        attempt_ref=started.attempt.attempt_ref,
        reservation_ref="scheduler-reservation:recovery",
        provider_ref="provider:worker",
        execution_boundary=SchedulerExecutionBoundary.REMOTE_SERVICE.value,
        attempt_number=started.attempt.number,
        handler_ref=started.attempt.handler_ref,
        capability_ref=started.attempt.capability_ref,
        contract_version=started.attempt.contract_version,
        started_at=started.attempt.started_at,
        deadline_at=started.attempt.deadline_at,
        attempt_state="running",
        task_state="running",
        task_state_version=started.task.state_version,
        task_digest=started.task.task_digest,
        reservation_status="active",
        command_state="running",
        claimed_by="scheduler:canonical",
    )
    return started, snapshot, candidate


class RecoveryStore:
    def __init__(self, snapshot: SchedulerDurableGraphSnapshot) -> None:
        self.snapshot = snapshot
        self.loads = 0

    def load_snapshot(self, **_kwargs):
        self.loads += 1
        return self.snapshot


class RecoveryTransaction(CompletionTransaction):
    def __init__(self, candidate, reconciliation) -> None:
        self.candidate = candidate
        self.reconciliation = reconciliation
        self.scan_calls = []
        self.commit_calls = []

    def scan_running_attempts(self, **kwargs):
        self.scan_calls.append(kwargs)
        return (self.candidate,)

    def commit_reconciled_interruption(self, **kwargs):
        self.commit_calls.append(kwargs)
        close_receipt = SchedulerHandlerCloseReceipt(
            attempted=True,
            closed=True,
            provider_ref=self.candidate.provider_ref,
            execution_boundary=SchedulerExecutionBoundary(
                self.candidate.execution_boundary
            ),
            attempt_ref=self.candidate.attempt_ref,
            execution_ref="",
            provider_proof_ref=self.reconciliation.provider_proof_ref,
            provider_proof_digest=self.reconciliation.provider_proof_digest,
        )
        return SchedulerHandlerExecutionCommit.create(
            scheduler_ref=self.candidate.scheduler_ref,
            command_ref=self.candidate.command_ref,
            task_ref=self.candidate.task_ref,
            attempt_ref=self.candidate.attempt_ref,
            reservation_ref=self.candidate.reservation_ref,
            outcome_ref="handler-outcome:reconciled",
            task_state="interrupted",
            task_state_version=kwargs["task_before"].state_version + 1,
            released_at=kwargs["occurred_at"],
            close_receipt=close_receipt,
        )


class RecoveryInputProvider(InputProvider):
    def __init__(self, reconciliation) -> None:
        super().__init__()
        self.reconciliation = reconciliation
        self.reconciled = []

    def reconcile_running_attempt(self, *, candidate):
        self.reconciled.append(candidate)
        return self.reconciliation


def _recovery_reconciliation(candidate, status):
    proof = status is SchedulerHandlerRecoveryStatus.CLOSED
    return SchedulerHandlerRecoveryReconciliation(
        attempt_ref=candidate.attempt_ref,
        provider_ref=candidate.provider_ref,
        execution_boundary=candidate.execution_boundary,
        status=status,
        provider_proof_ref="provider-closure:recovery"
        if proof
        else "",
        provider_proof_digest="sha256:" + "d" * 64 if proof else "",
    )


def test_runner_commits_closed_provider_reconciliation_and_reloads_once() -> None:
    started, snapshot, candidate = _running_recovery_snapshot()
    reconciliation = _recovery_reconciliation(
        candidate,
        SchedulerHandlerRecoveryStatus.CLOSED,
    )
    refreshed_task = started.task.interrupt_attempt(
        attempt=started.attempt,
        occurred_at="2026-07-19T20:00:01Z",
        actor_ref="actor:scheduler",
        cause_ref=reconciliation.provider_proof_ref,
    ).task
    refreshed_graph = SchedulerTaskGraph.create(
        graph_ref=snapshot.graph.graph_ref,
        command_ref=snapshot.command_ref,
        created_at=snapshot.graph.created_at,
        tasks=(refreshed_task,),
    )
    refreshed = SchedulerDurableGraphSnapshot.create(
        command_ref=snapshot.command_ref,
        scheduler_ref=snapshot.scheduler_ref,
        durable_revision=snapshot.durable_revision + 1,
        loaded_at="2026-07-19T20:00:01Z",
        graph=refreshed_graph,
        source_transaction_ref="scheduler-execution-transaction:recovery",
    )
    store = RecoveryStore(refreshed)
    transaction = RecoveryTransaction(candidate, reconciliation)
    provider = RecoveryInputProvider(reconciliation)
    runner = build_github_research_love_transactional_step_runner(
        scheduler_ref="scheduler:canonical",
        continuation_store=store,
        task_launch_transaction=LaunchTransaction(),
        handler_execution_transaction=transaction,
        ready_task_input_provider=provider,
    )

    actual = asyncio.run(
        runner.reconcile_running_attempts(
            snapshot=snapshot,
            occurred_at="2026-07-19T20:00:01Z",
            actor_ref="actor:scheduler",
        )
    )

    assert actual == refreshed
    assert transaction.scan_calls == [
        {
            "scheduler_ref": "scheduler:canonical",
            "command_ref": "scheduler-command:recovery",
        }
    ]
    assert len(provider.reconciled) == 1
    assert len(transaction.commit_calls) == 1
    assert transaction.commit_calls[0]["task_before"] is started.task
    assert store.loads == 1
    assert actual.graph.task(candidate.task_ref).state is SchedulerTaskState.INTERRUPTED


@pytest.mark.parametrize(
    "status",
    (SchedulerHandlerRecoveryStatus.ACTIVE, SchedulerHandlerRecoveryStatus.UNKNOWN),
)
def test_runner_does_not_mutate_or_reload_active_or_unknown_provider_attempts(status):
    _started, snapshot, candidate = _running_recovery_snapshot()
    reconciliation = _recovery_reconciliation(candidate, status)
    store = RecoveryStore(snapshot)
    transaction = RecoveryTransaction(candidate, reconciliation)
    provider = RecoveryInputProvider(reconciliation)
    runner = build_github_research_love_transactional_step_runner(
        scheduler_ref="scheduler:canonical",
        continuation_store=store,
        task_launch_transaction=LaunchTransaction(),
        handler_execution_transaction=transaction,
        ready_task_input_provider=provider,
    )

    actual = asyncio.run(
        runner.reconcile_running_attempts(
            snapshot=snapshot,
            occurred_at="2026-07-19T20:20:01Z",
            actor_ref="actor:scheduler",
        )
    )

    assert actual is snapshot
    assert transaction.scan_calls
    assert transaction.commit_calls == []
    assert store.loads == 0


def test_runner_reuses_recovery_inventory_without_repeating_sql_scan() -> None:
    _started, snapshot, candidate = _running_recovery_snapshot()
    reconciliation = _recovery_reconciliation(
        candidate,
        SchedulerHandlerRecoveryStatus.ACTIVE,
    )
    store = RecoveryStore(snapshot)
    transaction = RecoveryTransaction(candidate, reconciliation)
    provider = RecoveryInputProvider(reconciliation)
    runner = build_github_research_love_transactional_step_runner(
        scheduler_ref="scheduler:canonical",
        continuation_store=store,
        task_launch_transaction=LaunchTransaction(),
        handler_execution_transaction=transaction,
        ready_task_input_provider=provider,
    )

    first = asyncio.run(
        runner.reconcile_running_attempts(
            snapshot=snapshot,
            occurred_at="2026-07-19T20:00:01Z",
            actor_ref="actor:scheduler",
        )
    )
    second = asyncio.run(
        runner.reconcile_running_attempts(
            snapshot=snapshot,
            occurred_at="2026-07-19T20:00:02Z",
            actor_ref="actor:scheduler",
        )
    )

    assert first is snapshot
    assert second is snapshot
    assert len(transaction.scan_calls) == 1
    assert len(provider.reconciled) == 2
    assert transaction.commit_calls == []

    runner.invalidate_recovery_scan()
    asyncio.run(
        runner.reconcile_running_attempts(
            snapshot=snapshot,
            occurred_at="2026-07-19T20:00:03Z",
            actor_ref="actor:scheduler",
        )
    )
    assert len(transaction.scan_calls) == 2
