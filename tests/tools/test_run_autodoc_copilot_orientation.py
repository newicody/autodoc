from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from contracts.copilot_orientation_candidate import (
    validate_copilot_orientation_candidate,
)
from contracts.git_artifact_exchange import (
    build_git_exchange_artifact_v2,
    canonical_payload_digest,
    validate_git_exchange_artifact_v2,
)
from tools import run_autodoc_copilot_orientation as producer


def _server_context():
    proof = {
        "schema": "missipy.github.issue_lineage_proof.v1",
        "verified_at": "2026-12-13T00:00:00Z",
        "source_ancestry": [],
        "result_parent": None,
    }
    return build_git_exchange_artifact_v2(
        repository="newicody/projects",
        root_issue_ref="github-frame:newicody/projects/issues/17",
        source_issue_ref="github-frame:newicody/projects/issues/17",
        result_issue_ref=None,
        cycle_ordinal=2,
        role="server_context",
        payload={
            "schema": "missipy.github.server_context.v1",
            "request": {"objective": "Study a physical system"},
            "scheduler_component_snapshots": [],
            "scientific_framing_assessment": {},
            "authority": {
                "context_source": "scheduler_and_registered_components",
                "copilot_is_authority": False,
                "execution_authorized": False,
            },
        },
        created_at="2026-12-13T00:00:00Z",
        lineage_proof=proof,
    ).to_mapping()


def _orientation():
    return {
        "problem_formulation": "Represent the system with a verifiable model.",
        "guiding_axis": "Build a traceable model around measured constraints.",
        "target_solution_form": "A modular model with independently verifiable outputs.",
        "architecture_elements": ["Model", "Evidence store", "Validation surface"],
        "component_responsibilities": ["The model represents", "The store preserves evidence"],
        "interaction_model": ["Evidence flows into the model", "Validation consumes model outputs"],
        "expected_deliverables": ["Model specification", "Evidence report"],
        "success_criteria": ["Traceability", "Reproducible validation"],
        "laboratory_candidates": ["Candidate laboratory, subject to live availability"],
        "specialist_roles": ["independent validator"],
        "capability_requirements": ["reproducible validation"],
        "alternatives_and_tradeoffs": ["Compare a reduced model with a full model"],
        "open_questions": ["Some operating constraints remain unknown"],
    }


def test_extract_accepts_exact_orientation_object():
    assert producer._extract(json.dumps(_orientation())) == _orientation()


def test_extract_accepts_copilot_jsonl_assistant_message():
    event = {
        "type": "assistant.message",
        "data": {"content": json.dumps(_orientation())},
    }
    stdout = "\n".join(
        [
            json.dumps({"type": "session.start"}),
            json.dumps(event),
            json.dumps({"type": "session.complete"}),
        ]
    )
    assert producer._extract(stdout) == _orientation()


def test_extract_ignores_non_assistant_jsonl_events():
    stdout = "\n".join(
        [
            json.dumps(
                {"type": "tool.result", "data": {"content": json.dumps(_orientation())}}
            ),
            json.dumps({"type": "session.complete"}),
        ]
    )
    with pytest.raises(ValueError, match="exact research-orientation"):
        producer._extract(stdout)


def test_extract_rejects_execution_plan_shape():
    with pytest.raises(ValueError, match="exact research-orientation"):
        producer._extract(json.dumps({"objective": "x", "proposed_steps": ["run"]}))


def test_extract_rejects_empty_required_sections():
    orientation = _orientation()
    orientation["interaction_model"] = []
    with pytest.raises(ValueError, match="interaction_model must not be empty"):
        producer._extract(json.dumps(orientation))


def test_build_orientation_envelope_links_exact_server_context_digest():
    context = _server_context()
    envelope = producer.build_orientation_envelope(
        server_context=context,
        orientation=_orientation(),
        created_at="2026-12-13T00:01:00Z",
    )
    validate_git_exchange_artifact_v2(envelope)
    assert envelope["role"] == "copilot_orientation"
    assert envelope["root_issue_ref"] == context["root_issue_ref"]
    assert envelope["source_issue_ref"] == context["source_issue_ref"]
    assert envelope["lineage_proof"] == context["lineage_proof"]
    assert envelope["predecessor_ref"] == context["artifact_ref"]
    assert envelope["predecessor_digest"] == context["payload_digest"]
    assert envelope["payload"]["server_context_artifact_ref"] == context["artifact_ref"]
    assert envelope["payload"]["server_context_digest"] == context["payload_digest"]
    assert envelope["payload"]["proposal_only"] is True
    assert envelope["payload"]["execution_authorized"] is False
    assert envelope["payload"]["trusted"] is False


def test_build_orientation_rejects_non_context_predecessor():
    context = _server_context()
    context["role"] = "copilot_orientation"
    with pytest.raises(ValueError, match="predecessor must be server_context"):
        producer.build_orientation_envelope(
            server_context=context,
            orientation=_orientation(),
        )


def test_build_orientation_rejects_context_with_invalid_payload_schema():
    context = _server_context()
    context["payload"]["schema"] = "unexpected"
    context["payload_digest"] = canonical_payload_digest(context["payload"])
    with pytest.raises(ValueError, match="server_context payload schema"):
        producer.build_orientation_envelope(
            server_context=context,
            orientation=_orientation(),
        )


def test_main_writes_validated_orientation_envelope(tmp_path, monkeypatch):
    context = _server_context()
    context_path = tmp_path / "server-context.json"
    context_path.write_text(json.dumps(context), encoding="utf-8")
    output_path = tmp_path / "copilot-orientation.json"

    class Completed:
        returncode = 0
        stdout = json.dumps(_orientation())
        stderr = ""

    monkeypatch.setattr(producer.subprocess, "run", lambda *_args, **_kwargs: Completed())
    assert producer.main([
        "--repository", "newicody/projects",
        "--server-context-envelope", str(context_path),
        "--output", str(output_path),
    ]) == 0
    candidate = json.loads(output_path.read_text(encoding="utf-8"))
    validate_copilot_orientation_candidate(
        candidate, repository="newicody/projects",
    )
    assert candidate["server_context_digest"] == context["payload_digest"]
    assert candidate["server_context_artifact_ref"] == context["artifact_ref"]
    assert candidate["proposal_only"] is True
    assert candidate["execution_authorized"] is False


def test_main_requires_and_includes_server_response_issue_when_context_references_it(
    tmp_path, monkeypatch,
):
    context = build_git_exchange_artifact_v2(
        repository="newicody/projects",
        root_issue_ref="github-frame:newicody/projects/issues/17",
        source_issue_ref="github-frame:newicody/projects/issues/17",
        result_issue_ref="github-frame:newicody/projects/issues/18",
        cycle_ordinal=2,
        role="server_context",
        payload={
            "schema": "missipy.github.server_context.v1",
            "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
            "request": {"objective": "Study a physical system"},
        },
        created_at="2026-12-13T00:00:00Z",
        lineage_proof={
            "schema": "missipy.github.issue_lineage_proof.v1",
            "verified_at": "2026-12-13T00:00:00Z",
            "source_ancestry": [],
            "result_parent": {
                "parent_issue_ref": "github-frame:newicody/projects/issues/17",
                "child_issue_ref": "github-frame:newicody/projects/issues/18",
                "verification_endpoint": "/repos/newicody/projects/issues/18/parent",
                "observed_at": "2026-12-13T00:00:00Z",
            },
        },
    ).to_mapping()
    context_path = tmp_path / "server-context.json"
    context_path.write_text(json.dumps(context), encoding="utf-8")
    issue_path = tmp_path / "server-issue.json"
    issue_path.write_text(json.dumps({
        "number": 18,
        "html_url": "https://github.com/newicody/projects/issues/18",
        "title": "Server response",
        "body": "Observed server state <!-- autodoc:server-result:0123456789abcdef01234567 -->",
    }), encoding="utf-8")
    output_path = tmp_path / "candidate.json"
    calls = []

    class Completed:
        returncode = 0
        stdout = json.dumps(_orientation())
        stderr = ""

    call_kwargs = {}

    def run(command, **kwargs):
        calls.append(command)
        call_kwargs.update(kwargs)
        return Completed()

    monkeypatch.setattr(producer.subprocess, "run", run)
    monkeypatch.setattr(
        producer,
        "load_application_configuration",
        lambda _root=None: SimpleNamespace(
            paths={"copilot_executable": "copilot-configured"},
            config={"github_copilot_cli": {"runtime": {"timeout_seconds": "73"}}},
        ),
    )
    assert producer.main([
        "--repository", "newicody/projects",
        "--server-context-envelope", str(context_path),
        "--server-issue-envelope", str(issue_path),
        "--output", str(output_path),
    ]) == 0
    assert calls[0][0] == "copilot-configured"
    assert call_kwargs["timeout"] == 73
    assert "Observed server state" in calls[0][2]
    assert "prioritize the verified structured context" in calls[0][2]
    assert "laboratory_candidates" in calls[0][2]
    candidate = json.loads(output_path.read_text(encoding="utf-8"))
    assert candidate["server_context_digest"] == context["payload_digest"]


def test_main_rejects_context_with_result_issue_when_issue_file_is_missing(tmp_path):
    context = build_git_exchange_artifact_v2(
        repository="newicody/projects",
        root_issue_ref="github-frame:newicody/projects/issues/17",
        source_issue_ref="github-frame:newicody/projects/issues/17",
        result_issue_ref="github-frame:newicody/projects/issues/18",
        cycle_ordinal=2,
        role="server_context",
        payload={
            "schema": "missipy.github.server_context.v1",
            "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
        },
        created_at="2026-12-13T00:00:00Z",
        lineage_proof={
            "schema": "missipy.github.issue_lineage_proof.v1",
            "verified_at": "2026-12-13T00:00:00Z",
            "source_ancestry": [],
            "result_parent": {
                "parent_issue_ref": "github-frame:newicody/projects/issues/17",
                "child_issue_ref": "github-frame:newicody/projects/issues/18",
                "verification_endpoint": "/repos/newicody/projects/issues/18/parent",
                "observed_at": "2026-12-13T00:00:00Z",
            },
        },
    ).to_mapping()
    context_path = tmp_path / "server-context.json"
    context_path.write_text(json.dumps(context), encoding="utf-8")
    with pytest.raises(ValueError, match="server response Issue is required"):
        producer.main([
            "--repository", "newicody/projects",
            "--server-context-envelope", str(context_path),
            "--output", str(tmp_path / "candidate.json"),
        ])
