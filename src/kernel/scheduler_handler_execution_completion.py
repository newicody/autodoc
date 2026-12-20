"""Contrat transactionnel de clôture d'une exécution de handler Scheduler."""
from __future__ import annotations

import hashlib
from collections.abc import Awaitable
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from .scheduler_handler_execution import (
    SchedulerHandlerCloseReceipt,
    SchedulerHandlerExecutionOutcome,
    SchedulerHandlerRecoveryCandidate,
    SchedulerHandlerRecoveryReconciliation,
)
from .scheduler_task_model import SchedulerTask

SCHEMA = "missipy.scheduler.handler_execution_commit.v2"


@dataclass(frozen=True, slots=True)
class SchedulerHandlerExecutionCommit:
    """Reçu durable du commit terminal et de la fermeture effective du provider."""

    schema: str
    transaction_ref: str
    scheduler_ref: str
    command_ref: str
    task_ref: str
    attempt_ref: str
    reservation_ref: str
    outcome_ref: str
    task_state: str
    task_state_version: int
    released_at: str
    close_succeeded: bool
    provider_ref: str
    execution_boundary: str
    close_execution_ref: str
    provider_proof_ref: str
    provider_proof_digest: str
    close_error_type: str
    close_error_message: str
    commit_digest: str

    @classmethod
    def create(
        cls,
        *,
        scheduler_ref: str,
        command_ref: str,
        task_ref: str,
        attempt_ref: str,
        reservation_ref: str,
        outcome_ref: str,
        task_state: str,
        task_state_version: int,
        released_at: str,
        close_receipt: SchedulerHandlerCloseReceipt,
    ) -> SchedulerHandlerExecutionCommit:
        if not isinstance(close_receipt, SchedulerHandlerCloseReceipt):
            raise TypeError("close_receipt doit être SchedulerHandlerCloseReceipt")
        execution_boundary = close_receipt.execution_boundary.value
        parts = (
            scheduler_ref,
            command_ref,
            task_ref,
            attempt_ref,
            reservation_ref,
            outcome_ref,
            task_state,
            str(task_state_version),
            released_at,
            str(close_receipt.closed),
            close_receipt.provider_ref,
            execution_boundary,
            close_receipt.execution_ref,
            close_receipt.provider_proof_ref,
            close_receipt.provider_proof_digest,
            close_receipt.error_type,
            close_receipt.error_message,
        )
        digest = hashlib.sha256()
        for value in parts:
            encoded = value.encode("utf-8")
            digest.update(len(encoded).to_bytes(8, "big"))
            digest.update(encoded)
        bare_digest = digest.hexdigest()
        return cls(
            schema=SCHEMA,
            transaction_ref=f"scheduler-execution-transaction:{bare_digest[:24]}",
            scheduler_ref=scheduler_ref,
            command_ref=command_ref,
            task_ref=task_ref,
            attempt_ref=attempt_ref,
            reservation_ref=reservation_ref,
            outcome_ref=outcome_ref,
            task_state=task_state,
            task_state_version=task_state_version,
            released_at=released_at,
            close_succeeded=close_receipt.closed,
            provider_ref=close_receipt.provider_ref,
            execution_boundary=execution_boundary,
            close_execution_ref=close_receipt.execution_ref,
            provider_proof_ref=close_receipt.provider_proof_ref,
            provider_proof_digest=close_receipt.provider_proof_digest,
            close_error_type=close_receipt.error_type,
            close_error_message=close_receipt.error_message,
            commit_digest=f"sha256:{bare_digest}",
        )


@runtime_checkable
class SchedulerHandlerExecutionTransaction(Protocol):
    def scan_running_attempts(
        self,
        *,
        scheduler_ref: str,
        command_ref: str | None = None,
        limit: int = 100,
    ) -> tuple[SchedulerHandlerRecoveryCandidate, ...] | Awaitable[
        tuple[SchedulerHandlerRecoveryCandidate, ...]
    ]: ...

    def commit_reconciled_interruption(
        self,
        *,
        candidate: SchedulerHandlerRecoveryCandidate,
        reconciliation: SchedulerHandlerRecoveryReconciliation,
        task_before: SchedulerTask,
        occurred_at: str,
        actor_ref: str,
    ) -> SchedulerHandlerExecutionCommit | Awaitable[SchedulerHandlerExecutionCommit]: ...

    def commit_outcome(
        self,
        *,
        outcome: SchedulerHandlerExecutionOutcome[object],
        released_at: str,
    ) -> SchedulerHandlerExecutionCommit | Awaitable[SchedulerHandlerExecutionCommit]: ...


__all__ = [
    "SCHEMA",
    "SchedulerHandlerExecutionCommit",
    "SchedulerHandlerExecutionTransaction",
]
