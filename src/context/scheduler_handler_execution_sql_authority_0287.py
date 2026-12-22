"""Persistance relationnelle atomique de la fin d'un handler Scheduler."""
from __future__ import annotations

import hashlib
from collections.abc import Sequence
from typing import Protocol

from kernel.scheduler_handler_execution import (
    SchedulerHandlerCloseReceipt,
    SchedulerHandlerExecutionOutcome,
    SchedulerHandlerRecoveryCandidate,
    SchedulerHandlerRecoveryReconciliation,
    SchedulerHandlerRecoveryStatus,
)
from kernel.scheduler_handler_execution_completion import (
    SchedulerHandlerExecutionCommit,
)
from kernel.scheduler_task_model import (
    SchedulerExecutionBoundary,
    SchedulerTask,
    SchedulerTaskAttempt,
    SchedulerTaskAttemptState,
    SchedulerTaskFailure,
    SchedulerTaskResult,
    SchedulerTaskState,
    SchedulerTaskTransition,
)


class SchedulerHandlerExecutionSqlAuthorityError(RuntimeError):
    pass


class _Cursor(Protocol):
    rowcount: int
    def execute(self, sql: str, parameters: Sequence[object] = ()) -> object: ...
    def fetchone(self) -> Sequence[object] | None: ...
    def fetchall(self) -> Sequence[Sequence[object]]: ...
    def close(self) -> object: ...


class _Connection(Protocol):
    def cursor(self) -> _Cursor: ...
    def commit(self) -> object: ...
    def rollback(self) -> object: ...


def _sql_text(row: Sequence[object], index: int, field: str) -> str:
    value = row[index]
    if not isinstance(value, str):
        raise SchedulerHandlerExecutionSqlAuthorityError(
            f"colonne SQL {field} mal typée"
        )
    return value


class DbApiSchedulerHandlerExecutionTransaction:
    def __init__(self, connection: _Connection, *, paramstyle: str = "format") -> None:
        if paramstyle not in {"format", "qmark"}:
            raise SchedulerHandlerExecutionSqlAuthorityError("paramstyle invalide")
        if getattr(connection, "autocommit", False) is True:
            raise SchedulerHandlerExecutionSqlAuthorityError("autocommit interdit")
        self._connection = connection
        self._paramstyle = paramstyle

    @property
    def _p(self) -> str:
        return "?" if self._paramstyle == "qmark" else "%s"

    def initialize_schema(self) -> None:
        statements = (
            "CREATE TABLE IF NOT EXISTS scheduler_task_results (result_ref TEXT PRIMARY KEY, task_ref TEXT NOT NULL, attempt_ref TEXT NOT NULL UNIQUE, result_type_ref TEXT NOT NULL, completed_at TEXT NOT NULL, result_digest TEXT NOT NULL UNIQUE)",
            "CREATE TABLE IF NOT EXISTS scheduler_task_result_evidence_refs (result_ref TEXT NOT NULL, ordinal INTEGER NOT NULL, evidence_ref TEXT NOT NULL, PRIMARY KEY(result_ref, ordinal), UNIQUE(result_ref, evidence_ref))",
            "CREATE TABLE IF NOT EXISTS scheduler_task_failures (failure_ref TEXT PRIMARY KEY, task_ref TEXT NOT NULL, attempt_ref TEXT NOT NULL UNIQUE, error_type TEXT NOT NULL, message TEXT NOT NULL, retryable BOOLEAN NOT NULL, failed_at TEXT NOT NULL, failure_digest TEXT NOT NULL UNIQUE)",
            "CREATE TABLE IF NOT EXISTS scheduler_task_failure_evidence_refs (failure_ref TEXT NOT NULL, ordinal INTEGER NOT NULL, evidence_ref TEXT NOT NULL, PRIMARY KEY(failure_ref, ordinal), UNIQUE(failure_ref, evidence_ref))",
            "CREATE TABLE IF NOT EXISTS scheduler_task_interruptions (transition_ref TEXT PRIMARY KEY, task_ref TEXT NOT NULL, attempt_ref TEXT NOT NULL UNIQUE, interruption_kind TEXT NOT NULL, occurred_at TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS scheduler_handler_execution_transactions (transaction_ref TEXT PRIMARY KEY, scheduler_ref TEXT NOT NULL, command_ref TEXT NOT NULL, task_ref TEXT NOT NULL, attempt_ref TEXT NOT NULL UNIQUE, reservation_ref TEXT NOT NULL UNIQUE, outcome_ref TEXT NOT NULL UNIQUE, outcome_digest TEXT NOT NULL UNIQUE, terminal_ref TEXT NOT NULL, task_state TEXT NOT NULL, task_state_version INTEGER NOT NULL, close_succeeded BOOLEAN NOT NULL, released_at TEXT NOT NULL, commit_digest TEXT NOT NULL UNIQUE)",
            "CREATE TABLE IF NOT EXISTS scheduler_handler_execution_closure_receipts (transaction_ref TEXT PRIMARY KEY, scheduler_ref TEXT NOT NULL, command_ref TEXT NOT NULL, task_ref TEXT NOT NULL, attempt_ref TEXT NOT NULL UNIQUE, reservation_ref TEXT NOT NULL, provider_ref TEXT NOT NULL, execution_boundary TEXT NOT NULL, close_execution_ref TEXT NOT NULL, provider_proof_ref TEXT NOT NULL, provider_proof_digest TEXT NOT NULL, close_succeeded BOOLEAN NOT NULL, close_error_type TEXT NOT NULL, close_error_message TEXT NOT NULL, receipt_digest TEXT NOT NULL UNIQUE, FOREIGN KEY(transaction_ref) REFERENCES scheduler_handler_execution_transactions(transaction_ref))",
        )
        try:
            for sql in statements: self._execute(sql)
            self._connection.commit()
        except Exception as exc:  # noqa: BLE001 — frontière DB-API multi-driver.
            self._rollback(exc)
            raise SchedulerHandlerExecutionSqlAuthorityError(
                f"initialisation impossible ({type(exc).__name__})"
            ) from None

    def scan_running_attempts(
        self,
        *,
        scheduler_ref: str,
        command_ref: str | None = None,
        limit: int = 100,
    ) -> tuple[SchedulerHandlerRecoveryCandidate, ...]:
        """Read a bounded inventory; never changes task or reservation state."""
        if (
            not isinstance(scheduler_ref, str)
            or not scheduler_ref.startswith("scheduler:")
            or scheduler_ref == "scheduler:"
            or any(character.isspace() for character in scheduler_ref)
        ):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "scheduler_ref doit commencer par scheduler:"
            )
        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or not 1 <= limit <= 256
        ):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "limit doit être compris entre 1 et 256"
            )
        if command_ref is not None and (
            not isinstance(command_ref, str)
            or not command_ref.startswith("scheduler-command:")
            or command_ref == "scheduler-command:"
            or any(character.isspace() for character in command_ref)
        ):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "command_ref doit commencer par scheduler-command:"
            )
        filters = "WHERE launch.scheduler_ref = " + self._p + " "
        parameters: tuple[object, ...] = (scheduler_ref,)
        if command_ref is not None:
            filters += "AND launch.command_ref = " + self._p + " "
            parameters += (command_ref,)
        sql = (
            "SELECT launch.transaction_ref, launch.scheduler_ref, launch.command_ref, "
            "launch.task_ref, launch.attempt_ref, launch.reservation_ref, "
            "attempt.provider_ref, attempt.execution_boundary, attempt.attempt_number, "
            "attempt.handler_ref, attempt.capability_ref, attempt.contract_version, "
            "attempt.started_at, attempt.deadline_at, attempt.state, task.state, "
            "task.state_version, task.task_digest, COALESCE(reservation.status, ''), "
            "COALESCE(command_row.state, ''), COALESCE(command_row.claimed_by, ''), "
            "launch.scheduler_process_boot_id, launch.scheduler_process_pid, "
            "launch.scheduler_process_start_time_ticks "
            "FROM scheduler_task_launch_transactions AS launch "
            "JOIN scheduler_task_attempts AS attempt "
            "ON attempt.attempt_ref = launch.attempt_ref "
            "AND attempt.task_ref = launch.task_ref "
            "JOIN scheduler_tasks AS task ON task.task_ref = launch.task_ref "
            "LEFT JOIN scheduler_resource_reservations AS reservation "
            "ON reservation.reservation_ref = launch.reservation_ref "
            "LEFT JOIN scheduler_command_states AS command_row "
            "ON command_row.command_ref = launch.command_ref "
            + filters
            + "AND attempt.state = 'running' "
            "AND NOT EXISTS ("
            "SELECT 1 FROM scheduler_handler_execution_transactions AS terminal "
            "WHERE terminal.attempt_ref = launch.attempt_ref"
            ") ORDER BY attempt.started_at, attempt.attempt_ref LIMIT " + self._p
        )
        parameters += (limit,)
        try:
            rows = self._fetchall(sql, parameters)
            candidates: list[SchedulerHandlerRecoveryCandidate] = []
            for row in rows:
                if (
                    isinstance(row, (str, bytes, bytearray))
                    or not isinstance(row, Sequence)
                    or len(row) != 24
                ):
                    raise SchedulerHandlerExecutionSqlAuthorityError(
                        "ligne SQL mal formée pour l'inventaire des tentatives RUNNING"
                    )

                candidates.append(
                    SchedulerHandlerRecoveryCandidate(
                        launch_transaction_ref=_sql_text(row, 0, "transaction_ref"),
                        scheduler_ref=_sql_text(row, 1, "scheduler_ref"),
                        command_ref=_sql_text(row, 2, "command_ref"),
                        task_ref=_sql_text(row, 3, "task_ref"),
                        attempt_ref=_sql_text(row, 4, "attempt_ref"),
                        reservation_ref=_sql_text(row, 5, "reservation_ref"),
                        provider_ref=_sql_text(row, 6, "provider_ref"),
                        execution_boundary=_sql_text(row, 7, "execution_boundary"),
                        attempt_number=self._sql_integer(row[8], "attempt_number"),
                        handler_ref=_sql_text(row, 9, "handler_ref"),
                        capability_ref=_sql_text(row, 10, "capability_ref"),
                        contract_version=self._sql_integer(row[11], "contract_version"),
                        started_at=_sql_text(row, 12, "started_at"),
                        deadline_at=_sql_text(row, 13, "deadline_at"),
                        attempt_state=_sql_text(row, 14, "attempt_state"),
                        task_state=_sql_text(row, 15, "task_state"),
                        task_state_version=self._sql_integer(
                            row[16], "task_state_version"
                        ),
                        task_digest=_sql_text(row, 17, "task_digest"),
                        reservation_status=_sql_text(row, 18, "reservation_status"),
                        command_state=_sql_text(row, 19, "command_state"),
                        claimed_by=_sql_text(row, 20, "claimed_by"),
                        scheduler_process_boot_id=_sql_text(
                            row, 21, "scheduler_process_boot_id"
                        ),
                        scheduler_process_pid=self._sql_integer(
                            row[22], "scheduler_process_pid"
                        ),
                        scheduler_process_start_time_ticks=self._sql_integer(
                            row[23], "scheduler_process_start_time_ticks"
                        ),
                    )
                )
            self._connection.commit()
            return tuple(candidates)
        except SchedulerHandlerExecutionSqlAuthorityError as exc:
            self._rollback(exc)
            raise
        except Exception as exc:  # noqa: BLE001 — lecture DB-API variable.
            self._rollback(exc)
            raise SchedulerHandlerExecutionSqlAuthorityError(
                f"inventaire des tentatives RUNNING impossible ({type(exc).__name__})"
            ) from None

    def commit_outcome(
        self,
        *,
        outcome: SchedulerHandlerExecutionOutcome[object],
        released_at: str,
    ) -> SchedulerHandlerExecutionCommit:
        ticket = outcome.lease.created.ticket
        terminal = outcome.completion or outcome.failure_outcome or outcome.interruption
        if terminal is None:
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "issue Scheduler sans bundle terminal"
            )
        return self.commit_outcome_cell_request(
            scheduler_ref=ticket.scheduler_ref,
            command_ref=ticket.task_running.command_ref,
            task_ref=ticket.task_running.task_ref,
            attempt_ref=ticket.attempt.attempt_ref,
            reservation_ref=ticket.reservation.reservation_ref,
            launch_transaction_ref=ticket.launch_commit.transaction_ref,
            outcome_ref=outcome.outcome_ref,
            outcome_digest=outcome.outcome_digest,
            outcome_status=outcome.status.value,
            terminal_ref=outcome.terminal_ref,
            task_before=ticket.task_running,
            attempt_before=ticket.attempt,
            task_after=terminal.task,
            attempt_after=terminal.attempt,
            transition=terminal.transition,
            result=(
                outcome.completion.result
                if outcome.completion is not None
                else None
            ),
            failure=(
                outcome.failure_outcome.failure
                if outcome.failure_outcome is not None
                else None
            ),
            interruption_kind=(
                outcome.status.value if outcome.interruption is not None else ""
            ),
            close_receipt=outcome.close_receipt,
            released_at=released_at,
        )

    def commit_outcome_cell_request(
        self,
        *,
        scheduler_ref: str,
        command_ref: str,
        task_ref: str,
        attempt_ref: str,
        reservation_ref: str,
        launch_transaction_ref: str,
        outcome_ref: str,
        outcome_digest: str,
        outcome_status: str,
        terminal_ref: str,
        task_before: SchedulerTask,
        attempt_before: SchedulerTaskAttempt,
        task_after: SchedulerTask,
        attempt_after: SchedulerTaskAttempt,
        transition: SchedulerTaskTransition,
        result: SchedulerTaskResult | None,
        failure: SchedulerTaskFailure | None,
        interruption_kind: str,
        close_receipt: SchedulerHandlerCloseReceipt,
        released_at: str,
    ) -> SchedulerHandlerExecutionCommit:
        """Commit a terminal outcome; release resources only after confirmed close."""
        if not isinstance(close_receipt, SchedulerHandlerCloseReceipt):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "reçu de fermeture provider non typé"
            )
        variants = sum(
            value is not None for value in (result, failure)
        ) + bool(interruption_kind)
        if variants != 1:
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "une clôture exige exactement un résultat, échec ou interruption"
            )
        if (
            close_receipt.attempt_ref != attempt_ref
            or close_receipt.provider_ref != attempt_before.provider_ref
            or close_receipt.execution_boundary is not attempt_before.execution_boundary
        ):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "reçu de fermeture divergent de l'identité du lancement"
            )
        if (
            task_before.task_ref != task_ref
            or task_before.command_ref != command_ref
            or task_before.state is not SchedulerTaskState.RUNNING
            or attempt_before.task_ref != task_ref
            or attempt_before.attempt_ref != attempt_ref
            or attempt_before.state is not SchedulerTaskAttemptState.RUNNING
        ):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "la tâche ou tentative source ne correspond pas au lancement"
            )
        if (
            task_after.task_ref != task_ref
            or task_after.command_ref != command_ref
            or attempt_after.task_ref != task_ref
            or attempt_after.attempt_ref != attempt_ref
            or transition.task_ref != task_ref
            or transition.from_state is not SchedulerTaskState.RUNNING
            or transition.to_state is not task_after.state
            or transition.state_version != task_after.state_version
        ):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "le bundle terminal est incohérent"
            )
        if result is not None:
            if (
                outcome_status != "succeeded"
                or result.result_ref != terminal_ref
                or result.task_ref != task_ref
                or result.attempt_ref != attempt_ref
                or task_after.state is not SchedulerTaskState.COMPLETED
                or attempt_after.state is not SchedulerTaskAttemptState.SUCCEEDED
                or attempt_after.result_ref != result.result_ref
            ):
                raise SchedulerHandlerExecutionSqlAuthorityError(
                    "le résultat terminal diverge de l'issue"
                )
        elif failure is not None:
            if (
                outcome_status not in {"failed", "retry-wait"}
                or failure.failure_ref != terminal_ref
                or failure.task_ref != task_ref
                or failure.attempt_ref != attempt_ref
                or attempt_after.state is not SchedulerTaskAttemptState.FAILED
                or attempt_after.failure_ref != failure.failure_ref
                or task_after.state
                is not (
                    SchedulerTaskState.RETRY_WAIT
                    if outcome_status == "retry-wait"
                    else SchedulerTaskState.FAILED
                )
            ):
                raise SchedulerHandlerExecutionSqlAuthorityError(
                    "l'échec terminal diverge de l'issue"
                )
        elif outcome_status in {"cancelled", "timed-out"}:
            if (
                interruption_kind != outcome_status
                or transition.transition_ref != terminal_ref
                or task_after.state.value != outcome_status
                or attempt_after.state.value != outcome_status
                or attempt_after.result_ref
                or attempt_after.failure_ref
            ):
                raise SchedulerHandlerExecutionSqlAuthorityError(
                    "l'interruption terminale diverge de l'issue"
                )
        elif outcome_status == "interrupted":
            if (
                interruption_kind != "provider-reconciled-closed"
                or transition.transition_ref != terminal_ref
                or task_after.state is not SchedulerTaskState.INTERRUPTED
                or attempt_after.state is not SchedulerTaskAttemptState.INTERRUPTED
                or attempt_after.result_ref
                or attempt_after.failure_ref
                or not close_receipt.closed
                or not close_receipt.provider_proof_ref
                or not close_receipt.provider_proof_digest
                or close_receipt.execution_ref
            ):
                raise SchedulerHandlerExecutionSqlAuthorityError(
                    "une interruption réconciliée exige une preuve provider corrélée"
                )
        else:
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "statut d'interruption terminale non pris en charge"
            )
        if (
            not outcome_ref.startswith("handler-outcome:")
            or not terminal_ref
            or not outcome_digest.startswith("sha256:")
            or len(outcome_digest) != 71
        ):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "référence ou digest d'issue mal formé"
            )
        try:
            row = self._fetchone(
                "SELECT scheduler_ref, command_ref, task_ref, attempt_ref, "
                "reservation_ref FROM scheduler_task_launch_transactions "
                "WHERE transaction_ref = " + self._p,
                (launch_transaction_ref,),
            )
            expected_launch = (
                scheduler_ref,
                command_ref,
                task_ref,
                attempt_ref,
                reservation_ref,
            )
            if row is None or tuple(map(str, row)) != expected_launch:
                raise SchedulerHandlerExecutionSqlAuthorityError(
                    "lancement SQL divergent"
                )
            replay = self._load_replay_by_attempt(
                scheduler_ref=scheduler_ref,
                command_ref=command_ref,
                task_ref=task_ref,
                attempt_ref=attempt_ref,
                reservation_ref=reservation_ref,
                outcome_ref=outcome_ref,
                outcome_digest=outcome_digest,
                terminal_ref=terminal_ref,
                task_state=task_after.state.value,
                task_state_version=task_after.state_version,
                close_receipt=close_receipt,
            )
            if replay is not None:
                self._connection.commit()
                return replay
        except SchedulerHandlerExecutionSqlAuthorityError as exc:
            self._rollback(exc)
            raise
        except Exception as exc:  # noqa: BLE001 — lecture DB-API variable.
            self._rollback(exc)
            raise SchedulerHandlerExecutionSqlAuthorityError(
                f"lecture de rejeu terminal impossible ({type(exc).__name__})"
            ) from None
        # A failed close leaves external ownership uncertain. Persist the
        # terminal business outcome, but do not make those resources available.
        close_succeeded = close_receipt.closed
        durable_released_at = released_at if close_succeeded else ""
        expected = SchedulerHandlerExecutionCommit.create(
            scheduler_ref=scheduler_ref,
            command_ref=command_ref,
            task_ref=task_ref,
            attempt_ref=attempt_ref,
            reservation_ref=reservation_ref,
            outcome_ref=outcome_ref,
            task_state=task_after.state.value,
            task_state_version=task_after.state_version,
            released_at=durable_released_at,
            close_receipt=close_receipt,
        )
        try:
            if result is not None:
                self._insert(
                    "scheduler_task_results",
                    (
                        "result_ref", "task_ref", "attempt_ref",
                        "result_type_ref", "completed_at", "result_digest",
                    ),
                    (
                        result.result_ref, result.task_ref, result.attempt_ref,
                        result.result_type_ref, result.completed_at,
                        result.result_digest,
                    ),
                )
                for index, evidence_ref in enumerate(result.evidence_refs):
                    self._insert(
                        "scheduler_task_result_evidence_refs",
                        ("result_ref", "ordinal", "evidence_ref"),
                        (result.result_ref, index, evidence_ref),
                    )
            elif failure is not None:
                self._insert(
                    "scheduler_task_failures",
                    (
                        "failure_ref", "task_ref", "attempt_ref",
                        "error_type", "message", "retryable", "failed_at",
                        "failure_digest",
                    ),
                    (
                        failure.failure_ref, failure.task_ref,
                        failure.attempt_ref, failure.error_type, failure.message,
                        failure.retryable, failure.failed_at, failure.failure_digest,
                    ),
                )
                for index, evidence_ref in enumerate(failure.evidence_refs):
                    self._insert(
                        "scheduler_task_failure_evidence_refs",
                        ("failure_ref", "ordinal", "evidence_ref"),
                        (failure.failure_ref, index, evidence_ref),
                    )
            else:
                self._insert(
                    "scheduler_task_interruptions",
                    (
                        "transition_ref", "task_ref", "attempt_ref",
                        "interruption_kind", "occurred_at",
                    ),
                    (
                        transition.transition_ref, task_ref, attempt_ref,
                        interruption_kind, transition.occurred_at,
                    ),
                )

            changed = self._count(
                "UPDATE scheduler_task_attempts SET state=" + self._p
                + ", finished_at=" + self._p + ", result_ref=" + self._p
                + ", failure_ref=" + self._p + " WHERE attempt_ref=" + self._p
                + " AND state=" + self._p + " AND finished_at=''"
                + " AND task_ref=" + self._p + " AND attempt_number=" + self._p
                + " AND handler_ref=" + self._p + " AND capability_ref=" + self._p
                + " AND contract_version=" + self._p + " AND provider_ref=" + self._p
                + " AND execution_boundary=" + self._p + " AND started_at=" + self._p
                + " AND deadline_at=" + self._p,
                (
                    attempt_after.state.value, attempt_after.finished_at,
                    attempt_after.result_ref, attempt_after.failure_ref,
                    attempt_ref, "running", attempt_before.task_ref,
                    attempt_before.number, attempt_before.handler_ref,
                    attempt_before.capability_ref, attempt_before.contract_version,
                    attempt_before.provider_ref,
                    attempt_before.execution_boundary.value,
                    attempt_before.started_at, attempt_before.deadline_at,
                ),
            )
            if changed != 1:
                raise SchedulerHandlerExecutionSqlAuthorityError(
                    "conflit de tentative"
                )
            changed = self._count(
                "UPDATE scheduler_tasks SET state=" + self._p
                + ", state_version=" + self._p + ", updated_at=" + self._p
                + ", retry_not_before=" + self._p + ", task_digest=" + self._p
                + " WHERE task_ref=" + self._p
                + " AND state=" + self._p + " AND state_version=" + self._p
                + " AND task_digest=" + self._p,
                (
                    task_after.state.value, task_after.state_version,
                    task_after.updated_at, task_after.retry_not_before,
                    task_after.task_digest, task_ref,
                    task_before.state.value, task_before.state_version,
                    task_before.task_digest,
                ),
            )
            if changed != 1:
                raise SchedulerHandlerExecutionSqlAuthorityError(
                    "conflit de tâche"
                )
            self._insert(
                "scheduler_task_transitions",
                (
                    "transition_ref", "task_ref", "from_state", "to_state",
                    "state_version", "occurred_at", "actor_ref", "cause_ref",
                    "transition_digest",
                ),
                (
                    transition.transition_ref, transition.task_ref,
                    transition.from_state.value, transition.to_state.value,
                    transition.state_version, transition.occurred_at,
                    transition.actor_ref, transition.cause_ref,
                    transition.transition_digest,
                ),
            )
            if close_succeeded:
                self._release_resources(reservation_ref, released_at)
            changed = self._count(
                "UPDATE scheduler_command_states SET updated_at=" + self._p
                + " WHERE command_ref=" + self._p
                + " AND state='running' AND claimed_by=" + self._p,
                (released_at, command_ref, scheduler_ref),
            )
            if changed != 1:
                raise SchedulerHandlerExecutionSqlAuthorityError(
                    "commande non possédée"
                )
            self._insert(
                "scheduler_handler_execution_transactions",
                (
                    "transaction_ref", "scheduler_ref", "command_ref", "task_ref",
                    "attempt_ref", "reservation_ref", "outcome_ref", "outcome_digest",
                    "terminal_ref", "task_state", "task_state_version",
                    "close_succeeded", "released_at", "commit_digest",
                ),
                (
                    expected.transaction_ref, scheduler_ref, command_ref, task_ref,
                    attempt_ref, reservation_ref, outcome_ref, outcome_digest,
                    terminal_ref, expected.task_state, expected.task_state_version,
                    close_succeeded, durable_released_at, expected.commit_digest,
                ),
            )
            self._insert(
                "scheduler_handler_execution_closure_receipts",
                (
                    "transaction_ref", "scheduler_ref", "command_ref", "task_ref",
                    "attempt_ref", "reservation_ref", "provider_ref", "execution_boundary",
                    "close_execution_ref", "provider_proof_ref", "provider_proof_digest",
                    "close_succeeded", "close_error_type", "close_error_message", "receipt_digest",
                ),
                (
                    expected.transaction_ref, scheduler_ref, command_ref, task_ref,
                    attempt_ref, reservation_ref, close_receipt.provider_ref,
                    close_receipt.execution_boundary.value, close_receipt.execution_ref,
                    close_receipt.provider_proof_ref, close_receipt.provider_proof_digest,
                    close_receipt.closed, close_receipt.error_type,
                    close_receipt.error_message, expected.commit_digest,
                ),
            )
            self._connection.commit()
            return expected
        except SchedulerHandlerExecutionSqlAuthorityError as exc:
            self._rollback(exc)
            raise
        except Exception as exc:  # noqa: BLE001 — pilote DB-API variable.
            self._rollback(exc)
            raise SchedulerHandlerExecutionSqlAuthorityError(
                f"transaction de fin annulée ({type(exc).__name__})"
            ) from None

    def commit_reconciled_interruption(
        self,
        *,
        candidate: SchedulerHandlerRecoveryCandidate,
        reconciliation: SchedulerHandlerRecoveryReconciliation,
        task_before: SchedulerTask,
        occurred_at: str,
        actor_ref: str,
    ) -> SchedulerHandlerExecutionCommit:
        """Persist provider-confirmed closure without inventing a business result."""
        if not isinstance(candidate, SchedulerHandlerRecoveryCandidate):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "candidate de reprise non typée"
            )
        if not isinstance(reconciliation, SchedulerHandlerRecoveryReconciliation):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "retour provider de reprise non typé"
            )
        if reconciliation.status is not SchedulerHandlerRecoveryStatus.CLOSED:
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "seule une fermeture provider prouvée peut être persistée"
            )
        if (
            reconciliation.attempt_ref != candidate.attempt_ref
            or reconciliation.provider_ref != candidate.provider_ref
            or reconciliation.execution_boundary != candidate.execution_boundary
        ):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "preuve provider divergente de la tentative SQL"
            )
        if candidate.execution_boundary == "unknown":
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "une frontière unknown ne permet pas une transition typée"
            )
        try:
            boundary = SchedulerExecutionBoundary(candidate.execution_boundary)
        except ValueError as exc:
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "frontière provider inconnue"
            ) from exc
        if (
            task_before.task_ref != candidate.task_ref
            or task_before.command_ref != candidate.command_ref
            or task_before.state is not SchedulerTaskState.RUNNING
            or task_before.state_version != candidate.task_state_version
            or task_before.task_digest != candidate.task_digest
            or task_before.capability_ref != candidate.capability_ref
            or task_before.contract_version != candidate.contract_version
            or task_before.attempt_count != candidate.attempt_number
        ):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "snapshot tâche divergent de la candidate de reprise"
            )
        try:
            attempt_before = SchedulerTaskAttempt.start(
                task_ref=candidate.task_ref,
                number=candidate.attempt_number,
                handler_ref=candidate.handler_ref,
                capability_ref=candidate.capability_ref,
                contract_version=candidate.contract_version,
                started_at=candidate.started_at,
                deadline_at=candidate.deadline_at,
                provider_ref=candidate.provider_ref,
                execution_boundary=boundary,
            )
            if attempt_before.attempt_ref != candidate.attempt_ref:
                raise SchedulerHandlerExecutionSqlAuthorityError(
                    "identité de tentative non reproductible depuis SQL"
                )
            interrupted = task_before.interrupt_attempt(
                attempt=attempt_before,
                occurred_at=occurred_at,
                actor_ref=actor_ref,
                cause_ref=reconciliation.provider_proof_ref,
            )
        except SchedulerHandlerExecutionSqlAuthorityError:
            raise
        except (TypeError, ValueError) as exc:
            raise SchedulerHandlerExecutionSqlAuthorityError(
                f"transition de reprise invalide ({type(exc).__name__})"
            ) from None
        close_receipt = SchedulerHandlerCloseReceipt(
            attempted=True,
            closed=True,
            provider_ref=candidate.provider_ref,
            execution_boundary=boundary,
            attempt_ref=candidate.attempt_ref,
            execution_ref="",
            provider_proof_ref=reconciliation.provider_proof_ref,
            provider_proof_digest=reconciliation.provider_proof_digest,
        )
        digest_parts = (
            candidate.scheduler_ref,
            candidate.command_ref,
            candidate.task_ref,
            candidate.attempt_ref,
            candidate.reservation_ref,
            candidate.launch_transaction_ref,
            candidate.task_digest,
            str(candidate.task_state_version),
            candidate.provider_ref,
            candidate.execution_boundary,
            reconciliation.provider_proof_ref,
            reconciliation.provider_proof_digest,
            occurred_at,
            interrupted.transition.transition_digest,
        )
        digest = hashlib.sha256()
        for value in digest_parts:
            encoded = value.encode("utf-8")
            digest.update(len(encoded).to_bytes(8, "big"))
            digest.update(encoded)
        outcome_digest = f"sha256:{digest.hexdigest()}"
        outcome_ref = f"handler-outcome:{digest.hexdigest()[:24]}"
        return self.commit_outcome_cell_request(
            scheduler_ref=candidate.scheduler_ref,
            command_ref=candidate.command_ref,
            task_ref=candidate.task_ref,
            attempt_ref=candidate.attempt_ref,
            reservation_ref=candidate.reservation_ref,
            launch_transaction_ref=candidate.launch_transaction_ref,
            outcome_ref=outcome_ref,
            outcome_digest=outcome_digest,
            outcome_status=SchedulerTaskState.INTERRUPTED.value,
            terminal_ref=interrupted.transition.transition_ref,
            task_before=task_before,
            attempt_before=attempt_before,
            task_after=interrupted.task,
            attempt_after=interrupted.attempt,
            transition=interrupted.transition,
            result=None,
            failure=None,
            interruption_kind="provider-reconciled-closed",
            close_receipt=close_receipt,
            released_at=occurred_at,
        )

    def _release_resources(self, reservation_ref: str, released_at: str) -> None:
        rows = self._fetchall(
            "SELECT reservation.status, requirement.resource_ref, "
            "requirement.amount, inventory.reserved, inventory.state_version "
            "FROM scheduler_resource_reservations AS reservation "
            "LEFT JOIN scheduler_resource_reservation_requirements AS requirement "
            "ON requirement.reservation_ref = reservation.reservation_ref "
            "LEFT JOIN scheduler_resource_inventory AS inventory "
            "ON inventory.resource_ref = requirement.resource_ref "
            "WHERE reservation.reservation_ref=" + self._p
            + " ORDER BY requirement.ordinal",
            (reservation_ref,),
        )
        if not rows or any(str(row[0]) != "active" for row in rows):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "réservation non active"
            )
        resources: list[tuple[str, int, int, int]] = []
        for row in rows:
            if row[1] is None:
                if any(value is not None for value in row[2:]):
                    raise SchedulerHandlerExecutionSqlAuthorityError(
                        "inventaire incohérent"
                    )
                continue
            if row[3] is None or row[4] is None:
                raise SchedulerHandlerExecutionSqlAuthorityError(
                    "inventaire incohérent"
                )
            resource_ref = _sql_text(row, 1, "resource_ref")
            required = self._sql_integer(row[2], "amount")
            reserved = self._sql_integer(row[3], "reserved")
            version = self._sql_integer(row[4], "state_version")
            if reserved < required:
                raise SchedulerHandlerExecutionSqlAuthorityError(
                    "inventaire incohérent"
                )
            resources.append((resource_ref, required, reserved, version))
        for resource_ref, required, reserved, version in resources:
            changed = self._count(
                "UPDATE scheduler_resource_inventory SET reserved=" + self._p
                + ", state_version=state_version+1, updated_at=" + self._p
                + " WHERE resource_ref=" + self._p + " AND reserved=" + self._p
                + " AND state_version=" + self._p,
                (reserved - required, released_at, resource_ref, reserved, version),
            )
            if changed != 1:
                raise SchedulerHandlerExecutionSqlAuthorityError(
                    "conflit de libération"
                )
        changed = self._count(
            "UPDATE scheduler_resource_reservations SET status='released' "
            "WHERE reservation_ref=" + self._p + " AND status='active'",
            (reservation_ref,),
        )
        if changed != 1:
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "conflit de réservation"
            )

    def _load_replay_by_attempt(
        self,
        *,
        scheduler_ref: str,
        command_ref: str,
        task_ref: str,
        attempt_ref: str,
        reservation_ref: str,
        outcome_ref: str,
        outcome_digest: str,
        terminal_ref: str,
        task_state: str,
        task_state_version: int,
        close_receipt: SchedulerHandlerCloseReceipt,
    ) -> SchedulerHandlerExecutionCommit | None:
        row = self._fetchone(
            "SELECT scheduler_ref, command_ref, task_ref, attempt_ref, "
            "reservation_ref, outcome_ref, outcome_digest, terminal_ref, "
            "task_state, task_state_version, close_succeeded, released_at "
            "FROM scheduler_handler_execution_transactions "
            "WHERE attempt_ref=" + self._p,
            (attempt_ref,),
        )
        if row is None:
            return None
        stored_semantics = (
            str(row[0]),
            str(row[1]),
            str(row[2]),
            str(row[3]),
            str(row[4]),
            str(row[5]),
            str(row[6]),
            str(row[7]),
            str(row[8]),
            self._sql_integer(row[9], "task_state_version"),
            bool(row[10]),
        )
        requested_semantics = (
            scheduler_ref,
            command_ref,
            task_ref,
            attempt_ref,
            reservation_ref,
            outcome_ref,
            outcome_digest,
            terminal_ref,
            task_state,
            task_state_version,
            close_receipt.closed,
        )
        if stored_semantics != requested_semantics:
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "collision de clôture pour une tentative déjà terminée"
            )
        transaction_ref_row = self._fetchone(
            "SELECT transaction_ref FROM scheduler_handler_execution_transactions "
            "WHERE attempt_ref=" + self._p,
            (attempt_ref,),
        )
        if transaction_ref_row is None:
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "transaction terminale absente pendant la vérification du reçu"
            )
        receipt_row = self._fetchone(
            "SELECT scheduler_ref, command_ref, task_ref, attempt_ref, "
            "reservation_ref, provider_ref, execution_boundary, close_execution_ref, "
            "provider_proof_ref, provider_proof_digest, close_succeeded, "
            "close_error_type, close_error_message, receipt_digest "
            "FROM scheduler_handler_execution_closure_receipts WHERE transaction_ref="
            + self._p,
            (str(transaction_ref_row[0]),),
        )
        if receipt_row is None:
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "reçu de fermeture durable absent pour une tentative déjà terminée"
            )
        stored_receipt = (
            str(receipt_row[0]),
            str(receipt_row[1]),
            str(receipt_row[2]),
            str(receipt_row[3]),
            str(receipt_row[4]),
            str(receipt_row[5]),
            str(receipt_row[6]),
            str(receipt_row[7]),
            str(receipt_row[8]),
            str(receipt_row[9]),
            bool(receipt_row[10]),
            str(receipt_row[11]),
            str(receipt_row[12]),
        )
        requested_receipt = (
            scheduler_ref,
            command_ref,
            task_ref,
            attempt_ref,
            reservation_ref,
            close_receipt.provider_ref,
            close_receipt.execution_boundary.value,
            close_receipt.execution_ref,
            close_receipt.provider_proof_ref,
            close_receipt.provider_proof_digest,
            close_receipt.closed,
            close_receipt.error_type,
            close_receipt.error_message,
        )
        if stored_receipt != requested_receipt:
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "collision de reçu de fermeture pour une tentative déjà terminée"
            )
        replay_commit = SchedulerHandlerExecutionCommit.create(
            scheduler_ref=scheduler_ref,
            command_ref=command_ref,
            task_ref=task_ref,
            attempt_ref=attempt_ref,
            reservation_ref=reservation_ref,
            outcome_ref=outcome_ref,
            task_state=task_state,
            task_state_version=task_state_version,
            released_at=str(row[11]),
            close_receipt=close_receipt,
        )
        if (
            str(receipt_row[13]) != replay_commit.commit_digest
            or str(transaction_ref_row[0]) != replay_commit.transaction_ref
        ):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "identité ou digest du reçu de fermeture durable invalide"
            )
        return replay_commit

    def _insert(self, table, columns, values): self._execute(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(self._p for _ in columns)})",values)
    def _execute(self, sql, params=()):
        c=self._connection.cursor()
        try: c.execute(sql,params)
        finally: c.close()
    def _count(self, sql, params):
        c=self._connection.cursor()
        try: c.execute(sql,params); return int(c.rowcount)
        finally: c.close()
    def _fetchone(self, sql, params):
        c=self._connection.cursor()
        try: c.execute(sql,params); return c.fetchone()
        finally: c.close()
    def _fetchall(self, sql, params):
        c=self._connection.cursor()
        try: c.execute(sql,params); return c.fetchall()
        finally: c.close()
    @staticmethod
    def _sql_integer(value: object, field: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise SchedulerHandlerExecutionSqlAuthorityError(
                f"valeur SQL entière invalide pour {field}: {type(value).__name__}"
            )
        return value

    def _rollback(self, primary_error: Exception) -> None:
        try:
            self._connection.rollback()
        except Exception as rollback_error:  # noqa: BLE001 — même frontière DB-API.
            failures = ExceptionGroup(
                "échec primaire et échec du rollback SQL",
                [primary_error, rollback_error],
            )
            raise SchedulerHandlerExecutionSqlAuthorityError(
                "rollback impossible ; état transactionnel indéterminé"
            ) from failures


__all__=["DbApiSchedulerHandlerExecutionTransaction","SchedulerHandlerExecutionSqlAuthorityError"]
