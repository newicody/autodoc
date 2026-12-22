from __future__ import annotations

import asyncio
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import cast

import pytest

from context.scheduler_task_launch_sql_authority_0287 import (
    MAX_SCHEDULER_ADMISSION_INVENTORY_ITEMS,
    SCHEDULER_TASK_ADMISSION_SQL_SNAPSHOT_SCHEMA,
    DbApiSchedulerTaskLaunchTransaction,
    SchedulerTaskAdmissionSqlSnapshot,
    SchedulerTaskLaunchSqlAuthorityError,
    _Connection,
)
from kernel.linux_process_identity import LinuxProcessIdentity
from kernel.scheduler_handler_catalog import SchedulerHandlerCatalog
from kernel.scheduler_handler_contract import (
    HandlerExecutionPolicy,
    HandlerIdempotencyKind,
    HandlerInformation,
    SchedulerHandler,
)
from kernel.scheduler_task_admission import (
    SchedulerBudgetCharge,
    SchedulerCommandExecutionBudget,
    SchedulerFairnessPolicy,
    SchedulerResourceInventoryItem,
    SchedulerResourceProfile,
    SchedulerResourceRequirement,
    SchedulerRetryPolicy,
    SchedulerTaskAdmissionCandidate,
    SchedulerTaskAdmissionPlanner,
    SchedulerTaskExecutionBudget,
)
from kernel.scheduler_task_launch_preparation import (
    SchedulerTaskLaunchCommit,
    SchedulerTaskLaunchPreparationError,
    SchedulerTaskLaunchPreparationService,
)
from kernel.scheduler_task_model import (
    SchedulerExecutionBoundary,
    SchedulerTask,
)

NOW = "2026-07-19T12:00:00Z"
APPLIED_AT = "2026-07-19T12:00:01Z"


@dataclass(frozen=True, slots=True)
class DummyCommand:
    command_ref: str


@dataclass(frozen=True, slots=True)
class DummyResult:
    result_ref: str


class DummyResearchHandler(SchedulerHandler[DummyCommand, DummyResult]):
    ABSTRACT_HANDLER = False
    HANDLER_REF = "handler:dummy-research"
    CAPABILITY_REF = "capability:research-analysis"
    COMMAND_TYPE = DummyCommand
    RESULT_TYPE = DummyResult
    CONTRACT_VERSION = 1
    EXECUTION_POLICY = HandlerExecutionPolicy(
        idempotency=HandlerIdempotencyKind.DEDUPLICATED,
        timeout_policy_ref="timeout-policy:bounded-600s",
        retry_policy_ref="retry-policy:bounded-exponential",
        resource_profile_ref="resource-profile:research-cpu",
        laboratory_compatibility=("laboratory-kind:love",),
        provider_ref="provider:dummy-research",
        execution_boundary=SchedulerExecutionBoundary.IN_PROCESS,
    )
    INFORMATION = HandlerInformation(
        title="Analyse factice",
        summary="Handler jamais instancié par l’autorité SQL.",
    )

    async def execute(self, command: DummyCommand, context: object) -> DummyResult:
        return DummyResult("result:unused")


class DummyRemoteResearchHandler(DummyResearchHandler):
    ABSTRACT_HANDLER = False
    HANDLER_REF = "handler:dummy-research-remote"
    CAPABILITY_REF = DummyResearchHandler.CAPABILITY_REF
    COMMAND_TYPE = DummyCommand
    RESULT_TYPE = DummyResult
    CONTRACT_VERSION = 1
    INFORMATION = HandlerInformation(
        title="Analyse distante factice",
        summary="Handler distant jamais instancié par l’autorité SQL.",
    )
    EXECUTION_POLICY = HandlerExecutionPolicy(
        idempotency=HandlerIdempotencyKind.DEDUPLICATED,
        timeout_policy_ref="timeout-policy:bounded-600s",
        retry_policy_ref="retry-policy:bounded-exponential",
        resource_profile_ref="resource-profile:research-cpu",
        laboratory_compatibility=("laboratory-kind:love",),
        provider_ref="provider:dummy-remote",
        execution_boundary=SchedulerExecutionBoundary.REMOTE_SERVICE,
    )


def _ready_task() -> SchedulerTask:
    planned = SchedulerTask.plan(
        task_ref="scheduler-task:analysis-1",
        command_ref="scheduler-command:research-54",
        task_kind_ref="task-kind:research-analysis",
        capability_ref="capability:research-analysis",
        contract_version=1,
        priority=40,
        max_attempts=3,
        created_at="2026-07-19T11:00:00Z",
        context_refs=("context:issue-54",),
        evidence_refs=("evidence:triplet-54",),
    )
    return planned.mark_ready(
        dependency_states={},
        occurred_at="2026-07-19T11:00:01Z",
        actor_ref="scheduler:canonical",
        cause_ref="scheduler-cause:graph-ready",
    ).task


def _candidate() -> SchedulerTaskAdmissionCandidate:
    task = _ready_task()
    return SchedulerTaskAdmissionCandidate(
        task=task,
        command_budget=SchedulerCommandExecutionBudget(
            budget_ref="scheduler-command-budget:research-54",
            command_ref=task.command_ref,
            max_scheduler_steps=16,
            consumed_scheduler_steps=0,
            max_specialist_visits=2,
            consumed_specialist_visits=0,
            started_at="2026-07-19T10:00:00Z",
            deadline_at="2026-07-19T13:00:00Z",
        ),
        task_budget=SchedulerTaskExecutionBudget(
            budget_ref="scheduler-task-budget:analysis-1",
            task_ref=task.task_ref,
            max_attempts=task.max_attempts,
            timeout_seconds=600,
        ),
        budget_charge=SchedulerBudgetCharge(
            scheduler_steps=1,
            specialist_visits=1,
        ),
        resource_profile=SchedulerResourceProfile(
            profile_ref="resource-profile:research-cpu",
            requirements=(
                SchedulerResourceRequirement("resource:cpu-slot", 1),
                SchedulerResourceRequirement("resource:postgres-connection", 1),
            ),
        ),
        fairness_policy=SchedulerFairnessPolicy(
            policy_ref="fairness-policy:default",
            aging_interval_seconds=900,
            aging_priority_points=2,
        ),
        retry_policy=SchedulerRetryPolicy(
            policy_ref="retry-policy:bounded-exponential",
            base_delay_seconds=10,
            multiplier=2,
            max_delay_seconds=120,
        ),
    )


def _plan(candidate: SchedulerTaskAdmissionCandidate):
    return SchedulerTaskAdmissionPlanner().plan(
        candidates=(candidate,),
        inventory=(
            SchedulerResourceInventoryItem("resource:cpu-slot", 2, 0),
            SchedulerResourceInventoryItem(
                "resource:postgres-connection", 2, 0
            ),
        ),
        now=NOW,
        max_admissions=1,
    )


def _database(
    *,
    claimed_by: str = "scheduler:canonical",
    cpu_capacity: int = 2,
):
    connection = sqlite3.connect(":memory:")
    connection.execute(
        "CREATE TABLE scheduler_command_execution_budgets ("
        "command_ref TEXT PRIMARY KEY, "
        "max_scheduler_steps INTEGER NOT NULL, "
        "max_specialist_visits INTEGER NOT NULL, "
        "max_wall_time_s DOUBLE PRECISION NOT NULL)"
    )
    connection.execute(
        "CREATE TABLE scheduler_command_states ("
        "command_ref TEXT PRIMARY KEY, state_schema TEXT NOT NULL, "
        "state TEXT NOT NULL, state_version INTEGER NOT NULL, "
        "updated_at TEXT NOT NULL, claimed_by TEXT NOT NULL, "
        "claimed_at TEXT NOT NULL, started_at TEXT NOT NULL, "
        "completed_at TEXT NOT NULL, failed_at TEXT NOT NULL, "
        "last_error_code TEXT NOT NULL)"
    )
    connection.execute(
        "INSERT INTO scheduler_command_execution_budgets "
        "VALUES (?, ?, ?, ?)",
        ("scheduler-command:research-54", 16, 2, 1800.0),
    )
    connection.execute(
        "INSERT INTO scheduler_command_states VALUES "
        "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "scheduler-command:research-54",
            "missipy.scheduler.command_sql_state.v1",
            "claimed",
            2,
            NOW,
            claimed_by,
            NOW,
            "",
            "",
            "",
            "",
        ),
    )
    connection.commit()
    transaction = DbApiSchedulerTaskLaunchTransaction(
        cast(_Connection, connection),
        paramstyle="qmark",
    )
    transaction.initialize_schema()
    transaction.put_resource_inventory_item(
        resource_ref="resource:cpu-slot",
        capacity=cpu_capacity,
        reserved=0,
        state_version=1,
        updated_at=NOW,
    )
    transaction.put_resource_inventory_item(
        resource_ref="resource:postgres-connection",
        capacity=2,
        reserved=0,
        state_version=1,
        updated_at=NOW,
    )
    return connection, transaction


def _apply(
    transaction: DbApiSchedulerTaskLaunchTransaction,
    *,
    scheduler_process_identity: LinuxProcessIdentity | None = None,
    handler_type=DummyResearchHandler,
):
    candidate = _candidate()
    return SchedulerTaskLaunchPreparationService().apply(
        scheduler_ref="scheduler:canonical",
        command=DummyCommand(candidate.task.command_ref),
        candidate=candidate,
        plan=_plan(candidate),
        catalog=SchedulerHandlerCatalog((handler_type,)),
        transaction=transaction,
        applied_at=APPLIED_AT,
        scheduler_process_identity=scheduler_process_identity,
    )


class _CountingCursor:
    def __init__(
        self,
        cursor: sqlite3.Cursor,
        probe: _TransactionProbe,
    ) -> None:
        self._cursor = cursor
        self._probe = probe

    def execute(
        self,
        statement: str,
        parameters: Sequence[object] = (),
    ) -> sqlite3.Cursor:
        if statement.lstrip().upper().startswith("SELECT"):
            self._probe.select_count += 1
        return self._cursor.execute(statement, parameters)

    def fetchone(self) -> Sequence[object] | None:
        return self._cursor.fetchone()

    def fetchall(self) -> Sequence[Sequence[object]]:
        return self._cursor.fetchall()

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    def close(self) -> None:
        self._cursor.close()


class _TransactionProbe:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.commits = 0
        self.rollbacks = 0
        self.select_count = 0

    def cursor(self) -> _CountingCursor:
        return _CountingCursor(self.connection.cursor(), self)

    def commit(self) -> None:
        self.commits += 1
        self.connection.commit()

    def rollback(self) -> None:
        self.rollbacks += 1
        self.connection.rollback()


def test_launch_receipt_does_not_bind_scheduler_identity_to_remote_provider() -> None:
    _connection, transaction = _database()
    scheduler_identity = LinuxProcessIdentity(
        boot_id="boot-identity-a",
        pid=1234,
        start_time_ticks=987654,
    )

    ticket = _apply(
        transaction,
        scheduler_process_identity=scheduler_identity,
        handler_type=DummyRemoteResearchHandler,
    )

    assert (
        ticket.attempt.execution_boundary
        is SchedulerExecutionBoundary.REMOTE_SERVICE
    )
    assert (
        ticket.launch_commit.scheduler_process_boot_id,
        ticket.launch_commit.scheduler_process_pid,
        ticket.launch_commit.scheduler_process_start_time_ticks,
    ) == ("", 0, 0)


def test_launch_commit_uses_five_selects_for_multiple_resources() -> None:
    connection, transaction = _database()
    for resource_ref in ("resource:gpu-slot", "resource:memory-slot"):
        transaction.put_resource_inventory_item(
            resource_ref=resource_ref,
            capacity=2,
            reserved=0,
            state_version=1,
            updated_at=NOW,
        )

    candidate = _candidate()
    candidate = replace(
        candidate,
        resource_profile=SchedulerResourceProfile(
            profile_ref="resource-profile:research-cpu",
            requirements=(
                SchedulerResourceRequirement("resource:cpu-slot", 1),
                SchedulerResourceRequirement("resource:postgres-connection", 1),
                SchedulerResourceRequirement("resource:gpu-slot", 1),
                SchedulerResourceRequirement("resource:memory-slot", 1),
            ),
        ),
    )
    inventory = tuple(
        SchedulerResourceInventoryItem(resource_ref, 2, 0)
        for resource_ref in (
            "resource:cpu-slot",
            "resource:postgres-connection",
            "resource:gpu-slot",
            "resource:memory-slot",
        )
    )
    plan = SchedulerTaskAdmissionPlanner().plan(
        candidates=(candidate,),
        inventory=inventory,
        now=NOW,
        max_admissions=1,
    )
    probe = _TransactionProbe(connection)
    transaction._connection = cast(_Connection, probe)

    ticket = SchedulerTaskLaunchPreparationService().apply(
        scheduler_ref="scheduler:canonical",
        command=DummyCommand(candidate.task.command_ref),
        candidate=candidate,
        plan=plan,
        catalog=SchedulerHandlerCatalog((DummyResearchHandler,)),
        transaction=transaction,
        applied_at=APPLIED_AT,
    )

    assert ticket.task_running.state.value == "running"
    assert probe.select_count == 5
    assert probe.commits == 1
    assert probe.rollbacks == 0
    assert dict(
        connection.execute(
            "SELECT resource_ref, reserved FROM scheduler_resource_inventory "
            "WHERE resource_ref IN (?, ?, ?, ?)",
            (
                "resource:cpu-slot",
                "resource:postgres-connection",
                "resource:gpu-slot",
                "resource:memory-slot",
            ),
        ).fetchall()
    ) == {
        "resource:cpu-slot": 1,
        "resource:postgres-connection": 1,
        "resource:gpu-slot": 1,
        "resource:memory-slot": 1,
    }


def test_legacy_launch_receipt_preserves_pre_identity_digest() -> None:
    arguments = {
        "scheduler_ref": "scheduler:canonical",
        "command_ref": "scheduler-command:legacy",
        "task_ref": "scheduler-task:legacy",
        "attempt_ref": "scheduler-attempt:legacy",
        "reservation_ref": "scheduler-reservation:legacy",
        "admission_plan_digest": "sha256:" + "1" * 64,
        "task_state_version": 1,
        "scheduler_steps_after": 2,
        "specialist_visits_after": 3,
        "committed_at": "2026-07-19T12:00:00Z",
    }
    legacy = SchedulerTaskLaunchCommit.create(**arguments)
    with_process_identity = SchedulerTaskLaunchCommit.create(
        **arguments,
        scheduler_process_identity=LinuxProcessIdentity(
            boot_id="boot-identity-a",
            pid=1234,
            start_time_ticks=987654,
        ),
    )

    assert legacy.commit_digest == (
        "sha256:4d45ee089fab6f086932ab4726d3ac8ba7c91cfbd367f76185c802baddd095d0"
    )
    assert legacy.transaction_ref == (
        "scheduler-launch-transaction:4d45ee089fab6f086932ab47"
    )
    assert legacy.scheduler_process_boot_id == ""
    assert legacy.scheduler_process_pid == 0
    assert with_process_identity.commit_digest != legacy.commit_digest
    assert with_process_identity.transaction_ref != legacy.transaction_ref


def test_launch_receipt_rejects_boolean_process_identity_fields() -> None:
    _connection, transaction = _database()
    receipt = _apply(transaction).launch_commit

    with pytest.raises(
        SchedulerTaskLaunchPreparationError,
        match="scheduler_process_pid",
    ):
        replace(
            receipt,
            scheduler_process_boot_id="boot-identity",
            scheduler_process_pid=False,
            scheduler_process_start_time_ticks=987654,
        )


def test_launch_receipt_persists_scheduler_process_incarnation_and_replay() -> None:
    _connection, transaction = _database()
    identity = LinuxProcessIdentity(
        boot_id="boot-identity-a",
        pid=1234,
        start_time_ticks=987654,
    )

    ticket = _apply(transaction, scheduler_process_identity=identity)

    row = transaction._connection.execute(
        "SELECT scheduler_process_boot_id, scheduler_process_pid, "
        "scheduler_process_start_time_ticks "
        "FROM scheduler_task_launch_transactions"
    ).fetchone()
    assert row == ("boot-identity-a", 1234, 987654)
    replay = transaction._load_launch_commit(ticket.launch_commit.transaction_ref)
    assert replay == ticket.launch_commit
    assert replay is not None
    assert (
        replay.scheduler_process_boot_id,
        replay.scheduler_process_pid,
        replay.scheduler_process_start_time_ticks,
    ) == ("boot-identity-a", 1234, 987654)


def test_async_launch_preparation_preserves_scheduler_process_identity() -> None:
    _connection, transaction = _database()
    identity = LinuxProcessIdentity(
        boot_id="boot-async-launch",
        pid=2468,
        start_time_ticks=13579,
    )
    candidate = _candidate()

    async def execute():
        return await SchedulerTaskLaunchPreparationService().apply_async(
            scheduler_ref="scheduler:canonical",
            command=DummyCommand(candidate.task.command_ref),
            candidate=candidate,
            plan=_plan(candidate),
            catalog=SchedulerHandlerCatalog((DummyResearchHandler,)),
            transaction=transaction,
            applied_at=APPLIED_AT,
            scheduler_process_identity=identity,
        )

    ticket = asyncio.run(execute())

    assert (
        ticket.launch_commit.scheduler_process_boot_id,
        ticket.launch_commit.scheduler_process_pid,
        ticket.launch_commit.scheduler_process_start_time_ticks,
    ) == ("boot-async-launch", 2468, 13579)


def test_launch_receipt_rejects_a_partial_legacy_process_identity() -> None:
    _connection, transaction = _database()
    ticket = _apply(transaction)
    transaction._connection.execute(
        "UPDATE scheduler_task_launch_transactions "
        "SET scheduler_process_pid = 1234 "
        "WHERE transaction_ref = ?",
        (ticket.launch_commit.transaction_ref,),
    )
    transaction._connection.commit()

    with pytest.raises(
        SchedulerTaskLaunchSqlAuthorityError,
        match="identité de processus Scheduler partielle",
    ):
        transaction._load_launch_commit(ticket.launch_commit.transaction_ref)


def test_launch_commit_is_atomic_and_relational() -> None:
    connection, transaction = _database()
    ticket = _apply(transaction)

    command_state = connection.execute(
        "SELECT state, state_version, claimed_by, started_at "
        "FROM scheduler_command_states"
    ).fetchone()
    assert command_state == ("running", 3, "scheduler:canonical", APPLIED_AT)
    budget = connection.execute(
        "SELECT consumed_scheduler_steps, consumed_specialist_visits "
        "FROM scheduler_command_budget_states"
    ).fetchone()
    assert budget == (1, 1)
    task = connection.execute(
        "SELECT state, state_version, attempt_count, effective_priority "
        "FROM scheduler_tasks"
    ).fetchone()
    assert task == (
        "running",
        ticket.task_running.state_version,
        1,
        ticket.task_running.effective_priority,
    )
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_task_attempts"
    ).fetchone() == (1,)
    assert connection.execute(
        "SELECT provider_ref, execution_boundary FROM scheduler_task_attempts"
    ).fetchone() == ("provider:dummy-research", "in_process")
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_task_transitions"
    ).fetchone() == (1,)
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_resource_reservations"
    ).fetchone() == (1,)
    inventory = dict(
        connection.execute(
            "SELECT resource_ref, reserved FROM scheduler_resource_inventory"
        ).fetchall()
    )
    assert inventory == {
        "resource:cpu-slot": 1,
        "resource:postgres-connection": 1,
    }
    assert ticket.launch_commit.transaction_ref.startswith(
        "scheduler-launch-transaction:"
    )


def test_exact_replay_returns_same_commit_without_double_charge() -> None:
    connection, transaction = _database()
    first = _apply(transaction)
    probe = _TransactionProbe(connection)
    transaction._connection = cast(_Connection, probe)
    second = _apply(transaction)
    assert second.launch_commit == first.launch_commit
    assert probe.commits == 1
    assert probe.rollbacks == 0
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_task_launch_transactions"
    ).fetchone() == (1,)
    assert connection.execute(
        "SELECT consumed_scheduler_steps, consumed_specialist_visits "
        "FROM scheduler_command_budget_states"
    ).fetchone() == (1, 1)
    assert connection.execute(
        "SELECT SUM(reserved) FROM scheduler_resource_inventory"
    ).fetchone() == (2,)


def test_launch_replay_collision_rolls_back_read_transaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection, transaction = _database()
    _apply(transaction)
    probe = _TransactionProbe(connection)
    transaction._connection = cast(_Connection, probe)
    original_load = transaction._load_launch_commit

    def conflicting_replay(transaction_ref: str):
        replay = original_load(transaction_ref)
        assert replay is not None
        return SchedulerTaskLaunchCommit.create(
            scheduler_ref=replay.scheduler_ref,
            command_ref=replay.command_ref,
            task_ref=replay.task_ref,
            attempt_ref=replay.attempt_ref,
            reservation_ref=replay.reservation_ref,
            admission_plan_digest=replay.admission_plan_digest,
            task_state_version=replay.task_state_version,
            scheduler_steps_after=replay.scheduler_steps_after,
            specialist_visits_after=replay.specialist_visits_after,
            committed_at="2026-07-19T13:00:00Z",
        )

    monkeypatch.setattr(transaction, "_load_launch_commit", conflicting_replay)
    with pytest.raises(
        SchedulerTaskLaunchSqlAuthorityError,
        match="collision immuable",
    ):
        _apply(transaction)

    assert probe.commits == 0
    assert probe.rollbacks == 1


def test_stale_resource_snapshot_rolls_back_every_write() -> None:
    connection, transaction = _database(cpu_capacity=0)
    with pytest.raises(SchedulerTaskLaunchSqlAuthorityError, match="capacité"):
        _apply(transaction)
    assert connection.execute(
        "SELECT state, state_version FROM scheduler_command_states"
    ).fetchone() == ("claimed", 2)
    for table in (
        "scheduler_command_budget_states",
        "scheduler_tasks",
        "scheduler_task_attempts",
        "scheduler_resource_reservations",
        "scheduler_task_launch_transactions",
    ):
        assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)


def test_foreign_scheduler_claim_rolls_back() -> None:
    connection, transaction = _database(claimed_by="scheduler:other")
    with pytest.raises(SchedulerTaskLaunchSqlAuthorityError, match="réclamée"):
        _apply(transaction)
    assert connection.execute(
        "SELECT state, state_version FROM scheduler_command_states"
    ).fetchone() == ("claimed", 2)
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_task_launch_transactions"
    ).fetchone() == (0,)


@pytest.mark.parametrize(
    "malformation",
    ("text_integer", "boolean_integer", "short_row"),
)
def test_malformed_resource_row_rolls_back_prior_launch_mutations(
    malformation: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection, transaction = _database()
    original_fetchall = transaction._fetchall

    def fetchall_with_malformed_resource_row(
        sql: str,
        parameters: Sequence[object],
    ) -> tuple[Sequence[object], ...]:
        rows = original_fetchall(sql, parameters)
        if "FROM scheduler_resource_inventory" not in sql:
            return rows
        if not rows:
            return rows
        first = rows[0]
        if malformation == "text_integer":
            malformed = (first[0], "2", first[2], first[3])
        elif malformation == "boolean_integer":
            malformed = (first[0], first[1], False, first[3])
        else:
            malformed = first[:3]
        return (malformed, *rows[1:])

    monkeypatch.setattr(transaction, "_fetchall", fetchall_with_malformed_resource_row)

    with pytest.raises(
        SchedulerTaskLaunchSqlAuthorityError,
        match="ligne SQL mal formée pour inventaire de ressource",
    ):
        _apply(transaction)

    assert connection.execute(
        "SELECT state, state_version FROM scheduler_command_states"
    ).fetchone() == ("claimed", 2)
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_command_budget_states"
    ).fetchone() == (0,)
    for table in (
        "scheduler_tasks",
        "scheduler_task_attempts",
        "scheduler_resource_reservations",
        "scheduler_task_launch_transactions",
    ):
        assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
    assert connection.execute(
        "SELECT SUM(reserved) FROM scheduler_resource_inventory"
    ).fetchone() == (0,)


def test_legacy_attempt_rows_are_migrated_as_unknown_not_guessed() -> None:
    legacy_commit = SchedulerTaskLaunchCommit.create(
        scheduler_ref="scheduler:canonical",
        command_ref="scheduler-command:legacy",
        task_ref="scheduler-task:legacy",
        attempt_ref="scheduler-attempt:legacy",
        reservation_ref="scheduler-reservation:legacy",
        admission_plan_digest="sha256:" + "1" * 64,
        task_state_version=1,
        scheduler_steps_after=1,
        specialist_visits_after=1,
        committed_at=NOW,
    )
    connection = sqlite3.connect(":memory:")
    connection.execute(
        "CREATE TABLE scheduler_task_attempts ("
        "attempt_ref TEXT PRIMARY KEY, task_ref TEXT NOT NULL, "
        "attempt_number INTEGER NOT NULL, state TEXT NOT NULL, "
        "handler_ref TEXT NOT NULL, capability_ref TEXT NOT NULL, "
        "contract_version INTEGER NOT NULL, started_at TEXT NOT NULL, "
        "deadline_at TEXT NOT NULL, finished_at TEXT NOT NULL, "
        "result_ref TEXT NOT NULL, failure_ref TEXT NOT NULL, "
        "UNIQUE(task_ref, attempt_number))"
    )
    connection.execute(
        "CREATE TABLE scheduler_task_launch_transactions ("
        "transaction_ref TEXT PRIMARY KEY, authority_ref TEXT NOT NULL, "
        "scheduler_ref TEXT NOT NULL, command_ref TEXT NOT NULL, "
        "task_ref TEXT NOT NULL UNIQUE, attempt_ref TEXT NOT NULL UNIQUE, "
        "reservation_ref TEXT NOT NULL UNIQUE, admission_plan_digest TEXT NOT NULL, "
        "task_state_version INTEGER NOT NULL, "
        "scheduler_steps_before INTEGER NOT NULL, "
        "scheduler_steps_after INTEGER NOT NULL, "
        "specialist_visits_before INTEGER NOT NULL, "
        "specialist_visits_after INTEGER NOT NULL, "
        "budget_mutation_digest TEXT NOT NULL UNIQUE, "
        "committed_at TEXT NOT NULL, commit_digest TEXT NOT NULL UNIQUE)"
    )
    connection.execute(
        "INSERT INTO scheduler_task_launch_transactions VALUES "
        "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            legacy_commit.transaction_ref,
            "sql-authority:test",
            legacy_commit.scheduler_ref,
            legacy_commit.command_ref,
            legacy_commit.task_ref,
            legacy_commit.attempt_ref,
            legacy_commit.reservation_ref,
            legacy_commit.admission_plan_digest,
            legacy_commit.task_state_version,
            0,
            legacy_commit.scheduler_steps_after,
            0,
            legacy_commit.specialist_visits_after,
            "sha256:" + "2" * 64,
            legacy_commit.committed_at,
            legacy_commit.commit_digest,
        ),
    )
    connection.execute(
        "CREATE TABLE scheduler_tasks ("
        "task_ref TEXT PRIMARY KEY, command_ref TEXT NOT NULL, "
        "task_kind_ref TEXT NOT NULL, capability_ref TEXT NOT NULL, "
        "contract_version INTEGER NOT NULL, state TEXT NOT NULL, "
        "state_version INTEGER NOT NULL, initial_priority INTEGER NOT NULL, "
        "effective_priority INTEGER NOT NULL, max_attempts INTEGER NOT NULL, "
        "attempt_count INTEGER NOT NULL, created_at TEXT NOT NULL, "
        "updated_at TEXT NOT NULL, parent_task_ref TEXT NOT NULL, "
        "task_digest TEXT NOT NULL)"
    )
    connection.execute(
        "INSERT INTO scheduler_task_attempts VALUES "
        "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "scheduler-attempt:legacy",
            "scheduler-task:legacy",
            1,
            "running",
            "handler:legacy",
            "capability:legacy",
            1,
            NOW,
            APPLIED_AT,
            "",
            "",
            "",
        ),
    )
    connection.commit()

    transaction = DbApiSchedulerTaskLaunchTransaction(
        cast(_Connection, connection),
        paramstyle="qmark",
    )
    transaction.initialize_schema()

    row = connection.execute(
        "SELECT provider_ref, execution_boundary FROM scheduler_task_attempts "
        "WHERE attempt_ref = ?",
        ("scheduler-attempt:legacy",),
    ).fetchone()
    assert row == ("", "unknown")
    task_columns = {
        str(item[1])
        for item in connection.execute("PRAGMA table_info(scheduler_tasks)")
    }
    assert "retry_not_before" in task_columns
    launch_columns = {
        str(item[1])
        for item in connection.execute(
            "PRAGMA table_info(scheduler_task_launch_transactions)"
        )
    }
    assert {
        "scheduler_process_boot_id",
        "scheduler_process_pid",
        "scheduler_process_start_time_ticks",
    } <= launch_columns
    assert connection.execute(
        "SELECT scheduler_process_boot_id, scheduler_process_pid, "
        "scheduler_process_start_time_ticks FROM scheduler_task_launch_transactions "
        "WHERE transaction_ref = ?",
        (legacy_commit.transaction_ref,),
    ).fetchone() == ("", 0, 0)
    assert transaction._load_launch_commit(
        legacy_commit.transaction_ref
    ) == legacy_commit
    assert connection.execute(
        "SELECT retry_not_before FROM scheduler_tasks"
    ).fetchall() == []


def test_handler_policy_requires_provider_for_non_in_process_boundary() -> None:
    with pytest.raises(TypeError, match="provider_ref"):
        HandlerExecutionPolicy(
            idempotency=HandlerIdempotencyKind.DEDUPLICATED,
            timeout_policy_ref="timeout-policy:external",
            retry_policy_ref="retry-policy:external",
            resource_profile_ref="resource-profile:external",
            execution_boundary=SchedulerExecutionBoundary.REMOTE_SERVICE,
        )


def test_autocommit_connection_is_rejected() -> None:
    class AutocommitConnection:
        autocommit = True

    with pytest.raises(SchedulerTaskLaunchSqlAuthorityError, match="autocommit"):
        connection = cast(_Connection, AutocommitConnection())
        DbApiSchedulerTaskLaunchTransaction(connection)


def test_source_has_no_json_dispatcher_or_handler_execution() -> None:
    import context.scheduler_task_launch_sql_authority_0287 as module

    source = Path(module.__file__).read_text(encoding="utf-8")
    for forbidden in (
        "json.dumps",
        "json.loads",
        "JSONL",
        "Dispatcher",
        ".execute(command",
        "asyncio.create_task",
    ):
        assert forbidden not in source


def test_admission_sql_snapshot_reads_claimed_budget_and_resource_inventory() -> None:
    connection, transaction = _database()

    snapshot = transaction.load_task_admission_inputs(
        command_ref="scheduler-command:research-54",
        scheduler_ref="scheduler:canonical",
    )

    assert snapshot.schema == SCHEDULER_TASK_ADMISSION_SQL_SNAPSHOT_SCHEMA
    assert snapshot.command_ref == "scheduler-command:research-54"
    assert snapshot.scheduler_ref == "scheduler:canonical"
    assert snapshot.max_scheduler_steps == 16
    assert snapshot.consumed_scheduler_steps == 0
    assert snapshot.max_specialist_visits == 2
    assert snapshot.consumed_specialist_visits == 0
    assert snapshot.max_wall_time_seconds == 1800.0
    assert snapshot.started_at == NOW
    assert snapshot.budget_ref.startswith("scheduler-command-budget:")
    assert tuple(
        (item.resource_ref, item.capacity, item.reserved)
        for item in snapshot.resource_inventory
    ) == (
        ("resource:cpu-slot", 2, 0),
        ("resource:postgres-connection", 2, 0),
    )
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_command_budget_states"
    ).fetchone() == (0,)
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_resource_reservations"
    ).fetchone() == (0,)


def test_admission_sql_snapshot_uses_two_selects_for_command_and_inventory() -> None:
    connection, transaction = _database()
    probe = _TransactionProbe(connection)
    transaction._connection = cast(_Connection, probe)

    snapshot = transaction.load_task_admission_inputs(
        command_ref="scheduler-command:research-54",
        scheduler_ref="scheduler:canonical",
    )

    assert snapshot.consumed_scheduler_steps == 0
    assert len(snapshot.resource_inventory) == 2
    assert probe.select_count == 2
    assert probe.commits == 1
    assert probe.rollbacks == 0


def test_admission_sql_snapshot_rejects_a_missing_command_budget() -> None:
    connection, transaction = _database()
    connection.execute(
        "DELETE FROM scheduler_command_execution_budgets "
        "WHERE command_ref = ?",
        ("scheduler-command:research-54",),
    )
    connection.commit()

    with pytest.raises(
        SchedulerTaskLaunchSqlAuthorityError,
        match="command execution budget is missing",
    ):
        transaction.load_task_admission_inputs(
            command_ref="scheduler-command:research-54",
            scheduler_ref="scheduler:canonical",
        )


def test_admission_sql_snapshot_reuses_committed_consumption_and_inventory() -> None:
    _connection, transaction = _database()
    _apply(transaction)

    snapshot = transaction.load_task_admission_inputs(
        command_ref="scheduler-command:research-54",
        scheduler_ref="scheduler:canonical",
    )

    assert snapshot.budget_ref == "scheduler-command-budget:research-54"
    assert snapshot.consumed_scheduler_steps == 1
    assert snapshot.consumed_specialist_visits == 1
    assert snapshot.started_at == APPLIED_AT
    assert {
        item.resource_ref: (item.capacity, item.reserved)
        for item in snapshot.resource_inventory
    } == {
        "resource:cpu-slot": (2, 1),
        "resource:postgres-connection": (2, 1),
    }


def test_admission_sql_snapshot_rejects_another_scheduler_claim() -> None:
    _connection, transaction = _database(claimed_by="scheduler:other")

    with pytest.raises(
        SchedulerTaskLaunchSqlAuthorityError,
        match="not claimed by the requesting Scheduler",
    ):
        transaction.load_task_admission_inputs(
            command_ref="scheduler-command:research-54",
            scheduler_ref="scheduler:canonical",
        )


def test_admission_sql_snapshot_treats_zero_specialist_visit_budget_as_valid() -> None:
    connection, transaction = _database()
    connection.execute(
        "UPDATE scheduler_command_execution_budgets "
        "SET max_specialist_visits = 0 "
        "WHERE command_ref = ?",
        ("scheduler-command:research-54",),
    )
    connection.commit()

    snapshot = transaction.load_task_admission_inputs(
        command_ref="scheduler-command:research-54",
        scheduler_ref="scheduler:canonical",
    )

    assert snapshot.max_specialist_visits == 0
    assert snapshot.consumed_specialist_visits == 0


def test_admission_sql_snapshot_rejects_malformed_inventory_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _connection, transaction = _database()
    original_fetchall = transaction._fetchall

    def malformed_inventory(
        sql: str,
        parameters: Sequence[object],
    ) -> tuple[Sequence[object], ...]:
        rows = original_fetchall(sql, parameters)
        if "FROM scheduler_resource_inventory" in sql:
            return (("resource:cpu-slot", "2", 0),)
        return rows

    monkeypatch.setattr(transaction, "_fetchall", malformed_inventory)

    with pytest.raises(
        SchedulerTaskLaunchSqlAuthorityError,
        match="ligne SQL mal formée pour Scheduler resource inventory",
    ):
        transaction.load_task_admission_inputs(
            command_ref="scheduler-command:research-54",
            scheduler_ref="scheduler:canonical",
        )


def test_admission_sql_snapshot_wire_mapping_roundtrips_exactly() -> None:
    _connection, transaction = _database()

    snapshot = transaction.load_task_admission_inputs(
        command_ref="scheduler-command:research-54",
        scheduler_ref="scheduler:canonical",
    )

    assert SchedulerTaskAdmissionSqlSnapshot.from_mapping(
        snapshot.to_mapping()
    ) == snapshot


def test_admission_sql_snapshot_refuses_inventory_over_bound() -> None:
    inventory = tuple(
        SchedulerResourceInventoryItem(
            resource_ref=f"resource:item-{index:03d}",
            capacity=1,
            reserved=0,
        )
        for index in range(MAX_SCHEDULER_ADMISSION_INVENTORY_ITEMS + 1)
    )

    with pytest.raises(
        SchedulerTaskLaunchSqlAuthorityError,
        match="exceeds its read bound",
    ):
        SchedulerTaskAdmissionSqlSnapshot(
            schema=SCHEDULER_TASK_ADMISSION_SQL_SNAPSHOT_SCHEMA,
            command_ref="scheduler-command:research-54",
            scheduler_ref="scheduler:canonical",
            budget_ref="scheduler-command-budget:research-54",
            max_scheduler_steps=16,
            consumed_scheduler_steps=0,
            max_specialist_visits=0,
            consumed_specialist_visits=0,
            max_wall_time_seconds=1800.0,
            started_at=NOW,
            resource_inventory=inventory,
        )
