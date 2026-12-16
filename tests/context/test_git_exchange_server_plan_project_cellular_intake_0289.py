from __future__ import annotations

import asyncio
from collections.abc import Mapping

from context.git_exchange_artifact_watcher import (
    GitExchangeCopilotOrientationArtifactContext,
    GitExchangeServerPlanArtifactContext,
)
from context.git_exchange_server_plan_project_cellular_intake_0289 import (
    GitExchangeServerPlanProjectCellularIntake,
)
from contracts.git_artifact_exchange import (
    LINEAGE_PROOF_SCHEMA,
    build_git_exchange_artifact,
    build_git_exchange_artifact_v2,
)
from tools.run_autodoc_copilot_orientation import build_orientation_envelope


class _Scheduler:
    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}

    async def request_cell(
        self,
        _destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
    ) -> dict[str, object]:
        del timeout, metadata
        operation = str(payload["operation"])
        arguments = payload["arguments"]
        assert isinstance(arguments, Mapping)
        if operation.endswith(".get"):
            objects = operation == "context.object.get"
            collection = self.objects if objects else self.revisions
            key = "object_ref" if objects else "revision_ref"
            result = {
                "object" if objects else "revision":
                    collection.get(str(arguments[key]))
            }
        else:
            objects = operation == "context.object.put"
            collection = self.objects if objects else self.revisions
            key = "object_ref" if objects else "revision_ref"
            entity_ref = str(arguments[key])
            existing = collection.get(entity_ref)
            collection.setdefault(entity_ref, dict(arguments))
            result = {
                "entity_ref": entity_ref,
                "inserted": existing is None,
                "idempotent_replay": existing is not None,
            }
        return {
            "ok": True,
            "kind": "postgresql.result",
            "schema": "missipy.postgresql.result-envelope.v1",
            "operation": operation,
            "result": result,
        }


class _LineageResolver:
    def resolve_issue_root(self, issue_number: int):
        roots = {
            42: (41, (42, 41)),
            108: (41, (108, 41)),
        }
        return roots[issue_number]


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
    plan_payload = {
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
    plan = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=1,
        role="copilot_server_plan",
        payload=plan_payload,
        created_at="2026-12-01T10:05:00Z",
        predecessor_ref=initial["artifact_ref"],
        predecessor_digest=initial["payload_digest"],
    ).to_mapping()
    return GitExchangeServerPlanArtifactContext(
        artifact=plan,
        initial_artifact=initial,
        source_revision="git-commit:" + "a" * 40,
    )


def test_cellular_intake_persists_issue_first_snapshot_before_receiver() -> None:
    scheduler = _Scheduler()
    received = []

    async def receiver(artifact, **references):
        received.append((artifact, references))

    intake = GitExchangeServerPlanProjectCellularIntake(
        repository="newicody/projects",
        scheduler=scheduler,
        lineage_resolver=_LineageResolver(),
        receiver=receiver,
    )

    asyncio.run(intake(_context()))

    snapshots = [
        item for item in scheduler.objects.values()
        if item.get("object_kind") == "research_project_snapshot"
    ]
    assert len(snapshots) == 1
    assert snapshots[0]["metadata"]["project_ref"].startswith("research-project:")
    assert snapshots[0]["metadata"]["execution_authorized"] is False
    assert len(scheduler.revisions) == 1
    assert len(received) == 1
    assert received[0][1]["durable_project_ref"].startswith("research-project:")
    assert received[0][1]["durable_snapshot_ref"].startswith(
        "research-project-snapshot:"
    )


def test_cellular_intake_rejects_result_issue_outside_source_root() -> None:
    class _WrongRootResolver:
        def resolve_issue_root(self, issue_number: int):
            return (41, (42, 41)) if issue_number == 42 else (99, (108, 99))

    scheduler = _Scheduler()
    intake = GitExchangeServerPlanProjectCellularIntake(
        repository="newicody/projects",
        scheduler=scheduler,
        lineage_resolver=_WrongRootResolver(),
        receiver=lambda *_args, **_kwargs: None,
    )

    try:
        asyncio.run(intake(_context()))
    except ValueError as exc:
        assert "shared verified root" in str(exc)
    else:
        raise AssertionError("cross-root server plan must be rejected")
    assert scheduler.objects == {}
    assert scheduler.revisions == {}


def _orientation_context():
    initial = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=1,
        role="copilot_initial",
        payload={"objective": "Prepare research"},
        created_at="2026-12-01T10:00:00Z",
    ).to_mapping()
    result_parent = {
        "parent_issue_ref": "github-frame:newicody/projects/issues/41",
        "child_issue_ref": "github-frame:newicody/projects/issues/108",
        "verification_endpoint": "/repos/newicody/projects/issues/108/parent",
        "observed_at": "2026-12-01T10:05:00Z",
    }
    proof = {
        "schema": LINEAGE_PROOF_SCHEMA,
        "verified_at": "2026-12-01T10:05:00Z",
        "source_ancestry": [{
            "parent_issue_ref": "github-frame:newicody/projects/issues/41",
            "child_issue_ref": "github-frame:newicody/projects/issues/42",
            "verification_endpoint": "/repos/newicody/projects/issues/42/parent",
            "observed_at": "2026-12-01T10:05:00Z",
        }],
        "result_parent": result_parent,
    }
    server_context = build_git_exchange_artifact_v2(
        repository="newicody/projects",
        root_issue_ref="github-frame:newicody/projects/issues/41",
        source_issue_ref="github-frame:newicody/projects/issues/42",
        result_issue_ref="github-frame:newicody/projects/issues/108",
        cycle_ordinal=1,
        role="server_context",
        payload={
            "schema": "missipy.github.server_context.v1",
            "request": {
                "initial_artifact_ref": initial["artifact_ref"],
                "initial_payload_digest": initial["payload_digest"],
            },
            "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
            "server_issue_number": 108,
            "server_issue_url": "https://github.com/newicody/projects/issues/108",
        },
        created_at="2026-12-01T10:05:00Z",
        lineage_proof=proof,
    ).to_mapping()
    orientation = {
        "problem_formulation": "Represent the system with measured constraints.",
        "guiding_axis": "Build a traceable model.",
        "target_solution_form": "A modular validated model.",
        "architecture_elements": ["Model", "Evidence store"],
        "component_responsibilities": ["Model", "Evidence"],
        "interaction_model": ["Evidence informs model"],
        "expected_deliverables": ["Model specification"],
        "success_criteria": ["Traceability"],
        "laboratory_candidates": ["Laboratory A, availability to be checked"],
        "specialist_roles": ["Independent validator"],
        "capability_requirements": ["Reproducible validation"],
        "alternatives_and_tradeoffs": [],
        "open_questions": [],
    }
    artifact = build_orientation_envelope(
        server_context=server_context,
        orientation=orientation,
        created_at="2026-12-01T10:10:00Z",
    )
    return initial, server_context, artifact


def test_missing_server_result_issue_reports_canonical_artifact_identity():
    _initial, server_context, artifact = _orientation_context()
    invalid_context = dict(server_context)
    invalid_context["result_issue_ref"] = None
    invalid_context["lineage_proof"] = {
        **server_context["lineage_proof"],
        "result_parent": None,
    }
    invalid_artifact = dict(artifact)
    invalid_artifact["result_issue_ref"] = None
    invalid_artifact["lineage_proof"] = {
        **artifact["lineage_proof"],
        "result_parent": None,
    }
    intake = GitExchangeServerPlanProjectCellularIntake(
        repository="newicody/projects",
        scheduler=_Scheduler(),
        lineage_resolver=_LineageResolver(),
        receiver=lambda *_args, **_kwargs: None,
    )
    context = GitExchangeCopilotOrientationArtifactContext(
        artifact=invalid_artifact,
        server_context=invalid_context,
        source_revision="git-commit:" + "b" * 40,
    )

    try:
        asyncio.run(intake.accept_orientation(context))
    except ValueError as exc:
        message = str(exc)
        assert "canonical Copilot orientation" in message
        assert "copilot-orientation.json" in message
        assert "result_issue_ref=None" in message
        assert "server_context_result_issue_ref=None" in message
    else:
        raise AssertionError("orientation without a server response Issue must fail")


def test_canonical_orientation_is_retrieved_and_persisted_before_scheduler_proposal():
    _initial, server_context, artifact = _orientation_context()
    scheduler = _Scheduler()
    received = []

    async def receiver(received_artifact, **references):
        received.append((received_artifact, references))

    intake = GitExchangeServerPlanProjectCellularIntake(
        repository="newicody/projects",
        scheduler=scheduler,
        lineage_resolver=_LineageResolver(),
        receiver=receiver,
    )
    context = GitExchangeCopilotOrientationArtifactContext(
        artifact=artifact,
        server_context=server_context,
        source_revision="git-commit:" + "b" * 40,
    )

    asyncio.run(intake.accept_orientation(context))

    snapshots = [
        item for item in scheduler.objects.values()
        if item.get("object_kind") == "research_project_snapshot"
    ]
    assert len(snapshots) == 1
    assert snapshots[0]["metadata"]["source_issue_ref"] == (
        "github-frame:newicody/projects/issues/42"
    )
    assert snapshots[0]["metadata"]["result_issue_ref"] == (
        "github-frame:newicody/projects/issues/108"
    )
    assert snapshots[0]["metadata"]["copilot_artifact_ref"] == artifact["artifact_ref"]
    assert snapshots[0]["metadata"]["execution_authorized"] is False
    assert len(scheduler.revisions) == 1
    assert received[0][0] == artifact
    assert received[0][1]["durable_project_ref"].startswith("research-project:")
