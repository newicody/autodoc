from __future__ import annotations

import json

import pytest

from tools import fetch_git_exchange_artifact as fetcher


def test_server_context_lookup_is_scoped_to_root_source_and_cycle(monkeypatch):
    entries = [
        {
            "type": "blob",
            "path": "autodoc/exchanges/issues/17/cycles/2/sources/17/server-context.json",
        },
        {
            "type": "blob",
            "path": "autodoc/exchanges/issues/17/cycles/3/sources/17/server-context.json",
        },
        {
            "type": "blob",
            "path": "autodoc/exchanges/issues/21/cycles/2/sources/17/server-context.json",
        },
    ]
    monkeypatch.setattr(
        fetcher, "_tree_entries", lambda *_args, **_kwargs: entries,
    )
    assert fetcher._find_server_context_path(
        "newicody/projects", "master", 17, 2, root_issue_number=17, env={},
    ) == (
        "autodoc/exchanges/issues/17/cycles/2/sources/17/server-context.json"
    )


def test_server_context_lookup_rejects_duplicate_matching_context(monkeypatch):
    entries = [
        {
            "type": "blob",
            "path": "autodoc/exchanges/issues/17/cycles/2/sources/17/server-context.json",
        },
        {
            "type": "blob",
            "path": "autodoc/exchanges/issues/17/cycles/2/sources/17/server-context.json",
        },
    ]
    monkeypatch.setattr(
        fetcher, "_tree_entries", lambda *_args, **_kwargs: entries,
    )
    with pytest.raises(ValueError, match="exactly one server_context"):
        fetcher._find_server_context_path(
            "newicody/projects", "master", 17, 2, root_issue_number=17, env={},
        )


@pytest.mark.parametrize(
    ("mode_args", "expected_path", "envelope"),
    [
        (
            ["--role", "copilot_initial"],
            "autodoc/exchanges/issues/17/cycles/2/copilot_initial.json",
            {
                "role": "copilot_initial",
                "repository": "newicody/projects",
                "issue_number": 17,
                "cycle_ordinal": 2,
                "artifact_path": (
                    "autodoc/exchanges/issues/17/cycles/2/copilot_initial.json"
                ),
                "artifact_ref": "artifact:fixture",
                "payload_digest": "sha256:fixture",
            },
        ),
        (
            ["--v2-role", "server_context", "--root-issue-number", "17"],
            (
                "autodoc/exchanges/issues/17/cycles/2/sources/17/"
                "server-context.json"
            ),
            {
                "role": "server_context",
                "repository": "newicody/projects",
                "root_issue_ref": "github-frame:newicody/projects/issues/17",
                "source_issue_ref": "github-frame:newicody/projects/issues/17",
                "cycle_ordinal": 2,
                "artifact_ref": "artifact:fixture",
                "payload_digest": "sha256:fixture",
            },
        ),
    ],
)
def test_main_uses_only_the_github_cli_environment_allowlist_for_blob_reads(
    tmp_path,
    monkeypatch,
    mode_args,
    expected_path,
    envelope,
):
    captured_environments = []
    raw = json.dumps(envelope).encode("utf-8")
    monkeypatch.setenv("GH_TOKEN", "test-github-token")
    monkeypatch.setenv("AUTODOC_UNRELATED_SECRET", "must-not-be-forwarded")
    monkeypatch.setattr(
        fetcher,
        "_read_blob",
        lambda *_args, env: captured_environments.append(dict(env)) or raw,
    )
    monkeypatch.setattr(
        fetcher,
        "_find_server_context_path",
        lambda *_args, **_kwargs: expected_path,
    )
    monkeypatch.setattr(
        fetcher,
        "artifact_path",
        lambda *_args: expected_path,
    )
    monkeypatch.setattr(fetcher, "validate_git_exchange_artifact", lambda _value: None)
    monkeypatch.setattr(
        fetcher, "validate_git_exchange_artifact_v2", lambda _value: None
    )

    output = tmp_path / "artifact.json"
    assert fetcher.main(
        [
            "--repository",
            "newicody/projects",
            "--branch",
            "master",
            "--issue-number",
            "17",
            "--cycle-ordinal",
            "2",
            *mode_args,
            "--output",
            str(output),
        ]
    ) == 0

    assert output.read_bytes() == raw
    assert len(captured_environments) == 1
    assert captured_environments[0]["GH_TOKEN"] == "test-github-token"
    assert "AUTODOC_UNRELATED_SECRET" not in captured_environments[0]
