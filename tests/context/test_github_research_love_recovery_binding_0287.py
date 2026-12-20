from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from context.github_research_love_canonical_ready_task_binding_0287 import (
    GitHubResearchLoveCanonicalReadyTaskExecutionInputProvider,
    GitHubResearchLoveCanonicalReadyTaskBindingError,
)
from kernel.scheduler_handler_execution import (
    SchedulerHandlerRecoveryCandidate,
    SchedulerHandlerRecoveryReconciliation,
    SchedulerHandlerRecoveryStatus,
)


def _candidate() -> SchedulerHandlerRecoveryCandidate:
    return SchedulerHandlerRecoveryCandidate(
        launch_transaction_ref="scheduler-launch-transaction:launch-1",
        scheduler_ref="scheduler:owner",
        command_ref="scheduler-command:command-1",
        task_ref="scheduler-task:task-1",
        attempt_ref="scheduler-attempt:attempt-1",
        reservation_ref="scheduler-reservation:reservation-1",
        provider_ref="provider:worker-1",
        execution_boundary="remote-service",
        attempt_number=1,
        handler_ref="handler:research",
        capability_ref="capability:research",
        contract_version=1,
        started_at="2026-12-20T00:00:00Z",
        deadline_at="2026-12-20T00:05:00Z",
        attempt_state="running",
        task_state="running",
        task_state_version=2,
        task_digest="sha256:" + "a" * 64,
        reservation_status="active",
        command_state="running",
        claimed_by="scheduler:owner",
    )


def _provider(
    closer: object,
) -> GitHubResearchLoveCanonicalReadyTaskExecutionInputProvider:
    provider = object.__new__(
        GitHubResearchLoveCanonicalReadyTaskExecutionInputProvider
    )
    object.__setattr__(provider, "closer", closer)
    return provider


def test_missing_provider_reconciler_is_unknown_not_closed() -> None:
    result = asyncio.run(
        _provider(object()).reconcile_running_attempt(candidate=_candidate())
    )
    assert result.status is SchedulerHandlerRecoveryStatus.UNKNOWN
    assert result.provider_proof_ref == ""


def test_provider_reconciliation_must_match_candidate_identity() -> None:
    class Closer:
        async def reconcile(self, *, candidate: SchedulerHandlerRecoveryCandidate):
            return SchedulerHandlerRecoveryReconciliation(
                attempt_ref="scheduler-attempt:other",
                provider_ref=candidate.provider_ref,
                execution_boundary=candidate.execution_boundary,
                status=SchedulerHandlerRecoveryStatus.ACTIVE,
            )

    with pytest.raises(
        GitHubResearchLoveCanonicalReadyTaskBindingError,
        match="ne correspond pas",
    ):
        asyncio.run(
            _provider(Closer()).reconcile_running_attempt(candidate=_candidate())
        )


def test_provider_closed_reconciliation_requires_correlated_durable_proof() -> None:
    class Closer:
        async def reconcile(self, *, candidate: SchedulerHandlerRecoveryCandidate):
            return SchedulerHandlerRecoveryReconciliation(
                attempt_ref=candidate.attempt_ref,
                provider_ref=candidate.provider_ref,
                execution_boundary=candidate.execution_boundary,
                status=SchedulerHandlerRecoveryStatus.CLOSED,
                provider_proof_ref="provider-closure:proof-1",
                provider_proof_digest="sha256:" + "b" * 64,
            )

    result = asyncio.run(
        _provider(Closer()).reconcile_running_attempt(candidate=_candidate())
    )
    assert result.status is SchedulerHandlerRecoveryStatus.CLOSED
    assert result.provider_proof_ref == "provider-closure:proof-1"
