from __future__ import annotations

from typing import Any

import pytest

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
from context.github_research_love_sql_persistence_0287 import (
    PLAN_SCHEMA,
    GitHubResearchLoveSqlPersistencePlan,
    GitHubResearchLoveSqlPersistenceError,
    execute_github_research_love_sql_persistence_cellular,
)


def _plan() -> GitHubResearchLoveSqlPersistencePlan:
    first = ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref="context-object:cell-first",
        object_kind="specialist-analysis",
        content_schema_ref="missipy.analysis.first.v1",
        content_digest="sha256:" + "1" * 64,
        title="First analysis",
        body="{}",
        byte_count=2,
    )
    second = ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref="context-object:cell-second",
        object_kind="specialist-analysis",
        content_schema_ref="missipy.analysis.second.v1",
        content_digest="sha256:" + "2" * 64,
        title="Second analysis",
        body="{}",
        byte_count=2,
    )
    first_artifact = ContextArtifactDescriptor(
        schema=CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
        artifact_ref="artifact:cell-first",
        content_schema_ref=first.content_schema_ref,
        content_digest=first.content_digest,
        storage_ref="sql:" + first.object_ref,
        media_type="application/json",
        byte_count=2,
        created_at="2026-12-15T00:00:00Z",
    )
    second_artifact = ContextArtifactDescriptor(
        schema=CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
        artifact_ref="artifact:cell-second",
        content_schema_ref=second.content_schema_ref,
        content_digest=second.content_digest,
        storage_ref="sql:" + second.object_ref,
        media_type="application/json",
        byte_count=2,
        created_at="2026-12-15T00:00:00Z",
    )
    refs = (
        first.object_ref,
        first_artifact.artifact_ref,
        second.object_ref,
        second_artifact.artifact_ref,
    )
    revision = ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref="context-revision:cell-child",
        context_ref="context:love-base",
        parent_revision_refs=("context-revision:base",),
        memberships=tuple(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=ref,
                state="active",
            )
            for ref in refs
        ),
        validation_status="accepted",
        significance="minor",
        evidence_refs=(first_artifact.artifact_ref, second_artifact.artifact_ref),
        created_at="2026-12-15T00:00:00Z",
    )
    return GitHubResearchLoveSqlPersistencePlan(
        schema=PLAN_SCHEMA,
        parent_revision_ref="context-revision:base",
        first_object=first,
        second_object=second,
        first_artifact=first_artifact,
        second_artifact=second_artifact,
        revision=revision,
        work_package_ref="research-work-package:cell-test",
    )


class _CellClient:
    def __init__(self, plan: GitHubResearchLoveSqlPersistencePlan) -> None:
        self.plan = plan
        self.entities: dict[str, dict[str, Any]] = {}
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.parent = {
            "revision_ref": plan.parent_revision_ref,
            "context_ref": plan.revision.context_ref,
            "validation_status": "accepted",
        }

    async def execute(
        self, operation: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        self.calls.append((operation, dict(arguments)))
        if operation == "context.revision.get":
            revision_ref = arguments["revision_ref"]
            if revision_ref == self.parent["revision_ref"]:
                return {"revision": self.parent}
            return {"revision": self.entities.get(revision_ref)}
        if operation == "context.object.get":
            return {"object": self.entities.get(arguments["object_ref"])}
        if operation == "context.artifact.descriptor.get":
            return {"artifact": self.entities.get(arguments["artifact_ref"])}
        if operation in {
            "context.object.put",
            "context.artifact.descriptor.put",
            "context.revision.put",
        }:
            ref_key = {
                "context.object.put": "object_ref",
                "context.artifact.descriptor.put": "artifact_ref",
                "context.revision.put": "revision_ref",
            }[operation]
            ref = str(arguments[ref_key])
            self.entities[ref] = dict(arguments)
            return {
                "schema": "missipy.context.sql_write_result.v1",
                "entity_kind": operation,
                "entity_ref": ref,
                "inserted": True,
                "idempotent_replay": False,
            }
        raise AssertionError(operation)


@pytest.mark.asyncio
async def test_cellular_persistence_writes_revision_last_and_reads_back() -> None:
    plan = _plan()
    client = _CellClient(plan)

    receipt = await execute_github_research_love_sql_persistence_cellular(
        client, plan
    )

    write_operations = [
        operation
        for operation, _ in client.calls
        if operation.endswith(".put")
    ]
    assert write_operations == [
        "context.object.put",
        "context.object.put",
        "context.artifact.descriptor.put",
        "context.artifact.descriptor.put",
        "context.revision.put",
    ]
    assert receipt.readback_verified is True
    assert receipt.action == "created"
    assert receipt.writes["revision"]["inserted"] is True


@pytest.mark.asyncio
async def test_cellular_persistence_rejects_collision_before_any_write() -> None:
    plan = _plan()
    client = _CellClient(plan)
    client.entities[plan.first_object.object_ref] = {
        **plan.first_object.to_mapping(),
        "title": "different immutable content",
    }

    with pytest.raises(
        GitHubResearchLoveSqlPersistenceError,
        match="immutable first_object collision",
    ):
        await execute_github_research_love_sql_persistence_cellular(client, plan)

    assert not any(operation.endswith(".put") for operation, _ in client.calls)
