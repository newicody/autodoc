from __future__ import annotations

import base64
import json
from typing import Any

from contracts.git_artifact_exchange import build_git_exchange_artifact
from tools import publish_git_exchange_artifact as publisher


def _envelope():
    return build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=17,
        cycle_ordinal=1,
        role="copilot_initial",
        payload={"schema": "missipy.github.copilot_advisory.v2"},
        created_at="2026-11-29T00:00:00Z",
    ).to_mapping()


def test_publish_encodes_contents_api_body_as_base64(monkeypatch):
    envelope = _envelope()
    readback: dict[str, Any] = {"value": None}
    calls = []

    def fake_read_remote(repository, branch, path):
        return readback["value"]

    def fake_gh(args, *, allow_404=False):
        calls.append(args)
        readback["value"] = envelope
        return {"commit": {"sha": "commit-sha"}}

    monkeypatch.setattr(publisher, "_read_remote", fake_read_remote)
    monkeypatch.setattr(publisher, "_gh", fake_gh)

    status, commit_sha = publisher._publish(
        "newicody/projects", "master", envelope
    )

    assert status == "created"
    assert commit_sha == "commit-sha"
    content_arg = calls[0][calls[0].index("-f", calls[0].index("-f") + 1) + 1]
    encoded = content_arg.removeprefix("content=")
    decoded = base64.b64decode(encoded).decode("utf-8")
    assert json.loads(decoded) == envelope


def test_publish_replay_does_not_create_another_commit(monkeypatch):
    envelope = _envelope()
    monkeypatch.setattr(
        publisher, "_read_remote", lambda repository, branch, path: envelope
    )
    monkeypatch.setattr(
        publisher, "_gh",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("unexpected write")),
    )

    assert publisher._publish("newicody/projects", "master", envelope) == (
        "replay-noop",
        "",
    )



def test_publish_builds_server_plan_envelope_linked_to_initial(tmp_path, monkeypatch, capsys):
    initial = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=17,
        cycle_ordinal=2,
        role="copilot_initial",
        payload={"objective": "Research"},
        created_at="2026-11-29T00:00:00Z",
    ).to_mapping()
    initial_path = tmp_path / "initial.json"
    initial_path.write_text(json.dumps(initial), encoding="utf-8")
    payload = {
        "schema": "missipy.github.copilot_server_plan.v1",
        "server_issue_number": 108,
        "server_issue_url": "https://github.com/newicody/projects/issues/108",
        "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
        "responds_to_issue_number": 17,
        "cycle_ordinal": 2,
        "initial_artifact_digest": initial["payload_digest"],
        "research_proposal": {
            "objective": "Research",
            "expected_result": "Evidence report",
            "resource_requirements": [],
            "candidate_components": [],
            "data_sources": ["server Issue"],
            "methods": ["review"],
            "proposed_steps": ["inspect"],
            "success_criteria": ["traceable"],
        },
        "proposal_only": True,
        "execution_authorized": False,
        "trusted": False,
        "usable_as_authority": False,
    }
    payload_path = tmp_path / "plan.json"
    payload_path.write_text(json.dumps(payload), encoding="utf-8")
    captured = {}

    def fake_publish(repository, branch, envelope):
        captured.update(envelope)
        return "created", "commit-sha"

    monkeypatch.setattr(publisher, "_publish", fake_publish)
    assert publisher.main([
        "--repository", "newicody/projects",
        "--branch", "master",
        "--issue-number", "17",
        "--cycle-ordinal", "2",
        "--role", "copilot_server_plan",
        "--payload", str(payload_path),
        "--initial-envelope", str(initial_path),
    ]) == 0
    assert captured["role"] == "copilot_server_plan"
    assert captured["predecessor_ref"] == initial["artifact_ref"]
    assert captured["predecessor_digest"] == initial["payload_digest"]
    assert captured["payload"] == payload
    assert json.loads(capsys.readouterr().out)["status"] == "created"



def _v2_envelope(payload=None, *, source=17, ancestry=None):
    from contracts.git_artifact_exchange import build_git_exchange_artifact_v2
    proof = {
        "schema": "missipy.github.issue_lineage_proof.v1",
        "verified_at": "2026-12-13T00:00:00Z",
        "source_ancestry": ancestry or [],
        "result_parent": None,
    }
    return build_git_exchange_artifact_v2(
        repository="newicody/projects",
        root_issue_ref="github-frame:newicody/projects/issues/17",
        source_issue_ref="github-frame:newicody/projects/issues/" + str(source),
        result_issue_ref=None, cycle_ordinal=3, role="server_context",
        payload=payload or {"schema": "missipy.github.server_context.v1"},
        created_at="2026-12-13T00:00:00Z", lineage_proof=proof,
    ).to_mapping()

def test_v2_replay_is_idempotent_without_commit(monkeypatch):
    envelope = _v2_envelope()
    monkeypatch.setattr(publisher, "_read_remote", lambda *_args: envelope)
    monkeypatch.setattr(publisher, "_gh", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("unexpected write")))
    assert publisher._publish_v2("newicody/projects", "main", envelope) == ("replay-noop", "")


def test_v2_payload_collision_is_rejected(monkeypatch):
    import pytest
    old = _v2_envelope({"schema": "missipy.github.server_context.v1", "v": 1})
    new = _v2_envelope({"schema": "missipy.github.server_context.v1", "v": 2})
    monkeypatch.setattr(publisher, "_read_remote", lambda *_args: old)
    with pytest.raises(Exception, match="collision"):
        publisher._publish_v2("newicody/projects", "main", new)


def test_v2_lineage_collision_is_rejected(monkeypatch):
    import pytest
    old_edges = [
        {
            "parent_issue_ref": "github-frame:newicody/projects/issues/17",
            "child_issue_ref": "github-frame:newicody/projects/issues/18",
            "verification_endpoint": "/repos/newicody/projects/issues/18/parent",
            "observed_at": "2026-12-13T00:00:00Z",
        },
        {
            "parent_issue_ref": "github-frame:newicody/projects/issues/18",
            "child_issue_ref": "github-frame:newicody/projects/issues/19",
            "verification_endpoint": "/repos/newicody/projects/issues/19/parent",
            "observed_at": "2026-12-13T00:00:00Z",
        },
    ]
    new_edges = [
        {
            "parent_issue_ref": "github-frame:newicody/projects/issues/17",
            "child_issue_ref": "github-frame:newicody/projects/issues/20",
            "verification_endpoint": "/repos/newicody/projects/issues/20/parent",
            "observed_at": "2026-12-13T00:01:00Z",
        },
        {
            "parent_issue_ref": "github-frame:newicody/projects/issues/20",
            "child_issue_ref": "github-frame:newicody/projects/issues/19",
            "verification_endpoint": "/repos/newicody/projects/issues/19/parent",
            "observed_at": "2026-12-13T00:01:00Z",
        },
    ]
    existing = _v2_envelope(source=19, ancestry=old_edges)
    incoming = _v2_envelope(source=19, ancestry=new_edges)
    monkeypatch.setattr(publisher, "_read_remote", lambda *_args: existing)
    with pytest.raises(Exception, match="collision"):
        publisher._publish_v2("newicody/projects", "main", incoming)from __future__ import annotations

import base64
import json
from typing import Any

from contracts.git_artifact_exchange import build_git_exchange_artifact
from tools import publish_git_exchange_artifact as publisher


def _envelope():
    return build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=17,
        cycle_ordinal=1,
        role="copilot_initial",
        payload={"schema": "missipy.github.copilot_advisory.v2"},
        created_at="2026-11-29T00:00:00Z",
    ).to_mapping()


def test_publish_encodes_contents_api_body_as_base64(monkeypatch):
    envelope = _envelope()
    readback: dict[str, Any] = {"value": None}
    calls = []

    def fake_read_remote(repository, branch, path):
        return readback["value"]

    def fake_gh(args, *, allow_404=False):
        calls.append(args)
        readback["value"] = envelope
        return {"commit": {"sha": "commit-sha"}}

    monkeypatch.setattr(publisher, "_read_remote", fake_read_remote)
    monkeypatch.setattr(publisher, "_gh", fake_gh)

    status, commit_sha = publisher._publish(
        "newicody/projects", "master", envelope
    )

    assert status == "created"
    assert commit_sha == "commit-sha"
    content_arg = calls[0][calls[0].index("-f", calls[0].index("-f") + 1) + 1]
    encoded = content_arg.removeprefix("content=")
    decoded = base64.b64decode(encoded).decode("utf-8")
    assert json.loads(decoded) == envelope


def test_publish_replay_does_not_create_another_commit(monkeypatch):
    envelope = _envelope()
    monkeypatch.setattr(
        publisher, "_read_remote", lambda repository, branch, path: envelope
    )
    monkeypatch.setattr(
        publisher, "_gh",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("unexpected write")),
    )

    assert publisher._publish("newicody/projects", "master", envelope) == (
        "replay-noop",
        "",
    )



def test_publish_builds_server_plan_envelope_linked_to_initial(tmp_path, monkeypatch, capsys):
    initial = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=17,
        cycle_ordinal=2,
        role="copilot_initial",
        payload={"objective": "Research"},
        created_at="2026-11-29T00:00:00Z",
    ).to_mapping()
    initial_path = tmp_path / "initial.json"
    initial_path.write_text(json.dumps(initial), encoding="utf-8")
    payload = {
        "schema": "missipy.github.copilot_server_plan.v1",
        "server_issue_number": 108,
        "server_issue_url": "https://github.com/newicody/projects/issues/108",
        "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
        "responds_to_issue_number": 17,
        "cycle_ordinal": 2,
        "initial_artifact_digest": initial["payload_digest"],
        "research_proposal": {
            "objective": "Research",
            "expected_result": "Evidence report",
            "resource_requirements": [],
            "candidate_components": [],
            "data_sources": ["server Issue"],
            "methods": ["review"],
            "proposed_steps": ["inspect"],
            "success_criteria": ["traceable"],
        },
        "proposal_only": True,
        "execution_authorized": False,
        "trusted": False,
        "usable_as_authority": False,
    }
    payload_path = tmp_path / "plan.json"
    payload_path.write_text(json.dumps(payload), encoding="utf-8")
    captured = {}

    def fake_publish(repository, branch, envelope):
        captured.update(envelope)
        return "created", "commit-sha"

    monkeypatch.setattr(publisher, "_publish", fake_publish)
    assert publisher.main([
        "--repository", "newicody/projects",
        "--branch", "master",
        "--issue-number", "17",
        "--cycle-ordinal", "2",
        "--role", "copilot_server_plan",
        "--payload", str(payload_path),
        "--initial-envelope", str(initial_path),
    ]) == 0
    assert captured["role"] == "copilot_server_plan"
    assert captured["predecessor_ref"] == initial["artifact_ref"]
    assert captured["predecessor_digest"] == initial["payload_digest"]
    assert captured["payload"] == payload
    assert json.loads(capsys.readouterr().out)["status"] == "created"



def _v2_envelope(payload=None, *, source=17, ancestry=None):
    from contracts.git_artifact_exchange import build_git_exchange_artifact_v2
    proof = {
        "schema": "missipy.github.issue_lineage_proof.v1",
        "verified_at": "2026-12-13T00:00:00Z",
        "source_ancestry": ancestry or [],
        "result_parent": None,
    }
    return build_git_exchange_artifact_v2(
        repository="newicody/projects",
        root_issue_ref="github-frame:newicody/projects/issues/17",
        source_issue_ref="github-frame:newicody/projects/issues/" + str(source),
        result_issue_ref=None, cycle_ordinal=3, role="server_context",
        payload=payload or {"schema": "missipy.github.server_context.v1"},
        created_at="2026-12-13T00:00:00Z", lineage_proof=proof,
    ).to_mapping()

def test_v2_replay_is_idempotent_without_commit(monkeypatch):
    envelope = _v2_envelope()
    monkeypatch.setattr(publisher, "_read_remote", lambda *_args: envelope)
    monkeypatch.setattr(publisher, "_gh", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("unexpected write")))
    assert publisher._publish_v2("newicody/projects", "main", envelope) == ("replay-noop", "")


def test_v2_payload_collision_is_rejected(monkeypatch):
    import pytest
    old = _v2_envelope({"schema": "missipy.github.server_context.v1", "v": 1})
    new = _v2_envelope({"schema": "missipy.github.server_context.v1", "v": 2})
    monkeypatch.setattr(publisher, "_read_remote", lambda *_args: old)
    with pytest.raises(Exception, match="collision"):
        publisher._publish_v2("newicody/projects", "main", new)


def test_v2_lineage_collision_is_rejected(monkeypatch):
    import pytest
    old_edges = [
        {
            "parent_issue_ref": "github-frame:newicody/projects/issues/17",
            "child_issue_ref": "github-frame:newicody/projects/issues/18",
            "verification_endpoint": "/repos/newicody/projects/issues/18/parent",
            "observed_at": "2026-12-13T00:00:00Z",
        },
        {
            "parent_issue_ref": "github-frame:newicody/projects/issues/18",
            "child_issue_ref": "github-frame:newicody/projects/issues/19",
            "verification_endpoint": "/repos/newicody/projects/issues/19/parent",
            "observed_at": "2026-12-13T00:00:00Z",
        },
    ]
    new_edges = [
        {
            "parent_issue_ref": "github-frame:newicody/projects/issues/17",
            "child_issue_ref": "github-frame:newicody/projects/issues/20",
            "verification_endpoint": "/repos/newicody/projects/issues/20/parent",
            "observed_at": "2026-12-13T00:01:00Z",
        },
        {
            "parent_issue_ref": "github-frame:newicody/projects/issues/20",
            "child_issue_ref": "github-frame:newicody/projects/issues/19",
            "verification_endpoint": "/repos/newicody/projects/issues/19/parent",
            "observed_at": "2026-12-13T00:01:00Z",
        },
    ]
    old = _v2_envelope(source=19, ancestry=old_edges)
    new = _v2_envelope(source=19, ancestry=new_edges)
    monkeypatch.setattr(publisher, "_read_remote", lambda *_args: old)
    with pytest.raises(Exception, match="collision"):
        publisher._publish_v2("newicody/projects", "main", new)




def test_v2_cli_does_not_require_v1_issue_arguments(tmp_path, monkeypatch, capsys):
    envelope = _v2_envelope()
    envelope_path = tmp_path / "server-context.json"
    envelope_path.write_text(json.dumps(envelope), encoding="utf-8")
    monkeypatch.setattr(
        publisher, "_publish_v2",
        lambda _repository, _branch, _envelope: ("replay-noop", ""),
    )
    assert publisher.main([
        "--repository", "newicody/projects",
        "--branch", "main",
        "--v2-envelope", str(envelope_path),
    ]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "replay-noop"
