from __future__ import annotations

import pytest

from kernel.scheduler_handler_execution import (
    SchedulerHandlerRecoveryReconciliation,
    SchedulerHandlerRecoveryStatus,
)


def test_closed_provider_reconciliation_requires_durable_proof() -> None:
    with pytest.raises(TypeError, match="preuve durable"):
        SchedulerHandlerRecoveryReconciliation(
            attempt_ref="scheduler-attempt:attempt-1",
            provider_ref="provider:worker-1",
            execution_boundary="remote_service",
            status=SchedulerHandlerRecoveryStatus.CLOSED,
        )


def test_closed_provider_reconciliation_accepts_correlated_proof() -> None:
    result = SchedulerHandlerRecoveryReconciliation(
        attempt_ref="scheduler-attempt:attempt-1",
        provider_ref="provider:worker-1",
        execution_boundary="remote_service",
        status=SchedulerHandlerRecoveryStatus.CLOSED,
        provider_proof_ref="provider-closure:proof-1",
        provider_proof_digest="sha256:" + "a" * 64,
    )
    assert result.status is SchedulerHandlerRecoveryStatus.CLOSED
    assert result.provider_proof_ref == "provider-closure:proof-1"


@pytest.mark.parametrize(
    "status",
    (SchedulerHandlerRecoveryStatus.ACTIVE, SchedulerHandlerRecoveryStatus.UNKNOWN),
)
def test_non_closed_provider_reconciliation_cannot_claim_closure_proof(
    status: SchedulerHandlerRecoveryStatus,
) -> None:
    with pytest.raises(TypeError, match="seul un état CLOSED"):
        SchedulerHandlerRecoveryReconciliation(
            attempt_ref="scheduler-attempt:attempt-1",
            provider_ref="provider:worker-1",
            execution_boundary="remote_service",
            status=status,
            provider_proof_ref="provider-closure:proof-1",
            provider_proof_digest="sha256:" + "a" * 64,
        )


def test_unknown_execution_boundary_cannot_be_closed_without_provider_proof() -> None:
    with pytest.raises(TypeError, match="preuve durable"):
        SchedulerHandlerRecoveryReconciliation(
            attempt_ref="scheduler-attempt:attempt-1",
            provider_ref="provider:legacy",
            execution_boundary="unknown",
            status=SchedulerHandlerRecoveryStatus.CLOSED,
        )


def test_unknown_execution_boundary_cannot_be_closed_even_with_a_proof() -> None:
    with pytest.raises(TypeError, match="frontière unknown"):
        SchedulerHandlerRecoveryReconciliation(
            attempt_ref="scheduler-attempt:attempt-1",
            provider_ref="provider:legacy",
            execution_boundary="unknown",
            status=SchedulerHandlerRecoveryStatus.CLOSED,
            provider_proof_ref="provider-closure:proof-legacy",
            provider_proof_digest="sha256:" + "b" * 64,
        )
