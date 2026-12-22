from __future__ import annotations

import hashlib
import json
import struct
from collections.abc import Mapping
from types import SimpleNamespace
from typing import Any

import pytest

from context.specialist_memory_qdrant_component import (
    SPECIALIST_MEMORY_QDRANT_COMMAND_SCHEMA,
    SPECIALIST_MEMORY_QDRANT_COMPONENT_REF,
    SPECIALIST_MEMORY_QDRANT_RESULT_SCHEMA,
    SPECIALIST_MEMORY_QDRANT_VECTOR_F32_SCHEMA,
    SpecialistMemoryQdrantComponent,
)
from contracts.data_handle import DATA_HANDLE_SCHEMA, DataHandle
from contracts.event import CellMessageResponse, Event, EventType
from inference.qdrant_projection_adapter import (
    QdrantProjectionPoint,
    QdrantProjectionPolicy,
    QdrantProjectionTarget,
    QdrantProjectionWriteResult,
    QdrantRecallHit,
    QdrantRecallResult,
)


class _DataBlocks:
    def __init__(self) -> None:
        self.blocks: dict[str, bytes] = {}
        self.handles: dict[str, DataHandle] = {}
        self.created = 0

    def add_input(self, data: bytes) -> DataHandle:
        return self._add(
            data,
            content_schema=SPECIALIST_MEMORY_QDRANT_VECTOR_F32_SCHEMA,
            zone="e5-query-vector",
            handle_id="block:input-vector",
        )

    def create(self, data: bytes, *, content_schema: str, zone: str) -> DataHandle:
        self.created += 1
        return self._add(
            data,
            content_schema=content_schema,
            zone=zone,
            handle_id=f"block:result-{self.created}",
        )

    def _add(
        self,
        data: bytes,
        *,
        content_schema: str,
        zone: str,
        handle_id: str,
    ) -> DataHandle:
        handle = DataHandle(
            schema=DATA_HANDLE_SCHEMA,
            handle_id=handle_id,
            storage="memfd",
            uri=f"memfd://{handle_id}",
            content_schema=content_schema,
            size_bytes=len(data),
            hash=hashlib.sha256(data).hexdigest(),
            producer="component:sdf-e5-query",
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


class _ScopeAuthorizer:
    def __init__(self, allowed: bool = True) -> None:
        self.allowed = allowed
        self.calls: list[dict[str, object]] = []

    def authorize_memory_scope(
        self,
        *,
        caller_component_ref: str,
        operation: str,
        memory_metadata: Mapping[str, str],
        memory_access_context: Mapping[str, object],
        message_metadata: Mapping[str, object],
    ) -> bool:
        self.calls.append(
            {
                "caller_component_ref": caller_component_ref,
                "operation": operation,
                "memory_metadata": memory_metadata,
                "memory_access_context": memory_access_context,
                "message_metadata": message_metadata,
            }
        )
        return self.allowed


class _QdrantExecutor:
    def __init__(self) -> None:
        self.recall_calls: list[dict[str, Any]] = []
        self.projection_calls: list[dict[str, Any]] = []

    def search_vector(self, vector, *, target, policy, query):
        self.recall_calls.append(
            {
                "vector": tuple(vector),
                "target": target,
                "policy": policy,
                "query": query,
            }
        )
        return QdrantRecallResult(
            target=target,
            query=query,
            hits=(
                QdrantRecallHit(
                    point_id="qdrant-point:candidate-1",
                    sql_context_ref="sql:context:experience-1",
                    score=0.93,
                    source_ref="scientist-experience:sdf-1",
                    payload=(("memory_space_ref", "specialist-memory-space:sdf"),),
                ),
            ),
        )

    def upsert_points(self, points, *, target, policy):
        values = tuple(points)
        self.projection_calls.append(
            {"points": values, "target": target, "policy": policy}
        )
        return QdrantProjectionWriteResult(
            target=target,
            point_ids=tuple(point.point_id for point in values),
            acknowledged=True,
        )


class _Binding:
    def __init__(self) -> None:
        self.executor = _QdrantExecutor()
        self.target = QdrantProjectionTarget(
            collection_name="autodoc_e5_test",
            vector_dimension=384,
        )
        self.policy = QdrantProjectionPolicy()
        self.configuration = SimpleNamespace(
            valid=True,
            target=self.target,
            projection_policy=self.policy,
            requested_operations=("projection", "recall"),
            effect_gate=SimpleNamespace(allow_search=True, allow_write=True),
            sql_authority_scope=SimpleNamespace(
                authority_ref="sql-authority:postgresql:test"
            ),
        )
        self.close_count = 0

    def close(self) -> None:
        self.close_count += 1


def _memory_metadata(**overrides: str) -> dict[str, str]:
    metadata = {
        "memory_space_ref": "specialist-memory-space:sdf-personal",
        "memory_scope": "personal",
        "profile_ref": "specialist-e5-profile:sdf-methods",
        "specialist_ref": "specialist:sdf",
        "memory_type": "methods",
        "embedding_space_ref": "embedding-space:e5-small-v1",
    }
    metadata.update(overrides)
    return metadata


def _vector_bytes() -> bytes:
    return struct.pack("<384f", 1.0, *([0.0] * 383))


def _event(
    handle: DataHandle,
    *,
    operation: str,
    arguments: dict[str, object],
) -> Event:
    memory_metadata = arguments["memory_metadata"]
    specialist_ref = memory_metadata["specialist_ref"]
    personal = memory_metadata["memory_scope"] == "personal"
    access_context = {
        "memory_space_ref": memory_metadata["memory_space_ref"],
        "memory_scope": memory_metadata["memory_scope"],
        "owner_specialist_ref": specialist_ref if personal else None,
        "owner_scientist_ref": memory_metadata.get("scientist_ref"),
        "project_ref": memory_metadata.get("project_ref"),
        "member_specialist_refs": [] if personal else [specialist_ref],
        "access_policy_refs": [] if personal else ["access-policy:memory-test"],
        "profile_refs": [memory_metadata["profile_ref"]],
        "profile_ref": memory_metadata["profile_ref"],
        "specialist_ref": specialist_ref,
        "memory_type": memory_metadata["memory_type"],
        "embedding_space_ref": memory_metadata["embedding_space_ref"],
        "point_metadata": dict(memory_metadata),
    }
    return Event(
        type=EventType.CELL_MESSAGE,
        source="component:sdf-e5-query-child",
        dest=SPECIALIST_MEMORY_QDRANT_COMPONENT_REF,
        payload={
            "kind": "qdrant.specialist_memory.command",
            "schema": SPECIALIST_MEMORY_QDRANT_COMMAND_SCHEMA,
            "operation": operation,
            "input_handle_id": handle.handle_id,
            "arguments": arguments,
        },
        metadata={"memory_space_access": access_context},
        data_handles=(handle,),
    )


@pytest.mark.asyncio
async def test_recall_uses_memfd_vector_and_filters_to_personal_memory_space() -> None:
    binding = _Binding()
    blocks = _DataBlocks()
    scope_authorizer = _ScopeAuthorizer()
    component = SpecialistMemoryQdrantComponent(
        lambda: binding,
        embedding_space_ref="embedding-space:e5-small-v1",
        scope_authorizer=scope_authorizer,
    )
    component.bind_data_blocks_access(blocks)
    await component.initialize()
    input_handle = blocks.add_input(_vector_bytes())

    response = await component.on_cell_message(
        _event(
            input_handle,
            operation="recall",
            arguments={
                "query_ref": "qdrant-query:sdf-methods",
                "limit": 4,
                "memory_metadata": _memory_metadata(),
            },
        )
    )

    assert isinstance(response, CellMessageResponse)
    assert response.payload["schema"] == SPECIALIST_MEMORY_QDRANT_RESULT_SCHEMA
    assert response.payload["operation"] == "recall"
    query = binding.executor.recall_calls[0]["query"]
    assert dict(query.payload_filters) == {
        "embedding_space_ref": "embedding-space:e5-small-v1",
        "memory_scope": "personal",
        "memory_space_ref": "specialist-memory-space:sdf-personal",
        "memory_type": "methods",
        "specialist_ref": "specialist:sdf",
    }
    assert dict(query.payload_any_filters) == {
        "profile_ref": ("specialist-e5-profile:sdf-methods",)
    }
    assert binding.executor.recall_calls[0]["vector"] == (1.0, *([0.0] * 383))
    assert scope_authorizer.calls[0]["caller_component_ref"] == (
        "component:sdf-e5-query-child"
    )
    assert scope_authorizer.calls[0]["operation"] == "recall"
    access_context = scope_authorizer.calls[0]["memory_access_context"]
    assert access_context["owner_specialist_ref"] == "specialist:sdf"
    assert input_handle.handle_id not in blocks.blocks

    result_handle = response.data_handles[0]
    result = json.loads(blocks.read(result_handle.handle_id))
    assert result["requires_postgresql_hydration"] is True
    assert result["recall"]["sql_context_refs"] == ["sql:context:experience-1"]
    assert "content" not in result["recall"]["hits"][0]
    blocks.release(result_handle.handle_id)
    await component.finalize()
    assert binding.close_count == 1


@pytest.mark.asyncio
async def test_shared_qdrant_component_accepts_each_validated_embedding_space() -> None:
    binding = _Binding()
    blocks = _DataBlocks()
    component = SpecialistMemoryQdrantComponent(
        lambda: binding,
        scope_authorizer=_ScopeAuthorizer(),
    )
    component.bind_data_blocks_access(blocks)
    await component.initialize()
    memory_metadata = _memory_metadata(
        embedding_space_ref="embedding-space:mechanics-e5-v2"
    )
    handle = blocks.add_input(_vector_bytes())

    response = await component.on_cell_message(
        _event(
            handle,
            operation="recall",
            arguments={
                "query_ref": "qdrant-query:mechanics-methods",
                "memory_metadata": memory_metadata,
            },
        )
    )

    result_handle = response.data_handles[0]
    result = json.loads(blocks.read(result_handle.handle_id))
    assert result["embedding_space_ref"] == "embedding-space:mechanics-e5-v2"
    assert result["memory_metadata"]["embedding_space_ref"] == (
        "embedding-space:mechanics-e5-v2"
    )
    assert dict(binding.executor.recall_calls[0]["query"].payload_filters)[
        "embedding_space_ref"
    ] == "embedding-space:mechanics-e5-v2"
    blocks.release(result_handle.handle_id)
    await component.finalize()


class _AsyncScopeAuthorizer:
    def __init__(self) -> None:
        self.called = False

    async def authorize_memory_scope(
        self,
        *,
        caller_component_ref: str,
        operation: str,
        memory_metadata: Mapping[str, str],
        memory_access_context: Mapping[str, object],
        message_metadata: Mapping[str, object],
    ) -> bool:
        _ = (operation, memory_metadata, memory_access_context, message_metadata)
        self.called = True
        return caller_component_ref == "component:sdf-e5-query-child"


@pytest.mark.asyncio
async def test_qdrant_awaits_asynchronous_scope_authorization() -> None:
    binding = _Binding()
    blocks = _DataBlocks()
    authorizer = _AsyncScopeAuthorizer()
    component = SpecialistMemoryQdrantComponent(
        lambda: binding,
        embedding_space_ref="embedding-space:e5-small-v1",
        scope_authorizer=authorizer,
    )
    component.bind_data_blocks_access(blocks)
    await component.initialize()
    input_handle = blocks.add_input(_vector_bytes())

    response = await component.on_cell_message(
        _event(
            input_handle,
            operation="recall",
            arguments={
                "query_ref": "qdrant-query:async-authorizer",
                "limit": 4,
                "memory_metadata": _memory_metadata(),
            },
        )
    )

    assert isinstance(response, CellMessageResponse)
    assert authorizer.called is True
    assert len(binding.executor.recall_calls) == 1
    blocks.release(response.data_handles[0].handle_id)
    await component.finalize()


@pytest.mark.asyncio
async def test_shared_recall_filters_include_all_declared_member_profiles() -> None:
    binding = _Binding()
    blocks = _DataBlocks()
    component = SpecialistMemoryQdrantComponent(
        lambda: binding,
        embedding_space_ref="embedding-space:e5-small-v1",
        scope_authorizer=_ScopeAuthorizer(),
    )
    component.bind_data_blocks_access(blocks)
    await component.initialize()
    input_handle = blocks.add_input(_vector_bytes())
    request = _event(
        input_handle,
        operation="recall",
        arguments={
            "query_ref": "qdrant-query:shared-methods",
            "memory_metadata": _memory_metadata(
                memory_space_ref="specialist-memory-space:shared-science",
                memory_scope="shared",
            ),
        },
    )
    access_context = dict(request.metadata["memory_space_access"])
    access_context["member_specialist_refs"] = [
        "specialist:sdf",
        "specialist:mechanics",
    ]
    access_context["access_policy_refs"] = ["access-policy:shared-science"]
    access_context["profile_refs"] = [
        "specialist-e5-profile:sdf-methods",
        "specialist-e5-profile:mechanics-methods",
    ]
    request = Event(
        type=request.type,
        source=request.source,
        dest=request.dest,
        payload=request.payload,
        metadata={"memory_space_access": access_context},
        data_handles=request.data_handles,
    )

    response = await component.on_cell_message(request)
    query = binding.executor.recall_calls[0]["query"]

    assert dict(query.payload_filters) == {
        "embedding_space_ref": "embedding-space:e5-small-v1",
        "memory_scope": "shared",
        "memory_space_ref": "specialist-memory-space:shared-science",
        "memory_type": "methods",
    }
    assert dict(query.payload_any_filters) == {
        "profile_ref": (
            "specialist-e5-profile:mechanics-methods",
            "specialist-e5-profile:sdf-methods",
        ),
        "specialist_ref": ("specialist:mechanics", "specialist:sdf"),
    }
    result_handle = response.data_handles[0]
    result = json.loads(blocks.read(result_handle.handle_id))
    assert result["recall_filters"]["any"]["specialist_ref"] == [
        "specialist:mechanics",
        "specialist:sdf",
    ]
    blocks.release(result_handle.handle_id)
    await component.finalize()


@pytest.mark.asyncio
async def test_projection_writes_one_reference_only_point_with_personal_metadata(
) -> None:
    binding = _Binding()
    blocks = _DataBlocks()
    component = SpecialistMemoryQdrantComponent(
        lambda: binding,
        embedding_space_ref="embedding-space:e5-small-v1",
        scope_authorizer=_ScopeAuthorizer(),
    )
    component.bind_data_blocks_access(blocks)
    await component.initialize()
    input_handle = blocks.add_input(_vector_bytes())

    response = await component.on_cell_message(
        _event(
            input_handle,
            operation="project",
            arguments={
                "point_id": "qdrant-point:experience-1",
                "embedding_ref": "embedding:passage:experience-1",
                "source_ref": "scientist-experience:sdf-1",
                "sql_context_ref": "sql:context:experience-1",
                "memory_metadata": _memory_metadata(),
            },
        )
    )

    assert isinstance(response, CellMessageResponse)
    written = binding.executor.projection_calls[0]["points"][0]
    assert isinstance(written, QdrantProjectionPoint)
    assert written.sql_context_ref == "sql:context:experience-1"
    assert dict(written.payload) == _memory_metadata()
    result = json.loads(blocks.read(response.data_handles[0].handle_id))
    assert result["projection"]["acknowledged"] is True
    blocks.release(response.data_handles[0].handle_id)
    await component.finalize()


@pytest.mark.asyncio
async def test_wrong_embedding_space_is_rejected_and_input_memfd_is_released() -> None:
    binding = _Binding()
    blocks = _DataBlocks()
    component = SpecialistMemoryQdrantComponent(
        lambda: binding,
        embedding_space_ref="embedding-space:e5-small-v1",
        scope_authorizer=_ScopeAuthorizer(),
    )
    component.bind_data_blocks_access(blocks)
    await component.initialize()
    input_handle = blocks.add_input(_vector_bytes())

    with pytest.raises(ValueError, match="does not match"):
        await component.on_cell_message(
            _event(
                input_handle,
                operation="recall",
                arguments={
                    "query_ref": "qdrant-query:wrong-space",
                    "memory_metadata": _memory_metadata(
                        embedding_space_ref="embedding-space:other"
                    ),
                },
            )
        )

    assert input_handle.handle_id not in blocks.blocks
    assert binding.executor.recall_calls == []
    await component.finalize()


@pytest.mark.asyncio
async def test_incoherent_memory_owner_claim_is_rejected_before_authorizer() -> None:
    binding = _Binding()
    blocks = _DataBlocks()
    scope_authorizer = _ScopeAuthorizer()
    component = SpecialistMemoryQdrantComponent(
        lambda: binding,
        embedding_space_ref="embedding-space:e5-small-v1",
        scope_authorizer=scope_authorizer,
    )
    component.bind_data_blocks_access(blocks)
    await component.initialize()
    input_handle = blocks.add_input(_vector_bytes())
    request = _event(
        input_handle,
        operation="recall",
        arguments={
            "query_ref": "qdrant-query:forged-owner",
            "memory_metadata": _memory_metadata(),
        },
    )
    access_context = dict(request.metadata["memory_space_access"])
    access_context["owner_specialist_ref"] = "specialist:other"
    request = Event(
        type=request.type,
        source=request.source,
        dest=request.dest,
        payload=request.payload,
        metadata={"memory_space_access": access_context},
        data_handles=request.data_handles,
    )

    with pytest.raises(ValueError, match="ownership context is incoherent"):
        await component.on_cell_message(request)

    assert scope_authorizer.calls == []
    assert binding.executor.recall_calls == []
    assert input_handle.handle_id not in blocks.blocks
    await component.finalize()


@pytest.mark.asyncio
async def test_recall_rejects_unauthorized_caller_before_qdrant_and_releases_memfd(
) -> None:
    binding = _Binding()
    blocks = _DataBlocks()
    component = SpecialistMemoryQdrantComponent(
        lambda: binding,
        embedding_space_ref="embedding-space:e5-small-v1",
        scope_authorizer=_ScopeAuthorizer(allowed=False),
    )
    component.bind_data_blocks_access(blocks)
    await component.initialize()
    input_handle = blocks.add_input(_vector_bytes())

    with pytest.raises(PermissionError, match="not authorized"):
        await component.on_cell_message(
            _event(
                input_handle,
                operation="recall",
                arguments={
                    "query_ref": "qdrant-query:unauthorized",
                    "memory_metadata": _memory_metadata(),
                },
            )
        )

    assert binding.executor.recall_calls == []
    assert input_handle.handle_id not in blocks.blocks
    await component.finalize()


@pytest.mark.asyncio
async def test_initialization_releases_binding_when_recall_gate_is_disabled() -> None:
    binding = _Binding()
    binding.configuration.effect_gate.allow_search = False
    component = SpecialistMemoryQdrantComponent(
        lambda: binding,
        embedding_space_ref="embedding-space:e5-small-v1",
        scope_authorizer=_ScopeAuthorizer(),
    )

    with pytest.raises(RuntimeError, match="effect gate"):
        await component.initialize()

    assert binding.close_count == 1
