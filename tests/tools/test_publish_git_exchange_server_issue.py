from __future__ import annotations

import json

import pytest

from contracts.copilot_scientific_framing import INITIAL_SCHEMA
from contracts.git_artifact_exchange import build_git_exchange_artifact
from tools import publish_git_exchange_server_issue as publisher


def test_github_cli_environment_passes_only_explicitly_allowed_variables(monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "github-token")
    monkeypatch.setenv("GITHUB_TOKEN", "actions-token")
    monkeypatch.setenv("AUTODOC_EXCHANGE_GIT_TOKEN", "publication-token")
    monkeypatch.setenv("UNRELATED_SECRET", "must-not-leak")

    environment = publisher._github_cli_environment()

    assert environment["GH_TOKEN"] == "github-token"
    assert environment["GITHUB_TOKEN"] == "actions-token"
    assert "AUTODOC_EXCHANGE_GIT_TOKEN" not in environment
    assert "UNRELATED_SECRET" not in environment


def test_resolve_lineage_accepts_source_as_root(monkeypatch):
    calls = []
    def api(_gh, args, *, allow_404=False):
        calls.append((args[0], allow_404))
        return {"number": 42} if len(calls) == 1 else None
    monkeypatch.setattr(publisher, "_gh_json", api)
    root, ancestry, proof = publisher._resolve_lineage("gh", "newicody/projects", 42)
    assert root == 42 and ancestry == []
    assert proof["source_ancestry"] == [] and proof["result_parent"] is None
    assert calls == [("repos/newicody/projects/issues/42", False), ("repos/newicody/projects/issues/42/parent", True)]


def test_resolve_lineage_orders_nested_direct_edges(monkeypatch):
    responses = iter([
        {"number": 99},
        {"number": 88, "repository_url": "https://api.github.com/repos/newicody/projects"},
        {"number": 77, "repository_url": "https://api.github.com/repos/newicody/projects"},
        None,
    ])
    monkeypatch.setattr(publisher, "_gh_json", lambda *_args, **_kwargs: next(responses))
    root, ancestry, _proof = publisher._resolve_lineage("gh", "newicody/projects", 99)
    assert root == 77
    assert [(e["parent_issue_ref"], e["child_issue_ref"]) for e in ancestry] == [
        ("github-frame:newicody/projects/issues/77", "github-frame:newicody/projects/issues/88"),
        ("github-frame:newicody/projects/issues/88", "github-frame:newicody/projects/issues/99"),
    ]


def test_resolve_lineage_rejects_cycles(monkeypatch):
    responses = iter([{"number": 10}, {"number": 9}, {"number": 10}])
    monkeypatch.setattr(publisher, "_gh_json", lambda *_args, **_kwargs: next(responses))
    with pytest.raises(RuntimeError, match="cycle"):
        publisher._resolve_lineage("gh", "newicody/projects", 10)


def test_resolve_lineage_rejects_depth_over_32(monkeypatch):
    calls = {"count": 0}
    def api(_gh, _args, *, allow_404=False):
        calls["count"] += 1
        if calls["count"] == 1:
            return {"number": 100}
        return {"number": 101 - calls["count"]} if calls["count"] <= 34 else None
    monkeypatch.setattr(publisher, "_gh_json", api)
    with pytest.raises(RuntimeError, match="maximum depth"):
        publisher._resolve_lineage("gh", "newicody/projects", 100)


def test_source_existence_precedes_parent_not_found(monkeypatch):
    calls = []
    def api(_gh, _args, *, allow_404=False):
        calls.append(allow_404)
    monkeypatch.setattr(publisher, "_gh_json", api)
    with pytest.raises(RuntimeError, match="source Issue"):
        publisher._resolve_lineage("gh", "newicody/projects", 42)
    assert calls == [False]


def test_non_404_parent_api_error_is_not_root(monkeypatch):
    responses = iter([{"number": 42}, RuntimeError("API forbidden")])
    def api(*_args, **_kwargs):
        value = next(responses)
        if isinstance(value, Exception):
            raise value
        return value
    monkeypatch.setattr(publisher, "_gh_json", api)
    with pytest.raises(RuntimeError, match="forbidden"):
        publisher._resolve_lineage("gh", "newicody/projects", 42)


def test_publisher_does_not_attempt_git_write_when_lineage_fails(monkeypatch, tmp_path):
    payload = {
        "schema": INITIAL_SCHEMA, "artifact_ref": "copilot-advisory:test",
        "request_artifact_ref": "request:test", "concrete_objective": "Inspect the system",
        "expected_result": "A report", "provided_constraints": [],
        "success_criteria": ["Traceable evidence"], "scientific_representations": ["Structured report"],
        "data_requirements": [], "analysis_requirements": [], "visualization_requirements": [],
        "evidence_requirements": [], "report_outline": ["Findings"],
        "trusted": False, "usable_as_authority": False,
    }
    initial = build_git_exchange_artifact(
        repository="newicody/projects", issue_number=42, cycle_ordinal=1,
        role="copilot_initial", payload=payload, created_at="2026-12-13T00:00:00Z",
    ).to_mapping()
    initial_path = tmp_path / "initial.json"
    initial_path.write_text(json.dumps(initial), encoding="utf-8")
    snapshots_path = tmp_path / "snapshots.json"
    snapshots_path.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(publisher, "build_server_scientific_framing_assessment", lambda _snapshots: {})
    monkeypatch.setattr(publisher, "_resolve_lineage", lambda *_args: (_ for _ in ()).throw(RuntimeError("lineage invalid")))
    monkeypatch.setattr(publisher, "_publish_v2", lambda **_kwargs: (_ for _ in ()).throw(AssertionError("Git write attempted")))
    with pytest.raises(RuntimeError, match="lineage invalid"):
        publisher.main([
            "--repository", "newicody/projects", "--branch", "main",
            "--issue-number", "42", "--cycle-ordinal", "1",
            "--initial-envelope", str(initial_path), "--component-snapshots", str(snapshots_path),
        ])



def test_self_parent_is_rejected(monkeypatch):
    responses = iter([{"number": 55}, {"number": 55}])
    monkeypatch.setattr(publisher, "_gh_json", lambda *_args, **_kwargs: next(responses))
    with pytest.raises(RuntimeError, match="cycle"):
        publisher._resolve_lineage("gh", "newicody/projects", 55)


def test_builds_server_context_v2_with_idempotent_child_issue(monkeypatch, tmp_path, capsys):
    from contracts.git_artifact_exchange import LINEAGE_PROOF_SCHEMA
    from contracts.server_component_state import ServerComponentStateSnapshot

    advisory = {
        "schema": INITIAL_SCHEMA,
        "artifact_ref": "copilot-advisory:test",
        "request_artifact_ref": "request:test",
        "concrete_objective": "Inspect the system",
        "expected_result": "A report",
        "provided_constraints": [],
        "success_criteria": ["Traceable evidence"],
        "scientific_representations": ["Structured report"],
        "data_requirements": [],
        "analysis_requirements": [],
        "visualization_requirements": [],
        "evidence_requirements": [],
        "report_outline": ["Findings"],
        "trusted": False,
        "usable_as_authority": False,
    }
    initial = build_git_exchange_artifact(
        repository="newicody/projects", issue_number=42, cycle_ordinal=1,
        role="copilot_initial", payload=advisory,
        created_at="2026-12-13T00:00:00Z",
    ).to_mapping()
    initial_path = tmp_path / "initial.json"
    initial_path.write_text(json.dumps(initial), encoding="utf-8")
    snapshot = ServerComponentStateSnapshot(
        component_ref="component:scheduler",
        source_ref="component-state-source:scheduler-runtime",
        observed_at="2026-12-13T00:00:00Z",
        status="complete", availability="available", freshness="fresh",
        communication_status="connected",
    )
    snapshots_path = tmp_path / "snapshots.json"
    snapshots_path.write_text(json.dumps([snapshot.to_mapping()]), encoding="utf-8")
    proof = {
        "schema": LINEAGE_PROOF_SCHEMA,
        "verified_at": "2026-12-13T00:00:00Z",
        "source_ancestry": [],
        "result_parent": None,
    }
    monkeypatch.setattr(
        publisher, "_resolve_lineage", lambda *_args: (42, [], proof),
    )
    monkeypatch.setattr(
        publisher,
        "_ensure_server_issue",
        lambda **kwargs: {
            "id": 4300,
            "number": 43,
            "html_url": "https://github.com/newicody/projects/issues/43",
            "body": kwargs["body"],
        },
    )
    captured = {}
    def publish(**kwargs):
        captured.update(kwargs["envelope"])
        return {"valid": True, "status": "created"}
    monkeypatch.setattr(publisher, "_publish_v2", publish)

    assert publisher.main([
        "--repository", "newicody/projects", "--branch", "main",
        "--issue-number", "42", "--cycle-ordinal", "1",
        "--initial-envelope", str(initial_path),
        "--component-snapshots", str(snapshots_path),
    ]) == 0
    assert captured["role"] == "server_context"
    assert captured["root_issue_ref"] == "github-frame:newicody/projects/issues/42"
    assert captured["source_issue_ref"] == captured["root_issue_ref"]
    assert captured["result_issue_ref"] == "github-frame:newicody/projects/issues/43"
    assert captured["lineage_proof"]["result_parent"]["parent_issue_ref"] == (
        "github-frame:newicody/projects/issues/42"
    )
    assert captured["payload"]["server_issue_number"] == 43
    assert captured["payload"]["server_issue_marker"].startswith("autodoc:server-result:")
    assert captured["payload"]["schema"] == "missipy.github.server_context.v1"
    assert captured["payload"]["scheduler_component_snapshots"][0]["component_ref"] == "component:scheduler"
    assert captured["payload"]["request"]["request_artifact_ref"] == "request:test"
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["result_issue_ref"] == "github-frame:newicody/projects/issues/43"
    assert receipt["server_issue_number"] == 43



def test_server_response_issue_creation_attaches_one_child_and_reuses_marker(monkeypatch):
    calls = []
    marker = publisher._server_issue_marker(
        "newicody/projects", 41, 42, 3, "a" * 64,
    )
    body = f"Server context <!-- {marker} -->"

    def api(_gh, arguments, *, allow_404=False):
        calls.append((tuple(arguments), allow_404))
        endpoint = arguments[2] if arguments and arguments[0] == "--method" else arguments[0]
        if endpoint.startswith("search/issues?"):
            return {"items": []}
        if endpoint == "repos/newicody/projects/issues":
            return {
                "id": 10800,
                "number": 108,
                "html_url": "https://github.com/newicody/projects/issues/108",
                "body": body,
            }
        if endpoint == "repos/newicody/projects/issues/108/parent":
            return None if allow_404 else {"number": 41}
        if endpoint == "repos/newicody/projects/issues/41/sub_issues":
            return {"sub_issue": {"number": 108}}
        raise AssertionError(f"unexpected GitHub API call: {arguments}")

    monkeypatch.setattr(publisher, "_gh_json", api)
    issue = publisher._ensure_server_issue(
        gh_command="gh",
        repository="newicody/projects",
        root_issue_number=41,
        source_issue_number=42,
        cycle_ordinal=3,
        initial_digest="a" * 64,
        body=body,
    )
    assert issue["number"] == 108
    assert any(
        len(args) >= 3
        and args[:3] == (
            "--method",
            "POST",
            "repos/newicody/projects/issues/41/sub_issues",
        )
        and "-F" in args
        and "sub_issue_id=10800" in args
        for args, _allow_404 in calls
    )


def test_server_response_issue_replay_does_not_create_or_attach_duplicate(monkeypatch):
    marker = publisher._server_issue_marker(
        "newicody/projects", 41, 42, 3, "a" * 64,
    )
    body = f"Server context <!-- {marker} -->"
    calls = []

    def api(_gh, arguments, *, allow_404=False):
        calls.append(tuple(arguments))
        endpoint = arguments[2] if arguments and arguments[0] == "--method" else arguments[0]
        if endpoint.startswith("search/issues?"):
            return {"items": [{
                "id": 10800,
                "number": 108,
                "html_url": "https://github.com/newicody/projects/issues/108",
                "repository_url": "https://api.github.com/repos/newicody/projects",
                "body": body,
            }]}
        if endpoint == "repos/newicody/projects/issues/108/parent":
            return {"number": 41}
        raise AssertionError(f"unexpected GitHub API call: {arguments}")

    monkeypatch.setattr(publisher, "_gh_json", api)
    issue = publisher._ensure_server_issue(
        gh_command="gh",
        repository="newicody/projects",
        root_issue_number=41,
        source_issue_number=42,
        cycle_ordinal=3,
        initial_digest="a" * 64,
        body=body,
    )
    assert issue["number"] == 108
    assert not any(args[:2] == ("--method", "POST") for args in calls)
