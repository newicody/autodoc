from __future__ import annotations

from types import SimpleNamespace

import pytest

from context.git_exchange_server_plan_artifact_receiver import (
    GitExchangeServerPlanArtifactReceiver,
)
from contracts.git_artifact_exchange import build_git_exchange_artifact


def _plan():
    initial = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=3,
        role="copilot_initial",
        payload={"objective": "Prepare research", "expected_result": "Research plan", "resource_requirements": [], "candidate_components": [], "data_sources": ["server Issue"], "methods": ["review"], "proposed_steps": ["inspect sources"], "success_criteria": ["traceable evidence"]},
        created_at="2026-11-30T12:00:00Z",
    )
    payload = {
        "schema": "missipy.github.copilot_server_plan.v1",
        "server_issue_number": 108,
        "server_issue_url": "https://github.com/newicody/projects/issues/108",
        "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
        "responds_to_issue_number": 42,
        "cycle_ordinal": 3,
        "initial_artifact_digest": initial.payload_digest,
        "research_proposal": {"objective": "Prepare research", "expected_result": "Research plan", "resource_requirements": [], "candidate_components": [], "data_sources": ["server Issue"], "methods": ["review"], "proposed_steps": ["inspect sources"], "success_criteria": ["traceable evidence"]},
        "proposal_only": True,
        "execution_authorized": False,
        "trusted": False,
        "usable_as_authority": False,
    }
    return build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=3,
        role="copilot_server_plan",
        payload=payload,
        created_at="2026-11-30T12:05:00Z",
        predecessor_ref=initial.artifact_ref,
        predecessor_digest=initial.payload_digest,
    ).to_mapping()


@pytest.mark.asyncio
async def test_submits_bound_plan_to_scheduler_without_authorizing_execution():
    calls = []

    async def emit(event):
        calls.append(event)

    receiver = GitExchangeServerPlanArtifactReceiver(
        repository="newicody/projects",
        scheduler=SimpleNamespace(emit=emit),
    )
    artifact = _plan()
    await receiver(artifact)
    assert len(calls) == 1
    event = calls[0]
    assert event.type.name == "SCHEDULER_ROUTE_REQUEST"
    assert event.source == "git-exchange.copilot-server-plan"
    assert event.payload == artifact
    assert event.metadata["server_issue_number"] == 108
    assert event.metadata["proposal_only"] is True
    assert event.metadata["execution_authorized"] is False


@pytest.mark.asyncio
async def test_rejects_non_utc_timestamp_before_scheduler_submission():
    calls = []

    async def emit(event):
        calls.append(event)

    artifact = _plan()
    artifact["created_at"] = "2026-11-30T12:05:00"
    receiver = GitExchangeServerPlanArtifactReceiver(
        repository="newicody/projects",
        scheduler=SimpleNamespace(emit=emit),
    )
    with pytest.raises(ValueError, match="UTC"):
        await receiver(artifact)
    assert calls == []
