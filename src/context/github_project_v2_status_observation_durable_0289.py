"""Append-only SQL persistence for reconciled ProjectV2 status observations."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Protocol

from context.context_revision_sql_authority_0287 import (
    CONTEXT_AUTHORITY_OBJECT_SCHEMA,
    CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    ContextAuthorityObject,
    ContextRevision,
    ContextRevisionMembership,
)


class GitHubProjectV2StatusObservationError(ValueError):
    """Raised when a status baseline cannot be persisted consistently."""


class GitHubProjectV2StatusPostgreSqlCellClient(Protocol):
    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, object],
    ) -> dict[str, object]: ...


async def persist_github_project_v2_status_observation_cellular(
    *,
    project_ref: str,
    repository: str,
    root_issue_ref: str,
    project_id: str,
    item_ref: str,
    status_field_ref: str,
    current_status: str,
    source_ref: str,
    observed_at: str,
    postgresql_client: GitHubProjectV2StatusPostgreSqlCellClient,
    parent_revision_ref: str | None = None,
    previous_status: str | None = None,
    issue_title: str = "",
    issue_url: str = "",
) -> str:
    """Persist one query-verified status baseline in the project revision graph."""
    fields = (
        project_ref,
        repository,
        root_issue_ref,
        project_id,
        item_ref,
        status_field_ref,
        current_status,
        source_ref,
        observed_at,
    )
    if any(not isinstance(value, str) or not value.strip() for value in fields):
        raise GitHubProjectV2StatusObservationError(
            "status observation fields must be non-empty text"
        )
    identity = json.dumps(
        [project_ref, project_id, item_ref, status_field_ref, source_ref],
        separators=(",", ":"),
    )
    identity_digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    object_ref = "github-project-v2-status-observation:" + identity_digest
    payload = {
        "schema": "missipy.github.project_v2_status_observation.v1",
        "project_ref": project_ref,
        "repository": repository,
        "root_issue_ref": root_issue_ref,
        "project_id": project_id,
        "item_ref": item_ref,
        "status_field_ref": status_field_ref,
        "current_status": current_status,
        "source_ref": source_ref,
        "observed_at": observed_at,
        "previous_status": previous_status,
        "issue_title": issue_title,
        "issue_url": issue_url,
        "execution_authorized": False,
        "scheduler_admission_performed": False,
    }
    body = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )
    content_digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    object_item = ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=object_ref,
        object_kind="github_project_v2_status_observation",
        content_schema_ref="missipy.github.project_v2_status_observation_content.v1",
        content_digest="sha256:" + content_digest,
        title="ProjectV2 Status observation",
        body=body,
        byte_count=len(body.encode("utf-8")),
        metadata={
            "project_ref": project_ref,
            "project_id": project_id,
            "item_ref": item_ref,
            "status_field_ref": status_field_ref,
            "current_status": current_status,
            "execution_authorized": False,
        },
    )
    revision_seed = project_ref + "|" + object_ref
    revision_digest = hashlib.sha256(revision_seed.encode("utf-8")).hexdigest()
    revision = ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref="context-revision:" + revision_digest,
        context_ref=project_ref,
        parent_revision_refs=(parent_revision_ref,) if parent_revision_ref else (),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=object_ref,
                state="active",
            ),
        ),
        validation_status="accepted",
        significance="minor",
        evidence_refs=(source_ref,),
        created_at=observed_at,
        metadata={
            "status_observation": True,
            "repository": repository,
            "root_issue_ref": root_issue_ref,
            "project_v2_id": project_id,
            "item_ref": item_ref,
            "status_field_ref": status_field_ref,
            "current_status": current_status,
            "source_ref": source_ref,
            "observed_at": observed_at,
            "previous_status": previous_status,
            "issue_title": issue_title,
            "issue_url": issue_url,
            "execution_authorized": False,
            "scheduler_admission_performed": False,
        },
    )
    current_object = (
        await postgresql_client.execute(
            "context.object.get", {"object_ref": object_ref},
        )
    ).get("object")
    current_revision = (
        await postgresql_client.execute(
            "context.revision.get", {"revision_ref": revision.revision_ref},
        )
    ).get("revision")
    if current_object is not None and current_object != object_item.to_mapping():
        raise GitHubProjectV2StatusObservationError(
            "immutable ProjectV2 status observation collision"
        )
    if current_revision is not None and current_revision != revision.to_mapping():
        raise GitHubProjectV2StatusObservationError(
            "immutable ProjectV2 status revision collision"
        )
    if current_object is None:
        await _put(
            postgresql_client,
            "context.object.put",
            object_item.to_mapping(),
            object_ref,
        )
    if current_revision is None:
        await _put(
            postgresql_client,
            "context.revision.put",
            revision.to_mapping(),
            revision.revision_ref,
        )
    verified_object = (
        await postgresql_client.execute(
            "context.object.get", {"object_ref": object_ref},
        )
    ).get("object")
    verified_revision = (
        await postgresql_client.execute(
            "context.revision.get", {"revision_ref": revision.revision_ref},
        )
    ).get("revision")
    if verified_object != object_item.to_mapping():
        raise GitHubProjectV2StatusObservationError(
            "ProjectV2 status observation readback mismatch"
        )
    if verified_revision != revision.to_mapping():
        raise GitHubProjectV2StatusObservationError(
            "ProjectV2 status revision readback mismatch"
        )
    return revision.revision_ref


async def _put(
    client: GitHubProjectV2StatusPostgreSqlCellClient,
    operation: str,
    item: Mapping[str, object],
    expected_ref: str,
) -> None:
    receipt = await client.execute(operation, item)
    if (
        receipt.get("entity_ref") != expected_ref
        or not isinstance(receipt.get("inserted"), bool)
        or not isinstance(receipt.get("idempotent_replay"), bool)
    ):
        raise GitHubProjectV2StatusObservationError(
            "PostgreSQL returned an invalid immutable-write receipt"
        )


__all__ = (
    "GitHubProjectV2StatusObservationError",
    "GitHubProjectV2StatusPostgreSqlCellClient",
    "persist_github_project_v2_status_observation_cellular",
)
