from __future__ import annotations

import asyncio
import base64
import json
from types import SimpleNamespace

import pytest

from contracts.git_artifact_exchange import build_git_exchange_artifact
from context.git_exchange_artifact_watcher import GitExchangeArtifactWatcher


def _artifact(issue=17, cycle=1):
    return build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=issue,
        cycle_ordinal=cycle,
        role="copilot_initial",
        payload={"schema": "missipy.github.copilot_advisory.v2"},
        created_at="2026-11-30T12:00:00Z",
    ).to_mapping()


def _runner(paths, artifacts):
    def run(command, **_kwargs):
        endpoint = command[-1]
        if "/commits/" in endpoint:
            return SimpleNamespace(returncode=0, stderr="", stdout=json.dumps({"sha": "a" * 40}))
        if "/git/trees/" in endpoint:
            return SimpleNamespace(
                returncode=0, stderr="",
                stdout=json.dumps({"truncated": False, "tree": [{"path": p, "type": "blob"} for p in paths]}),
            )
        path = endpoint.split("/contents/", 1)[1].split("?ref=", 1)[0]
        raw = json.dumps(artifacts[path]).encode()
        return SimpleNamespace(
            returncode=0,
            stderr="",
            stdout=json.dumps({
                "encoding": "base64",
                "content": base64.b64encode(raw).decode(),
            }),
        )
    return run


@pytest.mark.asyncio
async def test_dispatches_only_initial_artifacts_without_server_response():
    initial = _artifact()
    path = initial["artifact_path"]
    received = []
    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="main",
        on_initial_artifact=lambda item: _append(received, item),
        run_process=_runner([path], {path: initial}),
    )
    assert await watcher.scan_once() == 1
    assert received == [initial]
    assert await watcher.scan_once() == 0


@pytest.mark.asyncio
async def test_skips_initial_artifact_when_server_response_already_exists():
    initial = _artifact()
    initial_path = initial["artifact_path"]
    response_path = initial_path.replace(
        "copilot-initial.json", "server-response.json"
    )
    received = []
    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="main",
        on_initial_artifact=lambda item: _append(received, item),
        run_process=_runner([initial_path, response_path], {initial_path: initial}),
    )
    assert await watcher.scan_once() == 0
    assert received == []


@pytest.mark.asyncio
async def test_does_not_mark_artifact_processed_when_callback_fails():
    initial = _artifact()
    path = initial["artifact_path"]
    attempts = 0

    async def callback(_item):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("temporary collection failure")

    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="main",
        on_initial_artifact=callback,
        run_process=_runner([path], {path: initial}),
    )
    with pytest.raises(RuntimeError, match="temporary"):
        await watcher.scan_once()
    assert await watcher.scan_once() == 1
    assert attempts == 2


async def _append(target, item):
    target.append(item)
