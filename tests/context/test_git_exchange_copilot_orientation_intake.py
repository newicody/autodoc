from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from context.git_exchange_artifact_watcher import (
    GitExchangeArtifactWatcher,
    GitExchangeCopilotOrientationArtifactContext,
    GitExchangeCopilotOrientationCandidateContext,
)
from context.git_exchange_server_processor import GitExchangeServerProcessor
from contracts.git_artifact_exchange import (
    LINEAGE_PROOF_SCHEMA,
    build_git_exchange_artifact,
    build_git_exchange_artifact_v2,
)
from tools.run_autodoc_copilot_orientation import (
    build_orientation_candidate,
    build_orientation_envelope,
)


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
        "laboratory_candidates": ["Laboratoire de modélisation si disponibilité confirmée"],
        "specialist_roles": ["spécialiste de modélisation"],
        "capability_requirements": ["validation reproductible"],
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


class _CellAccess:
    component_ref = "component:git-exchange"

    def __init__(self):
        self.event_bus = _Bus()

    async def emit_event(self, event):
        return None

    async def publish_observation(self, event):
        await self.event_bus.publish(event)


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

    cell_access = _CellAccess()
    processor = GitExchangeServerProcessor(
        cell_access=cell_access,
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
        for event in cell_access.event_bus.events
        if event.type.name == "OPERATIONAL_REPORT"
    ]
    assert stages == [
        "copilot_orientation_candidate_received",
        "copilot_orientation_publication_started",
        "copilot_orientation_published",
    ]


def _server_context_with_result_issue():
    initial = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=17,
        cycle_ordinal=2,
        role="copilot_initial",
        payload={"objective": "Study a physical system"},
        created_at="2026-12-13T00:00:00Z",
    ).to_mapping()
    proof = {
        "schema": LINEAGE_PROOF_SCHEMA,
        "verified_at": "2026-12-13T00:00:00Z",
        "source_ancestry": [],
        "result_parent": {
            "parent_issue_ref": "github-frame:newicody/projects/issues/17",
            "child_issue_ref": "github-frame:newicody/projects/issues/18",
            "verification_endpoint": "/repos/newicody/projects/issues/18/parent",
            "observed_at": "2026-12-13T00:00:00Z",
        },
    }
    return build_git_exchange_artifact_v2(
        repository="newicody/projects",
        root_issue_ref="github-frame:newicody/projects/issues/17",
        source_issue_ref="github-frame:newicody/projects/issues/17",
        result_issue_ref="github-frame:newicody/projects/issues/18",
        cycle_ordinal=2,
        role="server_context",
        payload={
            "schema": "missipy.github.server_context.v1",
            "request": {
                "initial_artifact_ref": initial["artifact_ref"],
                "initial_payload_digest": initial["payload_digest"],
            },
            "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
        },
        created_at="2026-12-13T00:00:00Z",
        lineage_proof=proof,
    ).to_mapping()


@pytest.mark.asyncio
async def test_watcher_retrieves_canonical_orientation_and_exact_server_context():
    server_context = _server_context_with_result_issue()
    artifact = build_orientation_envelope(
        server_context=server_context,
        orientation=_orientation(),
        created_at="2026-12-13T00:01:00Z",
    )
    orientation_path = artifact["artifact_path"]
    received = []

    def run(command, **_kwargs):
        endpoint = command[-1]
        if "/commits/" in endpoint:
            payload = {"sha": "c" * 40}
        elif "/git/trees/" in endpoint:
            payload = {
                "truncated": False,
                "tree": [{"path": orientation_path, "type": "blob"}],
            }
        else:
            value = (
                server_context
                if "server-context.json" in endpoint
                else artifact
            )
            raw = json.dumps(value).encode()
            payload = {
                "encoding": "base64",
                "content": base64.b64encode(raw).decode(),
            }
        return SimpleNamespace(
            returncode=0, stdout=json.dumps(payload), stderr="",
        )

    async def on_initial(_artifact):
        return None

    async def on_orientation(context):
        received.append(context)

    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="master",
        on_initial_artifact=on_initial,
        on_copilot_orientation_artifact=on_orientation,
        run_process=run,
    )

    assert await watcher.scan_once() == 1
    assert len(received) == 1
    assert isinstance(received[0], GitExchangeCopilotOrientationArtifactContext)
    assert received[0].artifact["artifact_ref"] == artifact["artifact_ref"]
    assert received[0].server_context["artifact_ref"] == server_context["artifact_ref"]
    assert received[0].source_revision == "git-commit:" + "c" * 40
    assert await watcher.scan_once() == 0
