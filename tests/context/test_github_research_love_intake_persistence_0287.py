from __future__ import annotations

import hashlib
import json
from typing import Any

import pytest

from context.correlated_research_work_package_0287 import (
    build_copilot_source_proposal_ref,
)
from context.github_research_love_intake_persistence_0287 import (
    SUBJECT_CONTENT_SCHEMA,
    GitHubResearchLoveIntakePersistenceError,
    build_github_research_love_intake_bundle,
    load_github_research_love_intake_cellular,
    persist_github_research_love_intake_cellular,
    rehydrate_github_research_love_study,
)
from contracts.data_handle import DATA_HANDLE_SCHEMA, DataHandle


def _handle(body: str) -> DataHandle:
    raw = body.encode()
    return DataHandle(
        schema=DATA_HANDLE_SCHEMA,
        handle_id="block:subject-body",
        storage="memfd",
        uri="memfd://subject-body",
        content_schema=SUBJECT_CONTENT_SCHEMA,
        size_bytes=len(raw),
        hash="sha256:" + hashlib.sha256(raw).hexdigest(),
        producer="component:github-intake",
        zone="research-intake",
        created_at="2026-12-16T12:00:00Z",
    )


def _inputs() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], str]:
    body = "Texte source autoritaire."
    work_package = {
        "schema": "missipy.research.correlated_work_package.v2",
        "work_package_ref": "research-work-package:issue-42",
        "repository": "newicody/projects",
        "source_issue": {"number": 42, "url": "https://github.com/newicody/projects/issues/42"},
        "root_issue_ref": "github-issue:newicody/projects#1",
        "source_issue_ref": "github-issue:newicody/projects#42",
        "source_candidate_ref": "candidate:issue-42",
        "origin_frame_id": "github-frame:newicody/projects/issues/42",
        "ticket_revision_id": "github-ticket-revision:rev-42",
        "authoritative_request": {
            "artifact_ref": "github-request:req-42",
            "repository": "newicody/projects",
            "body": body,
            "issue_number": 42,
            "issue_url": "https://github.com/newicody/projects/issues/42",
            "origin_frame_id": "github-frame:newicody/projects/issues/42",
            "ticket_revision_id": "github-ticket-revision:rev-42",
            "authoritative": True,
            "advisory_content_embedded": False,
        },
        "correlation_manifest": {
            "origin_frame_id": "github-frame:newicody/projects/issues/42",
            "ticket_revision_id": "github-ticket-revision:rev-42",
            "request_artifact_ref": "github-request:req-42",
            "request_sha256": "1" * 64,
            "advisory_artifact_ref": "github-advisory:adv-42",
            "advisory_sha256": "2" * 64,
            "request_is_authority": True,
            "advisory_is_authority": False,
        },
        "copilot_advisory": {
            "artifact_ref": "github-advisory:adv-42",
            "origin_frame_id": "github-frame:newicody/projects/issues/42",
            "ticket_revision_id": "github-ticket-revision:rev-42",
            "request_artifact_ref": "github-request:req-42",
            "response_digest": "3" * 64,
            "trusted": False,
            "usable_as_hint": True,
            "usable_as_authority": False,
        },
        "advisory_present": True,
        "request_authoritative": True,
        "advisory_used_as_hint_only": True,
        "run_id": "run:abc",
        "commit_sha": "a" * 40,
        "context_generation": 1,
        "evidence_refs": ["evidence:github-issue-42"],
    }
    work_package["source_proposal_ref"] = build_copilot_source_proposal_ref(
        repository="newicody/projects",
        origin_frame_id=work_package["origin_frame_id"],
        ticket_revision_id=work_package["ticket_revision_id"],
        request_artifact_ref=work_package["authoritative_request"]["artifact_ref"],
        request_sha256=work_package["correlation_manifest"]["request_sha256"],
        advisory_artifact_ref=work_package["copilot_advisory"]["artifact_ref"],
        advisory_sha256=work_package["correlation_manifest"]["advisory_sha256"],
        advisory_response_digest=work_package["copilot_advisory"]["response_digest"],
    )
    study = {
        "schema": "missipy.love.study_request.v1",
        "study_ref": "love-study:issue-42",
        "source_issue_ref": "github-issue:newicody/projects#42",
        "objective": "Étudier la demande",
        "subject_text": body,
        "constraints": ["Conserver les incertitudes."],
        "success_criteria": ["Résultat traçable."],
        "context_refs": ["ctx:issue-42"],
        "evidence_refs": ["evidence:github-issue-42"],
        "requested_specialist_refs": ["specialist:love-concept-and-affect-analyst"],
        "language": "fr",
        "synthesis_policy": "deferred",
        "metadata": {"request_authoritative": True},
        "request_authoritative": True,
        "global_synthesis_created": False,
        "scheduler_route_created": False,
    }
    task = {
        "schema": "missipy.specialist.task_request.v1",
        "task_ref": "specialist-task:love-42",
        "scheduler_submission_required": True,
        "scheduler_decision_embedded": False,
        "specialist_can_launch_followups": False,
        "objective": "Analyser",
    }
    visit = {
        "schema": "missipy.laboratory.visit_request.v1",
        "visit_ref": "laboratory-visit:love-42",
        "specialist_ref": "specialist:love-concept-and-affect-analyst",
        "laboratory_ref": "laboratory:love-studies",
    }
    parent = {
        "revision_ref": "context-revision:love-base",
        "context_ref": "context:love-base",
        "validation_status": "accepted",
    }
    return work_package, study, task, visit, parent, body


class _CellClient:
    def __init__(self, parent: dict[str, Any]) -> None:
        self.entities: dict[str, dict[str, Any]] = {
            parent["revision_ref"]: parent,
        }
        self.calls: list[str] = []
        self.supports_artifact_streams = True
        self.subject_bytes = b"Texte source autoritaire."
        self.subject_handle: DataHandle | None = None

    async def execute(
        self,
        operation: str,
        arguments: dict[str, Any],
        *,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> dict[str, Any]:
        self.calls.append(operation)
        if operation == "context.revision.get":
            return {"revision": self.entities.get(arguments["revision_ref"])}
        if operation == "context.revision.bundle.read":
            revision = self.entities.get(arguments["revision_ref"])
            if revision is None:
                return {"revision": None, "objects": [], "artifacts": []}
            memberships = revision.get("memberships", [])
            refs = {
                item["object_ref"]
                for item in memberships
                if isinstance(item, dict)
            }
            return {
                "revision": revision,
                "objects": [
                    item for ref, item in self.entities.items()
                    if ref in refs and "object_kind" in item
                ],
                "artifacts": [
                    item for ref, item in self.entities.items()
                    if ref in refs and "artifact_ref" in item
                ],
                "relations": [],
                "projections": [],
            }
        if operation == "context.object.get":
            return {"object": self.entities.get(arguments["object_ref"])}
        if operation == "context.artifact.descriptor.get":
            return {"artifact": self.entities.get(arguments["artifact_ref"])}
        if operation == "context.artifact.put":
            assert len(data_handles) == 1
            assert data_handles[0].handle_id == arguments["input_handle_id"]
            self.subject_handle = data_handles[0]
            descriptor = dict(arguments)
            descriptor.pop("input_handle_id")
            self.entities[descriptor["artifact_ref"]] = descriptor
            return {"entity_ref": descriptor["artifact_ref"]}
        if operation == "context.artifact.get":
            descriptor = self.entities[arguments["artifact_ref"]]
            assert self.subject_handle is not None
            return {
                "artifact": descriptor,
                "artifact_data_handle": self.subject_handle.to_mapping(),
            }
        if operation in {"context.object.put", "context.revision.put"}:
            key = "object_ref" if operation == "context.object.put" else "revision_ref"
            self.entities[arguments[key]] = dict(arguments)
            return {"entity_ref": arguments[key]}
        raise AssertionError(operation)

    def iter_artifact_chunks(self, handle_id: str):
        assert self.subject_handle is not None
        assert handle_id == self.subject_handle.handle_id
        yield self.subject_bytes

    def release_artifact(self, handle_id: str) -> None:
        assert self.subject_handle is not None
        assert handle_id == self.subject_handle.handle_id


def _bundle():
    work_package, study, task, visit, parent, body = _inputs()
    bundle = build_github_research_love_intake_bundle(
        work_package=work_package,
        study=study,
        task=task,
        visit=visit,
        subject_handle=_handle(body),
        parent_revision=parent,
        created_at="2026-12-16T12:00:00Z",
    )
    return bundle, parent, body


def test_bundle_keeps_subject_body_out_of_sql_object() -> None:
    bundle, _, body = _bundle()
    payload = bundle.intake_object.body
    assert body not in payload
    assert body not in str(bundle.provenance)
    assert body not in str(bundle.intake_object.metadata)
    assert bundle.subject_artifact.content_digest == _handle(body).hash
    assert bundle.source_proposal_ref == bundle.provenance["source_proposal_ref"]
    assert bundle.source_proposal_ref.startswith("copilot-proposal:")
    assert bundle.created_at == "2026-12-16T12:00:00Z"
    assert '"source_proposal_ref"' in payload


def test_bundle_rejects_work_package_without_verified_source_proposal() -> None:
    work_package, study, task, visit, parent, body = _inputs()
    work_package["copilot_advisory"] = {}
    work_package["correlation_manifest"] = {
        **work_package["correlation_manifest"],
        "advisory_artifact_ref": None,
        "advisory_sha256": None,
    }
    work_package["advisory_present"] = False
    work_package["source_proposal_ref"] = None

    with pytest.raises(
        GitHubResearchLoveIntakePersistenceError,
        match="requires a verified Copilot source proposal",
    ):
        build_github_research_love_intake_bundle(
            work_package=work_package,
            study=study,
            task=task,
            visit=visit,
            subject_handle=_handle(body),
            parent_revision=parent,
            created_at="2026-12-16T12:00:00Z",
        )


def test_bundle_rejects_subject_text_different_from_authoritative_issue_body() -> None:
    work_package, study, task, visit, parent, body = _inputs()
    forged_study = {**study, "subject_text": body + " Copilot-added text."}

    with pytest.raises(
        GitHubResearchLoveIntakePersistenceError,
        match="does not match the authoritative GitHub request body",
    ):
        build_github_research_love_intake_bundle(
            work_package=work_package,
            study=forged_study,
            task=task,
            visit=visit,
            subject_handle=_handle(forged_study["subject_text"]),
            parent_revision=parent,
            created_at="2026-12-16T12:00:00Z",
        )


def test_bundle_rejects_mismatched_memfd_digest() -> None:
    work_package, study, task, visit, parent, _ = _inputs()
    wrong = _handle("autre contenu")
    with pytest.raises(GitHubResearchLoveIntakePersistenceError, match="does not match"):
        build_github_research_love_intake_bundle(
            work_package=work_package,
            study=study,
            task=task,
            visit=visit,
            subject_handle=wrong,
            parent_revision=parent,
            created_at="2026-12-16T12:00:00Z",
        )


@pytest.mark.asyncio
async def test_cellular_persistence_writes_cas_before_revision_and_reads_back() -> None:
    bundle, parent, body = _bundle()
    client = _CellClient(parent)
    receipt = await persist_github_research_love_intake_cellular(
        client, bundle, _handle(body)
    )
    assert receipt.readback_verified
    assert receipt.action == "created"
    assert client.calls == [
        "context.revision.get",
        "context.revision.get",
        "context.object.get",
        "context.artifact.descriptor.get",
        "context.artifact.put",
        "context.object.put",
        "context.revision.put",
        "context.revision.get",
        "context.object.get",
        "context.artifact.descriptor.get",
        "context.artifact.get",
    ]


@pytest.mark.asyncio
async def test_cellular_loader_rejects_scheduler_scoped_client_before_sql_read() -> None:
    bundle, parent, _ = _bundle()
    client = _CellClient(parent)
    client.supports_artifact_streams = False

    with pytest.raises(
        GitHubResearchLoveIntakePersistenceError,
        match="component-scoped PostgreSQL memfd access",
    ):
        await load_github_research_love_intake_cellular(
            client,
            bundle.work_package_ref,
        )

    assert client.calls == []


@pytest.mark.asyncio
async def test_cellular_loader_rehydrates_verified_proposal_and_subject_from_sql() -> None:
    bundle, parent, body = _bundle()
    client = _CellClient(parent)
    receipt = await persist_github_research_love_intake_cellular(
        client, bundle, _handle(body)
    )
    assert receipt.readback_verified

    restored = await load_github_research_love_intake_cellular(
        client,
        bundle.work_package_ref,
    )

    assert restored.work_package_ref == bundle.work_package_ref
    assert restored.source_proposal_ref == bundle.source_proposal_ref
    assert restored.subject_artifact_ref == bundle.subject_artifact.artifact_ref
    assert restored.subject_text == body
    assert restored.study["subject_text"] == body
    expected_body_digest = "sha256:" + hashlib.sha256(
        body.encode("utf-8")
    ).hexdigest()
    assert bundle.subject_artifact.content_digest == expected_body_digest
    assert (
        bundle.intake_object.metadata["authoritative_body_sha256"]
        == expected_body_digest
    )
    assert restored.specialist_task["task_ref"] == "specialist-task:love-42"
    assert restored.laboratory_visit["visit_ref"] == "laboratory-visit:love-42"


@pytest.mark.asyncio
async def test_cellular_loader_rejects_tampered_source_proposal_identity() -> None:
    bundle, parent, body = _bundle()
    client = _CellClient(parent)
    await persist_github_research_love_intake_cellular(
        client, bundle, _handle(body)
    )
    payload = json.loads(client.entities[bundle.intake_object.object_ref]["body"])
    payload["source_proposal_ref"] = "copilot-proposal:" + "0" * 64
    client.entities[bundle.intake_object.object_ref]["body"] = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    client.entities[bundle.intake_object.object_ref]["content_digest"] = (
        "sha256:" + hashlib.sha256(
            client.entities[bundle.intake_object.object_ref]["body"].encode("utf-8")
        ).hexdigest()
    )

    with pytest.raises(
        GitHubResearchLoveIntakePersistenceError,
        match="durable intake payload does not match|source proposal reference is not consistent",
    ):
        await load_github_research_love_intake_cellular(
            client,
            bundle.work_package_ref,
        )


@pytest.mark.asyncio
async def test_cellular_loader_rejects_tampered_authoritative_body_digest() -> None:
    bundle, parent, body = _bundle()
    client = _CellClient(parent)
    await persist_github_research_love_intake_cellular(
        client, bundle, _handle(body)
    )
    object_value = client.entities[bundle.intake_object.object_ref]
    payload = json.loads(object_value["body"])
    payload["authoritative_body_sha256"] = "sha256:" + "0" * 64
    object_value["body"] = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    object_value["content_digest"] = (
        "sha256:" + hashlib.sha256(object_value["body"].encode("utf-8")).hexdigest()
    )

    with pytest.raises(
        GitHubResearchLoveIntakePersistenceError,
        match="durable intake payload does not match",
    ):
        await load_github_research_love_intake_cellular(
            client,
            bundle.work_package_ref,
        )


@pytest.mark.asyncio
async def test_cellular_persistence_is_idempotent_on_exact_replay() -> None:
    bundle, parent, body = _bundle()
    client = _CellClient(parent)
    first = await persist_github_research_love_intake_cellular(client, bundle, _handle(body))
    second = await persist_github_research_love_intake_cellular(client, bundle, _handle(body))
    assert first.action == "created"
    assert second.action == "replay"
    assert second.readback_verified


def test_rehydration_restores_authoritative_subject_text() -> None:
    bundle, _, body = _bundle()
    restored = rehydrate_github_research_love_study(
        bundle.intake_object.to_mapping(), body
    )
    assert restored["subject_text"] == body
    assert restored["request_authoritative"] is True



@pytest.mark.asyncio
async def test_cellular_persistence_rejects_immutable_object_collision() -> None:
    bundle, parent, body = _bundle()
    client = _CellClient(parent)
    client.entities[bundle.intake_object.object_ref] = {
        **bundle.intake_object.to_mapping(),
        "title": "different intake",
    }
    with pytest.raises(GitHubResearchLoveIntakePersistenceError, match="collision"):
        await persist_github_research_love_intake_cellular(
            client, bundle, _handle(body)
        )
    assert "context.artifact.put" not in client.calls
