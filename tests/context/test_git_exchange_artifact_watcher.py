from __future__ import annotations

import asyncio
import base64
import json
import time
from types import SimpleNamespace

import pytest

from context.git_exchange_artifact_watcher import (
    GitExchangeArtifactRejectedError,
    GitExchangeArtifactWatcher,
    GitExchangeArtifactWatcherError,
)
from contracts.git_artifact_exchange import build_git_exchange_artifact


def _artifact(issue=17, cycle=1):
    return build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=issue,
        cycle_ordinal=cycle,
        role="copilot_initial",
        payload={"schema": "missipy.github.copilot_advisory.v2"},
        created_at="2026-11-30T12:00:00Z",
    ).to_mapping()


def _refined_artifact(initial, response):
    return build_git_exchange_artifact(
        repository="newicody/projects", issue_number=initial["issue_number"],
        cycle_ordinal=initial["cycle_ordinal"], role="copilot_refined",
        payload={"schema": "missipy.github.copilot_refined_research_request.v1"},
        created_at="2026-11-30T12:05:00Z",
        predecessor_ref=response["artifact_ref"],
        predecessor_digest=response["payload_digest"],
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
    receipts = []
    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="main",
        on_initial_artifact=lambda item: _append(received, item),
        run_process=_runner([path], {path: initial}),
        on_scan=receipts.append,
    )
    assert await watcher.scan_once() == 1
    assert received == [initial]
    assert receipts[0]["commit_sha"] == "a" * 40
    assert receipts[0]["candidate_count"] == 1
    assert receipts[0]["dispatched_count"] == 1
    assert await watcher.scan_once() == 0


@pytest.mark.asyncio
async def test_initial_artifact_is_read_from_the_observed_commit_when_branch_moves():
    observed = _artifact()
    branch_advanced = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=17,
        cycle_ordinal=1,
        role="copilot_initial",
        payload={"schema": "missipy.github.copilot_advisory.v2", "revision": "new"},
        created_at="2026-11-30T12:01:00Z",
    ).to_mapping()
    commit_sha = "a" * 40
    requested_refs = []
    received = []

    def run(command, **_kwargs):
        endpoint = command[-1]
        if "/commits/" in endpoint:
            payload = {"sha": commit_sha}
        elif "/git/trees/" in endpoint:
            payload = {
                "truncated": False,
                "tree": [{"path": observed["artifact_path"], "type": "blob"}],
            }
        else:
            ref = endpoint.split("?ref=", 1)[1]
            requested_refs.append(ref)
            value = observed if ref == commit_sha else branch_advanced
            raw = json.dumps(value).encode()
            payload = {
                "encoding": "base64",
                "content": base64.b64encode(raw).decode(),
            }
        return SimpleNamespace(
            returncode=0, stderr="", stdout=json.dumps(payload),
        )

    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="main",
        on_initial_artifact=lambda item: _append(received, item),
        run_process=run,
    )

    assert await watcher.scan_once() == 1
    assert requested_refs == [commit_sha]
    assert received == [observed]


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


@pytest.mark.asyncio
async def test_dispatches_refined_artifact_only_after_initial_and_server_response():
    initial = _artifact()
    response = build_git_exchange_artifact(
        repository="newicody/projects", issue_number=17, cycle_ordinal=1,
        role="server_response", payload={"schema": "missipy.server.response.v1"},
        created_at="2026-11-30T12:03:00Z",
        predecessor_ref=initial["artifact_ref"], predecessor_digest=initial["payload_digest"],
    ).to_mapping()
    refined = _refined_artifact(initial, response)
    received = []
    paths = [initial["artifact_path"], response["artifact_path"], refined["artifact_path"]]
    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects", branch="master",
        on_initial_artifact=lambda item: _append(received, ("initial", item)),
        on_refined_artifact=lambda item: _append(received, ("refined", item)),
        run_process=_runner(paths, {
            initial["artifact_path"]: initial,
            response["artifact_path"]: response,
            refined["artifact_path"]: refined,
        }),
    )
    assert await watcher.scan_once() == 1
    assert received == [("refined", refined)]
    assert await watcher.scan_once() == 0


@pytest.mark.asyncio
async def test_refined_artifact_is_not_dispatched_without_server_response():
    initial = _artifact()
    response = build_git_exchange_artifact(
        repository="newicody/projects", issue_number=17, cycle_ordinal=1,
        role="server_response", payload={"schema": "missipy.server.response.v1"},
        created_at="2026-11-30T12:03:00Z",
        predecessor_ref=initial["artifact_ref"], predecessor_digest=initial["payload_digest"],
    ).to_mapping()
    refined = _refined_artifact(initial, response)
    received = []
    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects", branch="master",
        on_initial_artifact=lambda item: _append(received, item),
        on_refined_artifact=lambda item: _append(received, item),
        run_process=_runner(
            [initial["artifact_path"], refined["artifact_path"]],
            {
                initial["artifact_path"]: initial,
                refined["artifact_path"]: refined,
            },
        ),
    )
    assert await watcher.scan_once() == 0
    assert received == []



@pytest.mark.asyncio
async def test_dispatches_copilot_server_plan_and_does_not_replay_initial_issue():
    initial = _artifact(issue=29, cycle=4)
    payload = {
        "schema": "missipy.github.copilot_server_plan.v1",
        "server_issue_number": 309,
        "server_issue_url": "https://github.com/newicody/projects/issues/309",
        "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
        "responds_to_issue_number": 29,
        "cycle_ordinal": 4,
        "initial_artifact_digest": initial["payload_digest"],
        "research_proposal": {"objective": "Continue research", "expected_result": "Research plan", "resource_requirements": [], "candidate_components": [], "data_sources": ["server Issue"], "methods": ["review"], "proposed_steps": ["inspect sources"], "success_criteria": ["traceable evidence"]},
        "proposal_only": True,
        "execution_authorized": False,
        "trusted": False,
        "usable_as_authority": False,
    }
    plan = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=29,
        cycle_ordinal=4,
        role="copilot_server_plan",
        payload=payload,
        created_at="2026-11-30T12:05:00Z",
        predecessor_ref=initial["artifact_ref"],
        predecessor_digest=initial["payload_digest"],
    ).to_mapping()
    received = []
    paths = [initial["artifact_path"], plan["artifact_path"]]
    artifacts = {
        initial["artifact_path"]: initial,
        plan["artifact_path"]: plan,
    }
    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="master",
        on_initial_artifact=lambda item: _append(received, ("initial", item)),
        on_server_plan_artifact=lambda item: _append(received, ("plan", item)),
        run_process=_runner(paths, artifacts),
    )
    assert await watcher.scan_once() == 1
    assert received == [("plan", plan)]
    assert await watcher.scan_once() == 0



@pytest.mark.asyncio
async def test_reports_server_plan_when_scheduler_intake_callback_is_missing():
    initial = _artifact(issue=31, cycle=5)
    payload = {
        "schema": "missipy.github.copilot_server_plan.v1",
        "server_issue_number": 311,
        "server_issue_url": "https://github.com/newicody/projects/issues/311",
        "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
        "responds_to_issue_number": 31,
        "cycle_ordinal": 5,
        "initial_artifact_digest": initial["payload_digest"],
        "research_proposal": {
            "objective": "Continue research",
            "expected_result": "Research plan",
            "resource_requirements": [],
            "candidate_components": [],
            "data_sources": ["server Issue"],
            "methods": ["review"],
            "proposed_steps": ["inspect sources"],
            "success_criteria": ["traceable evidence"],
        },
        "proposal_only": True,
        "execution_authorized": False,
        "trusted": False,
        "usable_as_authority": False,
    }
    plan = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=31,
        cycle_ordinal=5,
        role="copilot_server_plan",
        payload=payload,
        created_at="2026-11-30T12:05:00Z",
        predecessor_ref=initial["artifact_ref"],
        predecessor_digest=initial["payload_digest"],
    ).to_mapping()
    paths = [initial["artifact_path"], plan["artifact_path"]]
    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="master",
        on_initial_artifact=lambda item: _append([], item),
        run_process=_runner(paths, {
            initial["artifact_path"]: initial,
            plan["artifact_path"]: plan,
        }),
    )
    with pytest.raises(RuntimeError, match="no Scheduler intake callback"):
        await watcher.scan_once()


@pytest.mark.asyncio
async def test_server_plan_context_carries_initial_artifact_and_observed_commit():
    initial = _artifact(issue=37, cycle=6)
    payload = {
        "schema": "missipy.github.copilot_server_plan.v1",
        "server_issue_number": 317,
        "server_issue_url": "https://github.com/newicody/projects/issues/317",
        "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
        "responds_to_issue_number": 37,
        "cycle_ordinal": 6,
        "initial_artifact_digest": initial["payload_digest"],
        "research_proposal": {
            "objective": "Compare candidate solvers",
            "expected_result": "Evidence-based comparison and aggregated findings",
            "resource_requirements": [],
            "candidate_components": [],
            "data_sources": ["ProjectV2 issue", "initial Copilot artifact"],
            "methods": ["parallel solver evaluation", "cross-result comparison"],
            "proposed_steps": ["inventory solvers", "evaluate in parallel", "aggregate results"],
            "success_criteria": ["traceable evidence", "preserved solver statistics"],
        },
        "proposal_only": True,
        "execution_authorized": False,
        "trusted": False,
        "usable_as_authority": False,
    }
    plan = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=37,
        cycle_ordinal=6,
        role="copilot_server_plan",
        payload=payload,
        created_at="2026-11-30T12:05:00Z",
        predecessor_ref=initial["artifact_ref"],
        predecessor_digest=initial["payload_digest"],
    ).to_mapping()
    received = []
    paths = [initial["artifact_path"], plan["artifact_path"]]
    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="master",
        on_initial_artifact=lambda item: _append([], item),
        on_server_plan_context=lambda item: _append(received, item),
        run_process=_runner(paths, {
            initial["artifact_path"]: initial,
            plan["artifact_path"]: plan,
        }),
    )

    assert await watcher.scan_once() == 1
    assert len(received) == 1
    context = received[0]
    assert context.artifact == plan
    assert context.initial_artifact == initial
    assert context.source_revision == f"git-commit:{'a' * 40}"


@pytest.mark.asyncio
async def test_blocking_github_process_calls_do_not_block_the_scheduler_loop():
    initial = _artifact()
    path = initial["artifact_path"]
    finished = False
    ticks = 0

    def slow_runner(command, **kwargs):
        time.sleep(0.02)
        return _runner([path], {path: initial})(command, **kwargs)

    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="main",
        on_initial_artifact=lambda item: _append([], item),
        run_process=slow_runner,
    )

    async def heartbeat():
        nonlocal ticks
        while not finished:
            ticks += 1
            await asyncio.sleep(0)

    heartbeat_task = asyncio.create_task(heartbeat())
    try:
        assert await watcher.scan_once() == 1
    finally:
        finished = True
        await heartbeat_task

    assert ticks > 0




@pytest.mark.asyncio
async def test_permanent_orientation_rejection_is_quarantined_and_does_not_block_later_scans():
    orientation_path = (
        "autodoc/exchanges/issues/79/cycles/1/sources/79/copilot-orientation.json"
    )
    orientation = {
        "artifact_path": orientation_path,
        "artifact_ref": "git-artifact:orientation",
        "payload_digest": "a" * 64,
        "root_issue_ref": "github-frame:newicody/projects/issues/79",
        "source_issue_ref": "github-frame:newicody/projects/issues/79",
        "result_issue_ref": None,
        "cycle_ordinal": 1,
        "role": "copilot_orientation",
        "predecessor_ref": "git-artifact:server-context",
        "predecessor_digest": "b" * 64,
    }
    server_context = {
        "artifact_path": (
            "autodoc/exchanges/issues/79/cycles/1/sources/79/server-context.json"
        ),
        "artifact_ref": "git-artifact:server-context",
        "payload_digest": "b" * 64,
        "root_issue_ref": orientation["root_issue_ref"],
        "source_issue_ref": orientation["source_issue_ref"],
        "result_issue_ref": None,
        "cycle_ordinal": 1,
        "role": "server_context",
    }
    errors = []
    attempts = 0

    async def reject(_context):
        nonlocal attempts
        attempts += 1
        raise GitExchangeArtifactRejectedError(
            "server_context must identify its server response Issue"
        )

    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="master",
        on_initial_artifact=lambda item: _append([], item),
        on_copilot_orientation_artifact=reject,
        run_process=_runner([], {}),
        on_error=errors.append,
    )
    watcher._tree_snapshot = lambda: ("c" * 40, {orientation_path})  # type: ignore[method-assign]
    watcher._read_v2_artifact = (  # type: ignore[method-assign]
        lambda path, _role, *, ref: orientation if path == orientation_path else server_context
    )

    assert await watcher.scan_once() == 0
    assert await watcher.scan_once() == 0
    assert attempts == 1
    assert len(errors) == 1
    assert isinstance(errors[0], GitExchangeArtifactRejectedError)

@pytest.mark.asyncio
async def test_invalid_orientation_candidate_is_quarantined_and_does_not_repeat():
    path = (
        "autodoc/exchange-candidates/copilot-orientation/issues/79/"
        "cycles/1/sources/79/candidate.json"
    )
    errors = []
    callbacks = []

    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="master",
        on_initial_artifact=lambda item: _append([], item),
        on_copilot_orientation_candidate=lambda item: _append(callbacks, item),
        run_process=_runner([], {}),
        on_error=errors.append,
    )
    watcher._tree_snapshot = lambda: ("c" * 40, {path})  # type: ignore[method-assign]

    def reject(_path, *, ref):
        assert ref == "c" * 40
        raise GitExchangeArtifactRejectedError(
            "orientation candidate failed permanent schema validation"
        )

    watcher._read_orientation_candidate = reject  # type: ignore[method-assign]

    assert await watcher.scan_once() == 0
    assert await watcher.scan_once() == 0
    assert callbacks == []
    assert len(errors) == 1
    assert isinstance(errors[0], GitExchangeArtifactRejectedError)



def test_watcher_prefers_cellular_github_api_reader_when_configured() -> None:
    endpoints = []
    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="master",
        on_initial_artifact=lambda item: _append([], item),
        github_api_json=lambda endpoint: (
            endpoints.append(endpoint) or {"sha": "a" * 40}
        ),
    )

    result = watcher._gh_json("repos/newicody/projects/commits/master")

    assert result == {"sha": "a" * 40}
    assert endpoints == ["repos/newicody/projects/commits/master"]


def test_watcher_fails_closed_without_cellular_api_or_explicit_runner() -> None:
    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="master",
        on_initial_artifact=lambda _artifact: asyncio.sleep(0),
    )
    with pytest.raises(GitExchangeArtifactWatcherError, match="cellular access is unavailable"):
        watcher._gh_json("repos/newicody/projects/commits/master")


@pytest.mark.asyncio
async def test_late_orientation_candidate_is_dispatched_when_it_appears() -> None:
    candidate_path = (
        "autodoc/exchange-candidates/copilot-orientation/issues/79/"
        "cycles/2/sources/81/candidate.json"
    )
    candidate = {
        "issue_number": 81,
        "cycle_ordinal": 2,
        "candidate_path": candidate_path,
    }
    paths: set[str] = set()
    received = []
    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="master",
        on_initial_artifact=lambda item: _append([], item),
        on_copilot_orientation_candidate=lambda item: _append(received, item),
        run_process=_runner([], {}),
    )
    watcher._tree_snapshot = lambda: ("d" * 40, set(paths))  # type: ignore[method-assign]
    watcher._read_orientation_candidate = (  # type: ignore[method-assign]
        lambda _path, *, ref: candidate
    )

    # No response yet: this is an idle scan, not an intake or an error.
    assert await watcher.scan_once() == 0
    assert received == []

    # Copilot publishes later; the next scan picks up the immutable path.
    paths.add(candidate_path)
    assert await watcher.scan_once() == 1
    assert len(received) == 1
    assert received[0].candidate == candidate
    assert received[0].source_revision == f"git-commit:{'d' * 40}"
