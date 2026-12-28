from __future__ import annotations

from types import SimpleNamespace

import pytest

from context.git_exchange_artifact_watcher import GitExchangeServerPlanArtifactContext
from context.git_exchange_server_plan_project_intake_0287 import (
    GitExchangeServerPlanProjectIntake,
    GitExchangeServerPlanProjectIntakeError,
)
from context.github_issue_project_lineage_0288 import (
    GitHubIssueProjectLineage,
)
from contracts.git_artifact_exchange import build_git_exchange_artifact


def _context():
    initial = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=1,
        role="copilot_initial",
        payload={"objective": "Prepare research"},
        created_at="2026-12-01T10:00:00Z",
    ).to_mapping()
    proposal = {
        "objective": "Compare candidate solvers",
        "expected_result": "Evidence-based comparison",
        "resource_requirements": [],
        "candidate_components": [],
        "data_sources": ["ProjectV2 issue", "initial Copilot artifact"],
        "methods": ["parallel solver evaluation"],
        "proposed_steps": ["inventory solvers", "evaluate in parallel"],
        "success_criteria": ["traceable evidence"],
    }
    payload = {
        "schema": "missipy.github.copilot_server_plan.v1",
        "server_issue_number": 108,
        "server_issue_url": "https://github.com/newicody/projects/issues/108",
        "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
        "responds_to_issue_number": 42,
        "cycle_ordinal": 1,
        "initial_artifact_digest": initial["payload_digest"],
        "research_proposal": proposal,
        "proposal_only": True,
        "execution_authorized": False,
        "trusted": False,
        "usable_as_authority": False,
    }
    artifact = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=1,
        role="copilot_server_plan",
        payload=payload,
        created_at="2026-12-01T10:05:00Z",
        predecessor_ref=initial["artifact_ref"],
        predecessor_digest=initial["payload_digest"],
    ).to_mapping()
    return GitExchangeServerPlanArtifactContext(
        artifact=artifact,
        initial_artifact=initial,
        source_revision="git-commit:" + "a" * 40,
    )


def _lineage():
    return GitHubIssueProjectLineage(
        repository="newicody/projects",
        root_issue_ref="github-frame:newicody/projects/issues/41",
        cycle_ordinal=1,
        source_issue_ref="github-frame:newicody/projects/issues/42",
        result_issue_ref="github-frame:newicody/projects/issues/108",
        verified_issue_refs=(
            "github-frame:newicody/projects/issues/41",
            "github-frame:newicody/projects/issues/42",
            "github-frame:newicody/projects/issues/108",
        ),
    )


@pytest.mark.asyncio
async def test_persists_proposal_before_scheduler_route(monkeypatch):
    context = _context()
    calls = []
    persisted = []

    def persist(snapshot, *, authority_store):
        persisted.append((snapshot, authority_store))
        return SimpleNamespace(
            project_ref="research-project:" + "a" * 64,
            snapshot_ref="research-project-snapshot:" + "d" * 64,
            revision_ref="context-revision:" + "e" * 64,
        )

    async def emit(event):
        calls.append(event)

    monkeypatch.setattr(
        "context.git_exchange_server_plan_project_intake_0287.persist_research_project_snapshot",
        persist,
    )
    authority = SimpleNamespace(
        put_object=lambda _: None,
        get_object=lambda _: None,
        put_revision=lambda _: None,
        get_revision=lambda _: None,
    )
    intake = GitExchangeServerPlanProjectIntake(
        repository="newicody/projects",
        authority_store=authority,
        cell_access=SimpleNamespace(emit_event=emit),
        lineage_resolver=lambda _: _lineage(),
    )
    await intake(context)

    assert len(persisted) == 1
    snapshot, used_authority = persisted[0]
    assert used_authority is authority
    assert snapshot.root_issue_ref == "github-frame:newicody/projects/issues/41"
    assert snapshot.project_id is None
    assert snapshot.source_issue_ref == "github-frame:newicody/projects/issues/42"
    assert snapshot.result_issue_ref == "github-frame:newicody/projects/issues/108"
    assert snapshot.cycle_ordinal == 1
    assert snapshot.initial_artifact_digest == context.initial_artifact["payload_digest"]
    assert snapshot.source_revision == context.source_revision
    assert snapshot.approval_state == "proposed"
    assert len(calls) == 1
    assert calls[0].metadata["proposal_only"] is True
    assert calls[0].metadata["execution_authorized"] is False
    assert calls[0].payload["root_issue_ref"] == (
        "github-frame:newicody/projects/issues/41"
    )
    assert calls[0].payload["source_issue_ref"] == (
        "github-frame:newicody/projects/issues/42"
    )
    assert calls[0].payload["result_issue_ref"] == (
        "github-frame:newicody/projects/issues/108"
    )
    assert calls[0].payload["source_revision"] == context.source_revision
    assert calls[0].metadata["durable_project_ref"].startswith("research-project:")
    assert calls[0].metadata["durable_snapshot_ref"].startswith(
        "research-project-snapshot:"
    )
    assert calls[0].metadata["durable_revision_ref"].startswith(
        "context-revision:"
    )


@pytest.mark.asyncio
async def test_rejects_lineage_for_another_result_issue_before_persistence(monkeypatch):
    context = _context()
    lineage = _lineage()
    wrong_lineage = GitHubIssueProjectLineage(
        repository=lineage.repository,
        root_issue_ref=lineage.root_issue_ref,
        cycle_ordinal=lineage.cycle_ordinal,
        source_issue_ref=lineage.source_issue_ref,
        result_issue_ref="github-frame:newicody/projects/issues/999",
        verified_issue_refs=(
            lineage.root_issue_ref,
            lineage.source_issue_ref,
            "github-frame:newicody/projects/issues/999",
        ),
    )
    persisted = []

    def persist(snapshot, *, authority_store):
        persisted.append(snapshot)
        raise AssertionError("must not persist an unbound proposal")

    monkeypatch.setattr(
        "context.git_exchange_server_plan_project_intake_0287.persist_research_project_snapshot",
        persist,
    )
    async def emit(_event):
        raise AssertionError("must not route an unbound proposal")

    intake = GitExchangeServerPlanProjectIntake(
        repository="newicody/projects",
        authority_store=SimpleNamespace(
            put_object=lambda _: None,
            get_object=lambda _: None,
            put_revision=lambda _: None,
            get_revision=lambda _: None,
        ),
        cell_access=SimpleNamespace(emit_event=emit),
        lineage_resolver=lambda _: wrong_lineage,
    )
    with pytest.raises(
        GitExchangeServerPlanProjectIntakeError,
        match="does not match",
    ):
        await intake(context)
    assert persisted == []


@pytest.mark.asyncio
async def test_later_cycle_requires_verified_parent_revision():
    context = _context()
    artifact = dict(context.artifact)
    artifact["cycle_ordinal"] = 2
    # Rebuild a valid cycle-2 exchange and its initial predecessor chain.
    initial = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=2,
        role="copilot_initial",
        payload={"objective": "Continue research"},
        created_at="2026-12-02T10:00:00Z",
    ).to_mapping()
    plan_payload = dict(artifact["payload"])
    plan_payload["cycle_ordinal"] = 2
    plan_payload["initial_artifact_digest"] = initial["payload_digest"]
    plan = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=2,
        role="copilot_server_plan",
        payload=plan_payload,
        created_at="2026-12-02T10:05:00Z",
        predecessor_ref=initial["artifact_ref"],
        predecessor_digest=initial["payload_digest"],
    ).to_mapping()
    cycle_context = GitExchangeServerPlanArtifactContext(
        artifact=plan,
        initial_artifact=initial,
        source_revision=context.source_revision,
    )
    lineage = _lineage()
    later_lineage = GitHubIssueProjectLineage(
        repository=lineage.repository,
        root_issue_ref=lineage.root_issue_ref,
        cycle_ordinal=2,
        source_issue_ref=lineage.source_issue_ref,
        result_issue_ref=lineage.result_issue_ref,
        verified_issue_refs=lineage.verified_issue_refs,
        parent_revision_ref="context-revision:" + "f" * 64,
    )
    intake = GitExchangeServerPlanProjectIntake(
        repository="newicody/projects",
        authority_store=SimpleNamespace(
            put_object=lambda _: None,
            get_object=lambda _: None,
            put_revision=lambda _: None,
            get_revision=lambda _: None,
        ),
        cell_access=SimpleNamespace(emit_event=lambda _: None),
        lineage_resolver=lambda _: later_lineage,
    )
    with pytest.raises(
        GitExchangeServerPlanProjectIntakeError,
        match="not present in the SQL authority",
    ):
        await intake(cycle_context)
