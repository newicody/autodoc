"""Durable cellular persistence for verified Issue/ProjectV2 triggers.

Trigger observations reuse the immutable context SQL authority. This module
adds no table, connection, queue, manager or execution authority.
"""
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
from context.github_issue_project_lineage_0288 import GitHubIssueProjectLineage
from context.github_issue_project_trigger_0288 import GitHubIssueProjectTrigger

TRIGGER_CONTENT_SCHEMA = "missipy.github.issue_project_trigger_content.v1"


class GitHubIssueProjectTriggerDurabilityError(ValueError):
    """Raised when a verified trigger cannot be persisted consistently."""


class GitHubIssueProjectTriggerPostgreSqlCellClient(Protocol):
    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, object],
    ) -> dict[str, object]: ...


def _canonical_json(value: Mapping[str, object]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _build_trigger_records(
    trigger: GitHubIssueProjectTrigger,
    lineage: GitHubIssueProjectLineage,
) -> tuple[ContextAuthorityObject, ContextRevision]:
    if not trigger.valid or not trigger.trigger_ref or not trigger.idempotency_key:
        raise GitHubIssueProjectTriggerDurabilityError(
            "only valid triggers are durable"
        )
    if trigger.project_ref != lineage.project_ref:
        raise GitHubIssueProjectTriggerDurabilityError(
            "trigger project identity differs from verified Issue lineage"
        )
    payload = {
        **trigger.to_mapping(),
        "repository": lineage.repository,
        "root_issue_ref": lineage.root_issue_ref,
        "source_issue_ref": lineage.source_issue_ref,
        "result_issue_ref": lineage.result_issue_ref,
        "verified_issue_refs": list(lineage.verified_issue_refs),
        "cycle_ref": lineage.cycle_ref,
        "cycle_ordinal": lineage.cycle_ordinal,
        "parent_revision_ref": lineage.parent_revision_ref or None,
        "project_v2_id": (
            lineage.control_board.project_id
            if lineage.control_board is not None
            else None
        ),
    }
    body = _canonical_json(payload)
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    object_item = ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=trigger.trigger_ref,
        object_kind="github_issue_project_trigger",
        content_schema_ref=TRIGGER_CONTENT_SCHEMA,
        content_digest=f"sha256:{digest}",
        title=f"GitHub project trigger {trigger.kind}",
        body=body,
        byte_count=len(body.encode("utf-8")),
        metadata={
            "project_ref": lineage.project_ref,
            "repository": lineage.repository,
            "root_issue_ref": lineage.root_issue_ref,
            "trigger_kind": trigger.kind,
            "idempotency_key": trigger.idempotency_key,
            "execution_authorized": False,
            "scheduler_admission_performed": False,
        },
    )
    revision_digest = hashlib.sha256(
        f"{lineage.project_ref}\0{trigger.trigger_ref}".encode("utf-8")
    ).hexdigest()
    revision = ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=f"context-revision:{revision_digest}",
        context_ref=lineage.project_ref,
        parent_revision_refs=(),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=trigger.trigger_ref,
                state="active",
            ),
        ),
        validation_status="proposed",
        significance="material",
        evidence_refs=(trigger.source_ref,),
        created_at=trigger.occurred_at,
        metadata={
            "trigger_ref": trigger.trigger_ref,
            "trigger_digest": digest,
            "trigger_kind": trigger.kind,
            "cycle_ref": lineage.cycle_ref,
            "cycle_ordinal": lineage.cycle_ordinal,
            "repository": lineage.repository,
            "root_issue_ref": lineage.root_issue_ref,
            "project_v2_id": (
                lineage.control_board.project_id
                if lineage.control_board is not None
                else None
            ),
            "item_ref": (
                lineage.control_board.item_ref
                if lineage.control_board is not None
                else None
            ),
            "status_field_ref": (
                lineage.control_board.status_field_ref
                if lineage.control_board is not None
                else None
            ),
            "previous_status": trigger.previous_status,
            "current_status": trigger.current_status,
            "strategy_ref": trigger.strategy_ref,
            "source_ref": trigger.source_ref,
            "execution_authorized": False,
            "scheduler_admission_performed": False,
        },
    )
    return object_item, revision


def _write_receipt(result: Mapping[str, object], expected_ref: str) -> bool:
    if (
        result.get("entity_ref") != expected_ref
        or not isinstance(result.get("inserted"), bool)
        or not isinstance(result.get("idempotent_replay"), bool)
    ):
        raise GitHubIssueProjectTriggerDurabilityError(
            "PostgreSQL returned an invalid immutable-write receipt"
        )
    return bool(result["inserted"])


async def persist_github_issue_project_trigger_cellular(
    trigger: GitHubIssueProjectTrigger,
    lineage: GitHubIssueProjectLineage,
    *,
    postgresql_client: GitHubIssueProjectTriggerPostgreSqlCellClient,
) -> str:
    """Persist trigger object and revision through the PostgreSQL cell API."""
    if not isinstance(lineage, GitHubIssueProjectLineage):
        raise TypeError("lineage must be verified GitHub Issue project lineage")
    object_item, revision = _build_trigger_records(trigger, lineage)
    object_ref = object_item.object_ref
    revision_ref = revision.revision_ref

    current_object = (await postgresql_client.execute(
        "context.object.get", {"object_ref": object_ref},
    )).get("object")
    current_revision = (await postgresql_client.execute(
        "context.revision.get", {"revision_ref": revision_ref},
    )).get("revision")
    if current_object is not None and current_object != object_item.to_mapping():
        raise GitHubIssueProjectTriggerDurabilityError(
            "immutable trigger object collision"
        )
    if current_revision is not None and current_revision != revision.to_mapping():
        raise GitHubIssueProjectTriggerDurabilityError(
            "immutable trigger revision collision"
        )

    if current_object is None:
        _write_receipt(
            await postgresql_client.execute(
                "context.object.put", object_item.to_mapping(),
            ),
            object_ref,
        )
    if current_revision is None:
        _write_receipt(
            await postgresql_client.execute(
                "context.revision.put", revision.to_mapping(),
            ),
            revision_ref,
        )

    verified_object = (await postgresql_client.execute(
        "context.object.get", {"object_ref": object_ref},
    )).get("object")
    verified_revision = (await postgresql_client.execute(
        "context.revision.get", {"revision_ref": revision_ref},
    )).get("revision")
    if verified_object != object_item.to_mapping():
        raise GitHubIssueProjectTriggerDurabilityError(
            "trigger object readback mismatch"
        )
    if verified_revision != revision.to_mapping():
        raise GitHubIssueProjectTriggerDurabilityError(
            "trigger revision readback mismatch"
        )
    return revision_ref


__all__ = (
    "GitHubIssueProjectTriggerDurabilityError",
    "GitHubIssueProjectTriggerPostgreSqlCellClient",
    "TRIGGER_CONTENT_SCHEMA",
    "persist_github_issue_project_trigger_cellular",
)
