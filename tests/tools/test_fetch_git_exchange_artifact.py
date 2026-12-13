from __future__ import annotations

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
