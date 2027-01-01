from __future__ import annotations

import asyncio
import hashlib
import json
import struct
from collections.abc import Mapping

from context.git_exchange_artifact_watcher import (
    GitExchangeCopilotOrientationArtifactContext,
    GitExchangeServerPlanArtifactContext,
)
from context.git_exchange_server_plan_project_cellular_intake_0289 import (
    SDF_INTAKE_CELL_REQUEST_TIMEOUT_SECONDS,
    GitExchangeServerPlanProjectIntakePublisher,
)
from context.github_research_love_intake_persistence_0287 import (
    load_github_research_love_intake_cellular,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from context.sdf_research_specialist_component_0301 import (
    SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
    SDFResearchSpecialistComponent,
)
from context.specialist_e5_component import (
    SPECIALIST_E5_EMBED_RESULT_SCHEMA,
    SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_KIND,
    SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_SCHEMA,
    SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_KIND,
    SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_SCHEMA,
    SPECIALIST_E5_VECTOR_F32_SCHEMA,
    SPECIALIST_SDF_E5_COMPONENT_REF,
)
from contracts.component_hierarchy import ComponentHierarchy, ComponentPlacement
from contracts.data_handle import DATA_HANDLE_SCHEMA, DataHandle
from contracts.event import Event, EventType
from contracts.git_artifact_exchange import (
    LINEAGE_PROOF_SCHEMA,
    build_git_exchange_artifact,
    build_git_exchange_artifact_v2,
)
from contracts.poubelle_intake import (
    POUBELLE_INTAKE_PARAMETERS_SCHEMA,
    POUBELLE_INTAKE_REQUEST_KIND,
    POUBELLE_INTAKE_REQUEST_SCHEMA,
    POUBELLE_INTAKE_RESULT_KIND,
    POUBELLE_INTAKE_RESULT_SCHEMA,
    SDF_POUBELLE_CANDIDATE_KIND,
    SDF_POUBELLE_CANDIDATE_SCHEMA,
)
from tools.run_autodoc_copilot_orientation import build_orientation_envelope


def _sdf_e5_runtime_identity() -> dict[str, object]:
    return {
        "model_id": "intfloat/multilingual-e5-small",
        "model_revision": (
            "sha256:84a035b57d3cce4d726e1fa00ba16228c0c53eb2691f05a51c717703f1390d51"
        ),
        "tokenizer_id": "intfloat/multilingual-e5-small",
        "tokenizer_revision": (
            "sha256:0c10249bc03774342609a9a0a42821cc12b19866501b3cc056bf13777d7c2587"
        ),
        "preprocessing_revision": "missipy-e5-preprocess-v1",
        "pooling": "mean",
        "dimension": 384,
        "normalized": True,
        "query_prefix": "query:",
        "passage_prefix": "passage:",
        "max_sequence_length": 128,
        "distance_metric": "cosine",
    }

class _TestDataBlocks:
    def __init__(self) -> None:
        self.blocks: dict[str, tuple[DataHandle, bytes]] = {}
        self._counter = 0

    def create(self, content: bytes, *, content_schema: str, zone: str) -> DataHandle:
        self._counter += 1
        handle_id = f"block:test-{self._counter}"
        handle = DataHandle(
            schema=DATA_HANDLE_SCHEMA,
            handle_id=handle_id,
            storage="memfd",
            uri="memfd:" + handle_id,
            content_schema=content_schema,
            size_bytes=len(content),
            hash="sha256:" + hashlib.sha256(content).hexdigest(),
            producer="component:git-exchange",
            zone=zone,
            created_at="2026-12-17T00:00:00Z",
        )
        self.blocks[handle_id] = (handle, content)
        return handle

    def read(self, handle_id: str) -> bytes:
        return self.blocks[handle_id][1]

    def iter_chunks(self, handle_id: str):
        yield self.read(handle_id)

    def release(self, handle_id: str) -> None:
        self.blocks.pop(handle_id, None)


class _Scheduler:
    component_ref = SDF_RESEARCH_SPECIALIST_COMPONENT_REF
    component_hierarchy = ComponentHierarchy(
        placements=(ComponentPlacement(component_ref=SDF_RESEARCH_SPECIALIST_COMPONENT_REF),)
    )

    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}
        self.artifacts: dict[str, tuple[dict[str, object], bytes]] = {}
        self.sdf_requests: list[dict[str, object]] = []
        self.poubelle_requests: list[dict[str, object]] = []
        self.events: list[Event] = []
        self.data_blocks = _TestDataBlocks()

    def specialist_ref_for(self, component_ref: str) -> str | None:
        return "specialist:sdf" if component_ref == self.component_ref else None

    async def emit_event(self, event: Event) -> tuple[()]:
        self.events.append(event)
        return ()

    async def request_cell(
        self,
        _destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> Event | dict[str, object]:
        if payload.get("kind") == SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_KIND:
            assert _destination == SPECIALIST_SDF_E5_COMPONENT_REF
            assert payload == {
                "kind": SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_KIND,
                "schema": SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_SCHEMA,
                "operation": "runtime_identity",
            }
            assert timeout > 0
            assert metadata == {
                "request_purpose": "sdf_memory_profile_provisioning",
                "data_operation": "e5.specialist_memory.runtime_identity",
            }
            return Event(
                type=EventType.CELL_MESSAGE,
                source=SPECIALIST_SDF_E5_COMPONENT_REF,
                dest=self.component_ref,
                payload={
                    "kind": SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_KIND,
                    "schema": SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_SCHEMA,
                    "specialist_ref": "specialist:sdf",
                    "runtime_identity": _sdf_e5_runtime_identity(),
                    "cloud_fallback": False,
                },
            )
        if payload.get("kind") == POUBELLE_INTAKE_REQUEST_KIND:
            assert _destination == "component:poubelle"
            assert timeout > 0
            self.poubelle_requests.append({
                "destination": _destination,
                "payload": dict(payload),
                "metadata": dict(metadata or {}),
            })
            request_ref = str(payload["request_ref"])
            invocation_ref = "sdf-intake-invocation:" + "f" * 64
            invocation_request = {
                "invocation_ref": invocation_ref,
                "intake_ref": "github-research-intake:test",
                "intake_revision_ref": "context-revision:github-research-intake-test",
                "work_package_ref": "research-work-package:test",
                "authoritative_request_digest": "e" * 64,
            }
            self.events.append(
                Event(
                    type=EventType.CELL_MESSAGE,
                    source="component:poubelle",
                    dest=self.component_ref,
                    payload={
                        "kind": "sdf.intake.invoke",
                        "schema": "missipy.research.sdf_intake_invocation_command.v2",
                        "invocation_ref": invocation_ref,
                        "request": invocation_request,
                        "authoritative_issue": {
                            "schema": "missipy.github.issue.source_snapshot.v1",
                        },
                    },
                    correlation_id=invocation_ref,
                    metadata={
                        "operation": "sdf.intake.invoke",
                        "invocation_ref": invocation_ref,
                        "intake_ref": invocation_request["intake_ref"],
                        "work_package_ref": invocation_request["work_package_ref"],
                        "authoritative_request_digest": invocation_request[
                            "authoritative_request_digest"
                        ],
                        "scheduler_authorization_granted": False,
                    },
                )
            )
            return Event(
                type=EventType.CELL_MESSAGE,
                source="component:poubelle",
                dest=self.component_ref,
                payload={
                    "kind": POUBELLE_INTAKE_RESULT_KIND,
                    "schema": POUBELLE_INTAKE_RESULT_SCHEMA,
                    "request_ref": request_ref,
                    "candidate_kind": payload["candidate_kind"],
                    "status": "proposed",
                    "approval_state": "proposed",
                    "snapshot_ref": "research-project-snapshot:test",
                    "revision_ref": "context-revision:test",
                    "intake_ref": invocation_request["intake_ref"],
                    "intake_revision_ref": invocation_request["intake_revision_ref"],
                    "sdf_invocation_ref": invocation_ref,
                    "sdf_invocation_readback_verified": True,
                    "project_snapshot_readback_verified": True,
                    "readback_verified": True,
                    "analysis_dispatched": False,
                    "invocation_dispatched": True,
                    "scheduler_authorization_granted": False,
                },
            )
        if payload.get("kind") == "sdf.intake.invoke":
            assert timeout == SDF_INTAKE_CELL_REQUEST_TIMEOUT_SECONDS
            self.sdf_requests.append(dict(payload))
            return {
                "payload": {
                    "kind": "sdf.intake.invocation.result",
                    "schema": "missipy.research.sdf_intake_invocation_result.v1",
                    "invocation_ref": payload["invocation_ref"],
                    "status": "blocked",
                    "reason": "sdf_analysis_not_connected",
                    "readback_verified": True,
                    "scheduler_admission_granted": False,
                }
            }
        if payload.get("kind") == "e5.specialist_memory.embed":
            assert _destination == SPECIALIST_SDF_E5_COMPONENT_REF
            assert timeout > 0
            arguments = payload["arguments"]
            assert isinstance(arguments, Mapping)
            memory_metadata = arguments["memory_metadata"]
            assert isinstance(memory_metadata, Mapping)
            input_handle = next(
                item for item in data_handles
                if item.handle_id == payload["input_handle_id"]
            )
            passage_text = self.data_blocks.read(input_handle.handle_id).decode(
                "utf-8"
            )
            assert passage_text.startswith("passage:")
            vector_bytes = struct.pack("<384f", 1.0, *([0.0] * 383))
            vector_handle = self.data_blocks.create(
                vector_bytes,
                content_schema=SPECIALIST_E5_VECTOR_F32_SCHEMA,
                zone="test-e5-vector",
            )
            runtime_identity = _sdf_e5_runtime_identity()
            return Event(
                type=EventType.CELL_MESSAGE,
                source=SPECIALIST_SDF_E5_COMPONENT_REF,
                dest=self.component_ref,
                payload={
                    "kind": "e5.specialist_memory.embedding",
                    "schema": SPECIALIST_E5_EMBED_RESULT_SCHEMA,
                    "operation": "embed",
                    "request_ref": arguments["request_ref"],
                    "role": arguments["role"],
                    "profile_ref": memory_metadata["profile_ref"],
                    "embedding_space_ref": memory_metadata["embedding_space_ref"],
                    **runtime_identity,
                    "vector_handle_id": vector_handle.handle_id,
                    "vector_content_schema": SPECIALIST_E5_VECTOR_F32_SCHEMA,
                    "vector_size_bytes": vector_handle.size_bytes,
                    "vector_hash": vector_handle.hash,
                },
                data_handles=(vector_handle,),
            )
        del metadata
        operation = str(payload["operation"])
        arguments = payload["arguments"]
        assert isinstance(arguments, Mapping)
        if operation == "context.artifact.put":
            descriptor = {
                key: value for key, value in arguments.items()
                if key != "input_handle_id"
            }
            handle_id = str(arguments["input_handle_id"])
            handle = next(item for item in data_handles if item.handle_id == handle_id)
            content = self.data_blocks.read(handle_id)
            assert handle.hash == "sha256:" + hashlib.sha256(content).hexdigest()
            artifact_ref = str(arguments["artifact_ref"])
            self.artifacts.setdefault(artifact_ref, (dict(descriptor), content))
            result = {
                "entity_ref": artifact_ref,
                "inserted": True,
                "idempotent_replay": False,
            }
        elif operation == "context.artifact.descriptor.get":
            stored = self.artifacts.get(str(arguments["artifact_ref"]))
            result = {"artifact": stored[0] if stored is not None else None}
        elif operation == "context.artifact.get":
            stored = self.artifacts.get(str(arguments["artifact_ref"]))
            if stored is None:
                result = {"artifact": None}
            else:
                descriptor, content = stored
                handle = self.data_blocks.create(
                    content,
                    content_schema=str(descriptor["content_schema_ref"]),
                    zone="test-readback",
                )
                result = {
                    "artifact": descriptor,
                    "artifact_data_handle": handle.to_mapping(),
                }
        elif operation == "context.object.get":
            result = {"object": self.objects.get(str(arguments["object_ref"]))}
        elif operation == "context.revision.get":
            revision_ref = str(arguments["revision_ref"])
            if revision_ref == "context-revision:love-base-test":
                result = {
                    "revision": {
                        "revision_ref": revision_ref,
                        "context_ref": "context:love-base",
                        "validation_status": "accepted",
                    }
                }
            else:
                result = {"revision": self.revisions.get(revision_ref)}
        elif operation == "context.revision.list":
            context_ref = str(arguments["context_ref"])
            result = {
                "revisions": [
                    item for item in self.revisions.values()
                    if item.get("context_ref") == context_ref
                ]
            }
        elif operation == "context.revision.bundle.read":
            revision = self.revisions.get(str(arguments["revision_ref"]))
            if revision is None:
                result = {"revision": None, "objects": [], "artifacts": []}
            else:
                object_members: list[dict[str, object]] = []
                artifact_members: list[dict[str, object]] = []
                memberships = revision.get("memberships", [])
                for membership in memberships:
                    if not isinstance(membership, Mapping):
                        continue
                    member_ref = str(membership.get("object_ref", ""))
                    if member_ref in self.objects:
                        object_members.append(self.objects[member_ref])
                    elif member_ref in self.artifacts:
                        artifact_members.append(self.artifacts[member_ref][0])
                result = {
                    "revision": revision,
                    "objects": object_members,
                    "artifacts": artifact_members,
                }
        else:
            objects = operation == "context.object.put"
            collection = self.objects if objects else self.revisions
            key = "object_ref" if objects else "revision_ref"
            entity_ref = str(arguments[key])
            existing = collection.get(entity_ref)
            collection.setdefault(entity_ref, dict(arguments))
            result = {
                "entity_ref": entity_ref,
                "inserted": existing is None,
                "idempotent_replay": existing is not None,
            }
        return {
            "ok": True,
            "kind": "postgresql.result",
            "schema": "missipy.postgresql.result-envelope.v1",
            "operation": operation,
            "result": result,
        }


class _LineageResolver:
    def resolve_issue_root(self, issue_number: int):
        roots = {
            42: (41, (42, 41)),
            108: (41, (108, 41)),
        }
        return roots[issue_number]


def _context():
    initial = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=1,
        role="copilot_initial",
        payload={"objective": "Prepare research"},
        created_at="2026-12-01T10:00:00Z",
    ).to_mapping()
    proposal = {
        "objective": "Compare candidate solvers",
        "expected_result": "Evidence-based comparison",
        "resource_requirements": [],
        "candidate_components": [],
        "data_sources": ["ProjectV2 issue", "initial Copilot artifact"],
        "methods": ["parallel solver evaluation"],
        "proposed_steps": ["inventory solvers", "evaluate in parallel"],
        "success_criteria": ["traceable evidence"],
    }
    plan_payload = {
        "schema": "missipy.github.copilot_server_plan.v1",
        "server_issue_number": 108,
        "server_issue_url": "https://github.com/newicody/projects/issues/108",
        "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
        "responds_to_issue_number": 42,
        "cycle_ordinal": 1,
        "initial_artifact_digest": initial["payload_digest"],
        "research_proposal": proposal,
        "proposal_only": True,
        "execution_authorized": False,
        "trusted": False,
        "usable_as_authority": False,
    }
    plan = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=1,
        role="copilot_server_plan",
        payload=plan_payload,
        created_at="2026-12-01T10:05:00Z",
        predecessor_ref=initial["artifact_ref"],
        predecessor_digest=initial["payload_digest"],
    ).to_mapping()
    return GitExchangeServerPlanArtifactContext(
        artifact=plan,
        initial_artifact=initial,
        source_revision="git-commit:" + "a" * 40,
    )


def test_cellular_intake_persists_issue_first_snapshot_before_receiver() -> None:
    scheduler = _Scheduler()
    received = []

    async def receiver(artifact, **references):
        received.append((artifact, references))

    intake = GitExchangeServerPlanProjectIntakePublisher(
        repository="newicody/projects",
        lineage_resolver=_LineageResolver(),
        receiver=receiver,
    )
    intake.bind_cell_access(scheduler)

    asyncio.run(intake(_context()))

    snapshots = [
        item for item in scheduler.objects.values()
        if item.get("object_kind") == "research_project_snapshot"
    ]
    assert len(snapshots) == 1
    assert snapshots[0]["metadata"]["project_ref"].startswith("research-project:")
    assert snapshots[0]["metadata"]["execution_authorized"] is False
    assert len(scheduler.revisions) == 1
    assert len(received) == 1
    assert received[0][1]["durable_project_ref"].startswith("research-project:")
    assert received[0][1]["durable_snapshot_ref"].startswith(
        "research-project-snapshot:"
    )


def test_cellular_intake_rejects_result_issue_outside_source_root() -> None:
    class _WrongRootResolver:
        def resolve_issue_root(self, issue_number: int):
            return (41, (42, 41)) if issue_number == 42 else (99, (108, 99))

    scheduler = _Scheduler()
    intake = GitExchangeServerPlanProjectIntakePublisher(
        repository="newicody/projects",
        lineage_resolver=_WrongRootResolver(),
        issue_reader=lambda _endpoint: _authoritative_issue(),
        receiver=lambda *_args, **_kwargs: None,
    )
    intake.bind_cell_access(scheduler)

    try:
        asyncio.run(intake(_context()))
    except ValueError as exc:
        assert "shared verified root" in str(exc)
    else:
        raise AssertionError("cross-root server plan must be rejected")
    assert scheduler.objects == {}
    assert scheduler.revisions == {}


def _authoritative_issue() -> dict[str, object]:
    issue = {
        "number": 42,
        "title": "Étude de recherche",
        "body": (
            "### Question ou objectif\nÉtudier le système.\n\n"
            "### Résultat attendu\nRapport argumenté.\n\n"
            "### Paramètres et précisions\nContraintes :\nHypothèses :\n"
            "Éléments à exclure :\nFormat attendu :\n\n"
            "### Niveau de contexte\nComplet"
        ),
        "html_url": "https://github.com/newicody/projects/issues/42",
        "repository_url": "https://api.github.com/repos/newicody/projects",
        "created_at": "2026-12-01T10:00:00Z",
        "updated_at": "2026-12-01T10:00:00Z",
        "labels": [{"name": "Recherche"}],
        "state": "open",
    }
    digest = hashlib.sha256(
        (
            "newicody/projects"
            + str(issue["number"])
            + str(issue["updated_at"])
            + str(issue["title"])
            + str(issue["body"])
        ).encode("utf-8")
    ).hexdigest()[:16]
    issue["request_artifact_ref"] = (
        f"github-request:newicody/projects:42:{digest}"
    )
    return issue


def _orientation_context():
    initial = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=1,
        role="copilot_initial",
        payload={"objective": "Prepare research"},
        created_at="2026-12-01T10:00:00Z",
    ).to_mapping()
    result_parent = {
        "parent_issue_ref": "github-frame:newicody/projects/issues/41",
        "child_issue_ref": "github-frame:newicody/projects/issues/108",
        "verification_endpoint": "/repos/newicody/projects/issues/108/parent",
        "observed_at": "2026-12-01T10:05:00Z",
    }
    proof = {
        "schema": LINEAGE_PROOF_SCHEMA,
        "verified_at": "2026-12-01T10:05:00Z",
        "source_ancestry": [{
            "parent_issue_ref": "github-frame:newicody/projects/issues/41",
            "child_issue_ref": "github-frame:newicody/projects/issues/42",
            "verification_endpoint": "/repos/newicody/projects/issues/42/parent",
            "observed_at": "2026-12-01T10:05:00Z",
        }],
        "result_parent": result_parent,
    }
    server_context = build_git_exchange_artifact_v2(
        repository="newicody/projects",
        root_issue_ref="github-frame:newicody/projects/issues/41",
        source_issue_ref="github-frame:newicody/projects/issues/42",
        result_issue_ref="github-frame:newicody/projects/issues/108",
        cycle_ordinal=1,
        role="server_context",
        payload={
            "schema": "missipy.github.server_context.v1",
            "request": {
                "initial_artifact_ref": initial["artifact_ref"],
                "initial_payload_digest": initial["payload_digest"],
                "request_artifact_ref": _authoritative_issue()["request_artifact_ref"],
                "request_revision_timestamp": _authoritative_issue()["updated_at"],
            },
            "server_issue_marker": "autodoc:server-result:0123456789abcdef01234567",
            "server_issue_number": 108,
            "server_issue_url": "https://github.com/newicody/projects/issues/108",
        },
        created_at="2026-12-01T10:05:00Z",
        lineage_proof=proof,
    ).to_mapping()
    orientation = {
        "problem_formulation": "Represent the system with measured constraints.",
        "guiding_axis": "Build a traceable model.",
        "target_solution_form": "A modular validated model.",
        "architecture_elements": ["Model", "Evidence store"],
        "component_responsibilities": ["Model", "Evidence"],
        "interaction_model": ["Evidence informs model"],
        "expected_deliverables": ["Model specification"],
        "success_criteria": ["Traceability"],
        "laboratory_candidates": ["Laboratory A, availability to be checked"],
        "specialist_roles": ["Independent validator"],
        "capability_requirements": ["Reproducible validation"],
        "alternatives_and_tradeoffs": [],
        "open_questions": [],
    }
    artifact = build_orientation_envelope(
        server_context=server_context,
        orientation=orientation,
        created_at="2026-12-01T10:10:00Z",
    )
    return initial, server_context, artifact


def test_missing_server_result_issue_reports_canonical_artifact_identity():
    _initial, server_context, artifact = _orientation_context()
    invalid_context = dict(server_context)
    invalid_context["result_issue_ref"] = None
    invalid_context["lineage_proof"] = {
        **server_context["lineage_proof"],
        "result_parent": None,
    }
    invalid_artifact = dict(artifact)
    invalid_artifact["result_issue_ref"] = None
    invalid_artifact["lineage_proof"] = {
        **artifact["lineage_proof"],
        "result_parent": None,
    }
    intake = GitExchangeServerPlanProjectIntakePublisher(
        repository="newicody/projects",
        lineage_resolver=_LineageResolver(),
        base_revision_ref="context-revision:love-base-test",
        receiver=lambda *_args, **_kwargs: None,
    )
    context = GitExchangeCopilotOrientationArtifactContext(
        artifact=invalid_artifact,
        server_context=invalid_context,
        source_revision="git-commit:" + "b" * 40,
    )

    try:
        asyncio.run(intake.accept_orientation(context))
    except ValueError as exc:
        message = str(exc)
        assert "canonical Copilot orientation" in message
        assert "copilot-orientation.json" in message
        assert "result_issue_ref=None" in message
        assert "server_context_result_issue_ref=None" in message
    else:
        raise AssertionError("orientation without a server response Issue must fail")


def test_canonical_orientation_is_retrieved_and_persisted_before_scheduler_proposal():
    _initial, server_context, artifact = _orientation_context()
    scheduler = _Scheduler()
    received = []

    async def receiver(received_artifact, **references):
        received.append((received_artifact, references))

    intake = GitExchangeServerPlanProjectIntakePublisher(
        repository="newicody/projects",
        lineage_resolver=_LineageResolver(),
        issue_reader=lambda _endpoint: _authoritative_issue(),
        base_revision_ref="context-revision:love-base-test",
        receiver=receiver,
    )
    intake.bind_cell_access(scheduler)
    context = GitExchangeCopilotOrientationArtifactContext(
        artifact=artifact,
        server_context=server_context,
        source_revision="git-commit:" + "b" * 40,
    )

    proposal_receipt = asyncio.run(intake.accept_orientation(context))
    assert proposal_receipt["status"] == "proposed"
    assert proposal_receipt["approval_state"] == "proposed"
    assert proposal_receipt["readback_verified"] is True
    assert proposal_receipt["analysis_dispatched"] is False
    assert proposal_receipt["scheduler_authorization_granted"] is False
    assert scheduler.sdf_requests == []

    snapshots = [
        item for item in scheduler.objects.values()
        if item.get("object_kind") == "research_project_snapshot"
    ]
    assert len(snapshots) == 1
    assert snapshots[0]["metadata"]["source_issue_ref"] == (
        "github-frame:newicody/projects/issues/42"
    )
    assert snapshots[0]["metadata"]["result_issue_ref"] == (
        "github-frame:newicody/projects/issues/108"
    )
    assert snapshots[0]["metadata"]["copilot_artifact_ref"] == artifact["artifact_ref"]
    assert snapshots[0]["metadata"]["execution_authorized"] is False
    snapshot_payload = json.loads(str(snapshots[0]["body"]))
    proposal = snapshot_payload["proposal"]
    assert proposal["schema"] == "missipy.research.project_proposal.v1"
    assert proposal["orientation"]["problem_formulation"] == (
        "Represent the system with measured constraints."
    )
    source_ref = proposal["authoritative_source_issue"]["artifact_ref"]
    assert source_ref in scheduler.artifacts
    stored_descriptor, stored_bytes = scheduler.artifacts[source_ref]
    assert stored_descriptor["content_digest"] == (
        "sha256:" + hashlib.sha256(stored_bytes).hexdigest()
    )
    source_snapshot = json.loads(stored_bytes)
    assert source_snapshot["body"] == _authoritative_issue()["body"]
    assert source_snapshot["request_artifact_ref"] == (
        _authoritative_issue()["request_artifact_ref"]
    )
    assert len(scheduler.revisions) == 3
    invocation_objects = [
        item for item in scheduler.objects.values()
        if item.get("object_kind") == "sdf_intake_invocation"
    ]
    assert len(invocation_objects) == 1
    invocation_payload = json.loads(str(invocation_objects[0]["body"]))
    assert invocation_payload["intake_ref"].startswith("github-research-intake:")
    assert invocation_payload["authoritative_request_digest"] == (
        hashlib.sha256(_authoritative_issue()["body"].encode("utf-8")).hexdigest()
    )
    intake_objects = [
        item for item in scheduler.objects.values()
        if item.get("object_kind") == "github-research-intake"
    ]
    assert len(intake_objects) == 1
    intake_payload = json.loads(str(intake_objects[0]["body"]))
    assert intake_payload["study"]["objective"] == "Étudier le système."
    assert intake_payload["study"]["source_issue_ref"] == (
        "github-issue:newicody/projects#42"
    )
    assert intake_payload["study"]["success_criteria"] == ["Rapport argumenté."]
    assert intake_payload["specialist_task"]["capability"] == "love.concept_analysis"
    assert intake_payload["specialist_task"]["scheduler_submission_required"] is True
    assert intake_payload["specialist_task"]["scheduler_decision_embedded"] is False
    assert intake_payload["laboratory_visit"]["metadata"]["proposal_only"] == "true"
    assert intake_payload["laboratory_visit"]["metadata"]["execution_authorized"] == "false"
    assert received[0][0] == artifact
    assert received[0][1]["durable_project_ref"].startswith("research-project:")
    assert received[0][1]["durable_love_intake_ref"].startswith("github-research-intake:")
    assert received[0][1]["specialist_task_ref"].startswith("specialist-task:")
    assert scheduler.objects[intake_objects[0]["object_ref"]]["metadata"]["request_authoritative"] is True
    assert intake_payload["study"]["constraints"] == []
    assert intake_payload["study"]["metadata"]["context_level"] == "Complet"
    assert intake_payload["source_proposal_ref"].startswith("copilot-proposal:")
    provenance = intake_payload["provenance"]
    assert provenance["schema"] == (
        "missipy.github.orientation_work_package.v1"
    )
    assert provenance["root_issue_ref"] == (
        "github-frame:newicody/projects/issues/41"
    )
    assert provenance["source_issue_ref"] == (
        "github-frame:newicody/projects/issues/42"
    )
    assert provenance["source_proposal_ref"] == intake_payload["source_proposal_ref"]
    assert provenance["orientation_used_as_hint_only"] is True
    assert provenance["authoritative_request"]["body_sha256"] == (
        hashlib.sha256(_authoritative_issue()["body"].encode("utf-8")).hexdigest()
    )
    assert provenance["authoritative_request"]["request_revision_timestamp"] == (
        _authoritative_issue()["updated_at"]
    )
    assert "body" not in provenance["authoritative_request"]
    assert provenance["copilot_orientation"]["proposal_only"] is True
    assert provenance["copilot_orientation"]["usable_as_authority"] is False
    assert received[0][1]["source_proposal_ref"] == intake_payload["source_proposal_ref"]
    assert scheduler.sdf_requests == []
    assert proposal_receipt["poubelle_intake_ref"] == intake_payload["intake_ref"]
    assert proposal_receipt["poubelle_intake_revision_ref"] == (
        proposal["github_research_love_intake"]["revision_ref"]
    )
    assert proposal_receipt["poubelle_intake_revision_ref"] == (
        intake.last_poubelle_intake_receipt["revision_ref"]
    )
    manifest = provenance["correlation_manifest"]
    source_snapshot_ref = manifest["source_issue_snapshot_artifact_ref"]
    source_snapshot_descriptor, source_snapshot_bytes = scheduler.artifacts[
        source_snapshot_ref
    ]
    assert source_snapshot_descriptor["content_digest"] == (
        "sha256:" + manifest["source_issue_snapshot_sha256"]
    )
    assert hashlib.sha256(source_snapshot_bytes).hexdigest() == (
        manifest["source_issue_snapshot_sha256"]
    )
    source_snapshot = json.loads(source_snapshot_bytes)
    assert source_snapshot["body"] == _authoritative_issue()["body"]
    assert source_snapshot["updated_at"] == _authoritative_issue()["created_at"]

    first_durable_refs = {
        "project_ref": proposal_receipt["project_ref"],
        "snapshot_ref": proposal_receipt["snapshot_ref"],
        "revision_ref": proposal_receipt["revision_ref"],
        "intake_ref": proposal_receipt["poubelle_intake_ref"],
        "intake_revision_ref": proposal_receipt["poubelle_intake_revision_ref"],
        "source_proposal_ref": proposal_receipt["source_proposal_ref"],
        "invocation_ref": proposal_receipt["sdf_invocation_ref"],
    }
    second_receipt = asyncio.run(intake.accept_orientation(context))
    second_durable_refs = {
        "project_ref": second_receipt["project_ref"],
        "snapshot_ref": second_receipt["snapshot_ref"],
        "revision_ref": second_receipt["revision_ref"],
        "intake_ref": second_receipt["poubelle_intake_ref"],
        "intake_revision_ref": second_receipt["poubelle_intake_revision_ref"],
        "source_proposal_ref": second_receipt["source_proposal_ref"],
        "invocation_ref": second_receipt["sdf_invocation_ref"],
    }
    assert second_durable_refs == first_durable_refs
    assert second_receipt["readback_verified"] is True
    assert second_receipt["sdf_invocation_readback_verified"] is True
    assert len(scheduler.objects) == 3
    assert len(scheduler.revisions) == 3
    assert len(scheduler.artifacts) == 2
    assert scheduler.sdf_requests == []
    assert intake.last_love_intake_receipt["action"] == "replay"
    assert len(received) == 2
    assert received[1][1]["durable_project_ref"] == received[0][1]["durable_project_ref"]
    assert received[1][1]["durable_snapshot_ref"] == received[0][1]["durable_snapshot_ref"]
    assert received[1][1]["durable_love_intake_ref"] == received[0][1]["durable_love_intake_ref"]
    assert received[1][1]["specialist_task_ref"] == received[0][1]["specialist_task_ref"]
    assert received[1][1]["laboratory_visit_ref"] == received[0][1]["laboratory_visit_ref"]
    intake_objects = [
        item for item in scheduler.objects.values()
        if item.get("object_kind") == "github-research-intake"
    ]
    assert len(intake_objects) == 1
    persisted_payload = json.loads(str(intake_objects[0]["body"]))
    loaded = asyncio.run(
        load_github_research_love_intake_cellular(
            PostgreSqlCellClient(scheduler),
            str(persisted_payload["work_package_ref"]),
        )
    )
    assert loaded.subject_text == _authoritative_issue()["body"]
    assert loaded.work_package["source_proposal_ref"] == loaded.source_proposal_ref




def test_sdf_requests_poubelle_and_dispatches_pre_admission_invocation() -> None:
    _initial, server_context, artifact = _orientation_context()
    scheduler = _Scheduler()
    component = SDFResearchSpecialistComponent()
    component.bind_cell_access(scheduler)
    source_revision = "git-commit:" + "b" * 40
    event = Event(
        type=EventType.CELL_MESSAGE,
        source="component:git-exchange",
        dest=SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
        payload={
            "kind": SDF_POUBELLE_CANDIDATE_KIND,
            "schema": SDF_POUBELLE_CANDIDATE_SCHEMA,
            "candidate_kind": "copilot_orientation",
            "artifact": artifact,
            "server_context": server_context,
            "source_revision": source_revision,
        },
        metadata={
            "operation": SDF_POUBELLE_CANDIDATE_KIND,
            "candidate_kind": "copilot_orientation",
            "source_revision": source_revision,
            "scheduler_authorization_granted": False,
        },
    )

    first = asyncio.run(component.on_cell_message(event))
    second = asyncio.run(component.on_cell_message(event))

    assert first.payload["status"] == "invocation_dispatched"
    assert first.payload["invocation_dispatched"] is True
    assert first.payload["sdf_invocation_readback_verified"] is True
    assert first.payload["project_snapshot_readback_verified"] is True
    assert first.payload["approval_state"] == "proposed"
    assert first.payload["analysis_dispatched"] is False
    assert first.payload["scheduler_admission_granted"] is False
    assert first.payload["readback_verified"] is True
    assert first.payload["poubelle_component_ref"] == "component:poubelle"
    assert second.payload == first.payload
    assert scheduler.sdf_requests == []
    assert len(scheduler.events) == 2
    assert all(
        event.payload["kind"] == "sdf.intake.invoke"
        and event.correlation_id == "sdf-intake-invocation:" + "f" * 64
        for event in scheduler.events
    )
    assert len(scheduler.poubelle_requests) == 2
    request = scheduler.poubelle_requests[0]
    assert request["destination"] == "component:poubelle"
    payload = request["payload"]
    assert payload["kind"] == POUBELLE_INTAKE_REQUEST_KIND
    assert payload["schema"] == POUBELLE_INTAKE_REQUEST_SCHEMA
    assert payload["parameters"] == {
        "schema": POUBELLE_INTAKE_PARAMETERS_SCHEMA,
        "approval_state": "proposed",
        "require_human_approval": False,
        "analysis_enabled": True,
        "scheduler_admission_enabled": False,
    }


def test_source_issue_must_match_the_initial_authoritative_request() -> None:
    _initial, server_context, artifact = _orientation_context()
    scheduler = _Scheduler()
    issue = _authoritative_issue()
    issue["body"] = str(issue["body"]) + "\n\nUne modification tardive."
    intake = GitExchangeServerPlanProjectIntakePublisher(
        repository="newicody/projects",
        lineage_resolver=_LineageResolver(),
        issue_reader=lambda _endpoint: issue,
        base_revision_ref="context-revision:love-base-test",
        receiver=lambda *_args, **_kwargs: None,
    )
    intake.bind_cell_access(scheduler)
    context = GitExchangeCopilotOrientationArtifactContext(
        artifact=artifact,
        server_context=server_context,
        source_revision="git-commit:" + "b" * 40,
    )

    try:
        asyncio.run(intake.accept_orientation(context))
    except ValueError as exc:
        assert "no longer matches the original authoritative request" in str(exc) or "no longer match the original authoritative request" in str(exc) or "no longer match the original" in str(exc)
    else:
        raise AssertionError("a changed source Issue must not replace the first request")
    assert scheduler.objects == {}
    assert scheduler.revisions == {}
    assert scheduler.artifacts == {}


def test_authoritative_issue_parser_extracts_multiline_constraints() -> None:
    issue = _authoritative_issue()
    issue["body"] = (
        "### Question ou objectif\nÉtudier le système.\n\n"
        "### Résultat attendu\nRapport argumenté.\n\n"
        "### Paramètres et précisions\n"
        "Contraintes :\nRespecter la traçabilité.\n"
        "Hypothèses :\nLes mesures sont versionnées.\n\n"
        "### Niveau de contexte\nCondensé"
    )

    parsed = GitExchangeServerPlanProjectIntakePublisher._parse_authoritative_issue_request(
        issue
    )

    assert parsed["objective"] == "Étudier le système."
    assert parsed["success_criteria"] == ("Rapport argumenté.",)
    assert parsed["constraints"] == (
        (
            "Contraintes :\nRespecter la traçabilité.\n"
            "Hypothèses :\nLes mesures sont versionnées."
        ),
    )
    assert parsed["context_level"] == "Condensé"


def test_authoritative_issue_parser_requires_context_level() -> None:
    issue = _authoritative_issue()
    issue["body"] = (
        "### Question ou objectif\nÉtudier le système.\n\n"
        "### Résultat attendu\nRapport argumenté."
    )
    try:
        GitExchangeServerPlanProjectIntakePublisher._parse_authoritative_issue_request(
            issue
        )
    except ValueError as exc:
        assert "Niveau de contexte" in str(exc)
    else:
        raise AssertionError("research request without context level must be rejected")

def test_project_activity_projection_does_not_change_authoritative_issue_identity() -> None:
    issue = _authoritative_issue()
    expected_body = str(issue["body"])
    initial_created_at = str(issue["created_at"])
    request_revision_timestamp = "2026-12-01T10:03:00Z"
    request_digest = hashlib.sha256(
        (
            "newicody/projects"
            + "42"
            + request_revision_timestamp
            + str(issue["title"])
            + expected_body
        ).encode("utf-8")
    ).hexdigest()[:16]
    issue["request_artifact_ref"] = (
        f"github-request:newicody/projects:42:{request_digest}"
    )
    issue["updated_at"] = "2026-12-16T05:20:20Z"
    issue["body"] = (
        expected_body
        + "\n\n<!-- missipy:project-activity:v1 -->\n"
        + "## Activité du serveur\n\nProjection ProjectV2 mise à jour.\n"
        + "<!-- /missipy:project-activity -->"
    )
    intake = GitExchangeServerPlanProjectIntakePublisher(
        repository="newicody/projects",
        lineage_resolver=_LineageResolver(),
        issue_reader=lambda _endpoint: issue,
        base_revision_ref="context-revision:love-base-test",
        receiver=lambda *_args, **_kwargs: None,
    )

    snapshot = asyncio.run(
        intake._read_authoritative_source_issue(
            42,
            request_artifact_ref=str(issue["request_artifact_ref"]),
            request_revision_timestamp=request_revision_timestamp,
        )
    )

    assert snapshot["body"] == expected_body
    assert snapshot["created_at"] == initial_created_at
    assert snapshot["updated_at"] == request_revision_timestamp
    assert "labels" not in snapshot
    assert "state" not in snapshot


def test_project_activity_projection_markers_must_be_unambiguous() -> None:
    valid = (
        "Demande humaine.\n\n"
        "<!-- missipy:project-activity:v1 -->\n"
        "projection\n"
        "<!-- /missipy:project-activity -->"
    )
    assert GitExchangeServerPlanProjectIntakePublisher._remove_project_activity_projection(
        valid
    ) == "Demande humaine."

    for invalid in (
        valid + "\n\n<!-- missipy:project-activity:v1 -->\nprojection",
        valid + "\n\nTexte ajouté après la projection",
        "<!-- /missipy:project-activity -->\n<!-- missipy:project-activity:v1 -->",
    ):
        try:
            GitExchangeServerPlanProjectIntakePublisher._remove_project_activity_projection(
                invalid
            )
        except ValueError:
            pass
        else:
            raise AssertionError("ambiguous ProjectV2 activity projection was accepted")

