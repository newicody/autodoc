from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from context.git_exchange_artifact_watcher import (
    GitExchangeArtifactWatcher,
    GitExchangeCopilotOrientationCandidateContext,
)
from context.git_exchange_server_processor import GitExchangeServerProcessor
from contracts.git_artifact_exchange import build_git_exchange_artifact_v2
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


def _watcher_runner(path: str, candidate: dict[str, object]):
    def run(command, **_kwargs):
        endpoint = command[-1]
        if "/commits/" in endpoint:
            payload = {"sha": "a" * 40}
        elif "/git/trees/" in endpoint:
            payload = {
                "truncated": False,
                "tree": [{"path": path, "type": "blob"}],
            }
        else:
            raw = json.dumps(candidate).encode()
            payload = {
                "encoding": "base64",
                "content": base64.b64encode(raw).decode(),
            }
        return SimpleNamespace(
            returncode=0, stdout=json.dumps(payload), stderr="",
        )
    return run


@pytest.mark.asyncio
async def test_watcher_dispatches_non_authoritative_orientation_candidate():
    candidate = build_orientation_candidate(
        server_context=_context(), orientation=_orientation(),
    )
    received = []

    async def on_initial(_artifact):
        return None

    async def on_candidate(context):
        received.append(context)

    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="master",
        on_initial_artifact=on_initial,
        on_copilot_orientation_candidate=on_candidate,
        run_process=_watcher_runner(candidate["candidate_path"], candidate),
    )
    assert await watcher.scan_once() == 1
    assert len(received) == 1
    assert received[0].candidate["candidate_path"] == candidate["candidate_path"]
    assert received[0].source_revision == "git-commit:" + "a" * 40
    assert await watcher.scan_once() == 0


class _Bus:
    def __init__(self):
        self.events = []

    async def publish(self, event):
        self.events.append(event)


class _Scheduler:
    def __init__(self):
        self.event_bus = _Bus()


@pytest.mark.asyncio
async def test_server_processor_invokes_live_verifier_and_canonical_publisher(tmp_path: Path):
    candidate = build_orientation_candidate(
        server_context=_context(), orientation=_orientation(),
    )
    calls = []

    def run_process(command, **kwargs):
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(
            args=command,
            returncode=0,
            stdout=json.dumps({
                "valid": True,
                "status": "created",
                "artifact_ref": "git-artifact:newicody/projects:orientation",
            }),
            stderr="",
        )

    processor = GitExchangeServerProcessor(
        scheduler=_Scheduler(),
        repository="newicody/projects",
        branch="master",
        work_dir=tmp_path,
        run_process=run_process,
    )
    await processor.on_orientation_candidate(
        GitExchangeCopilotOrientationCandidateContext(
            candidate=candidate,
            source_revision="git-commit:" + "b" * 40,
        )
    )
    assert len(calls) == 1
    command = calls[0][0]
    assert command[1].endswith("publish_git_exchange_copilot_orientation.py")
    candidate_path = Path(command[command.index("--candidate-envelope") + 1])
    assert json.loads(candidate_path.read_text()) == candidate
    stages = [
        event.metadata["stage"]
        for event in processor.scheduler.event_bus.events
        if event.type.name == "OPERATIONAL_REPORT"
    ]
    assert stages == [
        "copilot_orientation_candidate_received",
        "copilot_orientation_publication_started",
        "copilot_orientation_published",
    ]
