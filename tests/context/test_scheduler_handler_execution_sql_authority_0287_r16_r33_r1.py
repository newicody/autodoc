from __future__ import annotations

import sqlite3
from types import SimpleNamespace
from typing import Any, cast

import pytest

from context.scheduler_handler_execution_sql_authority_0287 import (
    DbApiSchedulerHandlerExecutionTransaction,
    SchedulerHandlerExecutionSqlAuthorityError,
)
from kernel.scheduler_handler_execution import SchedulerHandlerCloseReceipt
from kernel.scheduler_task_model import (
    SchedulerExecutionBoundary,
    SchedulerTaskAttemptState,
    SchedulerTaskState,
)


def _execution_fixture(
    *,
    close_succeeded: bool = True,
    execution_boundary: SchedulerExecutionBoundary = SchedulerExecutionBoundary.IN_PROCESS,
) -> tuple[
    sqlite3.Connection,
    DbApiSchedulerHandlerExecutionTransaction,
    SimpleNamespace,
]:
    connection = sqlite3.connect(":memory:")
    connection.executescript(
        """
        CREATE TABLE scheduler_task_launch_transactions (
            transaction_ref TEXT PRIMARY KEY,
            scheduler_ref TEXT,
            command_ref TEXT,
            task_ref TEXT,
            attempt_ref TEXT,
            reservation_ref TEXT
        );
        CREATE TABLE scheduler_task_attempts (
            attempt_ref TEXT PRIMARY KEY,
            task_ref TEXT,
            attempt_number INTEGER,
            state TEXT,
            handler_ref TEXT,
            capability_ref TEXT,
            contract_version INTEGER,
            provider_ref TEXT,
            execution_boundary TEXT,
            started_at TEXT,
            deadline_at TEXT,
            finished_at TEXT,
            result_ref TEXT,
            failure_ref TEXT
        );
        CREATE TABLE scheduler_tasks (
            task_ref TEXT PRIMARY KEY,
            state TEXT,
            state_version INTEGER,
            updated_at TEXT,
            retry_not_before TEXT NOT NULL DEFAULT '',
            task_digest TEXT
        );
        CREATE TABLE scheduler_task_transitions (
            transition_ref TEXT PRIMARY KEY,
            task_ref TEXT,
            from_state TEXT,
            to_state TEXT,
            state_version INTEGER,
            occurred_at TEXT,
            actor_ref TEXT,
            cause_ref TEXT,
            transition_digest TEXT
        );
        CREATE TABLE scheduler_resource_inventory (
            resource_ref TEXT PRIMARY KEY,
            capacity INTEGER,
            reserved INTEGER,
            state_version INTEGER,
            updated_at TEXT
        );
        CREATE TABLE scheduler_resource_reservations (
            reservation_ref TEXT PRIMARY KEY,
            status TEXT
        );
        CREATE TABLE scheduler_resource_reservation_requirements (
            reservation_ref TEXT,
            ordinal INTEGER,
            resource_ref TEXT,
            amount INTEGER,
            exclusive BOOLEAN
        );
        CREATE TABLE scheduler_command_states (
            command_ref TEXT PRIMARY KEY,
            state TEXT,
            claimed_by TEXT,
            updated_at TEXT
        );
        """
    )
    connection.execute(
        "INSERT INTO scheduler_task_launch_transactions VALUES (?,?,?,?,?,?)",
        (
            "scheduler-launch-transaction:x",
            "scheduler:canonical",
            "scheduler-command:x",
            "scheduler-task:x",
            "scheduler-attempt:x",
            "scheduler-reservation:x",
        ),
    )
    provider_ref = "provider:sql-test"
    connection.execute(
        "INSERT INTO scheduler_task_attempts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            "scheduler-attempt:x",
            "scheduler-task:x",
            1,
            "running",
            "handler:sql-test",
            "capability:sql-test",
            1,
            provider_ref,
            execution_boundary.value,
            "2026-07-19T10:00:00Z",
            "2026-07-19T10:05:00Z",
            "",
            "",
            "",
        ),
    )
    connection.execute(
        "INSERT INTO scheduler_tasks VALUES (?,?,?,?,?,?)",
        (
            "scheduler-task:x",
            "running",
            2,
            "2026-07-19T10:00:00Z",
            "",
            "sha256:" + "a" * 64,
        ),
    )
    connection.execute(
        "INSERT INTO scheduler_resource_inventory VALUES (?,?,?,?,?)",
        ("resource:cpu", 2, 1, 1, "2026-07-19T10:00:00Z"),
    )
    connection.execute(
        "INSERT INTO scheduler_resource_reservations VALUES (?,?)",
        ("scheduler-reservation:x", "active"),
    )
    connection.execute(
        "INSERT INTO scheduler_resource_reservation_requirements VALUES (?,?,?,?,?)",
        ("scheduler-reservation:x", 0, "resource:cpu", 1, 0),
    )
    connection.execute(
        "INSERT INTO scheduler_command_states VALUES (?,?,?,?)",
        (
            "scheduler-command:x",
            "running",
            "scheduler:canonical",
            "2026-07-19T10:00:00Z",
        ),
    )
    connection.commit()

    transaction = DbApiSchedulerHandlerExecutionTransaction(
        cast(Any, connection),
        paramstyle="qmark",
    )
    transaction.initialize_schema()

    task_before = SimpleNamespace(
        task_ref="scheduler-task:x",
        command_ref="scheduler-command:x",
        state=SchedulerTaskState.RUNNING,
        state_version=2,
        task_digest="sha256:" + "a" * 64,
    )
    task_after = SimpleNamespace(
        task_ref="scheduler-task:x",
        command_ref="scheduler-command:x",
        state=SchedulerTaskState.COMPLETED,
        state_version=3,
        updated_at="2026-07-19T10:01:00Z",
        retry_not_before="",
        task_digest="sha256:" + "b" * 64,
    )
    attempt_after = SimpleNamespace(
        attempt_ref="scheduler-attempt:x",
        task_ref="scheduler-task:x",
        state=SchedulerTaskAttemptState.SUCCEEDED,
        finished_at="2026-07-19T10:01:00Z",
        result_ref="scheduler-task-result:x",
        failure_ref="",
    )
    result = SimpleNamespace(
        result_ref="scheduler-task-result:x",
        task_ref="scheduler-task:x",
        attempt_ref="scheduler-attempt:x",
        result_type_ref="result-type:x",
        completed_at="2026-07-19T10:01:00Z",
        result_digest="sha256:" + "c" * 64,
        evidence_refs=("evidence:x",),
    )
    transition = SimpleNamespace(
        transition_ref="scheduler-transition:x",
        task_ref="scheduler-task:x",
        from_state=SchedulerTaskState.RUNNING,
        to_state=SchedulerTaskState.COMPLETED,
        state_version=3,
        occurred_at="2026-07-19T10:01:00Z",
        actor_ref="scheduler:canonical",
        cause_ref="handler-execution:x",
        transition_digest="sha256:" + "d" * 64,
    )
    completion = SimpleNamespace(
        task=task_after,
        attempt=attempt_after,
        result=result,
        transition=transition,
    )
    attempt_before = SimpleNamespace(
        attempt_ref="scheduler-attempt:x",
        task_ref="scheduler-task:x",
        state=SchedulerTaskAttemptState.RUNNING,
        finished_at="",
        result_ref="",
        failure_ref="",
        provider_ref=provider_ref,
        execution_boundary=execution_boundary,
    )
    ticket = SimpleNamespace(
        scheduler_ref="scheduler:canonical",
        task_running=task_before,
        attempt=attempt_before,
        reservation=SimpleNamespace(
            reservation_ref="scheduler-reservation:x"
        ),
        launch_commit=SimpleNamespace(
            transaction_ref="scheduler-launch-transaction:x"
        ),
    )
    outcome = SimpleNamespace(
        lease=SimpleNamespace(
            created=SimpleNamespace(ticket=ticket),
            execution_ref="handler-execution:sql-test",
        ),
        completion=completion,
        failure_outcome=None,
        interruption=None,
        outcome_ref="handler-outcome:x",
        outcome_digest="sha256:" + "e" * 64,
        terminal_ref="scheduler-task-result:x",
        status=SimpleNamespace(value="succeeded"),
        task_state=SchedulerTaskState.COMPLETED,
        close_receipt=SchedulerHandlerCloseReceipt(
            attempted=True,
            closed=close_succeeded,
            provider_ref=provider_ref,
            execution_boundary=execution_boundary,
            attempt_ref="scheduler-attempt:x",
            execution_ref="handler-execution:sql-test",
            provider_proof_ref=(
                "provider-closure:sql-test"
                if close_succeeded and execution_boundary is not SchedulerExecutionBoundary.IN_PROCESS
                else ""
            ),
            provider_proof_digest=(
                "sha256:" + "f" * 64
                if close_succeeded and execution_boundary is not SchedulerExecutionBoundary.IN_PROCESS
                else ""
            ),
            error_type="ProviderCloseError" if not close_succeeded else "",
            error_message="provider did not confirm close" if not close_succeeded else "",
        ),
    )
    return connection, transaction, outcome


def test_resource_release_uses_one_batched_read_for_multiple_resources(
    monkeypatch,
) -> None:
    _connection, transaction, _outcome = _execution_fixture()
    connection = transaction._connection
    for index in range(1, 4):
        resource_ref = f"resource:extra-{index}"
        connection.execute(
            "INSERT INTO scheduler_resource_inventory VALUES (?,?,?,?,?)",
            (resource_ref, 4, 2, 1, "2026-07-19T10:00:00Z"),
        )
        connection.execute(
            "INSERT INTO scheduler_resource_reservation_requirements "
            "VALUES (?,?,?,?,?)",
            ("scheduler-reservation:x", index, resource_ref, 2, 0),
        )
    connection.commit()
    select_statements: list[str] = []
    original_fetchall = transaction._fetchall
    original_fetchone = transaction._fetchone

    def counted_fetchall(sql: str, params=()):
        if sql.lstrip().upper().startswith("SELECT"):
            select_statements.append(sql)
        return original_fetchall(sql, params)

    def counted_fetchone(sql: str, params=()):
        if sql.lstrip().upper().startswith("SELECT"):
            select_statements.append(sql)
        return original_fetchone(sql, params)

    monkeypatch.setattr(transaction, "_fetchall", counted_fetchall)
    monkeypatch.setattr(transaction, "_fetchone", counted_fetchone)
    transaction._release_resources(
        "scheduler-reservation:x",
        "2026-07-19T10:01:00Z",
    )
    assert len(select_statements) == 1
    assert "LEFT JOIN scheduler_resource_reservation_requirements" in select_statements[0]
    assert "LEFT JOIN scheduler_resource_inventory" in select_statements[0]
    assert connection.execute(
        "SELECT resource_ref, reserved FROM scheduler_resource_inventory "
        "ORDER BY resource_ref"
    ).fetchall() == [
        ("resource:cpu", 0),
        ("resource:extra-1", 0),
        ("resource:extra-2", 0),
        ("resource:extra-3", 0),
    ]
    assert connection.execute(
        "SELECT status FROM scheduler_resource_reservations"
    ).fetchone() == ("released",)


def test_retry_deadline_is_persisted_with_retry_wait_outcome() -> None:
    connection, transaction, outcome = _execution_fixture()
    task_after = outcome.completion.task
    attempt_after = outcome.completion.attempt
    transition = outcome.completion.transition
    task_after.state = SchedulerTaskState.RETRY_WAIT
    task_after.retry_not_before = "2026-07-19T10:01:15Z"
    attempt_after.state = SchedulerTaskAttemptState.FAILED
    attempt_after.result_ref = ""
    attempt_after.failure_ref = "scheduler-task-failure:sql-retry"
    transition.to_state = SchedulerTaskState.RETRY_WAIT
    failure = SimpleNamespace(
        failure_ref="scheduler-task-failure:sql-retry",
        task_ref="scheduler-task:x",
        attempt_ref="scheduler-attempt:x",
        error_type="TemporaryBackendError",
        message="backend temporairement indisponible",
        retryable=True,
        failed_at="2026-07-19T10:01:00Z",
        failure_digest="sha256:" + "f" * 64,
        evidence_refs=(),
    )
    outcome.completion = None
    outcome.failure_outcome = SimpleNamespace(
        task=task_after,
        attempt=attempt_after,
        failure=failure,
        transition=transition,
    )
    outcome.terminal_ref = failure.failure_ref
    outcome.status = SimpleNamespace(value="retry-wait")
    outcome.task_state = SchedulerTaskState.RETRY_WAIT

    receipt = transaction.commit_outcome(
        outcome=cast(Any, outcome),
        released_at="2026-07-19T10:01:01Z",
    )

    assert receipt.task_state == "retry-wait"
    assert connection.execute(
        "SELECT state, retry_not_before FROM scheduler_tasks"
    ).fetchone() == ("retry-wait", "2026-07-19T10:01:15Z")


def test_success_is_persisted_and_resources_are_released_atomically() -> None:
    connection, transaction, outcome = _execution_fixture()

    receipt = transaction.commit_outcome(
        outcome=cast(Any, outcome),
        released_at="2026-07-19T10:01:01Z",
    )

    assert receipt.task_state == "completed"
    assert receipt.released_at == "2026-07-19T10:01:01Z"
    assert receipt.close_succeeded is True
    assert receipt.provider_ref == "provider:sql-test"
    assert receipt.execution_boundary == "in_process"
    assert receipt.close_execution_ref == "handler-execution:sql-test"
    assert connection.execute(
        "SELECT state FROM scheduler_tasks"
    ).fetchone() == ("completed",)
    assert connection.execute(
        "SELECT status FROM scheduler_resource_reservations"
    ).fetchone() == ("released",)
    assert connection.execute(
        "SELECT reserved FROM scheduler_resource_inventory"
    ).fetchone() == (0,)

    replay = transaction.commit_outcome(
        outcome=cast(Any, outcome),
        released_at="2026-07-19T10:02:59Z",
    )
    assert replay == receipt
    assert replay.released_at == "2026-07-19T10:01:01Z"
    closure = connection.execute(
        "SELECT provider_ref, execution_boundary, close_execution_ref, "
        "provider_proof_ref, provider_proof_digest, close_succeeded, "
        "close_error_type, close_error_message, receipt_digest "
        "FROM scheduler_handler_execution_closure_receipts"
    ).fetchone()
    assert closure[:8] == (
        "provider:sql-test", "in_process", "handler-execution:sql-test",
        "", "", 1, "", "",
    )
    assert closure[8] == receipt.commit_digest
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_handler_execution_transactions"
    ).fetchone() == (1,)
    assert connection.execute(
        "SELECT reserved FROM scheduler_resource_inventory"
    ).fetchone() == (0,)

    outcome.outcome_digest = "sha256:" + "f" * 64
    with pytest.raises(
        SchedulerHandlerExecutionSqlAuthorityError,
        match="collision de clôture",
    ):
        transaction.commit_outcome(
            outcome=cast(Any, outcome),
            released_at="2026-07-19T10:03:59Z",
        )
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_handler_execution_transactions"
    ).fetchone() == (1,)
    assert connection.execute(
        "SELECT reserved FROM scheduler_resource_inventory"
    ).fetchone() == (0,)

    outcome.lease.created.ticket.launch_commit.transaction_ref = (
        "scheduler-launch-transaction:missing"
    )
    with pytest.raises(
        SchedulerHandlerExecutionSqlAuthorityError,
        match="lancement SQL divergent",
    ):
        transaction.commit_outcome(
            outcome=cast(Any, outcome),
            released_at="2026-07-19T10:04:59Z",
        )
    assert connection.in_transaction is False


def test_failed_close_persists_outcome_without_releasing_resources() -> None:
    connection, transaction, outcome = _execution_fixture(close_succeeded=False)

    receipt = transaction.commit_outcome(
        outcome=cast(Any, outcome),
        released_at="2026-07-19T10:01:01Z",
    )

    assert receipt.task_state == "completed"
    assert receipt.released_at == ""
    assert connection.execute(
        "SELECT state FROM scheduler_tasks"
    ).fetchone() == ("completed",)
    assert connection.execute(
        "SELECT state FROM scheduler_task_attempts"
    ).fetchone() == ("succeeded",)
    assert connection.execute(
        "SELECT status FROM scheduler_resource_reservations"
    ).fetchone() == ("active",)
    assert connection.execute(
        "SELECT reserved FROM scheduler_resource_inventory"
    ).fetchone() == (1,)
    assert connection.execute(
        "SELECT close_succeeded, released_at "
        "FROM scheduler_handler_execution_transactions"
    ).fetchone() == (0, "")
    closure = connection.execute(
        "SELECT close_succeeded, close_error_type, close_error_message, provider_proof_ref "
        "FROM scheduler_handler_execution_closure_receipts"
    ).fetchone()
    assert closure == (0, "ProviderCloseError", "provider did not confirm close", "")

    replay = transaction.commit_outcome(
        outcome=cast(Any, outcome),
        released_at="2026-07-19T10:02:59Z",
    )
    assert replay == receipt
    assert replay.released_at == ""
    assert connection.execute(
        "SELECT status FROM scheduler_resource_reservations"
    ).fetchone() == ("active",)
    assert connection.execute(
        "SELECT reserved FROM scheduler_resource_inventory"
    ).fetchone() == (1,)
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_handler_execution_transactions"
    ).fetchone() == (1,)



def test_terminal_replay_refuses_missing_durable_provider_receipt() -> None:
    connection, transaction, outcome = _execution_fixture()
    transaction.commit_outcome(
        outcome=cast(Any, outcome),
        released_at="2026-07-19T10:01:01Z",
    )

    connection.execute(
        "DELETE FROM scheduler_handler_execution_closure_receipts"
    )
    connection.commit()

    with pytest.raises(
        SchedulerHandlerExecutionSqlAuthorityError,
        match="reçu de fermeture durable absent",
    ):
        transaction.commit_outcome(
            outcome=cast(Any, outcome),
            released_at="2026-07-19T10:02:59Z",
        )

    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_handler_execution_transactions"
    ).fetchone() == (1,)
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_handler_execution_closure_receipts"
    ).fetchone() == (0,)
    assert connection.execute(
        "SELECT status FROM scheduler_resource_reservations"
    ).fetchone() == ("released",)
    assert connection.execute(
        "SELECT reserved FROM scheduler_resource_inventory"
    ).fetchone() == (0,)



def test_external_provider_closure_proof_is_persisted_and_digest_bound() -> None:
    connection, transaction, outcome = _execution_fixture(
        execution_boundary=SchedulerExecutionBoundary.LOCAL_PROCESS,
    )

    receipt = transaction.commit_outcome(
        outcome=cast(Any, outcome),
        released_at="2026-07-19T10:01:01Z",
    )

    stored = connection.execute(
        "SELECT provider_ref, execution_boundary, close_execution_ref, "
        "provider_proof_ref, provider_proof_digest, close_succeeded, "
        "close_error_type, close_error_message, receipt_digest "
        "FROM scheduler_handler_execution_closure_receipts"
    ).fetchone()
    assert stored == (
        "provider:sql-test",
        "local_process",
        "handler-execution:sql-test",
        "provider-closure:sql-test",
        "sha256:" + "f" * 64,
        1,
        "",
        "",
        receipt.commit_digest,
    )

    replay = transaction.commit_outcome(
        outcome=cast(Any, outcome),
        released_at="2026-07-19T10:02:59Z",
    )
    assert replay == receipt

    original_receipt = outcome.close_receipt
    altered_receipt = SchedulerHandlerCloseReceipt(
        attempted=True,
        closed=True,
        provider_ref=original_receipt.provider_ref,
        execution_boundary=original_receipt.execution_boundary,
        attempt_ref=original_receipt.attempt_ref,
        execution_ref=original_receipt.execution_ref,
        provider_proof_ref=original_receipt.provider_proof_ref,
        provider_proof_digest="sha256:" + "e" * 64,
    )
    altered_outcome = SimpleNamespace(
        **{**vars(outcome), "close_receipt": altered_receipt}
    )
    with pytest.raises(
        SchedulerHandlerExecutionSqlAuthorityError,
        match="collision de reçu de fermeture",
    ):
        transaction.commit_outcome(
            outcome=cast(Any, altered_outcome),
            released_at="2026-07-19T10:03:59Z",
        )
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_handler_execution_transactions"
    ).fetchone() == (1,)
    assert connection.execute(
        "SELECT status FROM scheduler_resource_reservations"
    ).fetchone() == ("released",)
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_handler_execution_closure_receipts"
    ).fetchone() == (1,)




class _FailingRollbackConnection:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def cursor(self) -> sqlite3.Cursor:
        return self._connection.cursor()

    def commit(self) -> None:
        raise RuntimeError("commit failed")

    def rollback(self) -> None:
        raise RuntimeError("rollback failed")


@pytest.mark.parametrize("value", [True, "1", None])
def test_sql_integer_rejects_values_outside_db_integer_contract(
    value: object,
) -> None:
    with pytest.raises(SchedulerHandlerExecutionSqlAuthorityError):
        DbApiSchedulerHandlerExecutionTransaction._sql_integer(
            value,
            "reserved",
        )


def test_failed_rollback_preserves_primary_and_rollback_errors() -> None:
    connection = _FailingRollbackConnection(sqlite3.connect(":memory:"))
    transaction = DbApiSchedulerHandlerExecutionTransaction(
        cast(Any, connection)
    )

    with pytest.raises(SchedulerHandlerExecutionSqlAuthorityError) as captured:
        transaction.initialize_schema()

    cause = captured.value.__cause__
    assert isinstance(cause, ExceptionGroup)
    assert [str(error) for error in cause.exceptions] == [
        "commit failed",
        "rollback failed",
    ]


def test_running_attempt_scan_is_read_only_and_excludes_terminal_commits() -> None:
    connection, transaction, outcome = _execution_fixture(
        execution_boundary=SchedulerExecutionBoundary.LOCAL_PROCESS,
    )

    candidates = transaction.scan_running_attempts(
        scheduler_ref="scheduler:canonical",
        limit=10,
    )

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.attempt_ref == "scheduler-attempt:x"
    assert candidate.launch_transaction_ref == "scheduler-launch-transaction:x"
    assert candidate.provider_ref == "provider:sql-test"
    assert candidate.execution_boundary == "local_process"
    assert candidate.attempt_state == "running"
    assert candidate.task_state == "running"
    assert candidate.reservation_status == "active"
    assert candidate.command_state == "running"
    assert candidate.claimed_by == "scheduler:canonical"
    assert connection.in_transaction is False
    assert connection.execute(
        "SELECT reserved FROM scheduler_resource_inventory"
    ).fetchone() == (1,)

    transaction.commit_outcome(
        outcome=cast(Any, outcome),
        released_at="2026-07-19T10:01:01Z",
    )
    assert transaction.scan_running_attempts(
        scheduler_ref="scheduler:canonical",
    ) == ()
    assert connection.execute(
        "SELECT reserved FROM scheduler_resource_inventory"
    ).fetchone() == (0,)


@pytest.mark.parametrize("limit", [True, 0, 257, "10"])
def test_running_attempt_scan_rejects_invalid_or_unbounded_limits(
    limit: object,
) -> None:
    _connection, transaction, _outcome = _execution_fixture()

    with pytest.raises(
        SchedulerHandlerExecutionSqlAuthorityError,
        match="limit",
    ):
        transaction.scan_running_attempts(
            scheduler_ref="scheduler:canonical",
            limit=limit,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize(
    ("statement", "parameters"),
    [
        ("UPDATE scheduler_tasks SET state = ?", ("completed",)),
        ("UPDATE scheduler_resource_reservations SET status = ?", ("released",)),
        ("UPDATE scheduler_command_states SET state = ?", ("pending",)),
        (
            "UPDATE scheduler_command_states SET claimed_by = ?",
            ("scheduler:other",),
        ),
    ],
)
def test_running_attempt_scan_rejects_inconsistent_durable_ownership(
    statement: str,
    parameters: tuple[str, ...],
) -> None:
    connection, transaction, _outcome = _execution_fixture()
    connection.execute(statement, parameters)
    connection.commit()

    with pytest.raises(
        SchedulerHandlerExecutionSqlAuthorityError,
        match="inventaire des tentatives RUNNING impossible",
    ):
        transaction.scan_running_attempts(scheduler_ref="scheduler:canonical")

    assert connection.execute(
        "SELECT reserved FROM scheduler_resource_inventory"
    ).fetchone() == (1,)


def test_running_attempt_scan_batches_multiple_attempts_in_one_select() -> None:
    connection, transaction, _outcome = _execution_fixture()
    connection.execute(
        "INSERT INTO scheduler_task_launch_transactions VALUES (?,?,?,?,?,?)",
        (
            "scheduler-launch-transaction:y",
            "scheduler:canonical",
            "scheduler-command:x",
            "scheduler-task:y",
            "scheduler-attempt:y",
            "scheduler-reservation:y",
        ),
    )
    connection.execute(
        "INSERT INTO scheduler_task_attempts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            "scheduler-attempt:y",
            "scheduler-task:y",
            1,
            "running",
            "handler:sql-test",
            "capability:sql-test",
            1,
            "provider:sql-test",
            "in_process",
            "2026-07-19T10:00:01Z",
            "2026-07-19T10:05:01Z",
            "",
            "",
            "",
        ),
    )
    connection.execute(
        "INSERT INTO scheduler_tasks VALUES (?,?,?,?,?,?)",
        (
            "scheduler-task:y",
            "running",
            2,
            "2026-07-19T10:00:01Z",
            "",
            "sha256:" + "b" * 64,
        ),
    )
    connection.execute(
        "INSERT INTO scheduler_resource_reservations VALUES (?,?)",
        ("scheduler-reservation:y", "active"),
    )
    connection.execute(
        "INSERT INTO scheduler_resource_reservation_requirements VALUES (?,?,?,?,?)",
        ("scheduler-reservation:y", 0, "resource:cpu", 1, 0),
    )
    connection.execute(
        "UPDATE scheduler_resource_inventory SET reserved = 2 WHERE resource_ref = ?",
        ("resource:cpu",),
    )
    connection.commit()

    select_count = 0
    fetchall = transaction._fetchall

    def counted_fetchall(sql: str, parameters: tuple[object, ...] = ()):
        nonlocal select_count
        if sql.lstrip().upper().startswith(("SELECT", "WITH")):
            select_count += 1
        return fetchall(sql, parameters)

    transaction._fetchall = counted_fetchall
    candidates = transaction.scan_running_attempts(
        scheduler_ref="scheduler:canonical",
        limit=10,
    )

    assert tuple(candidate.attempt_ref for candidate in candidates) == (
        "scheduler-attempt:x",
        "scheduler-attempt:y",
    )
    assert select_count == 1
    assert connection.in_transaction is False
    assert connection.execute(
        "SELECT reserved FROM scheduler_resource_inventory"
    ).fetchone() == (2,)


def test_running_attempt_scan_preserves_unknown_legacy_execution_boundary() -> None:
    connection, transaction, _outcome = _execution_fixture()
    connection.execute(
        "UPDATE scheduler_task_attempts "
        "SET provider_ref = '', execution_boundary = 'unknown'"
    )
    connection.commit()

    candidates = transaction.scan_running_attempts(
        scheduler_ref="scheduler:canonical",
    )

    assert len(candidates) == 1
    assert candidates[0].provider_ref == ""
    assert candidates[0].execution_boundary == "unknown"
    assert connection.in_transaction is False
    assert connection.execute(
        "SELECT state FROM scheduler_task_attempts"
    ).fetchone() == ("running",)
    assert connection.execute(
        "SELECT status FROM scheduler_resource_reservations"
    ).fetchone() == ("active",)
    assert connection.execute(
        "SELECT reserved FROM scheduler_resource_inventory"
    ).fetchone() == (1,)
