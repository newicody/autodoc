"""SQL-only persistence for Scheduler-authorized task context mutations.

The service receives a minimal Scheduler state snapshot and the canonical
Scheduler task reference. It never reads or mutates a live Scheduler runtime.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Protocol

from context.context_revision_scheduler_execution_0287 import (
    TASK_CONTEXT_MUTATION_RECEIPT_SCHEMA,
    TaskContextMutation,
    TaskContextMutationReceipt,
    TaskContextRuntimeState,
    _apply_mutation_to_state,
    _sha256_mapping,
    _validate_mutation_against_state,
)

STORE_VERSION = "0287.r9"


class _Cursor(Protocol):
    rowcount: int
    def execute(self, operation: str, parameters: Sequence[object] = ()) -> object: ...
    def fetchone(self) -> Sequence[object] | None: ...
    def close(self) -> object: ...


class _Connection(Protocol):
    def cursor(self) -> _Cursor: ...
    def commit(self) -> object: ...
    def rollback(self) -> object: ...


class SchedulerTaskContextMutationStoreError(RuntimeError):
    """Raised when a durable context mutation cannot be committed safely."""


class PostgreSQLTaskContextMutationStore:
    """Persist only context bindings and idempotent receipts on owned SQL."""

    def __init__(self, connection: _Connection, *, paramstyle: str = "format") -> None:
        if paramstyle not in {"format", "qmark"}:
            raise SchedulerTaskContextMutationStoreError("paramstyle non pris en charge")
        if getattr(connection, "autocommit", False) is True:
            raise SchedulerTaskContextMutationStoreError("autocommit interdit")
        self._connection = connection
        self._paramstyle = paramstyle

    @property
    def _placeholder(self) -> str:
        return "%s" if self._paramstyle == "format" else "?"

    def initialize_schema(self) -> None:
        statements = (
            """CREATE TABLE IF NOT EXISTS scheduler_task_context_bindings (
                task_ref TEXT PRIMARY KEY, scheduler_task_ref TEXT UNIQUE,
                bound_revision_ref TEXT NOT NULL, pending_revision_ref TEXT NOT NULL,
                stale_against_revision_ref TEXT NOT NULL, active_checkpoint_ref TEXT NOT NULL,
                context_state_version INTEGER NOT NULL, updated_at TEXT NOT NULL)""",
            """CREATE TABLE IF NOT EXISTS scheduler_task_context_mutations (
                mutation_ref TEXT PRIMARY KEY, mutation_digest TEXT NOT NULL,
                decision_ref TEXT NOT NULL, task_ref TEXT NOT NULL, action TEXT NOT NULL,
                previous_state_version INTEGER NOT NULL, current_state_version INTEGER NOT NULL,
                bound_revision_ref TEXT NOT NULL, execution_ref TEXT NOT NULL,
                fork_task_ref TEXT NOT NULL, fork_execution_ref TEXT NOT NULL,
                status TEXT NOT NULL, applied_at TEXT NOT NULL)""",
        )
        try:
            for statement in statements:
                self._execute(statement, ())
            self._connection.commit()
        except Exception as exc:
            self._rollback(exc)
            raise SchedulerTaskContextMutationStoreError(
                f"initialisation du schéma annulée ({type(exc).__name__})"
            ) from exc

    def apply(
        self,
        mutation_values: Mapping[str, object],
        state_values: Mapping[str, object],
        scheduler_task_ref: str,
    ) -> TaskContextMutationReceipt:
        """Validate a Scheduler snapshot, commit SQL, and return its receipt."""
        mutation_data = dict(mutation_values)
        mutation_data.pop("scheduler_authorized", None)
        mutation = TaskContextMutation(**mutation_data)
        state = TaskContextRuntimeState(**dict(state_values))
        if state.task_ref != mutation.task_ref:
            raise SchedulerTaskContextMutationStoreError("mutation/state task_ref divergent")
        if not scheduler_task_ref.startswith("scheduler-task:"):
            raise SchedulerTaskContextMutationStoreError("scheduler_task_ref invalide")

        digest = _sha256_mapping(mutation.to_mapping())
        try:
            replay = self._load_receipt(mutation.mutation_ref)
            if replay is not None:
                stored_digest, receipt = replay
                if stored_digest != digest:
                    raise SchedulerTaskContextMutationStoreError(
                        "task mutation idempotency collision"
                    )
                self._connection.commit()
                return replace(receipt, replay=True)

            try:
                _validate_mutation_against_state(mutation, state)
                updated, forked, status = _apply_mutation_to_state(
                    mutation, state
                )
            except Exception as exc:
                raise SchedulerTaskContextMutationStoreError(
                    "mutation incompatible avec l'état Scheduler "
                    f"({type(exc).__name__})"
                ) from exc

            receipt = TaskContextMutationReceipt(
                schema=TASK_CONTEXT_MUTATION_RECEIPT_SCHEMA,
                mutation_ref=mutation.mutation_ref,
                status=status,
                task_ref=updated.task_ref,
                action=mutation.action,
                previous_state_version=state.state_version,
                current_state_version=updated.state_version,
                bound_revision_ref=updated.bound_revision_ref,
                execution_ref=updated.execution_ref,
                fork_task_ref=forked.task_ref if forked is not None else None,
                fork_execution_ref=(
                    forked.execution_ref if forked is not None else None
                ),
            )
            self._ensure_binding(state, scheduler_task_ref)
            self._update_binding(state, updated, mutation.requested_at)
            if forked is not None:
                self._insert_binding(forked, mutation.requested_at)
            self._insert_receipt(mutation, digest, receipt)
            self._connection.commit()
            return receipt
        except SchedulerTaskContextMutationStoreError as exc:
            self._rollback(exc)
            raise
        except Exception as exc:  # noqa: BLE001 - shared DB-API boundary.
            self._rollback(exc)
            raise SchedulerTaskContextMutationStoreError(
                f"transaction de mutation annulée ({type(exc).__name__})"
            ) from exc

    def _ensure_binding(self, state: TaskContextRuntimeState, scheduler_task_ref: str) -> None:
        row = self._fetchone(
            "SELECT scheduler_task_ref, bound_revision_ref, pending_revision_ref, "
            "stale_against_revision_ref, active_checkpoint_ref, context_state_version "
            "FROM scheduler_task_context_bindings WHERE task_ref = " + self._placeholder,
            (state.task_ref,),
        )
        values = self._binding_values(state)
        if row is None:
            self._execute(
                "INSERT INTO scheduler_task_context_bindings "
                "(task_ref, scheduler_task_ref, bound_revision_ref, pending_revision_ref, "
                "stale_against_revision_ref, active_checkpoint_ref, context_state_version, updated_at) "
                "VALUES (" + ", ".join([self._placeholder] * 8) + ")",
                (state.task_ref, scheduler_task_ref, *values[:4], values[4], "1970-01-01T00:00:00Z"),
            )
            return
        stored_ref = str(row[0]) if row[0] is not None else ""
        actual = tuple(str(value) if value is not None else "" for value in row[1:5])
        version = self._integer(row[5], "context_state_version")
        if actual != values[:4] or version != state.state_version:
            raise SchedulerTaskContextMutationStoreError("liaison SQL divergente de l'état Scheduler")
        if stored_ref not in {"", scheduler_task_ref}:
            raise SchedulerTaskContextMutationStoreError("liaison Scheduler divergente")
        if not stored_ref:
            self._execute(
                "UPDATE scheduler_task_context_bindings SET scheduler_task_ref = "
                + self._placeholder + " WHERE task_ref = " + self._placeholder
                + " AND scheduler_task_ref IS NULL",
                (scheduler_task_ref, state.task_ref),
            )

    def _update_binding(self, previous: TaskContextRuntimeState,
                        current: TaskContextRuntimeState, updated_at: str) -> None:
        p = self._placeholder
        count = self._execute(
            f"UPDATE scheduler_task_context_bindings SET bound_revision_ref = {p}, "
            f"pending_revision_ref = {p}, stale_against_revision_ref = {p}, "
            f"active_checkpoint_ref = {p}, context_state_version = {p}, updated_at = {p} "
            f"WHERE task_ref = {p} AND context_state_version = {p} AND bound_revision_ref = {p}",
            (current.bound_revision_ref, current.pending_revision_ref or "",
             current.stale_against_revision_ref or "", current.active_checkpoint_ref or "",
             current.state_version, updated_at, previous.task_ref,
             previous.state_version, previous.bound_revision_ref),
        )
        if count != 1:
            raise SchedulerTaskContextMutationStoreError("conflit de version optimiste")

    def _insert_binding(self, state: TaskContextRuntimeState, updated_at: str) -> None:
        self._execute(
            "INSERT INTO scheduler_task_context_bindings "
            "(task_ref, scheduler_task_ref, bound_revision_ref, pending_revision_ref, "
            "stale_against_revision_ref, active_checkpoint_ref, context_state_version, updated_at) "
            "VALUES (" + ", ".join([self._placeholder] * 8) + ")",
            (state.task_ref, None, *self._binding_values(state), updated_at),
        )

    def _insert_receipt(self, mutation: TaskContextMutation, digest: str,
                        receipt: TaskContextMutationReceipt) -> None:
        self._execute(
            "INSERT INTO scheduler_task_context_mutations "
            "(mutation_ref, mutation_digest, decision_ref, task_ref, action, "
            "previous_state_version, current_state_version, bound_revision_ref, "
            "execution_ref, fork_task_ref, fork_execution_ref, status, applied_at) "
            "VALUES (" + ", ".join([self._placeholder] * 13) + ")",
            (mutation.mutation_ref, digest, mutation.decision_ref, receipt.task_ref,
             receipt.action, receipt.previous_state_version, receipt.current_state_version,
             receipt.bound_revision_ref, receipt.execution_ref, receipt.fork_task_ref or "",
             receipt.fork_execution_ref or "", receipt.status, mutation.requested_at),
        )

    def _load_receipt(self, mutation_ref: str) -> tuple[str, TaskContextMutationReceipt] | None:
        row = self._fetchone(
            "SELECT mutation_digest, mutation_ref, status, task_ref, action, "
            "previous_state_version, current_state_version, bound_revision_ref, "
            "execution_ref, fork_task_ref, fork_execution_ref "
            "FROM scheduler_task_context_mutations WHERE mutation_ref = " + self._placeholder,
            (mutation_ref,),
        )
        if row is None:
            return None
        receipt = TaskContextMutationReceipt(
            schema=TASK_CONTEXT_MUTATION_RECEIPT_SCHEMA, mutation_ref=str(row[1]),
            status=str(row[2]), task_ref=str(row[3]), action=str(row[4]),
            previous_state_version=self._integer(row[5], "previous_state_version"),
            current_state_version=self._integer(row[6], "current_state_version"),
            bound_revision_ref=str(row[7]), execution_ref=str(row[8]),
            fork_task_ref=str(row[9]) or None, fork_execution_ref=str(row[10]) or None,
        )
        return str(row[0]), receipt

    @staticmethod
    def _binding_values(state: TaskContextRuntimeState) -> tuple[str, str, str, str, int]:
        return (state.bound_revision_ref, state.pending_revision_ref or "",
                state.stale_against_revision_ref or "", state.active_checkpoint_ref or "",
                state.state_version)

    def _execute(self, sql: str, parameters: Sequence[object]) -> int:
        cursor = self._connection.cursor()
        try:
            cursor.execute(sql, parameters)
            return cursor.rowcount
        finally:
            cursor.close()

    def _fetchone(self, sql: str, parameters: Sequence[object]) -> Sequence[object] | None:
        cursor = self._connection.cursor()
        try:
            cursor.execute(sql, parameters)
            return cursor.fetchone()
        finally:
            cursor.close()

    @staticmethod
    def _integer(value: object, name: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise SchedulerTaskContextMutationStoreError(f"{name} doit être entier")
        return value

    def _rollback(self, primary: Exception) -> None:
        try:
            self._connection.rollback()
        except Exception as rollback_error:  # noqa: BLE001 - DB drivers expose varied rollback errors
            raise SchedulerTaskContextMutationStoreError(
                "échec SQL et rollback impossible"
            ) from ExceptionGroup("transaction et rollback échoués", [primary, rollback_error])


__all__ = (
    "STORE_VERSION",
    "PostgreSQLTaskContextMutationStore",
    "SchedulerTaskContextMutationStoreError",
)
