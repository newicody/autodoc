"""PostgreSQL authority for Scheduler-authorized specialist context mutations.

Only revision bindings and immutable mutation receipts are persisted here.
The live task/runtime state remains Scheduler-owned and is supplied through an
injected runtime port; specialist execution history belongs to its existing
research and specialist result contracts.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Protocol

from context.context_revision_scheduler_execution_0287 import (
    TaskContextMutation,
    TaskContextMutationReceipt,
    TASK_CONTEXT_MUTATION_RECEIPT_SCHEMA,
    TaskContextRuntimeState,
    _apply_mutation_to_state,
    _sha256_mapping,
    _validate_mutation_against_state,
)

DEFAULT_SCHEDULER_TASK_CONTEXT_MUTATION_AUTHORITY_REF = (
    "sql-authority:scheduler-task-context-mutations"
)
SCHEDULER_TASK_CONTEXT_MUTATION_SQL_AUTHORITY_VERSION = "0287.r8"


class SchedulerTaskContextMutationSqlAuthorityError(RuntimeError):
    """Raised when a context mutation cannot be committed or replayed safely."""


class _Cursor(Protocol):
    rowcount: int

    def execute(self, operation: str, parameters: Sequence[object] = ()) -> object: ...

    def fetchone(self) -> Sequence[object] | None: ...

    def close(self) -> object: ...


class _Connection(Protocol):
    def cursor(self) -> _Cursor: ...

    def commit(self) -> object: ...

    def rollback(self) -> object: ...


class SchedulerTaskRuntimeMutationPort(Protocol):
    """Live Scheduler-owned state boundary; it is not a durable store."""

    def state(self, task_ref: str) -> TaskContextRuntimeState: ...

    def apply(self, mutation: TaskContextMutation) -> TaskContextMutationReceipt: ...


class PostgreSQLSchedulerTaskMutationPort:
    """Persist context bindings/receipts while delegating live state to Scheduler.

    The adapter never serializes a TaskContextRuntimeState. Its SQL rows contain
    only context-revision binding fields, the explicit specialist-task to
    Scheduler-task identity link, and the immutable receipt required for replay.
    The resolver reuses the canonical specialist-plan graph projection.
    """

    def __init__(
        self,
        connection: _Connection,
        runtime_port: SchedulerTaskRuntimeMutationPort,
        *,
        scheduler_task_ref_resolver: Callable[[str], str | None],
        paramstyle: str = "format",
        authority_ref: str = DEFAULT_SCHEDULER_TASK_CONTEXT_MUTATION_AUTHORITY_REF,
    ) -> None:
        if paramstyle not in {"format", "qmark"}:
            raise SchedulerTaskContextMutationSqlAuthorityError(
                "paramstyle doit être format ou qmark"
            )
        if not authority_ref.startswith("sql-authority:"):
            raise SchedulerTaskContextMutationSqlAuthorityError(
                "authority_ref doit commencer par sql-authority:"
            )
        if getattr(connection, "autocommit", False) is True:
            raise SchedulerTaskContextMutationSqlAuthorityError(
                "les mutations de contexte refusent une connexion autocommit"
            )
        if not callable(getattr(runtime_port, "state", None)) or not callable(
            getattr(runtime_port, "apply", None)
        ):
            raise TypeError("runtime_port doit exposer state() et apply()")
        self._connection = connection
        if not callable(scheduler_task_ref_resolver):
            raise TypeError("scheduler_task_ref_resolver doit être callable")
        self._runtime_port = runtime_port
        self._scheduler_task_ref_resolver = scheduler_task_ref_resolver
        self._paramstyle = paramstyle
        self._authority_ref = authority_ref

    @property
    def authority_ref(self) -> str:
        return self._authority_ref

    @property
    def durable(self) -> bool:
        return True

    def initialize_schema(self) -> None:
        """Create normalized context-binding and mutation-receipt tables."""

        statements = (
            """
            CREATE TABLE IF NOT EXISTS scheduler_task_context_bindings (
                task_ref TEXT PRIMARY KEY,
                scheduler_task_ref TEXT UNIQUE,
                bound_revision_ref TEXT NOT NULL,
                pending_revision_ref TEXT NOT NULL,
                stale_against_revision_ref TEXT NOT NULL,
                active_checkpoint_ref TEXT NOT NULL,
                context_state_version INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS scheduler_task_context_mutations (
                mutation_ref TEXT PRIMARY KEY,
                mutation_digest TEXT NOT NULL,
                decision_ref TEXT NOT NULL,
                task_ref TEXT NOT NULL,
                action TEXT NOT NULL,
                previous_state_version INTEGER NOT NULL,
                current_state_version INTEGER NOT NULL,
                bound_revision_ref TEXT NOT NULL,
                execution_ref TEXT NOT NULL,
                fork_task_ref TEXT NOT NULL,
                fork_execution_ref TEXT NOT NULL,
                status TEXT NOT NULL,
                applied_at TEXT NOT NULL
            )
            """,
        )
        try:
            for statement in statements:
                self._execute(statement, ())
            self._connection.commit()
        except Exception as exc:  # noqa: BLE001 - DB-API exceptions vary by driver.
            self._rollback(exc)
            raise SchedulerTaskContextMutationSqlAuthorityError(
                f"initialisation du schéma annulée ({type(exc).__name__})"
            ) from exc

    def state(self, task_ref: str) -> TaskContextRuntimeState:
        """Read the live state from Scheduler; SQL does not hydrate a runtime."""

        return self._runtime_port.state(task_ref)

    def apply(self, mutation: TaskContextMutation) -> TaskContextMutationReceipt:
        """Commit a minimal binding mutation and immutable receipt atomically."""

        digest = _sha256_mapping(mutation.to_mapping())
        replay = self._load_receipt(mutation.mutation_ref)
        if replay is not None:
            stored_digest, receipt = replay
            if stored_digest != digest:
                raise SchedulerTaskContextMutationSqlAuthorityError(
                    "task mutation idempotency collision"
                )
            self._synchronize_runtime(mutation, receipt)
            return replace(receipt, replay=True)

        state = self.state(mutation.task_ref)
        try:
            _validate_mutation_against_state(mutation, state)
            updated, forked, status = _apply_mutation_to_state(mutation, state)
        except Exception as exc:
            raise SchedulerTaskContextMutationSqlAuthorityError(
                f"mutation incompatible avec l'état Scheduler ({type(exc).__name__})"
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
            fork_execution_ref=forked.execution_ref if forked is not None else None,
            replay=False,
        )

        try:
            self._ensure_binding_matches(state)
            self._update_binding(state, updated, mutation.requested_at)
            if forked is not None:
                self._insert_binding(forked, mutation.requested_at)
            self._insert_receipt(mutation, digest, receipt)
            self._connection.commit()
        except SchedulerTaskContextMutationSqlAuthorityError as exc:
            self._rollback(exc)
            raise
        except Exception as exc:  # noqa: BLE001 - preserve the original DB-API failure.
            self._rollback(exc)
            raise SchedulerTaskContextMutationSqlAuthorityError(
                f"transaction de mutation annulée ({type(exc).__name__})"
            ) from exc

        try:
            runtime_receipt = self._runtime_port.apply(mutation)
            if replace(runtime_receipt, replay=False) != receipt:
                raise SchedulerTaskContextMutationSqlAuthorityError(
                    "le readback runtime diverge du reçu SQL validé"
                )
        except Exception as exc:
            raise SchedulerTaskContextMutationSqlAuthorityError(
                "mutation SQL validée mais synchronisation du runtime échouée; "
                "un replay exact est requis"
            ) from exc
        return receipt

    def _ensure_binding_matches(self, state: TaskContextRuntimeState) -> None:
        scheduler_task_ref = self._scheduler_task_ref_resolver(state.task_ref)
        if not isinstance(scheduler_task_ref, str) or not scheduler_task_ref.startswith(
            "scheduler-task:"
        ):
            raise SchedulerTaskContextMutationSqlAuthorityError(
                "la tâche spécialiste doit être reliée à une tâche Scheduler canonique"
            )
        row = self._fetchone(
            """
            SELECT scheduler_task_ref, bound_revision_ref, pending_revision_ref,
                   stale_against_revision_ref, active_checkpoint_ref,
                   context_state_version
            FROM scheduler_task_context_bindings
            WHERE task_ref = """ + self._placeholder,
            (state.task_ref,),
        )
        expected = self._binding_values(state)
        if row is None:
            self._execute(
                """
                INSERT INTO scheduler_task_context_bindings
                (task_ref, scheduler_task_ref, bound_revision_ref, pending_revision_ref,
                 stale_against_revision_ref, active_checkpoint_ref,
                 context_state_version, updated_at)
                VALUES (""" + ", ".join([self._placeholder] * 8) + ")",
                (state.task_ref, scheduler_task_ref, *expected, "1970-01-01T00:00:00Z"),
            )
            return
        stored_scheduler_task_ref = str(row[0]) if row[0] is not None else ""
        actual = tuple(str(value) if value is not None else "" for value in row[1:5])
        version = self._sql_integer(row[5], "context_state_version")
        if actual != expected[:4] or version != state.state_version:
            raise SchedulerTaskContextMutationSqlAuthorityError(
                "liaison SQL de contexte divergente de l’état Scheduler"
            )
        if stored_scheduler_task_ref not in {"", scheduler_task_ref}:
            raise SchedulerTaskContextMutationSqlAuthorityError(
                "la tâche Scheduler liée au spécialiste a changé"
            )
        if not stored_scheduler_task_ref:
            self._execute(
                """
                UPDATE scheduler_task_context_bindings
                SET scheduler_task_ref = """ + self._placeholder + """
                WHERE task_ref = """ + self._placeholder + """
                  AND scheduler_task_ref IS NULL
                """,
                (scheduler_task_ref, state.task_ref),
            )

    def bind_scheduler_task(
        self,
        specialist_task_ref: str,
        scheduler_task_ref: str,
    ) -> None:
        """Bind a staged fork after Scheduler has projected its canonical task."""

        resolved = self._scheduler_task_ref_resolver(specialist_task_ref)
        if resolved != scheduler_task_ref:
            raise SchedulerTaskContextMutationSqlAuthorityError(
                "la correspondance spécialiste/Scheduler ne concorde pas"
            )
        try:
            rowcount = self._execute(
                """
                UPDATE scheduler_task_context_bindings
                SET scheduler_task_ref = """ + self._placeholder + """
                WHERE task_ref = """ + self._placeholder + """
                  AND (scheduler_task_ref IS NULL
                       OR scheduler_task_ref = """ + self._placeholder + """)
                """,
                (scheduler_task_ref, specialist_task_ref, scheduler_task_ref),
            )
            if rowcount != 1:
                raise SchedulerTaskContextMutationSqlAuthorityError(
                    "liaison spécialiste/Scheduler absente ou divergente"
                )
            self._connection.commit()
        except SchedulerTaskContextMutationSqlAuthorityError as exc:
            self._rollback(exc)
            raise
        except Exception as exc:  # noqa: BLE001 - preserve DB-API failure.
            self._rollback(exc)
            raise SchedulerTaskContextMutationSqlAuthorityError(
                f"liaison spécialiste/Scheduler annulée ({type(exc).__name__})"
            ) from exc

    def _update_binding(
        self,
        previous: TaskContextRuntimeState,
        current: TaskContextRuntimeState,
        updated_at: str,
    ) -> None:
        placeholder = self._placeholder
        sql = f"""
            UPDATE scheduler_task_context_bindings
            SET bound_revision_ref = {placeholder},
                pending_revision_ref = {placeholder},
                stale_against_revision_ref = {placeholder},
                active_checkpoint_ref = {placeholder},
                context_state_version = {placeholder},
                updated_at = {placeholder}
            WHERE task_ref = {placeholder}
              AND context_state_version = {placeholder}
              AND bound_revision_ref = {placeholder}
        """
        rowcount = self._execute(
            sql,
            (
                current.bound_revision_ref,
                current.pending_revision_ref or "",
                current.stale_against_revision_ref or "",
                current.active_checkpoint_ref or "",
                current.state_version,
                updated_at,
                previous.task_ref,
                previous.state_version,
                previous.bound_revision_ref,
            ),
        )
        if rowcount != 1:
            raise SchedulerTaskContextMutationSqlAuthorityError(
                "conflit de version optimiste sur la liaison de contexte"
            )

    def _insert_binding(
        self,
        state: TaskContextRuntimeState,
        updated_at: str,
    ) -> None:
        self._execute(
            """
            INSERT INTO scheduler_task_context_bindings
            (task_ref, scheduler_task_ref, bound_revision_ref, pending_revision_ref,
             stale_against_revision_ref, active_checkpoint_ref,
             context_state_version, updated_at)
            VALUES (""" + ", ".join([self._placeholder] * 8) + ")",
            (state.task_ref, None, *self._binding_values(state), updated_at),
        )

    def _insert_receipt(
        self,
        mutation: TaskContextMutation,
        digest: str,
        receipt: TaskContextMutationReceipt,
    ) -> None:
        self._execute(
            """
            INSERT INTO scheduler_task_context_mutations
            (mutation_ref, mutation_digest, decision_ref, task_ref, action,
             previous_state_version, current_state_version, bound_revision_ref,
             execution_ref, fork_task_ref, fork_execution_ref, status, applied_at)
            VALUES (""" + ", ".join([self._placeholder] * 13) + ")",
            (
                mutation.mutation_ref,
                digest,
                mutation.decision_ref,
                receipt.task_ref,
                receipt.action,
                receipt.previous_state_version,
                receipt.current_state_version,
                receipt.bound_revision_ref,
                receipt.execution_ref,
                receipt.fork_task_ref or "",
                receipt.fork_execution_ref or "",
                receipt.status,
                mutation.requested_at,
            ),
        )

    def _load_receipt(
        self,
        mutation_ref: str,
    ) -> tuple[str, TaskContextMutationReceipt] | None:
        row = self._fetchone(
            """
            SELECT mutation_digest, mutation_ref, status, task_ref, action,
                   previous_state_version, current_state_version,
                   bound_revision_ref, execution_ref, fork_task_ref,
                   fork_execution_ref
            FROM scheduler_task_context_mutations
            WHERE mutation_ref = """ + self._placeholder,
            (mutation_ref,),
        )
        if row is None:
            return None
        receipt = TaskContextMutationReceipt(
            schema="missipy.scheduler.task_context_mutation_receipt.v1",
            mutation_ref=str(row[1]),
            status=str(row[2]),  # type: ignore[arg-type]
            task_ref=str(row[3]),
            action=str(row[4]),
            previous_state_version=self._sql_integer(row[5], "previous_state_version"),
            current_state_version=self._sql_integer(row[6], "current_state_version"),
            bound_revision_ref=str(row[7]),
            execution_ref=str(row[8]),
            fork_task_ref=str(row[9]) or None,
            fork_execution_ref=str(row[10]) or None,
            replay=False,
        )
        return str(row[0]), receipt

    def _synchronize_runtime(
        self,
        mutation: TaskContextMutation,
        receipt: TaskContextMutationReceipt,
    ) -> None:
        state = self.state(mutation.task_ref)
        if state.state_version < receipt.current_state_version:
            if state.state_version != receipt.previous_state_version:
                raise SchedulerTaskContextMutationSqlAuthorityError(
                    "état runtime incompatible avec le reçu SQL rejoué"
                )
            runtime_receipt = self._runtime_port.apply(mutation)
            if replace(runtime_receipt, replay=False) != receipt:
                raise SchedulerTaskContextMutationSqlAuthorityError(
                    "le runtime ne peut pas être réconcilié avec le reçu SQL"
                )
        if receipt.fork_task_ref is not None:
            try:
                forked_state = self.state(receipt.fork_task_ref)
            except Exception as exc:
                raise SchedulerTaskContextMutationSqlAuthorityError(
                    "le runtime n'a pas réhydraté la tâche spécialiste issue du fork"
                ) from exc
            if forked_state.execution_ref != receipt.fork_execution_ref:
                raise SchedulerTaskContextMutationSqlAuthorityError(
                    "la filiation d'exécution du fork diverge du reçu SQL"
                )

    @property
    def _placeholder(self) -> str:
        return "%s" if self._paramstyle == "format" else "?"

    @staticmethod
    def _binding_values(
        state: TaskContextRuntimeState,
    ) -> tuple[str, str, str, str, int]:
        return (
            state.bound_revision_ref,
            state.pending_revision_ref or "",
            state.stale_against_revision_ref or "",
            state.active_checkpoint_ref or "",
            state.state_version,
        )

    def _execute(self, sql: str, parameters: Sequence[object]) -> int:
        cursor = self._connection.cursor()
        try:
            cursor.execute(sql, parameters)
            return cursor.rowcount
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

    @staticmethod
    def _sql_integer(value: object, name: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise SchedulerTaskContextMutationSqlAuthorityError(
                f"{name} doit être un entier SQL"
            )
        return value

    def _rollback(self, primary: Exception) -> None:
        try:
            self._connection.rollback()
        except Exception as rollback_error:  # noqa: BLE001 - preserve both failures.
            raise SchedulerTaskContextMutationSqlAuthorityError(
                "échec SQL et rollback impossible"
            ) from ExceptionGroup(
                "transaction et rollback échoués",
                [primary, rollback_error],
            )


__all__ = (
    "DEFAULT_SCHEDULER_TASK_CONTEXT_MUTATION_AUTHORITY_REF",
    "PostgreSQLSchedulerTaskMutationPort",
    "SchedulerTaskContextMutationSqlAuthorityError",
    "SCHEDULER_TASK_CONTEXT_MUTATION_SQL_AUTHORITY_VERSION",
    "SchedulerTaskRuntimeMutationPort",
)
