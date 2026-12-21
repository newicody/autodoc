from __future__ import annotations

from types import SimpleNamespace

import pytest

from contracts.event import EventType

from context.git_exchange_server_plan_artifact_receiver import (
    GitExchangeServerPlanArtifactReceiver,
)
from contracts.git_artifact_exchange import (
    LINEAGE_PROOF_SCHEMA,
    build_git_exchange_artifact,
    build_git_exchange_artifact_v2,
)
from tools.run_autodoc_copilot_orientation import build_orientation_envelope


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
    await receiver(
        artifact,
        durable_project_ref="research-project:" + "a" * 64,
        durable_snapshot_ref="research-project-snapshot:" + "b" * 64,
        durable_revision_ref="context-revision:" + "c" * 64,
        root_issue_ref="github-frame:newicody/projects/issues/42",
        source_issue_ref="github-frame:newicody/projects/issues/42",
        result_issue_ref="github-frame:newicody/projects/issues/108",
        source_revision="git-commit:" + "d" * 40,
    )
    assert len(calls) == 1
    event = calls[0]
    assert event.type is EventType.SCHEDULER_RESEARCH_PROPOSAL
    assert event.source == "git-exchange.copilot-server-plan"
    assert event.payload["schema"] == "missipy.scheduler.research_proposal.v1"
    assert event.payload["artifact_ref"] == artifact["artifact_ref"]
    assert event.payload["payload_digest"] == artifact["payload_digest"]
    assert event.payload["durable_snapshot_ref"].startswith(
        "research-project-snapshot:"
    )
    assert "research_proposal" not in event.payload
    assert event.metadata["proposal_only"] is True
    assert event.metadata["execution_authorized"] is False


@pytest.mark.asyncio
async def test_rejects_proposal_without_durable_sql_references():
    calls = []

    async def emit(event):
        calls.append(event)

    receiver = GitExchangeServerPlanArtifactReceiver(
        repository="newicody/projects",
        scheduler=SimpleNamespace(emit=emit),
    )
    with pytest.raises(ValueError, match="SQL persistence"):
        await receiver(_plan())
    assert calls == []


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
        await receiver(
            artifact,
            durable_project_ref="research-project:" + "a" * 64,
            durable_snapshot_ref="research-project-snapshot:" + "b" * 64,
            durable_revision_ref="context-revision:" + "c" * 64,
            root_issue_ref="github-frame:newicody/projects/issues/42",
            source_issue_ref="github-frame:newicody/projects/issues/42",
            result_issue_ref="github-frame:newicody/projects/issues/108",
            source_revision="git-commit:" + "d" * 40,
        )
    assert calls == []


@pytest.mark.asyncio
async def test_submits_canonical_orientation_to_scheduler_as_non_authoritative_proposal():
    proof = {
        "schema": LINEAGE_PROOF_SCHEMA,
        "verified_at": "2026-11-30T12:00:00Z",
        "source_ancestry": [],
        "result_parent": {
            "parent_issue_ref": "github-frame:newicody/projects/issues/42",
            "child_issue_ref": "github-frame:newicody/projects/issues/108",
            "verification_endpoint": "/repos/newicody/projects/issues/108/parent",
            "observed_at": "2026-11-30T12:00:00Z",
        },
    }
    context = build_git_exchange_artifact_v2(
        repository="newicody/projects",
        root_issue_ref="github-frame:newicody/projects/issues/42",
        source_issue_ref="github-frame:newicody/projects/issues/42",
        result_issue_ref="github-frame:newicody/projects/issues/108",
        cycle_ordinal=3,
        role="server_context",
        payload={
            "schema": "missipy.github.server_context.v1",
            "request": {
                "initial_artifact_ref": "git-artifact:newicody/projects:autodoc/exchanges/issues/42/cycles/3/copilot-initial.json",
                "initial_payload_digest": "a" * 64,
            },
        },
        created_at="2026-11-30T12:00:00Z",
        lineage_proof=proof,
    ).to_mapping()
    orientation = {
        "problem_formulation": "Model the measured system.",
        "guiding_axis": "Build a reproducible model.",
        "target_solution_form": "A modular model.",
        "architecture_elements": ["Model", "Evidence store"],
        "component_responsibilities": ["Model", "Evidence"],
        "interaction_model": ["Evidence informs model"],
        "expected_deliverables": ["Model specification"],
        "success_criteria": ["Traceability"],
        "laboratory_candidates": ["Candidate laboratory"],
        "specialist_roles": ["Independent validator"],
        "capability_requirements": ["Reproducible validation"],
        "alternatives_and_tradeoffs": [],
        "open_questions": [],
    }
    artifact = build_orientation_envelope(
        server_context=context,
        orientation=orientation,
        created_at="2026-11-30T12:05:00Z",
    )
    calls = []

    async def emit(event):
        calls.append(event)

    receiver = GitExchangeServerPlanArtifactReceiver(
        repository="newicody/projects",
        scheduler=SimpleNamespace(emit=emit),
    )
    await receiver(
        artifact,
        durable_project_ref="research-project:" + "e" * 64,
        durable_snapshot_ref="research-project-snapshot:" + "f" * 64,
        durable_revision_ref="context-revision:" + "1" * 64,
        root_issue_ref="github-frame:newicody/projects/issues/42",
        source_issue_ref="github-frame:newicody/projects/issues/42",
        result_issue_ref="github-frame:newicody/projects/issues/108",
        source_revision="git-commit:" + "2" * 40,
        durable_love_intake_ref="github-research-intake:" + "3" * 24,
        durable_love_intake_revision_ref="context-revision:github-research-intake-" + "4" * 20,
        love_study_ref="love-study:github-" + "3" * 24,
        specialist_task_ref="specialist-task:" + "5" * 24,
        laboratory_visit_ref="laboratory-visit:github-research-" + "3" * 24,
        source_proposal_ref="copilot-proposal:" + "6" * 64,
    )

    assert len(calls) == 1
    event = calls[0]
    assert event.type is EventType.SCHEDULER_RESEARCH_PROPOSAL
    assert event.source == "git-exchange.copilot-orientation"
    assert event.payload["role"] == "copilot_orientation"
    assert event.payload["artifact_ref"] == artifact["artifact_ref"]
    assert event.payload["durable_love_intake_ref"].startswith("github-research-intake:")
    assert event.payload["specialist_task_ref"].startswith("specialist-task:")
    assert event.payload["source_proposal_ref"] == "copilot-proposal:" + "6" * 64
    assert event.metadata["source_proposal_ref"] == "copilot-proposal:" + "6" * 64
    assert event.metadata["proposal_only"] is True
    assert event.metadata["execution_authorized"] is False
