"""Transactional relational authority for admitted Scheduler task launches.

The adapter implements :class:`SchedulerTaskLaunchTransaction` on one injected
DB-API connection.  It stores the task, attempt, transition, bounded command
budget mutation and resource reservation in normalized tables, then moves the
already-claimed command to ``running`` in the same transaction.

It opens no driver, creates no Scheduler, executes no handler and stores no document or line-file authority.  A caller must initialize the schema and provide the same
connection already owned by the local PostgreSQL authority binding.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from kernel.linux_process_identity import LinuxProcessIdentity
from kernel.scheduler_handler_catalog import SchedulerHandlerBinding
from kernel.scheduler_task_admission import (
    SchedulerResourceInventoryItem,
    SchedulerResourceReservation,
    SchedulerTaskAdmissionDecision,
    SchedulerTaskAdmissionPlan,
)
from kernel.scheduler_task_launch_preparation import (
    SchedulerCommandBudgetMutation,
    SchedulerTaskLaunchCommit,
    SchedulerTaskLaunchTransaction,
)
from kernel.scheduler_task_model import (
    SchedulerExecutionBoundary,
    SchedulerTask,
    SchedulerTaskAttemptStart,
    SchedulerTaskState,
)

SCHEDULER_TASK_LAUNCH_SQL_AUTHORITY_VERSION = "0287.r16.r31.r2"
DEFAULT_SCHEDULER_TASK_LAUNCH_AUTHORITY_REF = (
    "sql-authority:scheduler-task-launches"
)


class SchedulerTaskLaunchSqlAuthorityError(RuntimeError):
    """Raised when a launch transaction cannot fail closed atomically."""


SCHEDULER_TASK_ADMISSION_SQL_SNAPSHOT_SCHEMA = (
    "missipy.scheduler.task_admission_sql_snapshot.v1"
)
MAX_SCHEDULER_ADMISSION_INVENTORY_ITEMS = 256


@dataclass(frozen=True, slots=True)
class SchedulerTaskAdmissionSqlSnapshot:
    """Read-only SQL facts needed to construct one admission candidate."""

    schema: str
    command_ref: str
    scheduler_ref: str
    budget_ref: str
    max_scheduler_steps: int
    consumed_scheduler_steps: int
    max_specialist_visits: int
    consumed_specialist_visits: int
    max_wall_time_seconds: float
    started_at: str
    resource_inventory: tuple[SchedulerResourceInventoryItem, ...]

    def __post_init__(self) -> None:
        if self.schema != SCHEDULER_TASK_ADMISSION_SQL_SNAPSHOT_SCHEMA:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "unsupported Scheduler admission SQL snapshot schema"
            )
        for name, value in (
            ("command_ref", self.command_ref),
            ("scheduler_ref", self.scheduler_ref),
            ("budget_ref", self.budget_ref),
        ):
            if not isinstance(value, str) or not value.strip():
                raise SchedulerTaskLaunchSqlAuthorityError(
                    f"{name} must be a non-empty string"
                )
        if not self.command_ref.startswith("scheduler-command:"):
            raise SchedulerTaskLaunchSqlAuthorityError("command_ref is invalid")
        if not self.scheduler_ref.startswith("scheduler:"):
            raise SchedulerTaskLaunchSqlAuthorityError("scheduler_ref is invalid")
        if not self.budget_ref.startswith("scheduler-command-budget:"):
            raise SchedulerTaskLaunchSqlAuthorityError("budget_ref is invalid")
        if (
            isinstance(self.max_scheduler_steps, bool)
            or not isinstance(self.max_scheduler_steps, int)
            or self.max_scheduler_steps < 1
        ):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "max_scheduler_steps must be a positive integer"
            )
        if (
            isinstance(self.max_specialist_visits, bool)
            or not isinstance(self.max_specialist_visits, int)
            or self.max_specialist_visits < 0
        ):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "max_specialist_visits must be a non-negative integer"
            )
        for name, value in (
            ("consumed_scheduler_steps", self.consumed_scheduler_steps),
            ("consumed_specialist_visits", self.consumed_specialist_visits),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise SchedulerTaskLaunchSqlAuthorityError(
                    f"{name} must be a non-negative integer"
                )
        if self.consumed_scheduler_steps > self.max_scheduler_steps:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "scheduler step consumption exceeds its command budget"
            )
        if self.consumed_specialist_visits > self.max_specialist_visits:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "specialist visit consumption exceeds its command budget"
            )
        if (
            isinstance(self.max_wall_time_seconds, bool)
            or not isinstance(self.max_wall_time_seconds, (int, float))
            or not math.isfinite(float(self.max_wall_time_seconds))
            or self.max_wall_time_seconds <= 0
        ):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "max_wall_time_seconds must be finite and positive"
            )
        if not isinstance(self.started_at, str) or not self.started_at.strip():
            raise SchedulerTaskLaunchSqlAuthorityError("started_at is required")
        try:
            inventory = tuple(self.resource_inventory)
        except TypeError as exc:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "resource_inventory must be a sequence"
            ) from exc
        if len(inventory) > MAX_SCHEDULER_ADMISSION_INVENTORY_ITEMS:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "Scheduler resource inventory exceeds its read bound"
            )
        if any(
            not isinstance(item, SchedulerResourceInventoryItem)
            for item in inventory
        ):
            raise TypeError(
                "resource_inventory must contain SchedulerResourceInventoryItem values"
            )
        if len({item.resource_ref for item in inventory}) != len(inventory):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "resource inventory contains duplicate resource references"
            )
        object.__setattr__(
            self,
            "resource_inventory",
            tuple(sorted(inventory, key=lambda item: item.resource_ref)),
        )

    @classmethod
    def from_mapping(cls, value: object) -> SchedulerTaskAdmissionSqlSnapshot:
        if not isinstance(value, dict):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "Scheduler admission SQL snapshot must be an object"
            )
        raw_inventory = value.get("resource_inventory")
        if not isinstance(raw_inventory, list):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "resource_inventory must be a list"
            )
        inventory: list[SchedulerResourceInventoryItem] = []
        for raw in raw_inventory:
            if not isinstance(raw, dict):
                raise SchedulerTaskLaunchSqlAuthorityError(
                    "resource inventory entry must be an object"
                )
            try:
                inventory.append(
                    SchedulerResourceInventoryItem(
                        resource_ref=raw["resource_ref"],
                        capacity=raw["capacity"],
                        reserved=raw["reserved"],
                    )
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise SchedulerTaskLaunchSqlAuthorityError(
                    "resource inventory entry is malformed"
                ) from exc
        return cls(
            schema=value.get("schema"),
            command_ref=value.get("command_ref"),
            scheduler_ref=value.get("scheduler_ref"),
            budget_ref=value.get("budget_ref"),
            max_scheduler_steps=value.get("max_scheduler_steps"),
            consumed_scheduler_steps=value.get("consumed_scheduler_steps"),
            max_specialist_visits=value.get("max_specialist_visits"),
            consumed_specialist_visits=value.get("consumed_specialist_visits"),
            max_wall_time_seconds=value.get("max_wall_time_seconds"),
            started_at=value.get("started_at"),
            resource_inventory=tuple(inventory),
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "command_ref": self.command_ref,
            "scheduler_ref": self.scheduler_ref,
            "budget_ref": self.budget_ref,
            "max_scheduler_steps": self.max_scheduler_steps,
            "consumed_scheduler_steps": self.consumed_scheduler_steps,
            "max_specialist_visits": self.max_specialist_visits,
            "consumed_specialist_visits": self.consumed_specialist_visits,
            "max_wall_time_seconds": float(self.max_wall_time_seconds),
            "started_at": self.started_at,
            "resource_inventory": [
                {
                    "resource_ref": item.resource_ref,
                    "capacity": item.capacity,
                    "reserved": item.reserved,
                }
                for item in self.resource_inventory
            ],
        }


def _require_sql_row(
    row: Sequence[object],
    *,
    expected_length: int,
    source: str,
) -> Sequence[object]:
    """Validate the DB-API row shape before reading any column."""
    if (
        isinstance(row, (str, bytes, bytearray))
        or not isinstance(row, Sequence)
        or len(row) != expected_length
    ):
        raise SchedulerTaskLaunchSqlAuthorityError(
            f"ligne SQL mal formée pour {source}: "
            f"{expected_length} colonnes attendues"
        )
    return row


def _sql_text(row: Sequence[object], index: int, *, source: str, column: str) -> str:
    value = row[index]
    if not isinstance(value, str):
        raise SchedulerTaskLaunchSqlAuthorityError(
            f"ligne SQL mal formée pour {source}: {column} doit être TEXT"
        )
    return value


def _sql_integer(
    row: Sequence[object],
    index: int,
    *,
    source: str,
    column: str,
) -> int:
    value = row[index]
    if type(value) is not int:
        raise SchedulerTaskLaunchSqlAuthorityError(
            f"ligne SQL mal formée pour {source}: {column} doit être INTEGER"
        )
    return value


class _Cursor(Protocol):
    rowcount: int

    def execute(
        self,
        sql: str,
        parameters: Sequence[object] = (),
    ) -> object: ...

    def fetchone(self) -> Sequence[object] | None: ...

    def fetchall(self) -> Sequence[Sequence[object]]: ...

    def close(self) -> object: ...


class _Connection(Protocol):
    def cursor(self) -> _Cursor: ...

    def commit(self) -> object: ...

    def rollback(self) -> object: ...


class DbApiSchedulerTaskLaunchTransaction(SchedulerTaskLaunchTransaction):
    """Atomic DB-API implementation of one admitted task launch.

    ``paramstyle`` is ``format`` for psycopg/PostgreSQL and ``qmark`` for the
    bounded SQLite test path.  The connection must not be configured for
    autocommit because every mutation belongs to one indivisible transaction.
    """

    def __init__(
        self,
        connection: _Connection,
        *,
        paramstyle: str = "format",
        authority_ref: str = DEFAULT_SCHEDULER_TASK_LAUNCH_AUTHORITY_REF,
    ) -> None:
        if paramstyle not in {"format", "qmark"}:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "paramstyle doit être format ou qmark"
            )
        if not authority_ref.startswith("sql-authority:"):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "authority_ref doit commencer par sql-authority:"
            )
        if getattr(connection, "autocommit", False) is True:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "la transaction de lancement refuse une connexion autocommit"
            )
        self._connection = connection
        self._paramstyle = paramstyle
        self._authority_ref = authority_ref

    @property
    def authority_ref(self) -> str:
        return self._authority_ref

    def initialize_schema(self) -> None:
        """Create the normalized launch authority schema idempotently."""

        statements = (
            """
            CREATE TABLE IF NOT EXISTS scheduler_command_budget_states (
                command_ref TEXT PRIMARY KEY,
                budget_ref TEXT NOT NULL UNIQUE,
                consumed_scheduler_steps INTEGER NOT NULL,
                consumed_specialist_visits INTEGER NOT NULL,
                state_version INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_tasks (
                task_ref TEXT PRIMARY KEY,
                command_ref TEXT NOT NULL,
                task_kind_ref TEXT NOT NULL,
                capability_ref TEXT NOT NULL,
                contract_version INTEGER NOT NULL,
                state TEXT NOT NULL,
                state_version INTEGER NOT NULL,
                initial_priority INTEGER NOT NULL,
                effective_priority INTEGER NOT NULL,
                max_attempts INTEGER NOT NULL,
                attempt_count INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                parent_task_ref TEXT NOT NULL,
                retry_not_before TEXT NOT NULL DEFAULT '',
                task_digest TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_task_dependencies (
                task_ref TEXT NOT NULL,
                ordinal INTEGER NOT NULL,
                dependency_task_ref TEXT NOT NULL,
                dependency_kind TEXT NOT NULL,
                PRIMARY KEY (task_ref, ordinal),
                UNIQUE (task_ref, dependency_task_ref)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_task_context_refs (
                task_ref TEXT NOT NULL,
                ordinal INTEGER NOT NULL,
                context_ref TEXT NOT NULL,
                PRIMARY KEY (task_ref, ordinal),
                UNIQUE (task_ref, context_ref)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_task_evidence_refs (
                task_ref TEXT NOT NULL,
                ordinal INTEGER NOT NULL,
                evidence_ref TEXT NOT NULL,
                PRIMARY KEY (task_ref, ordinal),
                UNIQUE (task_ref, evidence_ref)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_task_attempts (
                attempt_ref TEXT PRIMARY KEY,
                task_ref TEXT NOT NULL,
                attempt_number INTEGER NOT NULL,
                state TEXT NOT NULL,
                handler_ref TEXT NOT NULL,
                capability_ref TEXT NOT NULL,
                contract_version INTEGER NOT NULL,
                provider_ref TEXT NOT NULL,
                execution_boundary TEXT NOT NULL,
                started_at TEXT NOT NULL,
                deadline_at TEXT NOT NULL,
                finished_at TEXT NOT NULL,
                result_ref TEXT NOT NULL,
                failure_ref TEXT NOT NULL,
                UNIQUE (task_ref, attempt_number)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_task_transitions (
                transition_ref TEXT PRIMARY KEY,
                task_ref TEXT NOT NULL,
                from_state TEXT NOT NULL,
                to_state TEXT NOT NULL,
                state_version INTEGER NOT NULL,
                occurred_at TEXT NOT NULL,
                actor_ref TEXT NOT NULL,
                cause_ref TEXT NOT NULL,
                transition_digest TEXT NOT NULL UNIQUE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_resource_inventory (
                resource_ref TEXT PRIMARY KEY,
                capacity INTEGER NOT NULL,
                reserved INTEGER NOT NULL,
                state_version INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_resource_reservations (
                reservation_ref TEXT PRIMARY KEY,
                task_ref TEXT NOT NULL UNIQUE,
                profile_ref TEXT NOT NULL,
                reserved_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                reservation_digest TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_resource_reservation_requirements (
                reservation_ref TEXT NOT NULL,
                ordinal INTEGER NOT NULL,
                resource_ref TEXT NOT NULL,
                amount INTEGER NOT NULL,
                exclusive BOOLEAN NOT NULL,
                PRIMARY KEY (reservation_ref, ordinal),
                UNIQUE (reservation_ref, resource_ref)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_task_launch_transactions (
                transaction_ref TEXT PRIMARY KEY,
                authority_ref TEXT NOT NULL,
                scheduler_ref TEXT NOT NULL,
                command_ref TEXT NOT NULL,
                task_ref TEXT NOT NULL UNIQUE,
                attempt_ref TEXT NOT NULL UNIQUE,
                reservation_ref TEXT NOT NULL UNIQUE,
                admission_plan_digest TEXT NOT NULL,
                task_state_version INTEGER NOT NULL,
                scheduler_steps_before INTEGER NOT NULL,
                scheduler_steps_after INTEGER NOT NULL,
                specialist_visits_before INTEGER NOT NULL,
                specialist_visits_after INTEGER NOT NULL,
                budget_mutation_digest TEXT NOT NULL UNIQUE,
                committed_at TEXT NOT NULL,
                scheduler_process_boot_id TEXT NOT NULL DEFAULT '',
                scheduler_process_pid INTEGER NOT NULL DEFAULT 0,
                scheduler_process_start_time_ticks INTEGER NOT NULL DEFAULT 0,
                commit_digest TEXT NOT NULL UNIQUE
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_scheduler_tasks_command_state
            ON scheduler_tasks(command_ref, state, effective_priority, task_ref)
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_scheduler_resource_reservation_status
            ON scheduler_resource_reservations(status, expires_at, reservation_ref)
            """,
        )
        try:
            for statement in statements:
                self._execute(statement)
            self._ensure_execution_binding_columns()
            self._connection.commit()
        except Exception as exc:  # noqa: BLE001 - rollback any DB-API transaction failure
            self._rollback_quietly()
            raise SchedulerTaskLaunchSqlAuthorityError(
                "initialisation SQL des lancements Scheduler impossible "
                f"({type(exc).__name__})"
            ) from None

    def _ensure_execution_binding_columns(self) -> None:
        """Upgrade legacy attempt and task tables without rewriting history."""
        cursor = self._connection.cursor()
        try:
            if self._paramstyle == "qmark":
                cursor.execute("PRAGMA table_info(scheduler_task_attempts)")
                rows = cursor.fetchall()
                columns = {str(row[1]) for row in rows if len(row) > 1}
            else:
                cursor.execute(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = current_schema() "
                    "AND table_name = %s",
                    ("scheduler_task_attempts",),
                )
                rows = cursor.fetchall()
                columns = {str(row[0]) for row in rows if row}
        finally:
            cursor.close()
        if "provider_ref" not in columns:
            self._execute(
                "ALTER TABLE scheduler_task_attempts "
                "ADD COLUMN provider_ref TEXT NOT NULL DEFAULT ''"
            )
        if "execution_boundary" not in columns:
            self._execute(
                "ALTER TABLE scheduler_task_attempts "
                "ADD COLUMN execution_boundary TEXT NOT NULL DEFAULT 'unknown'"
            )

        task_cursor = self._connection.cursor()
        try:
            if self._paramstyle == "qmark":
                task_cursor.execute("PRAGMA table_info(scheduler_tasks)")
                task_rows = task_cursor.fetchall()
                task_columns = {
                    str(row[1])
                    for row in task_rows
                    if len(row) > 1
                }
            else:
                task_cursor.execute(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = current_schema() "
                    "AND table_name = %s",
                    ("scheduler_tasks",),
                )
                task_rows = task_cursor.fetchall()
                task_columns = {str(row[0]) for row in task_rows if row}
        finally:
            task_cursor.close()
        if "retry_not_before" not in task_columns:
            self._execute(
                "ALTER TABLE scheduler_tasks "
                "ADD COLUMN retry_not_before TEXT NOT NULL DEFAULT ''"
            )

        launch_cursor = self._connection.cursor()
        try:
            if self._paramstyle == "qmark":
                launch_cursor.execute(
                    "PRAGMA table_info(scheduler_task_launch_transactions)"
                )
                launch_rows = launch_cursor.fetchall()
                launch_columns = {
                    str(row[1]) for row in launch_rows if len(row) > 1
                }
            else:
                launch_cursor.execute(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema = current_schema() "
                    "AND table_name = %s",
                    ("scheduler_task_launch_transactions",),
                )
                launch_rows = launch_cursor.fetchall()
                launch_columns = {str(row[0]) for row in launch_rows if row}
        finally:
            launch_cursor.close()
        for column, sql_type, default in (
            ("scheduler_process_boot_id", "TEXT", "''"),
            ("scheduler_process_pid", "INTEGER", "0"),
            ("scheduler_process_start_time_ticks", "INTEGER", "0"),
        ):
            if column not in launch_columns:
                self._execute(
                    "ALTER TABLE scheduler_task_launch_transactions "
                    f"ADD COLUMN {column} {sql_type} NOT NULL DEFAULT {default}"
                )

    def load_task_admission_inputs(
        self,
        *,
        command_ref: str,
        scheduler_ref: str,
    ) -> SchedulerTaskAdmissionSqlSnapshot:
        """Read command budgets and inventory without applying any mutation."""

        if not isinstance(command_ref, str) or not command_ref.startswith(
            "scheduler-command:"
        ):
            raise SchedulerTaskLaunchSqlAuthorityError("command_ref is invalid")
        if not isinstance(scheduler_ref, str) or not scheduler_ref.startswith(
            "scheduler:"
        ):
            raise SchedulerTaskLaunchSqlAuthorityError("scheduler_ref is invalid")
        try:
            command_inputs = self._fetchone(
                "SELECT s.state, s.claimed_by, s.claimed_at, s.started_at, "
                "b.command_ref, b.max_scheduler_steps, b.max_specialist_visits, "
                "b.max_wall_time_s, bs.command_ref, bs.budget_ref, "
                "bs.consumed_scheduler_steps, bs.consumed_specialist_visits "
                "FROM scheduler_command_states AS s "
                "LEFT JOIN scheduler_command_execution_budgets AS b "
                "ON b.command_ref = s.command_ref "
                "LEFT JOIN scheduler_command_budget_states AS bs "
                "ON bs.command_ref = s.command_ref "
                "WHERE s.command_ref = " + self._placeholder,
                (command_ref,),
            )
            if command_inputs is None:
                raise SchedulerTaskLaunchSqlAuthorityError(
                    "Scheduler command state is missing"
                )
            command_inputs = _require_sql_row(
                command_inputs,
                expected_length=12,
                source="Scheduler command admission and budget snapshot",
            )
            state_name = _sql_text(
                command_inputs,
                0,
                source="Scheduler command admission state",
                column="state",
            )
            claimed_by = _sql_text(
                command_inputs,
                1,
                source="Scheduler command admission state",
                column="claimed_by",
            )
            claimed_at = _sql_text(
                command_inputs,
                2,
                source="Scheduler command admission state",
                column="claimed_at",
            )
            started_at = _sql_text(
                command_inputs,
                3,
                source="Scheduler command admission state",
                column="started_at",
            )
            if state_name not in {"claimed", "running"} or claimed_by != scheduler_ref:
                raise SchedulerTaskLaunchSqlAuthorityError(
                    "command is not claimed by the requesting Scheduler"
                )
            effective_started_at = started_at or claimed_at
            if not effective_started_at:
                raise SchedulerTaskLaunchSqlAuthorityError(
                    "command has no durable claim/start timestamp"
                )

            if command_inputs[4] is None:
                raise SchedulerTaskLaunchSqlAuthorityError(
                    "command execution budget is missing"
                )
            max_steps = _sql_integer(
                command_inputs,
                5,
                source="Scheduler command execution budget",
                column="max_scheduler_steps",
            )
            max_visits = _sql_integer(
                command_inputs,
                6,
                source="Scheduler command execution budget",
                column="max_specialist_visits",
            )
            max_wall_time = command_inputs[7]
            if (
                isinstance(max_wall_time, bool)
                or not isinstance(max_wall_time, (int, float))
                or not math.isfinite(float(max_wall_time))
                or max_wall_time <= 0
            ):
                raise SchedulerTaskLaunchSqlAuthorityError(
                    "max_wall_time_s is malformed in SQL"
                )

            if command_inputs[8] is None:
                budget_ref = "scheduler-command-budget:" + hashlib.sha256(
                    command_ref.encode("utf-8")
                ).hexdigest()[:24]
                consumed_steps = 0
                consumed_visits = 0
            else:
                budget_ref = _sql_text(
                    command_inputs,
                    9,
                    source="Scheduler command budget state",
                    column="budget_ref",
                )
                consumed_steps = _sql_integer(
                    command_inputs,
                    10,
                    source="Scheduler command budget state",
                    column="consumed_scheduler_steps",
                )
                consumed_visits = _sql_integer(
                    command_inputs,
                    11,
                    source="Scheduler command budget state",
                    column="consumed_specialist_visits",
                )

            inventory_rows = self._fetchall(
                "SELECT resource_ref, capacity, reserved "
                "FROM scheduler_resource_inventory ORDER BY resource_ref LIMIT "
                f"{MAX_SCHEDULER_ADMISSION_INVENTORY_ITEMS + 1}",
                (),
            )
            if len(inventory_rows) > MAX_SCHEDULER_ADMISSION_INVENTORY_ITEMS:
                raise SchedulerTaskLaunchSqlAuthorityError(
                    "Scheduler resource inventory exceeds its read bound"
                )
            inventory: list[SchedulerResourceInventoryItem] = []
            for row in inventory_rows:
                row = _require_sql_row(
                    row,
                    expected_length=3,
                    source="Scheduler resource inventory",
                )
                try:
                    inventory.append(
                        SchedulerResourceInventoryItem(
                            resource_ref=_sql_text(
                                row, 0, source="Scheduler resource inventory",
                                column="resource_ref",
                            ),
                            capacity=_sql_integer(
                                row, 1, source="Scheduler resource inventory",
                                column="capacity",
                            ),
                            reserved=_sql_integer(
                                row, 2, source="Scheduler resource inventory",
                                column="reserved",
                            ),
                        )
                    )
                except (TypeError, ValueError) as exc:
                    raise SchedulerTaskLaunchSqlAuthorityError(
                        "Scheduler resource inventory is malformed"
                    ) from exc

            snapshot = SchedulerTaskAdmissionSqlSnapshot(
                schema=SCHEDULER_TASK_ADMISSION_SQL_SNAPSHOT_SCHEMA,
                command_ref=command_ref,
                scheduler_ref=scheduler_ref,
                budget_ref=budget_ref,
                max_scheduler_steps=max_steps,
                consumed_scheduler_steps=consumed_steps,
                max_specialist_visits=max_visits,
                consumed_specialist_visits=consumed_visits,
                max_wall_time_seconds=float(max_wall_time),
                started_at=effective_started_at,
                resource_inventory=tuple(inventory),
            )
            self._connection.commit()
            return snapshot
        except SchedulerTaskLaunchSqlAuthorityError:
            self._rollback_quietly()
            raise
        except Exception as exc:  # noqa: BLE001 - sanitize DB-API read failures.
            self._rollback_quietly()
            raise SchedulerTaskLaunchSqlAuthorityError(
                "reading Scheduler admission SQL inputs failed "
                f"({type(exc).__name__})"
            ) from None

    def put_resource_inventory_item(
        self,
        *,
        resource_ref: str,
        capacity: int,
        reserved: int,
        state_version: int,
        updated_at: str,
    ) -> None:
        """Seed or replace one explicit resource inventory item.

        This narrow helper is for bootstrap/tests.  It performs no scheduling
        decision and is not a resource manager.
        """

        if not resource_ref.startswith("resource:"):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "resource_ref doit commencer par resource:"
            )
        for name, value in (
            ("capacity", capacity),
            ("reserved", reserved),
            ("state_version", state_version),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise SchedulerTaskLaunchSqlAuthorityError(
                    f"{name} doit être un entier positif ou nul"
                )
        if state_version < 1 or reserved > capacity:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "inventaire de ressource incohérent"
            )
        current = self._fetchone(
            "SELECT capacity, reserved, state_version, updated_at "
            "FROM scheduler_resource_inventory WHERE resource_ref = "
            f"{self._placeholder}",
            (resource_ref,),
        )
        try:
            if current is None:
                self._insert(
                    "scheduler_resource_inventory",
                    (
                        "resource_ref",
                        "capacity",
                        "reserved",
                        "state_version",
                        "updated_at",
                    ),
                    (resource_ref, capacity, reserved, state_version, updated_at),
                )
            else:
                self._execute(
                    "UPDATE scheduler_resource_inventory SET capacity = "
                    f"{self._placeholder}, reserved = {self._placeholder}, "
                    f"state_version = {self._placeholder}, updated_at = {self._placeholder} "
                    f"WHERE resource_ref = {self._placeholder}",
                    (capacity, reserved, state_version, updated_at, resource_ref),
                )
            self._connection.commit()
        except Exception as exc:  # noqa: BLE001 - rollback any DB-API transaction failure
            self._rollback_quietly()
            raise SchedulerTaskLaunchSqlAuthorityError(
                "écriture de l’inventaire Scheduler impossible "
                f"({type(exc).__name__})"
            ) from None

    def commit_launch(
        self,
        *,
        scheduler_ref: str,
        plan: SchedulerTaskAdmissionPlan,
        decision: SchedulerTaskAdmissionDecision,
        task_before: SchedulerTask,
        attempt_start: SchedulerTaskAttemptStart,
        budget_mutation: SchedulerCommandBudgetMutation,
        reservation: SchedulerResourceReservation,
        handler_binding: SchedulerHandlerBinding,
        committed_at: str,
        scheduler_process_identity: LinuxProcessIdentity | None = None,
    ) -> SchedulerTaskLaunchCommit:
        """Preserve the in-process port while sharing its atomic SQL path."""
        return self.commit_launch_cell_request(
            scheduler_ref=scheduler_ref,
            admission_plan_digest=plan.plan_digest,
            decision=decision,
            task_before=task_before,
            attempt_start=attempt_start,
            budget_mutation=budget_mutation,
            reservation=reservation,
            handler_ref=handler_binding.handler_ref,
            provider_ref=handler_binding.descriptor.execution_policy.provider_ref,
            execution_boundary=(
                handler_binding.descriptor.execution_policy.execution_boundary
            ),
            committed_at=committed_at,
            scheduler_process_identity=scheduler_process_identity,
        )

    def commit_launch_cell_request(
        self,
        *,
        scheduler_ref: str,
        admission_plan_digest: str,
        decision: SchedulerTaskAdmissionDecision,
        task_before: SchedulerTask,
        attempt_start: SchedulerTaskAttemptStart,
        budget_mutation: SchedulerCommandBudgetMutation,
        reservation: SchedulerResourceReservation,
        handler_ref: str,
        provider_ref: str,
        execution_boundary: SchedulerExecutionBoundary,
        committed_at: str,
        scheduler_process_identity: LinuxProcessIdentity | None = None,
    ) -> SchedulerTaskLaunchCommit:
        """Commit a compact typed cell request through the same SQL transaction."""
        expected = self._validate_and_build_commit(
            scheduler_ref=scheduler_ref,
            admission_plan_digest=admission_plan_digest,
            decision=decision,
            task_before=task_before,
            attempt_start=attempt_start,
            budget_mutation=budget_mutation,
            reservation=reservation,
            handler_ref=handler_ref,
            provider_ref=provider_ref,
            execution_boundary=execution_boundary,
            committed_at=committed_at,
            scheduler_process_identity=scheduler_process_identity,
        )
        try:
            replay = self._load_launch_commit(expected.transaction_ref)
            if replay is not None:
                if replay != expected:
                    raise SchedulerTaskLaunchSqlAuthorityError(
                        "collision immuable du reçu de lancement"
                    )
                self._connection.commit()
                return replay
        except SchedulerTaskLaunchSqlAuthorityError:
            self._rollback_quietly()
            raise
        except Exception as exc:  # noqa: BLE001 — lecture DB-API variable.
            self._rollback_quietly()
            raise SchedulerTaskLaunchSqlAuthorityError(
                "lecture du reçu de lancement impossible "
                f"({type(exc).__name__})"
            ) from None

        try:
            self._lock_command_for_launch(
                scheduler_ref=scheduler_ref,
                command_ref=task_before.command_ref,
                committed_at=committed_at,
            )
            self._charge_command_budget(
                mutation=budget_mutation,
                committed_at=committed_at,
            )
            self._reserve_resources(
                reservation=reservation,
                committed_at=committed_at,
            )
            self._persist_ready_task(task_before)
            self._move_task_to_running(
                task_before=task_before,
                task_running=attempt_start.task,
            )
            self._persist_attempt(attempt_start)
            self._persist_transition(attempt_start)
            self._persist_launch_commit(expected, budget_mutation)
            self._connection.commit()
            return expected
        except SchedulerTaskLaunchSqlAuthorityError:
            self._rollback_quietly()
            raise
        except Exception as exc:  # noqa: BLE001 - rollback any DB-API transaction failure
            self._rollback_quietly()
            raise SchedulerTaskLaunchSqlAuthorityError(
                "transaction SQL de lancement Scheduler annulée "
                f"({type(exc).__name__})"
            ) from None

    def _validate_and_build_commit(
        self,
        *,
        scheduler_ref: str,
        admission_plan_digest: str,
        decision: SchedulerTaskAdmissionDecision,
        task_before: SchedulerTask,
        attempt_start: SchedulerTaskAttemptStart,
        budget_mutation: SchedulerCommandBudgetMutation,
        reservation: SchedulerResourceReservation,
        handler_ref: str,
        provider_ref: str,
        execution_boundary: SchedulerExecutionBoundary,
        committed_at: str,
        scheduler_process_identity: LinuxProcessIdentity | None,
    ) -> SchedulerTaskLaunchCommit:
        task_running = attempt_start.task
        attempt = attempt_start.attempt
        transition = attempt_start.transition
        if task_before.state is not SchedulerTaskState.READY:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "task_before doit être ready"
            )
        if task_running.state is not SchedulerTaskState.RUNNING:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "task_running doit être running"
            )
        if decision.task_ref != task_before.task_ref:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "la décision et la tâche divergent"
            )
        if decision.reservation != reservation:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "la réservation diverge de la décision d’admission"
            )
        if task_running.task_ref != task_before.task_ref:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "les versions de tâche divergent"
            )
        if task_running.command_ref != budget_mutation.command_ref:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "la tâche et la mutation de budget divergent"
            )
        if attempt.task_ref != task_running.task_ref:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "la tentative et la tâche divergent"
            )
        if transition.task_ref != task_running.task_ref:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "la transition et la tâche divergent"
            )
        if reservation.task_ref != task_running.task_ref:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "la réservation et la tâche divergent"
            )
        if handler_ref != attempt.handler_ref:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "le handler résolu diverge de la tentative"
            )
        if (
            provider_ref != attempt.provider_ref
            or execution_boundary is not attempt.execution_boundary
        ):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "le provider ou sa frontière divergent de la tentative"
            )
        if scheduler_process_identity is not None and not isinstance(
            scheduler_process_identity, LinuxProcessIdentity
        ):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "scheduler_process_identity doit être LinuxProcessIdentity"
            )
        if (
            scheduler_process_identity is not None
            and execution_boundary is not SchedulerExecutionBoundary.IN_PROCESS
        ):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "l'identité du Scheduler ne peut pas prouver une frontière externe"
            )
        if not admission_plan_digest or committed_at != attempt.started_at:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "horodatage ou digest du lancement incohérent"
            )
        if transition.occurred_at != committed_at:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "la transition doit partager l’horodatage du commit"
            )
        return SchedulerTaskLaunchCommit.create(
            scheduler_ref=scheduler_ref,
            command_ref=task_running.command_ref,
            task_ref=task_running.task_ref,
            attempt_ref=attempt.attempt_ref,
            reservation_ref=reservation.reservation_ref,
            admission_plan_digest=admission_plan_digest,
            task_state_version=task_running.state_version,
            scheduler_steps_after=budget_mutation.scheduler_steps_after,
            specialist_visits_after=budget_mutation.specialist_visits_after,
            committed_at=committed_at,
            scheduler_process_identity=scheduler_process_identity,
        )

    def _lock_command_for_launch(
        self,
        *,
        scheduler_ref: str,
        command_ref: str,
        committed_at: str,
    ) -> None:
        row = self._fetchone(
            "SELECT state, state_version, claimed_by, started_at "
            "FROM scheduler_command_states WHERE command_ref = "
            f"{self._placeholder}",
            (command_ref,),
        )
        if row is None:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "commande Scheduler absente de l’autorité SQL"
            )
        row = _require_sql_row(row, expected_length=4, source="commande Scheduler")
        state = _sql_text(row, 0, source="commande Scheduler", column="state")
        version = _sql_integer(
            row, 1, source="commande Scheduler", column="state_version"
        )
        claimed_by = _sql_text(row, 2, source="commande Scheduler", column="claimed_by")
        started_at = _sql_text(row, 3, source="commande Scheduler", column="started_at")
        if state not in {"claimed", "running"} or claimed_by != scheduler_ref:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "la commande n’est pas réclamée par ce Scheduler"
            )
        next_started_at = started_at or committed_at
        changed = self._execute_count(
            "UPDATE scheduler_command_states SET state = "
            f"{self._placeholder}, state_version = state_version + 1, "
            f"updated_at = {self._placeholder}, started_at = {self._placeholder} "
            f"WHERE command_ref = {self._placeholder} AND state = {self._placeholder} "
            f"AND state_version = {self._placeholder} AND claimed_by = {self._placeholder}",
            (
                "running",
                committed_at,
                next_started_at,
                command_ref,
                state,
                version,
                scheduler_ref,
            ),
        )
        if changed != 1:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "conflit de version de l’état de commande"
            )

    def _charge_command_budget(
        self,
        *,
        mutation: SchedulerCommandBudgetMutation,
        committed_at: str,
    ) -> None:
        row = self._fetchone(
            "SELECT b.command_ref, b.max_scheduler_steps, "
            "b.max_specialist_visits, bs.command_ref, bs.budget_ref, "
            "bs.consumed_scheduler_steps, bs.consumed_specialist_visits, "
            "bs.state_version "
            "FROM scheduler_command_execution_budgets AS b "
            "LEFT JOIN scheduler_command_budget_states AS bs "
            "ON bs.command_ref = b.command_ref "
            "WHERE b.command_ref = " + self._placeholder,
            (mutation.command_ref,),
        )
        if row is None:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "budget maximal de commande absent"
            )
        row = _require_sql_row(
            row, expected_length=8, source="budget de commande"
        )
        if row[0] is None:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "budget maximal de commande absent"
            )
        max_scheduler_steps = _sql_integer(
            row, 1, source="budget maximal de commande", column="max_scheduler_steps"
        )
        max_specialist_visits = _sql_integer(
            row,
            2,
            source="budget maximal de commande",
            column="max_specialist_visits",
        )
        if (
            mutation.scheduler_steps_after > max_scheduler_steps
            or mutation.specialist_visits_after > max_specialist_visits
        ):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "la mutation dépasse le budget maximal"
            )

        if row[3] is None:
            if (
                mutation.scheduler_steps_before != 0
                or mutation.specialist_visits_before != 0
            ):
                raise SchedulerTaskLaunchSqlAuthorityError(
                    "état de budget absent pour une consommation non nulle"
                )
            self._insert(
                "scheduler_command_budget_states",
                (
                    "command_ref",
                    "budget_ref",
                    "consumed_scheduler_steps",
                    "consumed_specialist_visits",
                    "state_version",
                    "updated_at",
                ),
                (
                    mutation.command_ref,
                    mutation.budget_ref,
                    0,
                    0,
                    1,
                    committed_at,
                ),
            )
            state_row: Sequence[object] = (mutation.budget_ref, 0, 0, 1)
        else:
            state_row = row[4:8]

        state_row = _require_sql_row(
            state_row, expected_length=4, source="état de budget"
        )
        budget_ref = _sql_text(
            state_row, 0, source="état de budget", column="budget_ref"
        )
        steps_before = _sql_integer(
            state_row,
            1,
            source="état de budget",
            column="consumed_scheduler_steps",
        )
        visits_before = _sql_integer(
            state_row,
            2,
            source="état de budget",
            column="consumed_specialist_visits",
        )
        state_version = _sql_integer(
            state_row, 3, source="état de budget", column="state_version"
        )
        if budget_ref != mutation.budget_ref:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "budget_ref SQL divergent"
            )
        if (
            steps_before != mutation.scheduler_steps_before
            or visits_before != mutation.specialist_visits_before
        ):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "conflit de consommation du budget de commande"
            )
        changed = self._execute_count(
            "UPDATE scheduler_command_budget_states SET "
            f"consumed_scheduler_steps = {self._placeholder}, "
            f"consumed_specialist_visits = {self._placeholder}, "
            f"state_version = state_version + 1, updated_at = {self._placeholder} "
            f"WHERE command_ref = {self._placeholder} "
            f"AND consumed_scheduler_steps = {self._placeholder} "
            f"AND consumed_specialist_visits = {self._placeholder} "
            f"AND state_version = {self._placeholder}",
            (
                mutation.scheduler_steps_after,
                mutation.specialist_visits_after,
                committed_at,
                mutation.command_ref,
                steps_before,
                visits_before,
                state_version,
            ),
        )
        if changed != 1:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "conflit de version du budget de commande"
            )

    def _reserve_resources(
        self,
        *,
        reservation: SchedulerResourceReservation,
        committed_at: str,
    ) -> None:
        requirements = tuple(reservation.requirements)
        resource_refs = tuple(
            sorted(requirement.resource_ref for requirement in requirements)
        )
        if len(resource_refs) != len(set(resource_refs)):
            raise SchedulerTaskLaunchSqlAuthorityError(
                "la réservation contient une ressource dupliquée"
            )
        if len(resource_refs) > MAX_SCHEDULER_ADMISSION_INVENTORY_ITEMS:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "la réservation dépasse la borne de ressources"
            )

        inventory_by_ref: dict[str, tuple[int, int, int]] = {}
        if resource_refs:
            placeholders = ", ".join(
                self._placeholder for _ in resource_refs
            )
            lock_clause = " FOR UPDATE" if self._paramstyle == "format" else ""
            rows = self._fetchall(
                "SELECT resource_ref, capacity, reserved, state_version "
                "FROM scheduler_resource_inventory "
                f"WHERE resource_ref IN ({placeholders}) "
                "ORDER BY resource_ref" + lock_clause,
                resource_refs,
            )
            for raw_row in rows:
                row = _require_sql_row(
                    raw_row, expected_length=4, source="inventaire de ressource"
                )
                resource_ref = _sql_text(
                    row,
                    0,
                    source="inventaire de ressource",
                    column="resource_ref",
                )
                if (
                    resource_ref not in resource_refs
                    or resource_ref in inventory_by_ref
                ):
                    raise SchedulerTaskLaunchSqlAuthorityError(
                        "ligne SQL inattendue dans l'inventaire de ressources"
                    )
                inventory_by_ref[resource_ref] = (
                    _sql_integer(
                        row, 1, source="inventaire de ressource", column="capacity"
                    ),
                    _sql_integer(
                        row, 2, source="inventaire de ressource", column="reserved"
                    ),
                    _sql_integer(
                        row,
                        3,
                        source="inventaire de ressource",
                        column="state_version",
                    ),
                )

            missing_refs = tuple(
                resource_ref
                for resource_ref in resource_refs
                if resource_ref not in inventory_by_ref
            )
            if missing_refs:
                raise SchedulerTaskLaunchSqlAuthorityError(
                    f"ressource absente: {missing_refs[0]}"
                )

        requirements_by_ref = {
            requirement.resource_ref: requirement for requirement in requirements
        }
        for resource_ref in resource_refs:
            requirement = requirements_by_ref[resource_ref]
            capacity, reserved, state_version = inventory_by_ref[resource_ref]
            if requirement.exclusive and reserved != 0:
                raise SchedulerTaskLaunchSqlAuthorityError(
                    f"ressource exclusive déjà réservée: {requirement.resource_ref}"
                )
            if capacity - reserved < requirement.amount:
                raise SchedulerTaskLaunchSqlAuthorityError(
                    f"capacité insuffisante: {requirement.resource_ref}"
                )
            changed = self._execute_count(
                "UPDATE scheduler_resource_inventory SET reserved = "
                f"{self._placeholder}, state_version = state_version + 1, "
                f"updated_at = {self._placeholder} WHERE resource_ref = "
                f"{self._placeholder} AND capacity = {self._placeholder} "
                f"AND reserved = {self._placeholder} AND state_version = {self._placeholder}",
                (
                    reserved + requirement.amount,
                    committed_at,
                    requirement.resource_ref,
                    capacity,
                    reserved,
                    state_version,
                ),
            )
            if changed != 1:
                raise SchedulerTaskLaunchSqlAuthorityError(
                    f"conflit de réservation: {requirement.resource_ref}"
                )
        self._insert(
            "scheduler_resource_reservations",
            (
                "reservation_ref",
                "task_ref",
                "profile_ref",
                "reserved_at",
                "expires_at",
                "reservation_digest",
                "status",
            ),
            (
                reservation.reservation_ref,
                reservation.task_ref,
                reservation.profile_ref,
                reservation.reserved_at,
                reservation.expires_at,
                reservation.reservation_digest,
                "active",
            ),
        )
        for ordinal, requirement in enumerate(requirements):
            self._insert(
                "scheduler_resource_reservation_requirements",
                (
                    "reservation_ref",
                    "ordinal",
                    "resource_ref",
                    "amount",
                    "exclusive",
                ),
                (
                    reservation.reservation_ref,
                    ordinal,
                    requirement.resource_ref,
                    requirement.amount,
                    requirement.exclusive,
                ),
            )

    def _persist_ready_task(self, task: SchedulerTask) -> None:
        row = self._fetchone(
            "SELECT task_digest, state, state_version FROM scheduler_tasks "
            f"WHERE task_ref = {self._placeholder}",
            (task.task_ref,),
        )
        if row is not None:
            row = _require_sql_row(row, expected_length=3, source="tâche Scheduler")
            if (
                _sql_text(row, 0, source="tâche Scheduler", column="task_digest")
                != task.task_digest
                or _sql_text(row, 1, source="tâche Scheduler", column="state")
                != task.state.value
                or _sql_integer(
                    row, 2, source="tâche Scheduler", column="state_version"
                ) != task.state_version
            ):
                raise SchedulerTaskLaunchSqlAuthorityError(
                    "collision immuable de la tâche Scheduler"
                )
            return
        self._insert_task(task)
        for ordinal, dependency in enumerate(task.dependencies):
            self._insert(
                "scheduler_task_dependencies",
                (
                    "task_ref",
                    "ordinal",
                    "dependency_task_ref",
                    "dependency_kind",
                ),
                (task.task_ref, ordinal, dependency.task_ref, dependency.kind.value),
            )
        for ordinal, context_ref in enumerate(task.context_refs):
            self._insert(
                "scheduler_task_context_refs",
                ("task_ref", "ordinal", "context_ref"),
                (task.task_ref, ordinal, context_ref),
            )
        for ordinal, evidence_ref in enumerate(task.evidence_refs):
            self._insert(
                "scheduler_task_evidence_refs",
                ("task_ref", "ordinal", "evidence_ref"),
                (task.task_ref, ordinal, evidence_ref),
            )

    def _insert_task(self, task: SchedulerTask) -> None:
        self._insert(
            "scheduler_tasks",
            (
                "task_ref",
                "command_ref",
                "task_kind_ref",
                "capability_ref",
                "contract_version",
                "state",
                "state_version",
                "initial_priority",
                "effective_priority",
                "max_attempts",
                "attempt_count",
                "created_at",
                "updated_at",
                "parent_task_ref",
                "retry_not_before",
                "task_digest",
            ),
            (
                task.task_ref,
                task.command_ref,
                task.task_kind_ref,
                task.capability_ref,
                task.contract_version,
                task.state.value,
                task.state_version,
                task.initial_priority,
                task.effective_priority,
                task.max_attempts,
                task.attempt_count,
                task.created_at,
                task.updated_at,
                task.parent_task_ref,
                task.retry_not_before,
                task.task_digest,
            ),
        )

    def _move_task_to_running(
        self,
        *,
        task_before: SchedulerTask,
        task_running: SchedulerTask,
    ) -> None:
        changed = self._execute_count(
            "UPDATE scheduler_tasks SET state = "
            f"{self._placeholder}, state_version = {self._placeholder}, "
            f"effective_priority = {self._placeholder}, "
            f"attempt_count = {self._placeholder}, updated_at = {self._placeholder}, "
            f"retry_not_before = {self._placeholder}, "
            f"task_digest = {self._placeholder} WHERE task_ref = {self._placeholder} "
            f"AND state = {self._placeholder} AND state_version = {self._placeholder} "
            f"AND task_digest = {self._placeholder}",
            (
                task_running.state.value,
                task_running.state_version,
                task_running.effective_priority,
                task_running.attempt_count,
                task_running.updated_at,
                task_running.retry_not_before,
                task_running.task_digest,
                task_before.task_ref,
                task_before.state.value,
                task_before.state_version,
                task_before.task_digest,
            ),
        )
        if changed != 1:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "conflit de version de la tâche Scheduler"
            )

    def _persist_attempt(self, attempt_start: SchedulerTaskAttemptStart) -> None:
        attempt = attempt_start.attempt
        self._insert(
            "scheduler_task_attempts",
            (
                "attempt_ref",
                "task_ref",
                "attempt_number",
                "state",
                "handler_ref",
                "capability_ref",
                "contract_version",
                "provider_ref",
                "execution_boundary",
                "started_at",
                "deadline_at",
                "finished_at",
                "result_ref",
                "failure_ref",
            ),
            (
                attempt.attempt_ref,
                attempt.task_ref,
                attempt.number,
                attempt.state.value,
                attempt.handler_ref,
                attempt.capability_ref,
                attempt.contract_version,
                attempt.provider_ref,
                attempt.execution_boundary.value,
                attempt.started_at,
                attempt.deadline_at,
                attempt.finished_at,
                attempt.result_ref,
                attempt.failure_ref,
            ),
        )

    def _persist_transition(self, attempt_start: SchedulerTaskAttemptStart) -> None:
        transition = attempt_start.transition
        self._insert(
            "scheduler_task_transitions",
            (
                "transition_ref",
                "task_ref",
                "from_state",
                "to_state",
                "state_version",
                "occurred_at",
                "actor_ref",
                "cause_ref",
                "transition_digest",
            ),
            (
                transition.transition_ref,
                transition.task_ref,
                transition.from_state.value,
                transition.to_state.value,
                transition.state_version,
                transition.occurred_at,
                transition.actor_ref,
                transition.cause_ref,
                transition.transition_digest,
            ),
        )

    def _persist_launch_commit(
        self,
        commit: SchedulerTaskLaunchCommit,
        mutation: SchedulerCommandBudgetMutation,
    ) -> None:
        self._insert(
            "scheduler_task_launch_transactions",
            (
                "transaction_ref",
                "authority_ref",
                "scheduler_ref",
                "command_ref",
                "task_ref",
                "attempt_ref",
                "reservation_ref",
                "admission_plan_digest",
                "task_state_version",
                "scheduler_steps_before",
                "scheduler_steps_after",
                "specialist_visits_before",
                "specialist_visits_after",
                "budget_mutation_digest",
                "committed_at",
                "scheduler_process_boot_id",
                "scheduler_process_pid",
                "scheduler_process_start_time_ticks",
                "commit_digest",
            ),
            (
                commit.transaction_ref,
                self._authority_ref,
                commit.scheduler_ref,
                commit.command_ref,
                commit.task_ref,
                commit.attempt_ref,
                commit.reservation_ref,
                commit.admission_plan_digest,
                commit.task_state_version,
                mutation.scheduler_steps_before,
                commit.scheduler_steps_after,
                mutation.specialist_visits_before,
                commit.specialist_visits_after,
                mutation.mutation_digest,
                commit.committed_at,
                commit.scheduler_process_boot_id,
                commit.scheduler_process_pid,
                commit.scheduler_process_start_time_ticks,
                commit.commit_digest,
            ),
        )

    def _load_launch_commit(
        self,
        transaction_ref: str,
    ) -> SchedulerTaskLaunchCommit | None:
        row = self._fetchone(
            "SELECT scheduler_ref, command_ref, task_ref, attempt_ref, "
            "reservation_ref, admission_plan_digest, task_state_version, "
            "scheduler_steps_after, specialist_visits_after, committed_at, "
            "scheduler_process_boot_id, scheduler_process_pid, "
            "scheduler_process_start_time_ticks "
            "FROM scheduler_task_launch_transactions WHERE transaction_ref = "
            f"{self._placeholder}",
            (transaction_ref,),
        )
        if row is None:
            return None
        row = _require_sql_row(
            row, expected_length=13, source="reçu de lancement Scheduler"
        )
        source = "reçu de lancement Scheduler"
        process_boot_id = _sql_text(
            row, 10, source=source, column="scheduler_process_boot_id"
        )
        process_pid = _sql_integer(
            row, 11, source=source, column="scheduler_process_pid"
        )
        process_start_time_ticks = _sql_integer(
            row, 12, source=source, column="scheduler_process_start_time_ticks"
        )
        if process_boot_id:
            process_identity = LinuxProcessIdentity(
                boot_id=process_boot_id,
                pid=process_pid,
                start_time_ticks=process_start_time_ticks,
            )
        elif process_pid == 0 and process_start_time_ticks == 0:
            process_identity = None
        else:
            raise SchedulerTaskLaunchSqlAuthorityError(
                "identité de processus Scheduler partielle dans le reçu de lancement"
            )
        return SchedulerTaskLaunchCommit.create(
            scheduler_ref=_sql_text(
                row, 0, source=source, column="scheduler_ref"
            ),
            command_ref=_sql_text(
                row, 1, source=source, column="command_ref"
            ),
            task_ref=_sql_text(row, 2, source=source, column="task_ref"),
            attempt_ref=_sql_text(row, 3, source=source, column="attempt_ref"),
            reservation_ref=_sql_text(
                row, 4, source=source, column="reservation_ref"
            ),
            admission_plan_digest=_sql_text(
                row, 5, source=source, column="admission_plan_digest"
            ),
            task_state_version=_sql_integer(
                row, 6, source=source, column="task_state_version"
            ),
            scheduler_steps_after=_sql_integer(
                row, 7, source=source, column="scheduler_steps_after"
            ),
            specialist_visits_after=_sql_integer(
                row, 8, source=source, column="specialist_visits_after"
            ),
            committed_at=_sql_text(
                row, 9, source=source, column="committed_at"
            ),
            scheduler_process_identity=process_identity,
        )

    @property
    def _placeholder(self) -> str:
        return "?" if self._paramstyle == "qmark" else "%s"

    def _insert(
        self,
        table: str,
        columns: tuple[str, ...],
        values: tuple[object, ...],
    ) -> None:
        placeholders = ", ".join(self._placeholder for _ in columns)
        names = ", ".join(columns)
        self._execute(
            f"INSERT INTO {table} ({names}) VALUES ({placeholders})",
            values,
        )

    def _execute(
        self,
        sql: str,
        parameters: Sequence[object] = (),
    ) -> None:
        cursor = self._connection.cursor()
        try:
            cursor.execute(sql, parameters)
        finally:
            cursor.close()

    def _execute_count(
        self,
        sql: str,
        parameters: Sequence[object],
    ) -> int:
        cursor = self._connection.cursor()
        try:
            cursor.execute(sql, parameters)
            return int(cursor.rowcount)
        finally:
            cursor.close()

    def _fetchall(
        self,
        sql: str,
        parameters: Sequence[object],
    ) -> tuple[Sequence[object], ...]:
        cursor = self._connection.cursor()
        try:
            cursor.execute(sql, parameters)
            return tuple(cursor.fetchall())
        finally:
            cursor.close()

    def _fetchone(
        self,
        sql: str,
        parameters: Sequence[object],
    ) -> Sequence[object] | None:
        cursor = self._connection.cursor()
        try:
            cursor.execute(sql, parameters)
            return cursor.fetchone()
        finally:
            cursor.close()

    def _rollback_quietly(self) -> None:
        try:
            self._connection.rollback()
        except Exception:  # noqa: BLE001, S110 - rollback is best-effort; preserve primary failure
            pass


__all__ = (
    "DEFAULT_SCHEDULER_TASK_LAUNCH_AUTHORITY_REF",
    "SCHEDULER_TASK_ADMISSION_SQL_SNAPSHOT_SCHEMA",
    "SCHEDULER_TASK_LAUNCH_SQL_AUTHORITY_VERSION",
    "DbApiSchedulerTaskLaunchTransaction",
    "SchedulerTaskAdmissionSqlSnapshot",
    "SchedulerTaskLaunchSqlAuthorityError",
)
