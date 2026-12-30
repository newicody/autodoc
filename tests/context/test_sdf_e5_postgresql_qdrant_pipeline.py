from __future__ import annotations

import asyncio
import sqlite3
from types import SimpleNamespace
from typing import Any

import pytest

import context.specialist_e5_component as specialist_e5_module
from context.application_configuration_0293 import load_application_configuration
from context.autonomous_scheduler_openrc_service_0289 import (
    AutonomousSchedulerOpenRcService,
    build_autonomous_scheduler,
)
from context.context_revision_sql_authority_0287 import (
    CONTEXT_REVISION_SCHEMA,
    ContextRevision,
    DbApiContextRevisionAuthorityStore,
)
from context.love_postgresql_authority_binding_0287 import (
    LOVE_POSTGRESQL_AUTHORITY_BINDING_SCHEMA,
    LOVE_POSTGRESQL_BASE_REVISION_SEED_SCHEMA,
    LovePostgreSqlAuthorityBinding,
    LovePostgreSqlAuthorityBindingReceipt,
    LovePostgreSqlBaseRevisionSeedReceipt,
)
from context.love_postgresql_authority_component_0287 import (
    LovePostgreSqlAuthorityComponent,
)
from context.love_postgresql_shared_adapter_port_0287 import (
    LOVE_POSTGRESQL_SHARED_ADAPTER_PORT_SCHEMA,
    LovePostgreSqlSharedAdapterPort,
)
from context.specialist_e5_component import (
    SpecialistE5Runtime,
    SpecialistE5RuntimeIdentity,
)
from context.specialist_memory_qdrant_component import (
    SpecialistMemoryQdrantComponent,
)
from context.specialist_memory_scope_authorizer import (
    PostgreSqlSpecialistMemoryScopeAuthorizer,
)
from context.sql_context_store import SqlContextStorePolicy
from contracts.sdf_intake_invocation_0301 import (
    build_sdf_intake_invocation_request,
)
from inference.qdrant_projection_adapter import (
    QdrantProjectionPolicy,
    QdrantProjectionTarget,
    QdrantProjectionWriteResult,
    QdrantRecallHit,
    QdrantRecallResult,
)


class _EmbeddingPipeline:
    def __init__(self) -> None:
        self.inputs: list[str] = []

    async def embed_text(self, text: str) -> Any:
        self.inputs.append(text)
        return SimpleNamespace(
            vector=SimpleNamespace(
                values=(1.0, *([0.0] * 383)),
                dimension=384,
                normalized=True,
                pooling="mean",
            )
        )


class _QdrantExecutor:
    def __init__(self) -> None:
        self.points: dict[str, Any] = {}
        self.queries: list[tuple[tuple[float, ...], Any]] = []

    def upsert_points(self, points, *, target, policy):
        _ = policy
        items = tuple(points)
        for point in items:
            self.points[point.point_id] = point
        return QdrantProjectionWriteResult(
            target=target,
            point_ids=tuple(point.point_id for point in items),
        )

    def search_vector(self, vector, *, target, policy, query):
        _ = policy
        self.queries.append((tuple(vector), query))
        if not self.points:
            raise AssertionError("Qdrant recall ran before projection")
        point = next(iter(self.points.values()))
        payload = dict(point.payload)
        for key, value in query.payload_filters:
            assert payload.get(key) == value
        for key, values in query.payload_any_filters:
            assert payload.get(key) in values
        return QdrantRecallResult(
            target=target,
            query=query,
            hits=(
                QdrantRecallHit(
                    point_id=point.point_id,
                    sql_context_ref=point.sql_context_ref,
                    score=0.99,
                    source_ref=point.source_ref,
                    payload=point.payload,
                ),
            ),
        )


class _QdrantBinding:
    def __init__(self) -> None:
        self.executor = _QdrantExecutor()
        target = QdrantProjectionTarget(
            collection_name="sdf_memory_integration_test",
            vector_dimension=384,
        )
        self.configuration = SimpleNamespace(
            valid=True,
            target=target,
            projection_policy=QdrantProjectionPolicy(),
            requested_operations=("recall", "projection"),
            effect_gate=SimpleNamespace(
                allow_search=True,
                allow_write=True,
            ),
            sql_authority_scope=SimpleNamespace(
                authority_ref="sql-authority:sdf-memory-integration-test"
            ),
        )
        self.close_count = 0

    def close(self) -> None:
        self.close_count += 1


def _postgresql_authority_binding() -> tuple[
    LovePostgreSqlAuthorityBinding,
    ContextRevision,
]:
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    store = DbApiContextRevisionAuthorityStore(
        connection,
        SqlContextStorePolicy(paramstyle="qmark", auto_commit=True),
    )
    store.initialize_schema()

    intake_revision = ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref="context-revision:sdf-memory-integration-intake",
        context_ref="context:sdf-memory-integration-intake",
        parent_revision_refs=(),
        memberships=(),
        validation_status="accepted",
        significance="material",
        evidence_refs=("evidence:sdf-memory-integration-intake",),
        created_at="2026-12-30T07:00:00Z",
    )
    store.put_revision(intake_revision)

    authority_ref = "sql-authority:sdf-memory-integration-test"
    seed = LovePostgreSqlBaseRevisionSeedReceipt(
        schema=LOVE_POSTGRESQL_BASE_REVISION_SEED_SCHEMA,
        revision_ref=intake_revision.revision_ref,
        context_ref=intake_revision.context_ref,
        inserted=True,
        idempotent_replay=False,
    )
    receipt = LovePostgreSqlAuthorityBindingReceipt(
        schema=LOVE_POSTGRESQL_AUTHORITY_BINDING_SCHEMA,
        runtime_ref="runtime:sdf-memory-integration-test",
        sql_authority_ref=authority_ref,
        host="localhost",
        port=5432,
        database="autodoc_test",
        user="autodoc_test",
        schema_name="autodoc_test",
        driver="sqlite",
        seed=seed,
        boundaries={"test_backend_sqlite": True},
    )
    shared_port = LovePostgreSqlSharedAdapterPort(
        schema=LOVE_POSTGRESQL_SHARED_ADAPTER_PORT_SCHEMA,
        sql_authority_ref=authority_ref,
        paramstyle="qmark",
        _connection=connection,
    )
    return (
        LovePostgreSqlAuthorityBinding(
            authority_store=store,
            shared_adapter_port=shared_port,
            receipt=receipt,
        ),
        intake_revision,
    )


async def _wait_for_components_running(scheduler: Any) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 10.0
    while loop.time() < deadline:
        proxies = scheduler.registry.all()
        failed = {
            name: proxy.last_error
            for name, proxy in proxies.items()
            if proxy.state.name == "ERROR"
        }
        if failed:
            raise AssertionError(f"components failed during startup: {failed}")
        if proxies and all(
            proxy.state.name == "RUNNING" for proxy in proxies.values()
        ):
            return
        await asyncio.sleep(0.01)
    states = {
        name: proxy.state.name
        for name, proxy in scheduler.registry.all().items()
    }
    raise AssertionError(f"components did not become ready: {states}")


@pytest.mark.asyncio
async def test_sdf_e5_postgresql_qdrant_pipeline_rehydrates_under_canonical_scheduler(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    application_configuration = load_application_configuration()
    pipeline = _EmbeddingPipeline()
    identity = SpecialistE5RuntimeIdentity(
        model_id="intfloat/multilingual-e5-small",
        model_revision="sha256:" + "a" * 64,
        tokenizer_id="intfloat/multilingual-e5-small",
        tokenizer_revision="sha256:" + "b" * 64,
        preprocessing_revision="missipy-e5-preprocess-v1",
        pooling="mean",
        dimension=384,
        normalized=True,
        query_prefix="query:",
        passage_prefix="passage:",
        max_sequence_length=128,
        distance_metric="cosine",
    )
    runtime = SpecialistE5Runtime(pipeline=pipeline, identity=identity)
    original_e5_builder = (
        specialist_e5_module.build_configured_specialist_e5_component
    )

    def build_test_e5_component(configuration, *, specialist_key: str):
        return original_e5_builder(
            configuration,
            specialist_key=specialist_key,
            runtime_factory=lambda: runtime,
        )

    monkeypatch.setattr(
        specialist_e5_module,
        "build_configured_specialist_e5_component",
        build_test_e5_component,
    )

    postgresql_binding, intake_revision = _postgresql_authority_binding()
    postgresql_component = LovePostgreSqlAuthorityComponent(
        lambda: postgresql_binding
    )
    qdrant_binding = _QdrantBinding()
    qdrant_component = SpecialistMemoryQdrantComponent(
        lambda: qdrant_binding,
        scope_authorizer=PostgreSqlSpecialistMemoryScopeAuthorizer(),
    )
    stop_event = asyncio.Event()
    service_task: asyncio.Task[Any] | None = None

    try:
        scheduler = build_autonomous_scheduler(
            postgresql_component=postgresql_component,
            specialist_memory_qdrant_component=qdrant_component,
            application_configuration=application_configuration,
        )
        service = AutonomousSchedulerOpenRcService(scheduler)
        service_task = asyncio.create_task(service.run(stop_event))
        await _wait_for_components_running(scheduler)
        sdf_proxy = scheduler.registry.get("component:sdf-research-specialist")
        assert sdf_proxy is not None
        sdf = sdf_proxy._real

        provision = await sdf.provision_personal_memory_space(
            provenance_refs=("evidence:sdf-memory-integration-definition",),
            created_at="2026-12-30T07:01:00Z",
        )
        memory_space_ref = provision["memory_space_ref"]
        assert isinstance(memory_space_ref, str)
        assert provision["validation_status"] == "accepted"
        assert provision["profile_count"] == 6

        request = build_sdf_intake_invocation_request(
            intake_ref="github-research-intake:sdf-memory-integration",
            intake_revision_ref=intake_revision.revision_ref,
            work_package_ref="research-work-package:sdf-memory-integration",
            authoritative_request_ref="github-request:sdf-memory-integration",
            authoritative_request_digest="c" * 64,
            source_proposal_ref="copilot-proposal:sdf-memory-integration",
            subject_artifact_ref="artifact:sdf-memory-integration",
            scientist_ref="research-scientist:sdf-memory-integration",
            created_at="2026-12-30T07:02:00Z",
        )
        objective = "Étudier la stabilité thermique du matériau composite."
        passage_receipt = await sdf.persist_and_embed_problem_memory_passage(
            request=request,
            objective=objective,
            memory_space_ref=memory_space_ref,
        )

        assert passage_receipt["sql_readback_verified"] is True
        assert passage_receipt["qdrant_projection_performed"] is True
        assert passage_receipt["qdrant_projection_verified"] is True
        profile_ref = passage_receipt["profile_ref"]
        assert isinstance(profile_ref, str)

        recalled = await sdf.recall_specialist_memory_passages(
            memory_space_ref=memory_space_ref,
            profile_ref=profile_ref,
            query_ref="qdrant-query:sdf-memory-integration",
            request_ref="embedding-request:sdf-memory-integration-query",
            text="stabilité thermique du composite",
            limit=1,
        )

        assert recalled["sql_rehydrated"] is True
        assert recalled["qdrant_authoritative_content_included"] is False
        assert recalled["candidate_count"] == 1
        assert recalled["rejected_candidate_count"] == 0
        results = recalled["results"]
        assert isinstance(results, list) and len(results) == 1
        assert results[0]["body"] == objective
        assert results[0]["source_ref"] == passage_receipt["passage_ref"]

        assert len(qdrant_binding.executor.points) == 1
        assert len(qdrant_binding.executor.queries) == 1
        projected_point = next(iter(qdrant_binding.executor.points.values()))
        assert "body" not in dict(projected_point.payload)
        assert objective not in repr(projected_point.payload)
        assert len(pipeline.inputs) == 2
        assert any(value.startswith("passage:") for value in pipeline.inputs)
        assert any(value.startswith("query:") for value in pipeline.inputs)
    finally:
        if service_task is not None:
            stop_event.set()
            try:
                await asyncio.wait_for(service_task, timeout=10.0)
            finally:
                if not postgresql_binding.closed:
                    postgresql_binding.close()
                if qdrant_binding.close_count == 0:
                    qdrant_binding.close()
        else:
            if not postgresql_binding.closed:
                postgresql_binding.close()
            if qdrant_binding.close_count == 0:
                qdrant_binding.close()

    assert postgresql_binding.closed
    assert qdrant_binding.close_count == 1
