from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest

import context.github_research_love_canonical_ready_task_binding_0287 as binding_module
from context.github_research_love_canonical_ready_task_binding_0287 import (
    GitHubResearchLoveCanonicalReadyTaskBindingError,
    GitHubResearchLoveCanonicalReadyTaskExecutionInputProvider,
)
from kernel.linux_process_identity import LinuxProcessIdentity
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
        execution_boundary="remote_service",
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
    object.__setattr__(
        provider,
        "utc_now",
        lambda: "2026-12-20T08:00:00Z",
    )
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


def _in_process_candidate() -> SchedulerHandlerRecoveryCandidate:
    return replace(
        _candidate(),
        execution_boundary="in_process",
        scheduler_process_boot_id="boot-before",
        scheduler_process_pid=4321,
        scheduler_process_start_time_ticks=987654,
    )


def test_in_process_recovery_returns_active_while_recorded_incarnation_is_alive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        binding_module,
        "linux_process_identity_is_alive",
        lambda identity: True,
    )

    result = asyncio.run(
        _provider(object()).reconcile_running_attempt(
            candidate=_in_process_candidate()
        )
    )

    assert result.status is SchedulerHandlerRecoveryStatus.ACTIVE
    assert result.provider_proof_ref == ""
    assert result.provider_proof_digest == ""


def test_in_process_recovery_stays_unknown_when_kernel_evidence_is_ambiguous(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        binding_module,
        "linux_process_identity_is_alive",
        lambda identity: None,
    )

    result = asyncio.run(
        _provider(object()).reconcile_running_attempt(
            candidate=_in_process_candidate()
        )
    )

    assert result.status is SchedulerHandlerRecoveryStatus.UNKNOWN
    assert result.provider_proof_ref == ""


def test_in_process_recovery_requires_identity_for_legacy_attempts() -> None:
    candidate = replace(_candidate(), execution_boundary="in_process")

    result = asyncio.run(
        _provider(object()).reconcile_running_attempt(candidate=candidate)
    )

    assert result.status is SchedulerHandlerRecoveryStatus.UNKNOWN
    assert result.provider_proof_ref == ""


def test_in_process_recovery_emits_proof_only_after_kernel_proves_disappearance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed_identity = LinuxProcessIdentity(
        boot_id="boot-after",
        pid=7654,
        start_time_ticks=112233,
    )
    monkeypatch.setattr(
        binding_module,
        "linux_process_identity_is_alive",
        lambda identity: False,
    )
    monkeypatch.setattr(
        binding_module,
        "capture_linux_process_identity",
        lambda: observed_identity,
    )

    candidate = _in_process_candidate()
    result = asyncio.run(
        _provider(object()).reconcile_running_attempt(candidate=candidate)
    )

    assert result.status is SchedulerHandlerRecoveryStatus.CLOSED
    assert result.attempt_ref == candidate.attempt_ref
    assert result.provider_ref == candidate.provider_ref
    assert result.execution_boundary == candidate.execution_boundary
    assert result.provider_proof_ref.startswith(
        "provider-closure:scheduler-process-"
    )
    assert result.provider_proof_digest.startswith("sha256:")
    assert len(result.provider_proof_digest.removeprefix("sha256:")) == 64


def test_recovery_candidate_rejects_boolean_process_identity_fields() -> None:
    with pytest.raises(TypeError, match="scheduler_process_pid"):
        replace(_in_process_candidate(), scheduler_process_pid=False)


def test_in_process_recovery_does_not_close_when_observer_identity_is_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        binding_module,
        "linux_process_identity_is_alive",
        lambda identity: False,
    )

    def unavailable_identity():
        raise RuntimeError("procfs unavailable")

    monkeypatch.setattr(
        binding_module,
        "capture_linux_process_identity",
        unavailable_identity,
    )
    result = asyncio.run(
        _provider(object()).reconcile_running_attempt(
            candidate=_in_process_candidate()
        )
    )

    assert result.status is SchedulerHandlerRecoveryStatus.UNKNOWN
    assert result.provider_proof_ref == ""


