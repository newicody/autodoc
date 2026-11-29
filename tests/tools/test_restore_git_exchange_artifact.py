from __future__ import annotations

import json

from contracts.git_artifact_exchange import build_git_exchange_artifact
from tools import restore_git_exchange_artifact as restore_tool


def _envelope():
    return build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=55,
        cycle_ordinal=1,
        role="copilot_initial",
        payload={"schema": "missipy.github.copilot_advisory.v2"},
        created_at="2026-11-29T02:46:55.476755+00:00",
    ).to_mapping()


def test_restore_returns_false_when_initial_artifact_is_absent(monkeypatch, tmp_path):
    monkeypatch.setattr(
        restore_tool, "_read_remote",
        lambda repository, branch, path: None,
    )

    assert restore_tool.restore(
        "newicody/projects", "master", 55, 1,
        tmp_path / "advisory.json", tmp_path / "envelope.json",
    ) is False


def test_restore_reuses_valid_existing_envelope_without_mutation(
    monkeypatch, tmp_path
):
    envelope = _envelope()
    reads = []

    def fake_read_remote(repository, branch, path):
        reads.append((repository, branch, path))
        return envelope

    monkeypatch.setattr(restore_tool, "_read_remote", fake_read_remote)
    monkeypatch.setattr(restore_tool, "_handshake", lambda value: None)

    payload_path = tmp_path / "out" / "advisory.json"
    envelope_path = tmp_path / "out" / "envelope.json"

    assert restore_tool.restore(
        "newicody/projects", "master", 55, 1,
        payload_path, envelope_path,
    ) is True

    assert reads == [(
        "newicody/projects",
        "master",
        "autodoc/exchanges/issues/55/cycles/1/copilot-initial.json",
    )]
    assert json.loads(payload_path.read_text(encoding="utf-8")) == envelope["payload"]
    assert json.loads(envelope_path.read_text(encoding="utf-8")) == envelope
