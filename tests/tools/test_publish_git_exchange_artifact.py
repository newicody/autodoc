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
