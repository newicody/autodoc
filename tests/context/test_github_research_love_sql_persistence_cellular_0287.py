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
from context.github_research_love_first_visit_dispatch_0287 import (
    SCHEMA as FIRST_VISIT_DISPATCH_SCHEMA,
)
from context.github_research_love_second_visit_dispatch_0287 import (
    SCHEMA as SECOND_VISIT_DISPATCH_SCHEMA,
)
from context.github_research_love_sql_persistence_0287 import (
    PLAN_SCHEMA,
    GitHubResearchLoveSqlPersistenceError,
    GitHubResearchLoveSqlPersistencePlan,
    build_github_research_love_sql_persistence_plan_pure,
    execute_github_research_love_sql_persistence_cellular,
    prepare_github_research_love_sql_persistence_plan_cellular,
    persist_github_research_love_analyses_cellular,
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


def _dispatches() -> tuple[dict[str, Any], dict[str, Any]]:
    first_task = {
        "task_ref": "task:first",
        "expected_output_contract_ref": "contract:first",
    }
    second_task = {
        "task_ref": "task:second",
        "expected_output_contract_ref": "contract:second",
    }
    first_visit = {
        "visit_ref": "visit:first",
        "specialist_ref": "specialist:first",
        "laboratory_ref": "laboratory:first",
    }
    second_visit = {
        "visit_ref": "visit:second",
        "parent_visit_ref": "visit:first",
        "specialist_ref": "specialist:second",
        "laboratory_ref": "laboratory:second",
    }

    def result(visit: dict[str, Any], task: dict[str, Any]) -> dict[str, Any]:
        return {
            "schema": "missipy.laboratory.visit_result.v1",
            "status": "completed",
            "visit_ref": visit["visit_ref"],
            "specialist_ref": visit["specialist_ref"],
            "laboratory_ref": visit["laboratory_ref"],
            "output_contract_ref": task["expected_output_contract_ref"],
            "machine_result": {
                "schema": "missipy.analysis.result.v1",
                "analysis_ref": f"analysis:{visit['visit_ref']}",
                "specialist_ref": visit["specialist_ref"],
            },
        }

    first = {
        "schema": FIRST_VISIT_DISPATCH_SCHEMA,
        "valid": True,
        "status": "first-specialist-completed",
        "work_package_ref": "research-work-package:pure-builder-test",
        "surface": {"first_task": first_task, "first_visit": first_visit},
        "scheduler_receipt": {
            "execution": {
                "specialist_stage": "first_analysis",
                "result_valid": True,
                "result": result(first_visit, first_task),
            }
        },
    }
    second = {
        "schema": SECOND_VISIT_DISPATCH_SCHEMA,
        "valid": True,
        "status": "second-specialist-completed",
        "work_package_ref": first["work_package_ref"],
        "first_visit_ref": first_visit["visit_ref"],
        "preparation": {
            "second_task": second_task,
            "second_visit": second_visit,
        },
        "scheduler_receipt": {
            "execution": {
                "specialist_stage": "second_analysis",
                "result_valid": True,
                "result": result(second_visit, second_task),
            }
        },
    }
    return first, second


def test_pure_builder_is_deterministic_and_needs_no_runtime_ports() -> None:
    first, second = _dispatches()
    parent = {
        "revision_ref": "context-revision:base",
        "context_ref": "context:love-base",
        "validation_status": "accepted",
    }
    arguments = {
        "base_revision_ref": "context-revision:base",
        "parent_revision": parent,
        "first_dispatch": first,
        "second_dispatch": second,
        "created_at": "2026-12-15T00:00:00Z",
    }

    plan = build_github_research_love_sql_persistence_plan_pure(**arguments)
    replay = build_github_research_love_sql_persistence_plan_pure(**arguments)

    assert plan.to_mapping() == replay.to_mapping()
    assert plan.plan_digest == replay.plan_digest
    assert plan.revision.context_ref == parent["context_ref"]
    assert plan.revision.parent_revision_refs == ("context-revision:base",)


@pytest.mark.asyncio
async def test_cellular_plan_preparation_preserves_existing_sql_timestamp() -> None:
    first, second = _dispatches()
    parent = {
        "revision_ref": "context-revision:base",
        "context_ref": "context:love-base",
        "validation_status": "accepted",
        "parent_revision_refs": [],
        "memberships": [],
        "significance": "minor",
        "evidence_refs": [],
        "created_at": "2026-12-14T00:00:00Z",
        "metadata": {},
    }
    client = _CellClient(_plan())
    client.parent = parent
    original = build_github_research_love_sql_persistence_plan_pure(
        base_revision_ref=parent["revision_ref"],
        parent_revision=parent,
        first_dispatch=first,
        second_dispatch=second,
        created_at="2026-12-15T00:00:00Z",
    )
    persisted_at = "2026-12-14T12:30:00Z"
    first_artifact = original.first_artifact.to_mapping()
    second_artifact = original.second_artifact.to_mapping()
    persisted_revision = original.revision.to_mapping()
    first_artifact["created_at"] = persisted_at
    second_artifact["created_at"] = persisted_at
    persisted_revision["created_at"] = persisted_at
    client.entities[original.first_artifact.artifact_ref] = first_artifact
    client.entities[original.second_artifact.artifact_ref] = second_artifact
    client.entities[original.revision.revision_ref] = persisted_revision

    plan = await prepare_github_research_love_sql_persistence_plan_cellular(
        client,
        base_revision_ref=parent["revision_ref"],
        first_dispatch=first,
        second_dispatch=second,
        created_at="2026-12-15T00:00:00Z",
    )

    assert plan.revision.created_at == persisted_at
    assert plan.first_artifact.created_at == persisted_at
    assert plan.second_artifact.created_at == persisted_at
    assert [operation for operation, _ in client.calls] == [
        "context.revision.get",
        "context.artifact.descriptor.get",
        "context.artifact.descriptor.get",
        "context.revision.get",
    ]


@pytest.mark.asyncio
async def test_cellular_plan_preparation_rejects_timestamp_conflict() -> None:
    first, second = _dispatches()
    parent = {
        "revision_ref": "context-revision:base",
        "context_ref": "context:love-base",
        "validation_status": "accepted",
    }
    client = _CellClient(_plan())
    client.parent = parent
    original = build_github_research_love_sql_persistence_plan_pure(
        base_revision_ref=parent["revision_ref"],
        parent_revision=parent,
        first_dispatch=first,
        second_dispatch=second,
        created_at="2026-12-15T00:00:00Z",
    )
    first_artifact = original.first_artifact.to_mapping()
    second_artifact = original.second_artifact.to_mapping()
    first_artifact["created_at"] = "2026-12-14T12:30:00Z"
    second_artifact["created_at"] = "2026-12-14T13:30:00Z"
    client.entities[original.first_artifact.artifact_ref] = first_artifact
    client.entities[original.second_artifact.artifact_ref] = second_artifact

    with pytest.raises(
        GitHubResearchLoveSqlPersistenceError,
        match="disagree on created_at",
    ):
        await prepare_github_research_love_sql_persistence_plan_cellular(
            client,
            base_revision_ref=parent["revision_ref"],
            first_dispatch=first,
            second_dispatch=second,
            created_at="2026-12-15T00:00:00Z",
        )


@pytest.mark.asyncio
async def test_cellular_plan_preparation_requires_accepted_parent() -> None:
    first, second = _dispatches()
    client = _CellClient(_plan())
    client.parent = {
        "revision_ref": "context-revision:base",
        "context_ref": "context:love-base",
        "validation_status": "proposed",
    }

    with pytest.raises(
        GitHubResearchLoveSqlPersistenceError,
        match="not accepted",
    ):
        await prepare_github_research_love_sql_persistence_plan_cellular(
            client,
            base_revision_ref="context-revision:base",
            first_dispatch=first,
            second_dispatch=second,
            created_at="2026-12-15T00:00:00Z",
        )


@pytest.mark.asyncio
async def test_cellular_persistence_use_case_prepares_inspects_and_commits() -> None:
    first, second = _dispatches()
    client = _CellClient(_plan())

    result = await persist_github_research_love_analyses_cellular(
        postgresql_client=client,
        base_revision_ref=client.parent["revision_ref"],
        first_dispatch=first,
        second_dispatch=second,
        created_at="2026-12-15T00:00:00Z",
    )

    assert result.valid is True
    assert result.status == "persisted"
    assert result.readiness is not None and result.readiness.ready
    assert result.receipt is not None and result.receipt.readback_verified
    assert result.plan is not None
    assert client.entities[result.plan.revision.revision_ref] == (
        result.plan.revision.to_mapping()
    )
