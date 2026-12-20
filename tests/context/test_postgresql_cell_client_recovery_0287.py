from __future__ import annotations

import asyncio
from types import SimpleNamespace

from context.love_postgresql_authority_component_0287 import (
    LovePostgreSqlAuthorityComponent,
)
from context.postgresql_cell_client_0287 import (
    POSTGRESQL_RESULT_ENVELOPE_SCHEMA,
    POSTGRESQL_RESULT_KIND,
    PostgreSqlCellClient,
    encode_scheduler_execution_commit,
    encode_scheduler_launch_commit,
    encode_scheduler_task,
)
from kernel.linux_process_identity import LinuxProcessIdentity
from kernel.scheduler_handler_execution import (
    SchedulerExecutionBoundary,
    SchedulerHandlerCloseReceipt,
    SchedulerHandlerRecoveryCandidate,
    SchedulerHandlerRecoveryReconciliation,
    SchedulerHandlerRecoveryStatus,
)
from kernel.scheduler_handler_execution_completion import (
    SchedulerHandlerExecutionCommit,
)
from kernel.scheduler_task_launch_preparation import SchedulerTaskLaunchCommit
from kernel.scheduler_task_model import SchedulerTask

SCAN_SCHEMA = "missipy.scheduler.handler_execution_recovery_scan.v1"
COMMIT_SCHEMA = "missipy.scheduler.handler_execution_recovery_commit.v1"


def _recovery_objects() -> tuple[
    SchedulerTask,
    SchedulerHandlerRecoveryCandidate,
    SchedulerHandlerRecoveryReconciliation,
    SchedulerHandlerExecutionCommit,
]:
    planned = SchedulerTask.plan(
        task_ref="scheduler-task:cell-recovery",
        command_ref="scheduler-command:cell-recovery",
        task_kind_ref="task-kind:cell-recovery",
        capability_ref="capability:cell-recovery",
        contract_version=1,
        priority=60,
        max_attempts=2,
        created_at="2026-12-20T07:00:00Z",
    )
    ready = planned.mark_ready(
        dependency_states={},
        occurred_at="2026-12-20T07:00:01Z",
        actor_ref="scheduler:canonical",
        cause_ref="scheduler-cause:ready",
    ).task
    started = ready.start_attempt(
        handler_ref="handler:cell-recovery",
        contract_version=1,
        started_at="2026-12-20T07:00:02Z",
        deadline_at="2026-12-20T07:10:02Z",
        actor_ref="scheduler:canonical",
        cause_ref="scheduler-cause:launch",
        provider_ref="provider:cell-recovery",
        execution_boundary=SchedulerExecutionBoundary.REMOTE_SERVICE,
    )
    task = started.task
    candidate = SchedulerHandlerRecoveryCandidate(
        launch_transaction_ref="scheduler-launch-transaction:cell-recovery",
        scheduler_ref="scheduler:canonical",
        command_ref=task.command_ref,
        task_ref=task.task_ref,
        attempt_ref=started.attempt.attempt_ref,
        reservation_ref="scheduler-reservation:cell-recovery",
        provider_ref="provider:cell-recovery",
        execution_boundary=SchedulerExecutionBoundary.REMOTE_SERVICE.value,
        attempt_number=started.attempt.number,
        handler_ref=started.attempt.handler_ref,
        capability_ref=started.attempt.capability_ref,
        contract_version=started.attempt.contract_version,
        started_at=started.attempt.started_at,
        deadline_at=started.attempt.deadline_at,
        attempt_state="running",
        task_state="running",
        task_state_version=task.state_version,
        task_digest=task.task_digest,
        reservation_status="active",
        command_state="running",
        claimed_by="scheduler:canonical",
    )
    reconciliation = SchedulerHandlerRecoveryReconciliation(
        attempt_ref=candidate.attempt_ref,
        provider_ref=candidate.provider_ref,
        execution_boundary=candidate.execution_boundary,
        status=SchedulerHandlerRecoveryStatus.CLOSED,
        provider_proof_ref="provider-closure:cell-recovery",
        provider_proof_digest="sha256:" + "c" * 64,
    )
    receipt = SchedulerHandlerCloseReceipt(
        attempted=True,
        closed=True,
        provider_ref=candidate.provider_ref,
        execution_boundary=SchedulerExecutionBoundary.REMOTE_SERVICE,
        attempt_ref=candidate.attempt_ref,
        execution_ref="",
        provider_proof_ref=reconciliation.provider_proof_ref,
        provider_proof_digest=reconciliation.provider_proof_digest,
    )
    commit = SchedulerHandlerExecutionCommit.create(
        scheduler_ref=candidate.scheduler_ref,
        command_ref=candidate.command_ref,
        task_ref=candidate.task_ref,
        attempt_ref=candidate.attempt_ref,
        reservation_ref=candidate.reservation_ref,
        outcome_ref="handler-outcome:cell-recovery",
        task_state="interrupted",
        task_state_version=task.state_version + 1,
        released_at="2026-12-20T07:00:03Z",
        close_receipt=receipt,
    )
    return task, candidate, reconciliation, commit


class _CellAccess:
    def __init__(
        self,
        candidate: SchedulerHandlerRecoveryCandidate,
        commit: SchedulerHandlerExecutionCommit,
    ) -> None:
        self.candidate = candidate
        self.commit = commit
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        **_kwargs: object,
    ) -> dict[str, object]:
        del destination
        operation = payload["operation"]
        arguments = payload["arguments"]
        if not isinstance(operation, str) or not isinstance(arguments, dict):
            raise TypeError("payload PostgreSQL mal formé")
        self.calls.append((operation, dict(arguments)))
        if operation == "scheduler.handler_execution.recovery.scan":
            result = {
                "schema": SCAN_SCHEMA,
                "candidates": [self.candidate.to_mapping()],
            }
        elif operation == "scheduler.handler_execution.recovery.commit":
            result = {"commit": encode_scheduler_execution_commit(self.commit)}
        else:
            raise AssertionError(f"unexpected operation: {operation}")
        return {
            "ok": True,
            "kind": POSTGRESQL_RESULT_KIND,
            "schema": POSTGRESQL_RESULT_ENVELOPE_SCHEMA,
            "operation": operation,
            "result": result,
        }


def test_cell_client_scans_by_command_and_commits_provider_recovery() -> None:
    task, candidate, reconciliation, commit = _recovery_objects()
    access = _CellAccess(candidate, commit)
    client = PostgreSqlCellClient(access)

    async def execute() -> tuple[
        tuple[SchedulerHandlerRecoveryCandidate, ...],
        SchedulerHandlerExecutionCommit,
    ]:
        candidates = await client.scan_running_attempts(
            scheduler_ref=candidate.scheduler_ref,
            command_ref=candidate.command_ref,
        )
        persisted = await client.commit_reconciled_interruption(
            candidate=candidate,
            reconciliation=reconciliation,
            task_before=task,
            occurred_at=commit.released_at,
            actor_ref=candidate.scheduler_ref,
        )
        return candidates, persisted

    candidates, persisted = asyncio.run(execute())

    assert candidates == (candidate,)
    assert persisted == commit
    assert len(access.calls) == 2
    scan_operation, scan_arguments = access.calls[0]
    assert scan_operation == "scheduler.handler_execution.recovery.scan"
    assert scan_arguments["command_ref"] == candidate.command_ref
    commit_operation, commit_arguments = access.calls[1]
    assert commit_operation == "scheduler.handler_execution.recovery.commit"
    assert commit_arguments["schema"] == COMMIT_SCHEMA
    assert commit_arguments["candidate"] == candidate.to_mapping()
    assert commit_arguments["reconciliation"] == reconciliation.to_mapping()
    assert commit_arguments["actor_ref"] == candidate.scheduler_ref


def test_postgresql_component_dispatches_typed_recovery_to_existing_sql_owner() -> None:
    task, candidate, reconciliation, commit = _recovery_objects()

    class TransactionProbe:
        def __init__(self) -> None:
            self.arguments: dict[str, object] | None = None

        def commit_reconciled_interruption(
            self, **kwargs: object
        ) -> SchedulerHandlerExecutionCommit:
            self.arguments = kwargs
            return commit

    transaction = TransactionProbe()
    component = object.__new__(LovePostgreSqlAuthorityComponent)
    object.__setattr__(
        component,
        "_binding",
        SimpleNamespace(
            closed=False,
            authority_store=object(),
            scheduler_handler_execution_transaction=transaction,
        ),
    )
    arguments = {
        "schema": COMMIT_SCHEMA,
        "candidate": candidate.to_mapping(),
        "reconciliation": reconciliation.to_mapping(),
        "task_before": encode_scheduler_task(task),
        "occurred_at": commit.released_at,
        "actor_ref": candidate.scheduler_ref,
    }

    result = component._execute_operation(
        "scheduler.handler_execution.recovery.commit",
        arguments,
        SimpleNamespace(data_handles=()),
    )

    assert transaction.arguments is not None
    assert transaction.arguments["candidate"] == candidate
    assert transaction.arguments["reconciliation"] == reconciliation
    assert transaction.arguments["task_before"] == task
    assert result["commit"]["commit_digest"] == commit.commit_digest


def test_postgresql_component_forwards_command_filter_to_sql_inventory() -> None:
    _task, candidate, _reconciliation, _commit = _recovery_objects()

    class TransactionProbe:
        def __init__(self) -> None:
            self.arguments: dict[str, object] | None = None

        def scan_running_attempts(
            self, **kwargs: object
        ) -> tuple[SchedulerHandlerRecoveryCandidate, ...]:
            self.arguments = kwargs
            return (candidate,)

    transaction = TransactionProbe()
    component = object.__new__(LovePostgreSqlAuthorityComponent)
    object.__setattr__(
        component,
        "_binding",
        SimpleNamespace(
            closed=False,
            authority_store=object(),
            scheduler_handler_execution_transaction=transaction,
        ),
    )
    result = component._execute_operation(
        "scheduler.handler_execution.recovery.scan",
        {
            "schema": SCAN_SCHEMA,
            "scheduler_ref": candidate.scheduler_ref,
            "command_ref": candidate.command_ref,
            "limit": 16,
        },
        SimpleNamespace(data_handles=()),
    )

    assert transaction.arguments == {
        "scheduler_ref": candidate.scheduler_ref,
        "command_ref": candidate.command_ref,
        "limit": 16,
    }
    assert result["schema"] == SCAN_SCHEMA
    assert result["candidates"] == [candidate.to_mapping()]


def test_launch_commit_codec_preserves_scheduler_process_incarnation() -> None:
    identity = LinuxProcessIdentity(
        boot_id="boot-cell-wire",
        pid=4321,
        start_time_ticks=987654,
    )
    commit = SchedulerTaskLaunchCommit.create(
        scheduler_ref="scheduler:canonical",
        command_ref="scheduler-command:cell-wire",
        task_ref="scheduler-task:cell-wire",
        attempt_ref="scheduler-attempt:cell-wire",
        reservation_ref="scheduler-reservation:cell-wire",
        admission_plan_digest="sha256:" + "a" * 64,
        task_state_version=2,
        scheduler_steps_after=1,
        specialist_visits_after=0,
        committed_at="2026-12-20T08:00:00Z",
        scheduler_process_identity=identity,
    )

    encoded = encode_scheduler_launch_commit(commit)
    decoded = SchedulerTaskLaunchCommit(**encoded)

    assert decoded == commit
    assert encoded["scheduler_process_boot_id"] == identity.boot_id
    assert encoded["scheduler_process_pid"] == identity.pid
    assert encoded["scheduler_process_start_time_ticks"] == (
        identity.start_time_ticks
    )


