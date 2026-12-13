from __future__ import annotations

from contracts.git_artifact_exchange import build_git_exchange_artifact_v2
from tools import publish_git_exchange_copilot_orientation as publisher
from tools.run_autodoc_copilot_orientation import build_orientation_candidate


def _context():
    return build_git_exchange_artifact_v2(
        repository="newicody/projects",
        root_issue_ref="github-frame:newicody/projects/issues/17",
        source_issue_ref="github-frame:newicody/projects/issues/17",
        result_issue_ref=None,
        cycle_ordinal=2,
        role="server_context",
        payload={"schema": "missipy.github.server_context.v1"},
        created_at="2026-12-13T00:00:00Z",
        lineage_proof={
            "schema": "missipy.github.issue_lineage_proof.v1",
            "verified_at": "2026-12-13T00:00:00Z",
            "source_ancestry": [],
            "result_parent": None,
        },
    ).to_mapping()


def _orientation():
    return {
        "problem_formulation": "Represent the system with a verifiable model.",
        "guiding_axis": "Build a traceable model around measured constraints.",
        "target_solution_form": "A modular model with independently verifiable outputs.",
        "architecture_elements": ["Model", "Evidence store"],
        "component_responsibilities": ["The model represents", "The store preserves"],
        "interaction_model": ["Evidence flows into the model"],
        "expected_deliverables": ["Model specification"],
        "success_criteria": ["Traceability"],
        "alternatives_and_tradeoffs": [],
        "open_questions": [],
    }


def test_publication_reloads_context_and_uses_fresh_live_lineage(monkeypatch):
    context = _context()
    candidate = build_orientation_candidate(
        server_context=context, orientation=_orientation(),
    )
    live_proof = {
        "schema": "missipy.github.issue_lineage_proof.v1",
        "verified_at": "2026-12-13T01:00:00Z",
        "source_ancestry": [],
        "result_parent": None,
    }
    published = {}

    monkeypatch.setattr(
        publisher, "_read_server_context", lambda **_kwargs: context,
    )
    monkeypatch.setattr(
        publisher, "_resolve_lineage",
        lambda *_args: (17, [], live_proof),
    )

    def capture(*, repository, branch, envelope, run_process):
        published.update(envelope)
        return {
            "valid": True,
            "status": "created",
            "artifact_ref": envelope["artifact_ref"],
            "artifact_path": envelope["artifact_path"],
            "payload_digest": envelope["payload_digest"],
        }

    monkeypatch.setattr(publisher, "_publish_envelope", capture)
    receipt = publisher.publish_candidate(
        candidate, repository="newicody/projects", branch="master",
    )
    assert receipt["valid"] is True
    assert published["role"] == "copilot_orientation"
    assert published["lineage_proof"] == live_proof
    assert published["predecessor_ref"] == context["artifact_ref"]
    assert published["predecessor_digest"] == context["payload_digest"]


def test_publication_rejects_live_root_drift(monkeypatch):
    context = _context()
    candidate = build_orientation_candidate(
        server_context=context, orientation=_orientation(),
    )
    monkeypatch.setattr(
        publisher, "_read_server_context", lambda **_kwargs: context,
    )
    monkeypatch.setattr(
        publisher, "_resolve_lineage",
        lambda *_args: (18, [], context["lineage_proof"]),
    )
    try:
        publisher.publish_candidate(
            candidate, repository="newicody/projects", branch="master",
        )
    except ValueError as exc:
        assert "live GitHub Issue ancestry" in str(exc)
    else:
        raise AssertionError("live root drift was accepted")
