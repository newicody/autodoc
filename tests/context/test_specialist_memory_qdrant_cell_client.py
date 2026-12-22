from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import AsyncGenerator, Mapping
from types import SimpleNamespace
from typing import Any

import pytest

from context.specialist_memory_qdrant_cell_client import (
    SpecialistMemoryQdrantCellClient,
)
from context.specialist_memory_qdrant_component import (
    SPECIALIST_MEMORY_QDRANT_COMPONENT_REF,
    SPECIALIST_MEMORY_QDRANT_RECALL_RESULT_SCHEMA,
    SPECIALIST_MEMORY_QDRANT_VECTOR_F32_SCHEMA,
    SpecialistMemoryQdrantComponent,
)
from contracts.component import Component
from contracts.data_handle import DATA_HANDLE_SCHEMA, DataHandle
from contracts.event import Event, EventType
from contracts.specialist_e5_profile import (
    E5EmbeddingSpace,
    SpecialistE5Profile,
)
from contracts.specialist_memory_space import SpecialistMemorySpace
from inference.qdrant_projection_adapter import (
    QdrantProjectionPolicy,
    QdrantProjectionTarget,
    QdrantRecallHit,
    QdrantRecallResult,
)
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from runtime.component import ComponentProxy


def _profile(dimension: int = 384) -> SpecialistE5Profile:
    return SpecialistE5Profile(
        profile_ref="specialist-e5-profile:sdf-methods",
        specialist_ref="specialist:sdf",
        instance_ref="e5-instance:sdf-methods",
        memory_type="methods",
        embedding_space=E5EmbeddingSpace(
            embedding_space_ref="embedding-space:e5-small-v1",
            model_id="intfloat/multilingual-e5-small",
            model_revision="sha256:model-revision",
            tokenizer_id="intfloat/multilingual-e5-small",
            tokenizer_revision="sha256:tokenizer-revision",
            preprocessing_revision="missipy-e5-preprocess-v1",
            pooling="mean",
            dimension=dimension,
            normalized=True,
            query_prefix="query:",
            passage_prefix="passage:",
            max_sequence_length=128,
        ),
    )


def _memory_space(profile: SpecialistE5Profile) -> SpecialistMemorySpace:
    return SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:sdf-personal",
        scope="personal",
        profile_refs=(profile.profile_ref,),
        owner_specialist_ref="specialist:sdf",
    )


class _FakeDataBlocks:
    def __init__(self) -> None:
        self.blocks: dict[str, bytes] = {}
        self.handles: dict[str, DataHandle] = {}
        self.sequence = 0

    def create(
        self,
        data: bytes,
        *,
        content_schema: str,
        zone: str,
    ) -> DataHandle:
        self.sequence += 1
        handle_id = f"block:fake-{self.sequence}"
        handle = DataHandle(
            schema=DATA_HANDLE_SCHEMA,
            handle_id=handle_id,
            storage="memfd",
            uri=f"memfd://{handle_id}",
            content_schema=content_schema,
            size_bytes=len(data),
            hash="sha256:" + hashlib.sha256(data).hexdigest(),
            producer="component:specialist-memory-client",
            zone=zone,
            created_at="2026-12-20T00:00:00Z",
        )
        self.blocks[handle_id] = data
        self.handles[handle_id] = handle
        return handle

    def read(self, handle_id: str) -> bytes:
        return self.blocks[handle_id]

    def release(self, handle_id: str) -> None:
        self.blocks.pop(handle_id)
        self.handles.pop(handle_id)


class _FakeCellAccess:
    def __init__(self) -> None:
        self.data_blocks = _FakeDataBlocks()
        self.last_request: dict[str, Any] | None = None

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        metadata: dict[str, object] | None = None,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> Event:
        self.last_request = {
            "destination": destination,
            "payload": payload,
            "metadata": metadata,
            "data_handles": data_handles,
            "vector_bytes": self.data_blocks.read(data_handles[0].handle_id),
        }
        memory_metadata = payload["arguments"]["memory_metadata"]
        result = {
            "schema": SPECIALIST_MEMORY_QDRANT_RECALL_RESULT_SCHEMA,
            "embedding_space_ref": memory_metadata["embedding_space_ref"],
            "memory_metadata": memory_metadata,
            "recall": {
                "sql_context_refs": ["sql:context:experience-1"],
                "hits": [{"sql_context_ref": "sql:context:experience-1", "score": 0.9}],
            },
            "requires_postgresql_hydration": True,
        }
        encoded = json.dumps(result, separators=(",", ":")).encode("utf-8")
        output_handle = self.data_blocks.create(
            encoded,
            content_schema=SPECIALIST_MEMORY_QDRANT_RECALL_RESULT_SCHEMA,
            zone="qdrant-memory-result",
        )
        return Event(
            type=EventType.CELL_MESSAGE,
            source=destination,
            dest="component:specialist-memory-client",
            correlation_id="correlation:test",
            payload={
                "ok": True,
                "kind": "qdrant.specialist_memory.result",
                "schema": "missipy.qdrant.specialist_memory_result.v1",
                "operation": "recall",
                "result_handle_id": output_handle.handle_id,
                "result_content_schema": output_handle.content_schema,
                "result_size_bytes": output_handle.size_bytes,
                "result_hash": output_handle.hash,
            },
            data_handles=(output_handle,),
        )


class _AllowMemoryScope:
    def authorize_memory_scope(
        self,
        *,
        caller_component_ref: str,
        operation: str,
        memory_metadata: Mapping[str, str],
        memory_access_context: Mapping[str, object],
        message_metadata: Mapping[str, object],
    ) -> bool:
        return True


class _QdrantExecutor:
    def __init__(self) -> None:
        self.queries: list[Any] = []

    def search_vector(self, vector, *, target, policy, query):
        self.queries.append((tuple(vector), query))
        return QdrantRecallResult(
            target=target,
            query=query,
            hits=(
                QdrantRecallHit(
                    point_id="qdrant-point:experience-1",
                    sql_context_ref="sql:context:experience-1",
                    score=0.91,
                    source_ref="scientist-experience:sdf-1",
                    payload=(
                        ("memory_space_ref", "specialist-memory-space:sdf-personal"),
                    ),
                ),
            ),
        )

    def upsert_points(self, points, *, target, policy):
        raise AssertionError("this test exercises recall only")


class _Binding:
    def __init__(self) -> None:
        self.executor = _QdrantExecutor()
        self.configuration = SimpleNamespace(
            valid=True,
            target=QdrantProjectionTarget(
                collection_name="e5_small_test",
                vector_dimension=384,
            ),
            projection_policy=QdrantProjectionPolicy(),
            requested_operations=("recall",),
            effect_gate=SimpleNamespace(allow_search=True, allow_write=False),
            sql_authority_scope=SimpleNamespace(
                authority_ref="sql-authority:postgresql:test"
            ),
        )
        self.close_count = 0

    def close(self) -> None:
        self.close_count += 1


class _SpecialistChild(Component):
    name = "component:specialist-memory-client"

    def __init__(
        self, profile: SpecialistE5Profile, space: SpecialistMemorySpace
    ) -> None:
        self.profile = profile
        self.space = space
        self.cell_access = None

    def bind_cell_access(self, access: object) -> None:
        self.cell_access = access

    async def recall(self) -> dict[str, object]:
        if self.cell_access is None:
            raise RuntimeError("ComponentCellAccess has not been injected")
        client = SpecialistMemoryQdrantCellClient(self.cell_access)
        result = await client.recall(
            (1.0, *([0.0] * 383)),
            query_ref="qdrant-query:sdf-methods",
            memory_space=self.space,
            profile=self.profile,
            limit=4,
        )
        return dict(result)

    async def tick(self) -> AsyncGenerator[Event, Any]:
        await asyncio.Event().wait()
        yield Event(EventType.TICK, source=self.name)

    async def context(self) -> dict[str, object]:
        return {"component_ref": self.name}


def _scheduler() -> tuple[Scheduler, EventBus]:
    bus = EventBus()
    registry = Registry()
    scheduler = Scheduler(
        queue=PriorityQueue(),
        dispatcher=Dispatcher(bus),
        event_bus=bus,
        registry=registry,
        context_interval=60.0,
    )
    return scheduler, bus


@pytest.mark.asyncio
async def test_cell_client_encodes_profile_scope_and_releases_both_memfd_blocks(
) -> None:
    profile = _profile()
    space = _memory_space(profile)
    access = _FakeCellAccess()
    client = SpecialistMemoryQdrantCellClient(access)

    result = await client.recall(
        (1.0, *([0.0] * 383)),
        query_ref="qdrant-query:sdf-methods",
        memory_space=space,
        profile=profile,
        limit=4,
    )

    request = access.last_request
    assert request is not None
    assert request["destination"] == SPECIALIST_MEMORY_QDRANT_COMPONENT_REF
    assert request["payload"]["operation"] == "recall"
    assert request["data_handles"][0].content_schema == (
        SPECIALIST_MEMORY_QDRANT_VECTOR_F32_SCHEMA
    )
    assert len(request["vector_bytes"]) == 384 * 4
    assert request["metadata"]["memory_space_ref"] == space.memory_space_ref
    assert request["metadata"]["memory_scope"] == "personal"
    assert request["metadata"]["profile_ref"] == profile.profile_ref
    assert request["metadata"]["specialist_ref"] == profile.specialist_ref
    assert request["metadata"]["memory_type"] == profile.memory_type
    assert request["metadata"]["embedding_space_ref"] == profile.embedding_space_ref
    assert request["metadata"]["query_ref"] == "qdrant-query:sdf-methods"
    assert request["metadata"]["data_operation"] == "qdrant.specialist_memory.recall"
    access_context = request["metadata"]["memory_space_access"]
    assert access_context["owner_specialist_ref"] == "specialist:sdf"
    assert access_context["access_policy_refs"] == []
    assert access_context["point_metadata"] == (
        request["payload"]["arguments"]["memory_metadata"]
    )
    assert result["requires_postgresql_hydration"] is True
    assert result["recall"]["sql_context_refs"] == ["sql:context:experience-1"]
    assert access.data_blocks.blocks == {}


@pytest.mark.asyncio
async def test_cell_client_rejects_profile_vector_dimension_before_memfd_creation(
) -> None:
    profile = _profile(dimension=2)
    space = _memory_space(profile)
    access = _FakeCellAccess()
    client = SpecialistMemoryQdrantCellClient(access)

    with pytest.raises(ValueError, match="dimension differs"):
        await client.recall(
            (1.0,),
            query_ref="qdrant-query:sdf-methods",
            memory_space=space,
            profile=profile,
        )

    assert access.data_blocks.blocks == {}
    assert access.last_request is None


@pytest.mark.asyncio
async def test_specialist_proxy_memfd_round_trip_to_shared_qdrant_component() -> None:
    profile = _profile()
    space = _memory_space(profile)
    binding = _Binding()
    qdrant = SpecialistMemoryQdrantComponent(
        lambda: binding,
        embedding_space_ref=profile.embedding_space_ref,
        scope_authorizer=_AllowMemoryScope(),
    )
    specialist = _SpecialistChild(profile, space)
    scheduler, bus = _scheduler()
    qdrant_proxy = ComponentProxy(qdrant, scheduler)
    specialist_proxy = ComponentProxy(specialist, scheduler)
    scheduler.registry.register(qdrant_proxy.name, qdrant_proxy)
    scheduler.registry.register(specialist_proxy.name, specialist_proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    try:
        await qdrant_proxy.start()
        await specialist_proxy.start()
        result = await asyncio.wait_for(specialist.recall(), timeout=3.0)

        assert result["requires_postgresql_hydration"] is True
        assert result["recall"]["sql_context_refs"] == [
            "sql:context:experience-1"
        ]
        assert binding.executor.queries
        vector, query = binding.executor.queries[0]
        assert vector == (1.0, *([0.0] * 383))
        assert dict(query.payload_filters) == dict(
            space.recall_filter_items_for(profile)
        )
        assert dict(query.payload_any_filters) == dict(
            space.recall_filter_any_items_for(profile)
        )
        assert not specialist_proxy.active_data_handles
        assert not qdrant_proxy.active_data_handles
        assert bus._memfd_deliveries == {}
    finally:
        await specialist_proxy.stop()
        await qdrant_proxy.stop()
        await scheduler.shutdown()
        await scheduler_task

    assert binding.close_count == 1
