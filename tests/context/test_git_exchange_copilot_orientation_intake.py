from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from context.git_exchange_artifact_watcher import (
    GitExchangeArtifactWatcher,
    GitExchangeArtifactWatcherError,
    GitExchangeCopilotOrientationArtifactContext,
    GitExchangeCopilotOrientationCandidateContext,
)
from context.git_exchange_component_0289 import GitExchangeComponent
from context.git_exchange_server_processor import GitExchangeServerProcessor
from contracts.git_artifact_exchange import (
    LINEAGE_PROOF_SCHEMA,
    build_git_exchange_artifact,
    build_git_exchange_artifact_v2,
)
from contracts.poubelle_intake import (
    POUBELLE_COMPONENT_REF,
    POUBELLE_INTAKE_RESULT_KIND,
    POUBELLE_INTAKE_RESULT_SCHEMA,
    build_poubelle_intake_request_ref,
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


def _watcher_runner(
    path: str, candidate: dict[str, object], requested_refs: list[str] | None = None,
):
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
            if requested_refs is not None:
                requested_refs.append(endpoint.split("?ref=", 1)[1])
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
    requested_refs = []

    async def on_initial(_artifact):
        return None

    async def on_candidate(context):
        received.append(context)

    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="master",
        on_initial_artifact=on_initial,
        on_copilot_orientation_candidate=on_candidate,
        run_process=_watcher_runner(
            candidate["candidate_path"], candidate, requested_refs,
        ),
    )
    assert await watcher.scan_once() == 1
    assert len(received) == 1
    assert received[0].candidate["candidate_path"] == candidate["candidate_path"]
    assert received[0].source_revision == "git-commit:" + "a" * 40
    assert requested_refs == ["a" * 40]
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
async def test_watcher_routes_exact_git_orientation_to_poubelle_cellular_intake(
    monkeypatch,
):
    server_context = _server_context_with_result_issue()
    artifact = build_orientation_envelope(
        server_context=server_context,
        orientation=_orientation(),
        created_at="2026-12-13T00:01:00Z",
    )
    orientation_path = artifact["artifact_path"]
    observed_commit = "c" * 40

    class IntakeCellAccess(_CellAccess):
        def __init__(self):
            super().__init__()
            self.requests = []

        async def request_cell(
            self,
            destination,
            payload,
            *,
            timeout,
            metadata=None,
            data_handles=(),
        ):
            self.requests.append((destination, payload, timeout, dict(metadata or {})))
            return SimpleNamespace(
                source=destination,
                dest=self.component_ref,
                payload={
                    "kind": POUBELLE_INTAKE_RESULT_KIND,
                    "schema": POUBELLE_INTAKE_RESULT_SCHEMA,
                    "request_ref": payload["request_ref"],
                    "candidate_kind": "copilot_orientation",
                    "status": "proposed",
                    "approval_state": "proposed",
                    "snapshot_ref": "research-project-snapshot:verified",
                    "revision_ref": "context-revision:verified",
                    "invocation_dispatched": True,
                    "sdf_invocation_ref": "sdf-intake-invocation:" + "d" * 64,
                    "sdf_invocation_readback_verified": True,
                    "project_snapshot_readback_verified": True,
                    "readback_verified": True,
                    "analysis_dispatched": False,
                    "scheduler_authorization_granted": False,
                },
            )

    component = GitExchangeComponent(
        repository="newicody/projects",
        branch="master",
    )
    access = IntakeCellAccess()
    component.bind_cell_access(access)
    await component.initialize()

    def read_artifact(path, expected_role, *, ref):
        assert ref == observed_commit
        if expected_role == "server_context":
            assert path == server_context["artifact_path"]
            return server_context
        assert path == orientation_path
        assert expected_role == "copilot_orientation"
        return artifact

    monkeypatch.setattr(
        component.watcher,
        "_tree_snapshot",
        lambda: (observed_commit, {orientation_path}),
    )
    monkeypatch.setattr(component.watcher, "_read_v2_artifact", read_artifact)

    try:
        assert await component.watcher.scan_once() == 1
        assert await component.watcher.scan_once() == 0
        assert len(access.requests) == 1

        destination, request, timeout, metadata = access.requests[0]
        expected_revision = "git-commit:" + observed_commit
        assert destination == POUBELLE_COMPONENT_REF
        assert request["artifact"] == artifact
        assert request["server_context"] == server_context
        assert request["source_revision"] == expected_revision
        assert request["request_ref"] == build_poubelle_intake_request_ref(
            "copilot_orientation", artifact, expected_revision,
        )
        assert request["parameters"]["scheduler_admission_enabled"] is False
        assert timeout == 300.0
        assert metadata["source_revision"] == expected_revision
        assert metadata["scheduler_authorization_granted"] is False
    finally:
        await component.finalize()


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
    requested_refs = []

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
            requested_refs.append(endpoint.split("?ref=", 1)[1])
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
    assert requested_refs == ["c" * 40, "c" * 40]
    assert await watcher.scan_once() == 0


@pytest.mark.asyncio
async def test_watcher_rejects_orientation_with_different_lineage_snapshot():
    server_context = _server_context_with_result_issue()
    artifact = build_orientation_envelope(
        server_context=server_context,
        orientation=_orientation(),
        created_at="2026-12-13T00:01:00Z",
    )
    artifact["lineage_proof"] = dict(artifact["lineage_proof"])
    artifact["lineage_proof"]["verified_at"] = "2026-12-13T00:02:00Z"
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

    async def on_orientation(context):
        received.append(context)

    watcher = GitExchangeArtifactWatcher(
        repository="newicody/projects",
        branch="master",
        on_initial_artifact=lambda _artifact: _noop(),
        on_copilot_orientation_artifact=on_orientation,
        run_process=run,
    )

    with pytest.raises(
        GitExchangeArtifactWatcherError,
        match="canonical orientation does not bind its exact server_context",
    ):
        await watcher.scan_once()
    assert received == []


async def _noop():
    return None


@pytest.mark.asyncio
async def test_watcher_restart_replays_orientation_with_stable_poubelle_request_identity(
    monkeypatch,
):
    server_context = _server_context_with_result_issue()
    artifact = build_orientation_envelope(
        server_context=server_context,
        orientation=_orientation(),
        created_at="2026-12-13T00:01:00Z",
    )
    orientation_path = artifact["artifact_path"]
    observed_commit = "c" * 40
    requests = []

    class IntakeCellAccess(_CellAccess):
        async def request_cell(
            self,
            destination,
            payload,
            *,
            timeout,
            metadata=None,
            data_handles=(),
        ):
            requests.append((destination, payload, dict(metadata or {})))
            return SimpleNamespace(
                source=destination,
                dest=self.component_ref,
                payload={
                    "kind": POUBELLE_INTAKE_RESULT_KIND,
                    "schema": POUBELLE_INTAKE_RESULT_SCHEMA,
                    "request_ref": payload["request_ref"],
                    "candidate_kind": "copilot_orientation",
                    "status": "proposed",
                    "approval_state": "proposed",
                    "snapshot_ref": "research-project-snapshot:verified",
                    "revision_ref": "context-revision:verified",
                    "invocation_dispatched": True,
                    "sdf_invocation_ref": "sdf-intake-invocation:" + "d" * 64,
                    "sdf_invocation_readback_verified": True,
                    "project_snapshot_readback_verified": True,
                    "readback_verified": True,
                    "analysis_dispatched": False,
                    "scheduler_authorization_granted": False,
                },
            )

    async def run_watcher_instance():
        component = GitExchangeComponent(
            repository="newicody/projects",
            branch="master",
        )
        component.bind_cell_access(IntakeCellAccess())
        await component.initialize()

        def read_artifact(path, expected_role, *, ref):
            assert ref == observed_commit
            if expected_role == "server_context":
                assert path == server_context["artifact_path"]
                return server_context
            assert path == orientation_path
            assert expected_role == "copilot_orientation"
            return artifact

        monkeypatch.setattr(
            component.watcher,
            "_tree_snapshot",
            lambda: (observed_commit, {orientation_path}),
        )
        monkeypatch.setattr(component.watcher, "_read_v2_artifact", read_artifact)
        try:
            assert await component.watcher.scan_once() == 1
        finally:
            await component.finalize()

    await run_watcher_instance()
    await run_watcher_instance()

    assert len(requests) == 2
    first_destination, first_payload, first_metadata = requests[0]
    second_destination, second_payload, second_metadata = requests[1]
    assert first_destination == second_destination == POUBELLE_COMPONENT_REF
    assert first_payload == second_payload
    assert first_payload["request_ref"] == second_payload["request_ref"]
    assert first_metadata["request_ref"] == second_metadata["request_ref"]
    assert first_payload["source_revision"] == second_payload["source_revision"]
    assert first_payload["request_ref"] == build_poubelle_intake_request_ref(
        "copilot_orientation",
        artifact,
        "git-commit:" + observed_commit,
    )
