"""Durable, versioned research-project snapshots on the shared SQL authority.

A project snapshot is an immutable context object. Its revisions reuse the
canonical ContextRevision authority; this module adds no table, connection,
manager, scheduler or execution path. Copilot content remains advisory until
an explicit approval transition is persisted.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import Protocol

from context.context_revision_sql_authority_0287 import (
    CONTEXT_AUTHORITY_OBJECT_SCHEMA,
    CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    ContextAuthorityObject,
    ContextRevision,
    ContextRevisionMembership,
    ContextSqlWriteResult,
    DbApiContextRevisionAuthorityStore,
)
from context.love_postgresql_shared_adapter_port_0287 import (
    LovePostgreSqlSharedAdapterPort,
)
from context.sql_context_store import SqlContextStorePolicy

RESEARCH_PROJECT_SCHEMA = "missipy.research.project_snapshot.v3"
RESEARCH_PROJECT_CONTENT_SCHEMA = "missipy.research.project_snapshot_content.v3"
PREVIOUS_RESEARCH_PROJECT_SCHEMA = "missipy.research.project_snapshot.v2"
PREVIOUS_RESEARCH_PROJECT_CONTENT_SCHEMA = "missipy.research.project_snapshot_content.v2"
LEGACY_RESEARCH_PROJECT_SCHEMA = "missipy.research.project_snapshot.v1"
LEGACY_RESEARCH_PROJECT_CONTENT_SCHEMA = "missipy.research.project_snapshot_content.v1"
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_ROOT_ISSUE_REF_RE = re.compile(
    r"^github-frame:([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/([1-9][0-9]*)$"
)
_CYCLE_REF_RE = re.compile(
    r"^(?:github-project-v2-cycle|github-issue-project-cycle):[0-9a-f]{16,64}$"
)
_GIT_REVISION_RE = re.compile(r"^git-commit:[0-9a-f]{40}$")
_APPROVAL_STATES = frozenset({"proposed", "approved", "rejected"})


class ResearchProjectDurabilityError(ValueError):
    """Raised when a research-project snapshot or durable transition is invalid."""


class ResearchProjectAuthorityStore(Protocol):
    """The existing immutable context SQL authority surface."""

    def put_object(self, item: ContextAuthorityObject) -> ContextSqlWriteResult: ...
    def get_object(self, object_ref: str) -> ContextAuthorityObject | None: ...
    def put_revision(self, item: ContextRevision) -> ContextSqlWriteResult: ...
    def get_revision(self, revision_ref: str) -> ContextRevision | None: ...


@dataclass(frozen=True, slots=True)
class ResearchProjectSnapshot:
    """One immutable project/cycle proposal with GitHub and Copilot provenance."""

    repository: str
    root_issue_ref: str
    project_id: str | None
    cycle_ref: str | None
    cycle_ordinal: int
    initial_artifact_ref: str
    initial_artifact_digest: str
    copilot_artifact_ref: str
    copilot_response_digest: str
    source_revision: str
    created_at: str
    approval_state: str
    proposal: Mapping[str, object]
    parent_revision_ref: str | None = None
    approval_ref: str | None = None
    approval_actor_ref: str | None = None
    source_issue_ref: str | None = None
    result_issue_ref: str | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.repository, str)
            or not re.fullmatch(
                r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",
                self.repository,
            )
        ):
            raise ResearchProjectDurabilityError("repository must use owner/name form")
        for name in (
            "root_issue_ref", "initial_artifact_ref",
            "copilot_artifact_ref", "source_revision",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ResearchProjectDurabilityError(f"{name} is required")
        issue_match = _ROOT_ISSUE_REF_RE.fullmatch(self.root_issue_ref)
        if issue_match is None or issue_match.group(1) != self.repository:
            raise ResearchProjectDurabilityError(
                "root_issue_ref must identify an Issue in the project repository"
            )
        source_issue_ref = (
            self.root_issue_ref
            if self.source_issue_ref is None
            else self.source_issue_ref
        )
        result_issue_ref = (
            self.root_issue_ref
            if self.result_issue_ref is None
            else self.result_issue_ref
        )
        for name, value in (
            ("source_issue_ref", source_issue_ref),
            ("result_issue_ref", result_issue_ref),
        ):
            match = _ROOT_ISSUE_REF_RE.fullmatch(value) if isinstance(value, str) else None
            if match is None or match.group(1) != self.repository:
                raise ResearchProjectDurabilityError(
                    f"{name} must identify an Issue in the project repository"
                )
            object.__setattr__(self, name, value)
        source_issue_number = int(source_issue_ref.rsplit("/", 1)[-1])
        if self.cycle_ref is not None and (
            not isinstance(self.cycle_ref, str)
            or not _CYCLE_REF_RE.fullmatch(self.cycle_ref)
        ):
            raise ResearchProjectDurabilityError("cycle_ref is invalid")
        if self.project_id is not None and (
            not isinstance(self.project_id, str)
            or not self.project_id.startswith("PVT_")
        ):
            raise ResearchProjectDurabilityError(
                "project_id must be a ProjectV2 ID when present"
            )
        if (
            isinstance(self.cycle_ordinal, bool)
            or not isinstance(self.cycle_ordinal, int)
            or self.cycle_ordinal <= 0
        ):
            raise ResearchProjectDurabilityError("cycle_ordinal must be positive")
        initial_path = (
            f"autodoc/exchanges/issues/{source_issue_number}/cycles/"
            f"{self.cycle_ordinal}/copilot-initial.json"
        )
        copilot_paths = (
            (
                f"autodoc/exchanges/issues/{source_issue_number}/cycles/"
                f"{self.cycle_ordinal}/copilot-server-plan.json"
            ),
            (
                f"autodoc/exchanges/issues/{int(self.root_issue_ref.rsplit('/', 1)[-1])}/cycles/"
                f"{self.cycle_ordinal}/sources/{source_issue_number}/copilot-orientation.json"
            ),
        )
        if self.initial_artifact_ref != (
            f"git-artifact:{self.repository}:{initial_path}"
        ):
            raise ResearchProjectDurabilityError(
                "initial_artifact_ref does not match the project issue/cycle"
            )
        if self.copilot_artifact_ref not in {
            f"git-artifact:{self.repository}:{path}" for path in copilot_paths
        }:
            raise ResearchProjectDurabilityError(
                "copilot_artifact_ref does not match the project issue/cycle"
            )
        if not isinstance(self.source_revision, str) or not _GIT_REVISION_RE.fullmatch(
            self.source_revision
        ):
            raise ResearchProjectDurabilityError(
                "source_revision must be a full Git commit reference"
            )
        for name in ("initial_artifact_digest", "copilot_response_digest"):
            digest_value = getattr(self, name)
            if not isinstance(digest_value, str) or not _SHA256_RE.fullmatch(
                digest_value
            ):
                raise ResearchProjectDurabilityError(
                    f"{name} must be a lowercase SHA-256 digest"
                )
        if (
            not isinstance(self.approval_state, str)
            or self.approval_state not in _APPROVAL_STATES
        ):
            raise ResearchProjectDurabilityError("unsupported approval_state")
        if self.approval_state == "proposed":
            if self.approval_ref is not None or self.approval_actor_ref is not None:
                raise ResearchProjectDurabilityError(
                    "proposed snapshots cannot carry approval provenance"
                )
        elif (
            not isinstance(self.approval_ref, str)
            or not self.approval_ref.startswith("approval:")
            or not isinstance(self.approval_actor_ref, str)
            or not self.approval_actor_ref.startswith("actor:")
        ):
            raise ResearchProjectDurabilityError(
                "approved/rejected snapshots require approval and actor references"
            )
        if not isinstance(self.created_at, str):
            raise ResearchProjectDurabilityError("created_at must be text")
        try:
            created = datetime.fromisoformat(self.created_at)
        except ValueError as exc:
            raise ResearchProjectDurabilityError(
                "created_at must be ISO-8601 UTC"
            ) from exc
        offset = created.utcoffset()
        if created.tzinfo is None or offset is None or offset.total_seconds() != 0:
            raise ResearchProjectDurabilityError(
                "created_at must be timezone-aware UTC"
            )
        if (
            self.parent_revision_ref is not None
            and (
                not isinstance(self.parent_revision_ref, str)
                or not self.parent_revision_ref.startswith("context-revision:")
            )
        ):
            raise ResearchProjectDurabilityError(
                "parent_revision_ref must be a context revision"
            )
        if not isinstance(self.proposal, Mapping):
            raise ResearchProjectDurabilityError("proposal must be a mapping")
        _validate_json(self.proposal)
        object.__setattr__(self, "proposal", _freeze_json(self.proposal))


@dataclass(frozen=True, slots=True)
class ResearchProjectPersistenceReceipt:
    project_ref: str
    snapshot_ref: str
    revision_ref: str
    project_digest: str
    snapshot_digest: str
    object_inserted: bool
    revision_inserted: bool
    idempotent_replay: bool


def build_research_project_snapshot(
    snapshot: ResearchProjectSnapshot,
) -> tuple[ContextAuthorityObject, ContextRevision]:
    """Build the immutable context object and revision without performing IO."""
    payload = {
        "schema": RESEARCH_PROJECT_CONTENT_SCHEMA,
        "project_schema": RESEARCH_PROJECT_SCHEMA,
        "repository": snapshot.repository,
        "root_issue_ref": snapshot.root_issue_ref,
        "source_issue_ref": snapshot.source_issue_ref,
        "result_issue_ref": snapshot.result_issue_ref,
        "project_id": snapshot.project_id,
        "cycle_ref": snapshot.cycle_ref,
        "cycle_ordinal": snapshot.cycle_ordinal,
        "initial_artifact_ref": snapshot.initial_artifact_ref,
        "initial_artifact_digest": snapshot.initial_artifact_digest,
        "copilot_artifact_ref": snapshot.copilot_artifact_ref,
        "copilot_response_digest": snapshot.copilot_response_digest,
        "source_revision": snapshot.source_revision,
        "created_at": snapshot.created_at,
        "approval_state": snapshot.approval_state,
        "approval_ref": snapshot.approval_ref,
        "approval_actor_ref": snapshot.approval_actor_ref,
        "parent_revision_ref": snapshot.parent_revision_ref,
        "proposal": _thaw_json(snapshot.proposal),
        "execution_authorized": False,
        "scheduler_admission_performed": False,
    }
    encoded = _canonical_json(payload)
    digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    project_identity = chr(0).join(
        (snapshot.repository, snapshot.root_issue_ref)
    )
    project_digest = hashlib.sha256(
        project_identity.encode("utf-8")
    ).hexdigest()
    project_ref = f"research-project:{project_digest}"
    snapshot_ref = f"research-project-snapshot:{digest}"
    object_item = ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=snapshot_ref,
        object_kind="research_project_snapshot",
        content_schema_ref=RESEARCH_PROJECT_CONTENT_SCHEMA,
        content_digest=f"sha256:{digest}",
        title=(
            f"{snapshot.repository} "
            f"#{snapshot.root_issue_ref.rsplit(':', 1)[-1]} "
            f"cycle {snapshot.cycle_ordinal}"
        ),
        body=encoded,
        byte_count=len(encoded.encode("utf-8")),
        metadata={
            "project_ref": project_ref,
            "repository": snapshot.repository,
            "root_issue_ref": snapshot.root_issue_ref,
            "project_id": snapshot.project_id,
            "cycle_ref": snapshot.cycle_ref,
            "approval_state": snapshot.approval_state,
            "copilot_response_digest": snapshot.copilot_response_digest,
            "source_issue_ref": snapshot.source_issue_ref,
            "result_issue_ref": snapshot.result_issue_ref,
            "copilot_artifact_ref": snapshot.copilot_artifact_ref,
            "execution_authorized": False,
        },
    )
    revision_seed = (
        chr(0).join(
            (
                project_ref,
                digest,
                snapshot.parent_revision_ref or "",
                snapshot.created_at,
            )
        )
    )
    revision_digest = hashlib.sha256(revision_seed.encode("utf-8")).hexdigest()
    revision = ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=f"context-revision:{revision_digest}",
        context_ref=project_ref,
        parent_revision_refs=(
            (snapshot.parent_revision_ref,) if snapshot.parent_revision_ref else ()
        ),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=snapshot_ref,
                state="active",
            ),
        ),
        validation_status="proposed" if snapshot.approval_state == "proposed" else (
            "accepted" if snapshot.approval_state == "approved" else "rejected"
        ),
        significance="material",
        evidence_refs=(
            snapshot.initial_artifact_ref,
            snapshot.copilot_artifact_ref,
            *((snapshot.approval_ref,) if snapshot.approval_ref else ()),
        ),
        created_at=snapshot.created_at,
        metadata={
            "project_ref": project_ref,
            "project_identity_digest": project_digest,
            "snapshot_digest": digest,
            "repository": snapshot.repository,
            "root_issue_ref": snapshot.root_issue_ref,
            "source_issue_ref": snapshot.source_issue_ref,
            "result_issue_ref": snapshot.result_issue_ref,
            "project_id": snapshot.project_id,
            "cycle_ref": snapshot.cycle_ref,
            "cycle_ordinal": snapshot.cycle_ordinal,
            "initial_artifact_ref": snapshot.initial_artifact_ref,
            "copilot_artifact_ref": snapshot.copilot_artifact_ref,
            "proposal_objective": (
                snapshot.proposal.get("objective")
                if isinstance(snapshot.proposal.get("objective"), str)
                else ""
            ),
            "approval_state": snapshot.approval_state,
            "source_revision": snapshot.source_revision,
            "execution_authorized": False,
        },
    )
    return object_item, revision


def build_research_project_authority_store(
    adapter_port: LovePostgreSqlSharedAdapterPort,
) -> DbApiContextRevisionAuthorityStore:
    """Build the context authority on the already-owned shared SQL connection."""
    if not isinstance(adapter_port, LovePostgreSqlSharedAdapterPort):
        raise TypeError("adapter_port must be LovePostgreSqlSharedAdapterPort")
    store = adapter_port.build_adapter(
        DbApiContextRevisionAuthorityStore,
        required_methods=(
            "initialize_schema",
            "put_object",
            "get_object",
            "put_revision",
            "get_revision",
        ),
        required_connection_methods=("cursor", "commit", "rollback"),
        initialize_schema=True,
        keyword_arguments={
            "policy": SqlContextStorePolicy(
                paramstyle=adapter_port.paramstyle,
                auto_commit=True,
            )
        },
    )
    if not isinstance(store, DbApiContextRevisionAuthorityStore):
        raise ResearchProjectDurabilityError(
            "shared SQL port returned an unexpected authority adapter"
        )
    return store


def research_project_snapshot_from_mapping(
    value: Mapping[str, object],
) -> ResearchProjectSnapshot:
    """Rehydrate and revalidate one durable project snapshot payload."""
    if not isinstance(value, Mapping):
        raise ResearchProjectDurabilityError("snapshot payload must be a mapping")
    if value.get("schema") not in {
        RESEARCH_PROJECT_CONTENT_SCHEMA,
        PREVIOUS_RESEARCH_PROJECT_CONTENT_SCHEMA,
        LEGACY_RESEARCH_PROJECT_CONTENT_SCHEMA,
    }:
        raise ResearchProjectDurabilityError(
            "unsupported project snapshot content schema"
        )
    if value.get("project_schema") not in {
        RESEARCH_PROJECT_SCHEMA,
        PREVIOUS_RESEARCH_PROJECT_SCHEMA,
        LEGACY_RESEARCH_PROJECT_SCHEMA,
    }:
        raise ResearchProjectDurabilityError("unsupported project snapshot schema")
    if (
        value.get("execution_authorized") is not False
        or value.get("scheduler_admission_performed") is not False
    ):
        raise ResearchProjectDurabilityError(
            "a project snapshot cannot claim execution or Scheduler admission"
        )
    proposal = value.get("proposal")
    if not isinstance(proposal, Mapping):
        raise ResearchProjectDurabilityError("proposal must be a mapping")
    try:
        return ResearchProjectSnapshot(
            repository=_required_text_field(value, "repository"),
            root_issue_ref=_required_text_field(value, "root_issue_ref"),
            source_issue_ref=_optional_text_field(value, "source_issue_ref"),
            result_issue_ref=_optional_text_field(value, "result_issue_ref"),
            project_id=_optional_text_field(value, "project_id"),
            cycle_ref=_optional_text_field(value, "cycle_ref"),
            cycle_ordinal=_required_int_field(value, "cycle_ordinal"),
            initial_artifact_ref=_required_text_field(value, "initial_artifact_ref"),
            initial_artifact_digest=_required_text_field(value, "initial_artifact_digest"),
            copilot_artifact_ref=_required_text_field(value, "copilot_artifact_ref"),
            copilot_response_digest=_required_text_field(value, "copilot_response_digest"),
            source_revision=_required_text_field(value, "source_revision"),
            created_at=_required_text_field(value, "created_at"),
            approval_state=_required_text_field(value, "approval_state"),
            proposal=proposal,
            parent_revision_ref=_optional_text_field(value, "parent_revision_ref"),
            approval_ref=_optional_text_field(value, "approval_ref"),
            approval_actor_ref=_optional_text_field(value, "approval_actor_ref"),
        )
    except (KeyError, TypeError) as exc:
        raise ResearchProjectDurabilityError(
            "snapshot payload is missing required project fields"
        ) from exc


def load_research_project_snapshot(
    snapshot_ref: str,
    *,
    authority_store: ResearchProjectAuthorityStore,
) -> ResearchProjectSnapshot:
    """Load one immutable snapshot and verify its canonical content digest."""
    if not isinstance(snapshot_ref, str) or not snapshot_ref.startswith(
        "research-project-snapshot:"
    ):
        raise ResearchProjectDurabilityError(
            "snapshot_ref must identify a project snapshot"
        )
    stored = authority_store.get_object(snapshot_ref)
    if stored is None:
        raise ResearchProjectDurabilityError("project snapshot does not exist")
    return _load_research_project_snapshot_object(snapshot_ref, stored)


def _load_research_project_snapshot_object(
    snapshot_ref: str,
    stored: ContextAuthorityObject,
) -> ResearchProjectSnapshot:
    if stored.object_ref != snapshot_ref:
        raise ResearchProjectDurabilityError("stored project snapshot reference mismatch")
    if (
        stored.object_kind != "research_project_snapshot"
        or stored.content_schema_ref not in {
            RESEARCH_PROJECT_CONTENT_SCHEMA,
            PREVIOUS_RESEARCH_PROJECT_CONTENT_SCHEMA,
            LEGACY_RESEARCH_PROJECT_CONTENT_SCHEMA,
        }
        or not stored.body
    ):
        raise ResearchProjectDurabilityError("stored object is not a project snapshot")
    digest = hashlib.sha256(stored.body.encode("utf-8")).hexdigest()
    if stored.content_digest != f"sha256:{digest}":
        raise ResearchProjectDurabilityError("stored project snapshot digest mismatch")
    try:
        payload = json.loads(stored.body)
    except json.JSONDecodeError as exc:
        raise ResearchProjectDurabilityError(
            "stored project snapshot body is invalid JSON"
        ) from exc
    snapshot = research_project_snapshot_from_mapping(payload)
    if payload.get("schema") in {
        LEGACY_RESEARCH_PROJECT_CONTENT_SCHEMA,
        PREVIOUS_RESEARCH_PROJECT_CONTENT_SCHEMA,
    }:
        if payload.get("schema") == LEGACY_RESEARCH_PROJECT_CONTENT_SCHEMA:
            identity_parts = (
                snapshot.repository,
                snapshot.root_issue_ref,
                str(snapshot.project_id),
            )
        else:
            identity_parts = (snapshot.repository, snapshot.root_issue_ref)
        legacy_identity = chr(0).join(identity_parts)
        legacy_digest = hashlib.sha256(legacy_identity.encode("utf-8")).hexdigest()
        if stored.metadata.get("project_ref") != f"research-project:{legacy_digest}":
            raise ResearchProjectDurabilityError(
                "legacy project identity does not match its snapshot"
            )
        return snapshot
    expected_object, _ = build_research_project_snapshot(snapshot)
    if expected_object.to_mapping() != stored.to_mapping():
        raise ResearchProjectDurabilityError(
            "stored project snapshot does not match its validated payload"
        )
    return snapshot


class ResearchProjectPostgreSqlCellClient(Protocol):
    """Typed PostgreSQL cell operations required by project persistence."""

    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, object],
    ) -> dict[str, object]: ...


async def load_research_project_snapshot_cellular(
    snapshot_ref: str,
    *,
    postgresql_client: ResearchProjectPostgreSqlCellClient,
) -> ResearchProjectSnapshot:
    """Load and verify a project snapshot through the Scheduler cell network."""
    if not isinstance(snapshot_ref, str) or not snapshot_ref.startswith(
        "research-project-snapshot:"
    ):
        raise ResearchProjectDurabilityError(
            "snapshot_ref must identify a project snapshot"
        )
    result = await postgresql_client.execute(
        "context.object.get",
        {"object_ref": snapshot_ref},
    )
    raw_object = result.get("object")
    if not isinstance(raw_object, Mapping):
        raise ResearchProjectDurabilityError("project snapshot does not exist")
    try:
        stored = ContextAuthorityObject(**dict(raw_object))
    except (TypeError, ValueError) as exc:
        raise ResearchProjectDurabilityError(
            "PostgreSQL returned an invalid project snapshot object"
        ) from exc
    return _load_research_project_snapshot_object(snapshot_ref, stored)


def _cell_write_flags(
    result: Mapping[str, object],
    *,
    expected_ref: str,
) -> tuple[bool, bool]:
    if (
        result.get("entity_ref") != expected_ref
        or not isinstance(result.get("inserted"), bool)
        or not isinstance(result.get("idempotent_replay"), bool)
    ):
        raise ResearchProjectDurabilityError(
            "PostgreSQL returned an invalid immutable-write receipt"
        )
    return bool(result["inserted"]), bool(result["idempotent_replay"])


async def persist_research_project_snapshot_cellular(
    snapshot: ResearchProjectSnapshot,
    *,
    postgresql_client: ResearchProjectPostgreSqlCellClient,
) -> ResearchProjectPersistenceReceipt:
    """Persist and verify a project snapshot through PostgreSQL's cell API."""
    object_item, revision = build_research_project_snapshot(snapshot)
    object_ref = object_item.object_ref
    revision_ref = revision.revision_ref

    existing_object_result = await postgresql_client.execute(
        "context.object.get",
        {"object_ref": object_ref},
    )
    existing_revision_result = await postgresql_client.execute(
        "context.revision.get",
        {"revision_ref": revision_ref},
    )
    existing_object = existing_object_result.get("object")
    existing_revision = existing_revision_result.get("revision")
    if existing_object is not None and existing_object != object_item.to_mapping():
        raise ResearchProjectDurabilityError(
            "immutable project snapshot object collision"
        )
    if existing_revision is not None and existing_revision != revision.to_mapping():
        raise ResearchProjectDurabilityError(
            "immutable project snapshot revision collision"
        )

    if existing_object is None:
        object_write = await postgresql_client.execute(
            "context.object.put",
            object_item.to_mapping(),
        )
        object_inserted, object_replay = _cell_write_flags(
            object_write,
            expected_ref=object_ref,
        )
    else:
        object_inserted, object_replay = False, True

    if existing_revision is None:
        revision_write = await postgresql_client.execute(
            "context.revision.put",
            revision.to_mapping(),
        )
        revision_inserted, revision_replay = _cell_write_flags(
            revision_write,
            expected_ref=revision_ref,
        )
    else:
        revision_inserted, revision_replay = False, True

    verified_object_result = await postgresql_client.execute(
        "context.object.get",
        {"object_ref": object_ref},
    )
    verified_revision_result = await postgresql_client.execute(
        "context.revision.get",
        {"revision_ref": revision_ref},
    )
    verified_object = verified_object_result.get("object")
    verified_revision = verified_revision_result.get("revision")
    if verified_object != object_item.to_mapping():
        raise ResearchProjectDurabilityError("project object cell readback mismatch")
    if verified_revision != revision.to_mapping():
        raise ResearchProjectDurabilityError("project revision cell readback mismatch")

    return ResearchProjectPersistenceReceipt(
        project_ref=str(revision.context_ref),
        snapshot_ref=object_ref,
        revision_ref=revision_ref,
        project_digest=str(revision.context_ref).removeprefix("research-project:"),
        snapshot_digest=object_item.content_digest.removeprefix("sha256:"),
        object_inserted=object_inserted,
        revision_inserted=revision_inserted,
        idempotent_replay=object_replay or revision_replay,
    )


def persist_research_project_snapshot(
    snapshot: ResearchProjectSnapshot,
    *,
    authority_store: ResearchProjectAuthorityStore,
) -> ResearchProjectPersistenceReceipt:
    """Persist through the existing context authority and verify exact readback."""
    if not callable(getattr(authority_store, "put_object", None)) or not callable(
        getattr(authority_store, "put_revision", None)
    ):
        raise TypeError("authority_store must implement the context SQL authority")
    object_item, revision = build_research_project_snapshot(snapshot)
    object_result = authority_store.put_object(object_item)
    revision_result = authority_store.put_revision(revision)
    stored_object = authority_store.get_object(object_item.object_ref)
    stored_revision = authority_store.get_revision(revision.revision_ref)
    if stored_object is None or stored_object.to_mapping() != object_item.to_mapping():
        raise ResearchProjectDurabilityError("project object SQL readback mismatch")
    if stored_revision is None or stored_revision.to_mapping() != revision.to_mapping():
        raise ResearchProjectDurabilityError("project revision SQL readback mismatch")
    return ResearchProjectPersistenceReceipt(
        project_ref=str(revision.context_ref),
        snapshot_ref=object_item.object_ref,
        revision_ref=revision.revision_ref,
        project_digest=str(revision.context_ref).removeprefix("research-project:"),
        snapshot_digest=object_item.content_digest.removeprefix("sha256:"),
        object_inserted=object_result.inserted,
        revision_inserted=revision_result.inserted,
        idempotent_replay=(
            object_result.idempotent_replay or revision_result.idempotent_replay
        ),
    )


def _required_text_field(value: Mapping[str, object], name: str) -> str:
    field_value = value[name]
    if not isinstance(field_value, str):
        raise TypeError(f"{name} must be text")
    return field_value


def _optional_text_field(value: Mapping[str, object], name: str) -> str | None:
    field_value = value.get(name)
    if field_value is not None and not isinstance(field_value, str):
        raise TypeError(f"{name} must be text or None")
    return field_value


def _required_int_field(value: Mapping[str, object], name: str) -> int:
    field_value = value[name]
    if isinstance(field_value, bool) or not isinstance(field_value, int):
        raise TypeError(f"{name} must be an integer")
    return field_value


def _canonical_json(value: Mapping[str, object]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _validate_json(value: object) -> None:
    try:
        json.dumps(value, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ResearchProjectDurabilityError(
            "proposal must contain JSON-compatible values"
        ) from exc


def _freeze_json(value: object) -> object:
    if isinstance(value, Mapping):
        return MappingProxyType(
            {str(key): _freeze_json(item) for key, item in value.items()}
        )
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_json(item) for item in value)
    return value


def _thaw_json(value: object) -> object:
    if isinstance(value, Mapping):
        return {str(key): _thaw_json(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw_json(item) for item in value]
    return value


__all__ = (
    "RESEARCH_PROJECT_CONTENT_SCHEMA",
    "RESEARCH_PROJECT_SCHEMA",
    "ResearchProjectAuthorityStore",
    "ResearchProjectDurabilityError",
    "ResearchProjectPersistenceReceipt",
    "ResearchProjectSnapshot",
    "build_research_project_authority_store",
    "build_research_project_snapshot",
    "load_research_project_snapshot",
    "load_research_project_snapshot_cellular",
    "persist_research_project_snapshot",
    "persist_research_project_snapshot_cellular",
    "research_project_snapshot_from_mapping",
)
