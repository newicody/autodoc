"""Durable GitHub research intake on the existing PostgreSQL cellular authority.

The request, study, specialist task and visit are committed as one immutable
intake object/revision. The authoritative subject body is stored separately in
the existing CAS through context.artifact.put and its memfd DataHandle.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from context.context_revision_sql_authority_0287 import (
    CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
    CONTEXT_AUTHORITY_OBJECT_SCHEMA,
    CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    ContextArtifactDescriptor,
    ContextAuthorityObject,
    ContextRevision,
    ContextRevisionMembership,
)
from context.correlated_research_work_package_0287 import (
    ORIENTATION_WORK_PACKAGE_SCHEMA,
    verified_copilot_source_proposal_ref_from_work_package,
)
from contracts.data_handle import DataHandle

INTAKE_SCHEMA_V1 = "missipy.github.research_love_intake_bundle.v1"
INTAKE_SCHEMA = "missipy.github.research_love_intake_bundle.v2"
INTAKE_OBJECT_KIND = "github-research-intake"
INTAKE_CONTENT_SCHEMA_V1 = "missipy.github.research_love_intake_bundle_content.v1"
INTAKE_CONTENT_SCHEMA = "missipy.github.research_love_intake_bundle_content.v2"
SUBJECT_CONTENT_SCHEMA = "missipy.github.research_love_subject_text.v1"


class GitHubResearchLoveIntakePersistenceError(RuntimeError):
    """The immutable intake could not be committed or rehydrated safely."""


class PostgreSqlIntakeCellClient(Protocol):
    @property
    def supports_artifact_streams(self) -> bool: ...

    def iter_artifact_chunks(self, handle_id: str) -> Any: ...

    def release_artifact(self, handle_id: str) -> None: ...

    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        *,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> dict[str, Any]: ...


@dataclass(frozen=True, slots=True)
class GitHubResearchLoveIntakeBundle:
    """Canonical typed intake bundle, excluding the separately stored body."""

    schema: str
    intake_ref: str
    revision_ref: str
    parent_revision_ref: str
    context_ref: str
    subject_artifact: ContextArtifactDescriptor
    intake_object: ContextAuthorityObject
    work_package_ref: str
    source_proposal_ref: str | None
    created_at: str
    provenance: Mapping[str, Any]

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "intake_ref": self.intake_ref,
            "revision_ref": self.revision_ref,
            "parent_revision_ref": self.parent_revision_ref,
            "context_ref": self.context_ref,
            "subject_artifact": self.subject_artifact.to_mapping(),
            "intake_object": self.intake_object.to_mapping(),
            "work_package_ref": self.work_package_ref,
            "source_proposal_ref": self.source_proposal_ref,
            "created_at": self.created_at,
            "provenance": dict(self.provenance),
        }


@dataclass(frozen=True, slots=True)
class GitHubResearchLoveIntakeSnapshot:
    """Verified SDF-ready intake view rehydrated from SQL authority and CAS."""

    intake_ref: str
    revision_ref: str
    context_ref: str
    work_package_ref: str
    source_proposal_ref: str
    subject_artifact_ref: str
    created_at: str
    work_package: Mapping[str, Any]
    study: Mapping[str, Any]
    specialist_task: Mapping[str, Any]
    laboratory_visit: Mapping[str, Any]
    subject_text: str


@dataclass(frozen=True, slots=True)
class GitHubResearchLoveIntakeReceipt:
    """Readback proof for one immutable, replay-safe intake commit."""

    intake_ref: str
    revision_ref: str
    subject_artifact_ref: str
    readback_verified: bool
    action: str

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.github.research_love_intake_receipt.v1",
            "intake_ref": self.intake_ref,
            "revision_ref": self.revision_ref,
            "subject_artifact_ref": self.subject_artifact_ref,
            "readback_verified": self.readback_verified,
            "action": self.action,
            "postgresql_is_authority": True,
            "cas_is_content_store": True,
            "memfd_used_for_subject_body": True,
            "qdrant_write_performed": False,
            "scheduler_authorization_granted": False,
        }


def build_github_research_love_intake_bundle(
    *,
    work_package: Mapping[str, Any],
    study: Mapping[str, Any],
    task: Mapping[str, Any],
    visit: Mapping[str, Any],
    subject_handle: DataHandle,
    parent_revision: Mapping[str, Any],
    created_at: str,
) -> GitHubResearchLoveIntakeBundle:
    """Build deterministic immutable SQL records from validated contracts."""
    if not all(isinstance(value, Mapping) for value in (work_package, study, task, visit, parent_revision)):
        raise TypeError("intake inputs and parent revision must be mappings")
    if study.get("request_authoritative") is not True:
        raise GitHubResearchLoveIntakePersistenceError("study request is not authoritative")
    if study.get("global_synthesis_created") is not False or study.get("scheduler_route_created") is not False:
        raise GitHubResearchLoveIntakePersistenceError("study contains derived authority claims")
    if task.get("scheduler_submission_required") is not True:
        raise GitHubResearchLoveIntakePersistenceError("task must require Scheduler submission")
    if task.get("scheduler_decision_embedded") is not False or task.get("specialist_can_launch_followups") is not False:
        raise GitHubResearchLoveIntakePersistenceError("task embeds execution authority")
    work_package_ref = _required_text(work_package, "work_package_ref")
    if not work_package_ref.startswith("research-work-package:"):
        raise GitHubResearchLoveIntakePersistenceError("invalid work_package_ref")
    try:
        source_proposal_ref = (
            verified_copilot_source_proposal_ref_from_work_package(work_package)
        )
    except (TypeError, ValueError) as exc:
        raise GitHubResearchLoveIntakePersistenceError(
            f"work-package source proposal lineage is invalid: {exc}"
        ) from exc
    if not isinstance(source_proposal_ref, str):
        raise GitHubResearchLoveIntakePersistenceError(
            "SDF intake requires a verified Copilot source proposal"
        )
    parent_ref = _required_text(parent_revision, "revision_ref")
    context_ref = _required_text(parent_revision, "context_ref")
    if not parent_ref.startswith("context-revision:"):
        raise GitHubResearchLoveIntakePersistenceError("invalid parent revision")
    if parent_revision.get("validation_status") != "accepted":
        raise GitHubResearchLoveIntakePersistenceError("parent revision is not accepted")
    if subject_handle.content_schema != SUBJECT_CONTENT_SCHEMA:
        raise GitHubResearchLoveIntakePersistenceError("subject DataHandle schema mismatch")
    if not subject_handle.hash.startswith("sha256:"):
        raise GitHubResearchLoveIntakePersistenceError("subject DataHandle must carry SHA-256")
    request = work_package.get("authoritative_request")
    if not isinstance(request, Mapping):
        raise GitHubResearchLoveIntakePersistenceError(
            "work package authoritative request is missing"
        )
    authoritative_body = _required_text(request, "body")
    body = study.get("subject_text")
    if not isinstance(body, str) or not body:
        raise GitHubResearchLoveIntakePersistenceError("study subject_text is empty")
    if body != authoritative_body:
        raise GitHubResearchLoveIntakePersistenceError(
            "study subject_text does not match the authoritative GitHub request body"
        )
    body_bytes = body.encode("utf-8")
    digest = "sha256:" + hashlib.sha256(body_bytes).hexdigest()
    if subject_handle.hash != digest or subject_handle.size_bytes != len(body_bytes):
        raise GitHubResearchLoveIntakePersistenceError("subject DataHandle does not match authoritative body")
    suffix = _intake_suffix(work_package_ref)
    intake_ref = f"github-research-intake:{suffix}"
    artifact_ref = f"artifact:github-research-subject-{suffix}"
    object_ref = f"context-object:github-research-intake-{suffix}"
    revision_ref = f"context-revision:github-research-intake-{suffix}"
    storage_ref = "cas:sha256:" + digest.removeprefix("sha256:")
    artifact = ContextArtifactDescriptor(
        schema=CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
        artifact_ref=artifact_ref,
        content_schema_ref=SUBJECT_CONTENT_SCHEMA,
        content_digest=digest,
        storage_ref=storage_ref,
        media_type="text/plain; charset=utf-8",
        byte_count=len(body_bytes),
        created_at=created_at,
        metadata={
            "intake_ref": intake_ref,
            "work_package_ref": work_package_ref,
            "role": "authoritative-subject-text",
        },
    )
    study_without_body = dict(study)
    study_without_body.pop("subject_text", None)
    provenance = _without_inline_content(work_package)
    payload = {
        "schema": INTAKE_SCHEMA,
        "intake_ref": intake_ref,
        "work_package_ref": work_package_ref,
        "source_proposal_ref": source_proposal_ref,
        "authoritative_body_sha256": digest,
        "study": study_without_body,
        "subject_artifact_ref": artifact_ref,
        "specialist_task": dict(task),
        "laboratory_visit": dict(visit),
        "provenance": provenance,
        "created_at": created_at,
        "execution_authorized": False,
        "proposal_only": True,
    }
    encoded = _canonical_json(payload)
    object_digest = "sha256:" + hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    intake_object = ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=object_ref,
        object_kind=INTAKE_OBJECT_KIND,
        content_schema_ref=INTAKE_CONTENT_SCHEMA,
        content_digest=object_digest,
        title=f"GitHub research intake {work_package_ref}",
        body=encoded,
        media_type="application/json",
        byte_count=len(encoded.encode("utf-8")),
        metadata={
            "intake_ref": intake_ref,
            "work_package_ref": work_package_ref,
            "source_proposal_ref": source_proposal_ref,
            "authoritative_body_sha256": digest,
            "subject_artifact_ref": artifact_ref,
            "source_issue": _without_inline_content({"source_issue": work_package.get("source_issue")}).get("source_issue"),
            "source_candidate_ref": work_package.get("source_candidate_ref"),
            "request_authoritative": True,
        },
    )
    ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=revision_ref,
        context_ref=context_ref,
        parent_revision_refs=(parent_ref,),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=object_ref,
                state="active",
            ),
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=artifact_ref,
                state="active",
            ),
        ),
        validation_status="accepted",
        significance="material",
        evidence_refs=tuple(sorted(set(_string_refs(work_package.get("evidence_refs")) + (artifact_ref,)))),
        created_at=created_at,
        metadata={
            "intake_ref": intake_ref,
            "work_package_ref": work_package_ref,
            "source_proposal_ref": source_proposal_ref,
            "authoritative_body_sha256": digest,
            "intake_object_ref": object_ref,
            "subject_artifact_ref": artifact_ref,
            "proposal_only": True,
            "execution_authorized": False,
        },
    )
    return GitHubResearchLoveIntakeBundle(
        schema=INTAKE_SCHEMA,
        intake_ref=intake_ref,
        revision_ref=revision_ref,
        parent_revision_ref=parent_ref,
        context_ref=context_ref,
        subject_artifact=artifact,
        intake_object=intake_object,
        work_package_ref=work_package_ref,
        source_proposal_ref=source_proposal_ref,
        created_at=created_at,
        provenance=provenance,
    )


async def persist_github_research_love_intake_cellular(
    client: PostgreSqlIntakeCellClient,
    bundle: GitHubResearchLoveIntakeBundle,
    subject_handle: DataHandle,
) -> GitHubResearchLoveIntakeReceipt:
    """Persist CAS bytes, descriptor, intake object and revision via CELL_MESSAGE."""
    if not isinstance(bundle, GitHubResearchLoveIntakeBundle):
        raise TypeError("bundle must be GitHubResearchLoveIntakeBundle")
    if not isinstance(subject_handle, DataHandle):
        raise TypeError("subject_handle must be DataHandle")
    if subject_handle.hash != bundle.subject_artifact.content_digest or subject_handle.size_bytes != bundle.subject_artifact.byte_count:
        raise GitHubResearchLoveIntakePersistenceError("subject handle differs from planned artifact")
    parent_result = await client.execute("context.revision.get", {"revision_ref": bundle.parent_revision_ref})
    parent = parent_result.get("revision")
    if not isinstance(parent, Mapping) or parent.get("validation_status") != "accepted":
        raise GitHubResearchLoveIntakePersistenceError("accepted parent revision is unavailable")
    existing_revision = await client.execute("context.revision.get", {"revision_ref": bundle.revision_ref})
    existing_object = await client.execute("context.object.get", {"object_ref": bundle.intake_object.object_ref})
    existing_artifact = await client.execute("context.artifact.descriptor.get", {"artifact_ref": bundle.subject_artifact.artifact_ref})
    _assert_same_or_absent(existing_object.get("object"), bundle.intake_object.to_mapping(), "intake object")
    _assert_same_or_absent(existing_artifact.get("artifact"), bundle.subject_artifact.to_mapping(), "subject artifact")
    expected_revision = _revision_mapping(bundle)
    _assert_same_or_absent(existing_revision.get("revision"), expected_revision, "intake revision")
    if existing_revision.get("revision") is None:
        await client.execute(
            "context.artifact.put",
            {**bundle.subject_artifact.to_mapping(), "input_handle_id": subject_handle.handle_id},
            data_handles=(subject_handle,),
        )
        await client.execute("context.object.put", bundle.intake_object.to_mapping())
        await client.execute("context.revision.put", expected_revision)
    revision_readback = await client.execute("context.revision.get", {"revision_ref": bundle.revision_ref})
    object_readback = await client.execute("context.object.get", {"object_ref": bundle.intake_object.object_ref})
    artifact_readback = await client.execute("context.artifact.descriptor.get", {"artifact_ref": bundle.subject_artifact.artifact_ref})
    if revision_readback.get("revision") != expected_revision:
        raise GitHubResearchLoveIntakePersistenceError("intake revision readback mismatch")
    _assert_same_or_absent(object_readback.get("object"), bundle.intake_object.to_mapping(), "intake object")
    _assert_same_or_absent(artifact_readback.get("artifact"), bundle.subject_artifact.to_mapping(), "subject artifact")
    content_readback = await client.execute(
        "context.artifact.get",
        {"artifact_ref": bundle.subject_artifact.artifact_ref},
    )
    returned_descriptor = content_readback.get("artifact")
    returned_handle = content_readback.get("artifact_data_handle")
    if returned_descriptor != bundle.subject_artifact.to_mapping() or not isinstance(returned_handle, Mapping):
        raise GitHubResearchLoveIntakePersistenceError("CAS content readback metadata mismatch")
    handle_id = returned_handle.get("handle_id")
    if not isinstance(handle_id, str) or not handle_id:
        raise GitHubResearchLoveIntakePersistenceError("CAS content readback handle is missing")
    digest = hashlib.sha256()
    byte_count = 0
    try:
        for chunk in client.iter_artifact_chunks(handle_id):
            digest.update(chunk)
            byte_count += len(chunk)
    finally:
        client.release_artifact(handle_id)
    if (
        "sha256:" + digest.hexdigest() != bundle.subject_artifact.content_digest
        or byte_count != bundle.subject_artifact.byte_count
    ):
        raise GitHubResearchLoveIntakePersistenceError("CAS content readback digest mismatch")
    return GitHubResearchLoveIntakeReceipt(
        intake_ref=bundle.intake_ref,
        revision_ref=bundle.revision_ref,
        subject_artifact_ref=bundle.subject_artifact.artifact_ref,
        readback_verified=True,
        action="replay" if existing_revision.get("revision") is not None else "created",
    )


def rehydrate_github_research_love_study(
    intake_object: Mapping[str, Any],
    subject_text: str,
) -> dict[str, Any]:
    """Restore the full LoveStudyRequest mapping after authorized CAS retrieval."""
    if intake_object.get("object_kind") != INTAKE_OBJECT_KIND:
        raise GitHubResearchLoveIntakePersistenceError("object is not a GitHub research intake")
    try:
        payload = json.loads(str(intake_object["body"]))
    except (KeyError, json.JSONDecodeError) as exc:
        raise GitHubResearchLoveIntakePersistenceError("intake object body is invalid") from exc
    if not isinstance(payload, dict) or payload.get("schema") not in {
        INTAKE_SCHEMA_V1,
        INTAKE_SCHEMA,
    }:
        raise GitHubResearchLoveIntakePersistenceError("unsupported intake payload")
    study = payload.get("study")
    if not isinstance(study, dict):
        raise GitHubResearchLoveIntakePersistenceError("intake study is missing")
    return {**study, "subject_text": subject_text}




async def _verify_orientation_source_issue_snapshot(
    client: PostgreSqlIntakeCellClient,
    *,
    provenance: Mapping[str, Any],
    evidence_refs: Sequence[str],
    subject_text: str,
) -> None:
    """Rehydrate the exact Issue snapshot referenced by an orientation proposal."""
    if provenance.get("schema") != ORIENTATION_WORK_PACKAGE_SCHEMA:
        return
    manifest = provenance.get("correlation_manifest")
    request = provenance.get("authoritative_request")
    source_issue = provenance.get("source_issue")
    if not all(isinstance(item, Mapping) for item in (manifest, request, source_issue)):
        raise GitHubResearchLoveIntakePersistenceError(
            "orientation source Issue provenance is incomplete"
        )
    source_ref = _required_text(
        manifest, "source_issue_snapshot_artifact_ref"
    )
    source_digest = _required_text(
        manifest, "source_issue_snapshot_sha256"
    )
    if (
        not source_ref.startswith("artifact:github-source-issue-")
        or len(source_digest) != 64
        or any(character not in "0123456789abcdef" for character in source_digest)
        or source_ref not in evidence_refs
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "orientation source Issue snapshot is not a valid intake evidence reference"
        )
    result = await client.execute(
        "context.artifact.get",
        {"artifact_ref": source_ref},
    )
    raw_descriptor = result.get("artifact")
    raw_handle = result.get("artifact_data_handle")
    if not isinstance(raw_descriptor, Mapping) or not isinstance(raw_handle, Mapping):
        raise GitHubResearchLoveIntakePersistenceError(
            "orientation source Issue snapshot CAS descriptor or handle is missing"
        )
    try:
        descriptor = ContextArtifactDescriptor(**dict(raw_descriptor))
        handle = DataHandle.from_mapping(raw_handle)
    except (TypeError, ValueError) as exc:
        raise GitHubResearchLoveIntakePersistenceError(
            "orientation source Issue snapshot descriptor or handle is invalid"
        ) from exc
    if (
        descriptor.artifact_ref != source_ref
        or descriptor.content_schema_ref
        != "missipy.github.issue.source_snapshot.v1"
        or descriptor.content_digest != "sha256:" + source_digest
        or handle.content_schema != descriptor.content_schema_ref
        or handle.hash != descriptor.content_digest
        or handle.size_bytes != descriptor.byte_count
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "orientation source Issue snapshot CAS handle differs from its SQL descriptor"
        )
    source_bytes = bytearray()
    try:
        for chunk in client.iter_artifact_chunks(handle.handle_id):
            source_bytes.extend(chunk)
    finally:
        client.release_artifact(handle.handle_id)
    if (
        "sha256:" + hashlib.sha256(source_bytes).hexdigest()
        != descriptor.content_digest
        or len(source_bytes) != descriptor.byte_count
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "orientation source Issue snapshot CAS digest or size mismatch"
        )
    try:
        snapshot = json.loads(source_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GitHubResearchLoveIntakePersistenceError(
            "orientation source Issue snapshot is not valid UTF-8 JSON"
        ) from exc
    request_ref = _required_text(request, "artifact_ref")
    request_digest = _required_text(request, "body_sha256")
    request_revision_timestamp = _required_text(
        request, "request_revision_timestamp"
    )
    body = snapshot.get("body") if isinstance(snapshot, Mapping) else None
    title = snapshot.get("title") if isinstance(snapshot, Mapping) else None
    snapshot_timestamp = (
        snapshot.get("updated_at") if isinstance(snapshot, Mapping) else None
    )
    snapshot_repository = (
        snapshot.get("repository") if isinstance(snapshot, Mapping) else None
    )
    snapshot_issue_number = (
        snapshot.get("issue_number") if isinstance(snapshot, Mapping) else None
    )
    if (
        not isinstance(snapshot, Mapping)
        or snapshot.get("schema") != "missipy.github.issue.source_snapshot.v1"
        or snapshot_repository != request.get("repository")
        or snapshot_issue_number != request.get("issue_number")
        or snapshot.get("html_url") != request.get("issue_url")
        or snapshot.get("issue_ref")
        != f"github-frame:{snapshot_repository}/issues/{snapshot_issue_number}"
        or snapshot.get("request_artifact_ref") != request_ref
        or not isinstance(title, str)
        or not title
        or snapshot_timestamp != request_revision_timestamp
        or not request_revision_timestamp.endswith("Z")
        or not isinstance(body, str)
        or body != subject_text
        or hashlib.sha256(body.encode("utf-8")).hexdigest() != request_digest
        or source_issue.get("number") != snapshot_issue_number
        or source_issue.get("url") != snapshot.get("html_url")
        or request_ref != (
            f"github-request:{snapshot_repository}:{snapshot_issue_number}:"
            + hashlib.sha256(
                (
                    str(snapshot_repository)
                    + str(snapshot_issue_number)
                    + request_revision_timestamp
                    + title
                    + body
                ).encode("utf-8")
            ).hexdigest()[:16]
        )
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "orientation source Issue snapshot differs from its authoritative request"
        )


async def load_github_research_love_intake_cellular(
    client: PostgreSqlIntakeCellClient,
    work_package_ref: str,
) -> GitHubResearchLoveIntakeSnapshot:
    """Load one claimed work package through the existing SQL cell and CAS."""
    if not isinstance(work_package_ref, str) or not work_package_ref.startswith(
        "research-work-package:"
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "work_package_ref must identify a correlated research package"
        )
    if client.supports_artifact_streams is not True:
        raise GitHubResearchLoveIntakePersistenceError(
            "intake readback requires component-scoped PostgreSQL memfd access"
        )
    suffix = _intake_suffix(work_package_ref)
    intake_ref = f"github-research-intake:{suffix}"
    object_ref = f"context-object:github-research-intake-{suffix}"
    revision_ref = f"context-revision:github-research-intake-{suffix}"
    expected_artifact_ref = f"artifact:github-research-subject-{suffix}"

    bundle = await client.execute(
        "context.revision.bundle.read",
        {"revision_ref": revision_ref},
    )
    raw_revision = bundle.get("revision")
    raw_objects = bundle.get("objects")
    raw_artifacts = bundle.get("artifacts")
    if not isinstance(raw_revision, Mapping):
        raise GitHubResearchLoveIntakePersistenceError(
            "durable research intake revision is missing"
        )
    if not isinstance(raw_objects, list) or not isinstance(raw_artifacts, list):
        raise GitHubResearchLoveIntakePersistenceError(
            "durable research intake bundle is malformed"
        )
    try:
        raw_memberships = raw_revision.get("memberships")
        if not isinstance(raw_memberships, (list, tuple)) or not all(
            isinstance(item, Mapping) for item in raw_memberships
        ):
            raise TypeError("revision memberships are malformed")
        typed_revision = ContextRevision(
            schema=_required_text(raw_revision, "schema"),
            revision_ref=_required_text(raw_revision, "revision_ref"),
            context_ref=_required_text(raw_revision, "context_ref"),
            parent_revision_refs=tuple(raw_revision.get("parent_revision_refs", ())),
            memberships=tuple(
                ContextRevisionMembership(**dict(item))
                for item in raw_memberships
            ),
            validation_status=_required_text(raw_revision, "validation_status"),
            significance=_required_text(raw_revision, "significance"),
            evidence_refs=tuple(raw_revision.get("evidence_refs", ())),
            producer_task_ref=raw_revision.get("producer_task_ref"),
            producer_specialist_ref=raw_revision.get("producer_specialist_ref"),
            producer_laboratory_ref=raw_revision.get("producer_laboratory_ref"),
            created_at=_required_text(raw_revision, "created_at"),
            metadata=(
                dict(raw_revision.get("metadata", {}))
                if isinstance(raw_revision.get("metadata"), Mapping)
                else {}
            ),
        )
    except (TypeError, ValueError) as exc:
        raise GitHubResearchLoveIntakePersistenceError(
            "PostgreSQL returned an invalid intake context revision"
        ) from exc
    if (
        typed_revision.revision_ref != revision_ref
        or typed_revision.validation_status != "accepted"
        or typed_revision.to_mapping() != dict(raw_revision)
        or len(typed_revision.parent_revision_refs) != 1
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "durable research intake revision is not exact, accepted or correctly parented"
        )
    context_ref = typed_revision.context_ref
    revision_metadata = typed_revision.metadata
    if not isinstance(revision_metadata, Mapping) or (
        revision_metadata.get("intake_ref") != intake_ref
        or revision_metadata.get("work_package_ref") != work_package_ref
        or revision_metadata.get("source_proposal_ref") is None
        or not isinstance(revision_metadata.get("authoritative_body_sha256"), str)
        or revision_metadata.get("execution_authorized") is not False
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "durable intake revision metadata does not match the claimed work package"
        )
    memberships = typed_revision.memberships
    membership_pairs = {
        (item.object_ref, item.state) for item in memberships
    }
    if membership_pairs != {
        (object_ref, "active"),
        (expected_artifact_ref, "active"),
    } or len(memberships) != 2:
        raise GitHubResearchLoveIntakePersistenceError(
            "durable intake revision does not contain its exact object/artifact membership"
        )

    if len(raw_objects) != 1 or not isinstance(raw_objects[0], Mapping):
        raise GitHubResearchLoveIntakePersistenceError(
            "durable intake object membership is missing or ambiguous"
        )
    try:
        intake_object = ContextAuthorityObject(**dict(raw_objects[0]))
    except (TypeError, ValueError) as exc:
        raise GitHubResearchLoveIntakePersistenceError(
            "PostgreSQL returned an invalid intake authority object"
        ) from exc
    if (
        intake_object.object_ref != object_ref
        or intake_object.object_kind != INTAKE_OBJECT_KIND
        or intake_object.content_schema_ref != INTAKE_CONTENT_SCHEMA
        or not intake_object.body
        or intake_object.metadata.get("intake_ref") != intake_ref
        or intake_object.metadata.get("work_package_ref") != work_package_ref
        or intake_object.metadata.get("source_proposal_ref")
        != revision_metadata.get("source_proposal_ref")
        or intake_object.metadata.get("authoritative_body_sha256")
        != revision_metadata.get("authoritative_body_sha256")
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "durable intake object metadata or schema mismatch"
        )
    body_bytes = intake_object.body.encode("utf-8")
    if (
        intake_object.content_digest
        != "sha256:" + hashlib.sha256(body_bytes).hexdigest()
        or intake_object.byte_count != len(body_bytes)
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "durable intake object body digest or size mismatch"
        )
    try:
        payload = json.loads(intake_object.body)
    except json.JSONDecodeError as exc:
        raise GitHubResearchLoveIntakePersistenceError(
            "durable intake object body is invalid JSON"
        ) from exc
    if (
        not isinstance(payload, dict)
        or payload.get("schema") != INTAKE_SCHEMA
        or _canonical_json(payload) != intake_object.body
        or payload.get("intake_ref") != intake_ref
        or payload.get("work_package_ref") != work_package_ref
        or payload.get("source_proposal_ref")
        != revision_metadata.get("source_proposal_ref")
        or payload.get("authoritative_body_sha256")
        != revision_metadata.get("authoritative_body_sha256")
        or payload.get("proposal_only") is not True
        or payload.get("execution_authorized") is not False
        or payload.get("subject_artifact_ref") != expected_artifact_ref
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "durable intake payload does not match its immutable identity"
        )
    provenance = payload.get("provenance")
    if not isinstance(provenance, Mapping):
        raise GitHubResearchLoveIntakePersistenceError(
            "durable intake work-package provenance is missing"
        )
    try:
        verified_proposal_ref = (
            verified_copilot_source_proposal_ref_from_work_package(provenance)
        )
    except (TypeError, ValueError) as exc:
        raise GitHubResearchLoveIntakePersistenceError(
            f"durable work-package proposal lineage is invalid: {exc}"
        ) from exc
    source_proposal_ref = payload.get("source_proposal_ref")
    if (
        not isinstance(verified_proposal_ref, str)
        or source_proposal_ref != verified_proposal_ref
        or revision_metadata.get("source_proposal_ref") != verified_proposal_ref
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "source proposal reference is not consistent across SQL intake records"
        )

    if len(raw_artifacts) != 1 or not isinstance(raw_artifacts[0], Mapping):
        raise GitHubResearchLoveIntakePersistenceError(
            "durable subject artifact membership is missing or ambiguous"
        )
    try:
        artifact = ContextArtifactDescriptor(**dict(raw_artifacts[0]))
    except (TypeError, ValueError) as exc:
        raise GitHubResearchLoveIntakePersistenceError(
            "PostgreSQL returned an invalid subject artifact descriptor"
        ) from exc
    if (
        artifact.artifact_ref != expected_artifact_ref
        or artifact.content_schema_ref != SUBJECT_CONTENT_SCHEMA
        or artifact.content_digest != payload.get("authoritative_body_sha256")
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "subject artifact identity or content schema mismatch"
        )
    artifact_result = await client.execute(
        "context.artifact.get",
        {"artifact_ref": expected_artifact_ref},
    )
    if artifact_result.get("artifact") != artifact.to_mapping():
        raise GitHubResearchLoveIntakePersistenceError(
            "subject artifact descriptor readback mismatch"
        )
    raw_handle = artifact_result.get("artifact_data_handle")
    if not isinstance(raw_handle, Mapping):
        raise GitHubResearchLoveIntakePersistenceError(
            "subject artifact CAS content handle is missing"
        )
    try:
        handle = DataHandle.from_mapping(raw_handle)
    except (TypeError, ValueError) as exc:
        raise GitHubResearchLoveIntakePersistenceError(
            "subject artifact CAS DataHandle is invalid"
        ) from exc
    if (
        handle.content_schema != artifact.content_schema_ref
        or handle.hash != artifact.content_digest
        or handle.size_bytes != artifact.byte_count
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "subject artifact CAS handle differs from its SQL descriptor"
        )
    subject_bytes = bytearray()
    try:
        for chunk in client.iter_artifact_chunks(handle.handle_id):
            subject_bytes.extend(chunk)
    finally:
        client.release_artifact(handle.handle_id)
    if (
        "sha256:" + hashlib.sha256(subject_bytes).hexdigest()
        != artifact.content_digest
        or len(subject_bytes) != artifact.byte_count
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "subject artifact CAS content digest or size mismatch"
        )
    try:
        subject_text = bytes(subject_bytes).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise GitHubResearchLoveIntakePersistenceError(
            "authoritative subject artifact is not valid UTF-8"
        ) from exc
    await _verify_orientation_source_issue_snapshot(
        client,
        provenance=provenance,
        evidence_refs=typed_revision.evidence_refs,
        subject_text=subject_text,
    )
    study = rehydrate_github_research_love_study(
        intake_object.to_mapping(),
        subject_text,
    )
    specialist_task = payload.get("specialist_task")
    laboratory_visit = payload.get("laboratory_visit")
    if not isinstance(specialist_task, Mapping) or not isinstance(
        laboratory_visit, Mapping
    ):
        raise GitHubResearchLoveIntakePersistenceError(
            "durable specialist task or laboratory visit is missing"
        )
    return GitHubResearchLoveIntakeSnapshot(
        intake_ref=intake_ref,
        revision_ref=revision_ref,
        context_ref=context_ref,
        work_package_ref=work_package_ref,
        source_proposal_ref=verified_proposal_ref,
        subject_artifact_ref=artifact.artifact_ref,
        created_at=_required_text(payload, "created_at"),
        work_package=dict(provenance),
        study=study,
        specialist_task=dict(specialist_task),
        laboratory_visit=dict(laboratory_visit),
        subject_text=subject_text,
    )


def _intake_suffix(work_package_ref: str) -> str:
    seed = f"{INTAKE_SCHEMA}\0{work_package_ref}".encode()
    return hashlib.sha256(seed).hexdigest()[:20]


def _revision_mapping(bundle: GitHubResearchLoveIntakeBundle) -> dict[str, object]:
    return ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=bundle.revision_ref,
        context_ref=bundle.context_ref,
        parent_revision_refs=(bundle.parent_revision_ref,),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=bundle.intake_object.object_ref,
                state="active",
            ),
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=bundle.subject_artifact.artifact_ref,
                state="active",
            ),
        ),
        validation_status="accepted",
        significance="material",
        evidence_refs=tuple(sorted(set(_string_refs(bundle.provenance.get("evidence_refs")) + (bundle.subject_artifact.artifact_ref,)))),
        created_at=bundle.created_at,
        metadata={
            "intake_ref": bundle.intake_ref,
            "work_package_ref": bundle.work_package_ref,
            "source_proposal_ref": bundle.source_proposal_ref,
            "authoritative_body_sha256": bundle.subject_artifact.content_digest,
            "intake_object_ref": bundle.intake_object.object_ref,
            "subject_artifact_ref": bundle.subject_artifact.artifact_ref,
            "proposal_only": True,
            "execution_authorized": False,
        },
    ).to_mapping()


def _assert_same_or_absent(existing: object, expected: Mapping[str, Any], label: str) -> None:
    if existing is not None and dict(existing) != dict(expected):
        raise GitHubResearchLoveIntakePersistenceError(f"immutable {label} collision")


def _required_text(value: Mapping[str, Any], key: str) -> str:
    result = value.get(key)
    if not isinstance(result, str) or not result.strip():
        raise GitHubResearchLoveIntakePersistenceError(f"{key} must be non-empty text")
    return result


def _string_refs(value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, (tuple, list)) or not all(isinstance(item, str) for item in value):
        raise GitHubResearchLoveIntakePersistenceError("evidence_refs must be strings")
    return tuple(value)


def _without_inline_content(value: Mapping[str, Any]) -> dict[str, Any]:
    """Keep provenance identifiers and metadata, never duplicate source bytes."""
    forbidden = {"body", "subject_text", "raw_body", "content"}

    def clean(item: Any) -> Any:
        if isinstance(item, Mapping):
            return {
                str(key): clean(child)
                for key, child in item.items()
                if str(key).lower() not in forbidden
            }
        if isinstance(item, (list, tuple)):
            return [clean(child) for child in item]
        return item

    result = clean(value)
    if not isinstance(result, dict):
        raise GitHubResearchLoveIntakePersistenceError("provenance is not JSON-compatible")
    return result


def _canonical_json(value: Mapping[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


__all__ = (
    "INTAKE_CONTENT_SCHEMA",
    "INTAKE_SCHEMA",
    "SUBJECT_CONTENT_SCHEMA",
    "GitHubResearchLoveIntakeBundle",
    "GitHubResearchLoveIntakePersistenceError",
    "GitHubResearchLoveIntakeReceipt",
    "GitHubResearchLoveIntakeSnapshot",
    "build_github_research_love_intake_bundle",
    "load_github_research_love_intake_cellular",
    "persist_github_research_love_intake_cellular",
    "rehydrate_github_research_love_study",
)
