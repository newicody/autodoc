"""Cellular caller for specialist-memory Qdrant operations.

This adapter is owned by a specialist child component. It does not construct
Qdrant, OpenVINO, a Scheduler, a proxy, or another transport. It creates E5
vector memfd blocks and addresses the existing shared Qdrant Component through
the injected ComponentCellAccess.
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
from collections.abc import Mapping, Sequence
from typing import Protocol

from context.specialist_memory_qdrant_component import (
    SPECIALIST_MEMORY_PROJECTION_RESULT_SCHEMA,
    SPECIALIST_MEMORY_QDRANT_COMMAND_SCHEMA,
    SPECIALIST_MEMORY_QDRANT_COMPONENT_REF,
    SPECIALIST_MEMORY_QDRANT_RECALL_RESULT_SCHEMA,
    SPECIALIST_MEMORY_QDRANT_RESULT_SCHEMA,
    SPECIALIST_MEMORY_QDRANT_VECTOR_F32_SCHEMA,
)
from contracts.data_handle import DataHandle
from contracts.event import Event, EventType
from contracts.specialist_e5_profile import SpecialistE5Profile
from contracts.specialist_memory_space import SpecialistMemorySpace


class SpecialistMemoryQdrantCellClientError(RuntimeError):
    """Raised when a cellular Qdrant request or reply violates its contract."""


class SpecialistMemoryDataBlockAccess(Protocol):
    def create(
        self,
        data: bytes | bytearray | memoryview,
        *,
        content_schema: str,
        zone: str = "component",
    ) -> DataHandle: ...

    def read(self, handle_id: str) -> bytes: ...

    def release(self, handle_id: str) -> None: ...


class SpecialistMemoryCellAccess(Protocol):
    data_blocks: SpecialistMemoryDataBlockAccess

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        metadata: dict[str, object] | None = None,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> Event: ...


class SpecialistMemoryQdrantCellClient:
    """Use one specialist child proxy to call the shared Qdrant service."""

    def __init__(self, cell_access: SpecialistMemoryCellAccess) -> None:
        if not callable(getattr(cell_access, "request_cell", None)):
            raise TypeError("cell_access must expose request_cell()")
        data_blocks = getattr(cell_access, "data_blocks", None)
        if not all(
            callable(getattr(data_blocks, name, None))
            for name in ("create", "read", "release")
        ):
            raise TypeError(
                "cell_access.data_blocks must expose create(), read() and release()"
            )
        self._cell_access = cell_access

    async def recall(
        self,
        vector: Sequence[float],
        *,
        query_ref: str,
        memory_space: SpecialistMemorySpace,
        profile: SpecialistE5Profile,
        limit: int = 8,
    ) -> Mapping[str, object]:
        """Search one exact profile and memory scope; return refs, not content."""

        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit must be a positive integer")
        if not _typed_ref(query_ref, "qdrant-query:"):
            raise ValueError("query_ref must be a qdrant-query reference")
        metadata = self._metadata(memory_space, profile)
        access_context = memory_space.authorization_context_for(profile)
        packed = self._pack_vector(vector, profile)
        return await self._request(
            "recall",
            packed,
            metadata,
            access_context,
            {
                "query_ref": query_ref,
                "limit": limit,
                "memory_metadata": metadata,
            },
            expected_result_schema=SPECIALIST_MEMORY_QDRANT_RECALL_RESULT_SCHEMA,
        )

    async def project(
        self,
        vector: Sequence[float],
        *,
        point_id: str,
        embedding_ref: str,
        source_ref: str,
        sql_context_ref: str,
        memory_space: SpecialistMemorySpace,
        profile: SpecialistE5Profile,
    ) -> Mapping[str, object]:
        """Project one SQL-backed memory reference into its E5 Qdrant space."""

        if not _typed_ref(point_id, "qdrant-point:"):
            raise ValueError("point_id must be a qdrant-point reference")
        if not _typed_ref(embedding_ref, "embedding:"):
            raise ValueError("embedding_ref must be an embedding reference")
        if not _typed_ref(sql_context_ref, "sql:"):
            raise ValueError("sql_context_ref must be a SQL reference")
        if not _typed_ref(source_ref):
            raise ValueError("source_ref must be a typed reference")
        metadata = self._metadata(memory_space, profile)
        access_context = memory_space.authorization_context_for(profile)
        packed = self._pack_vector(vector, profile)
        return await self._request(
            "project",
            packed,
            metadata,
            access_context,
            {
                "point_id": point_id,
                "embedding_ref": embedding_ref,
                "source_ref": source_ref,
                "sql_context_ref": sql_context_ref,
                "memory_metadata": metadata,
            },
            expected_result_schema=SPECIALIST_MEMORY_PROJECTION_RESULT_SCHEMA,
        )

    async def _request(
        self,
        operation: str,
        vector_bytes: bytes,
        memory_metadata: Mapping[str, str],
        memory_access_context: Mapping[str, object],
        arguments: Mapping[str, object],
        *,
        expected_result_schema: str,
    ) -> Mapping[str, object]:
        input_handle = self._cell_access.data_blocks.create(
            vector_bytes,
            content_schema=SPECIALIST_MEMORY_QDRANT_VECTOR_F32_SCHEMA,
            zone="specialist-memory-vector",
        )
        output_handles: tuple[DataHandle, ...] = ()
        request_metadata: dict[str, object] = {
            "memory_space_ref": memory_metadata["memory_space_ref"],
            "memory_scope": memory_metadata["memory_scope"],
            "profile_ref": memory_metadata["profile_ref"],
            "specialist_ref": memory_metadata["specialist_ref"],
            "memory_type": memory_metadata["memory_type"],
            "embedding_space_ref": memory_metadata["embedding_space_ref"],
            "memory_space_access": dict(memory_access_context),
            "data_operation": f"qdrant.specialist_memory.{operation}",
        }
        for key in ("project_ref", "scientist_ref"):
            value = memory_metadata.get(key)
            if value is not None:
                request_metadata[key] = value
        for key in ("query_ref", "embedding_ref"):
            value = arguments.get(key)
            if isinstance(value, str):
                request_metadata[key] = value

        try:
            response = await self._cell_access.request_cell(
                SPECIALIST_MEMORY_QDRANT_COMPONENT_REF,
                {
                    "kind": "qdrant.specialist_memory.command",
                    "schema": SPECIALIST_MEMORY_QDRANT_COMMAND_SCHEMA,
                    "operation": operation,
                    "input_handle_id": input_handle.handle_id,
                    "arguments": dict(arguments),
                },
                metadata=request_metadata,
                data_handles=(input_handle,),
            )
            if not isinstance(response, Event):
                raise SpecialistMemoryQdrantCellClientError(
                    "Qdrant cellular response is not an Event"
                )
            output_handles = tuple(response.data_handles)
            if (
                response.type is not EventType.CELL_MESSAGE
                or response.source != SPECIALIST_MEMORY_QDRANT_COMPONENT_REF
                or not isinstance(response.payload, Mapping)
            ):
                raise SpecialistMemoryQdrantCellClientError(
                    "Qdrant cellular response has an invalid envelope"
                )
            payload = response.payload
            if payload.get("ok") is not True:
                raise SpecialistMemoryQdrantCellClientError(
                    "Qdrant cellular operation was rejected"
                )
            if (
                payload.get("kind") != "qdrant.specialist_memory.result"
                or payload.get("schema") != SPECIALIST_MEMORY_QDRANT_RESULT_SCHEMA
                or payload.get("operation") != operation
            ):
                raise SpecialistMemoryQdrantCellClientError(
                    "Qdrant cellular response kind, schema or operation is invalid"
                )
            if len(output_handles) != 1:
                raise SpecialistMemoryQdrantCellClientError(
                    "Qdrant cellular response must contain exactly one result block"
                )
            output_handle = output_handles[0]
            if (
                output_handle.storage != "memfd"
                or output_handle.content_schema != expected_result_schema
                or payload.get("result_handle_id") != output_handle.handle_id
                or payload.get("result_content_schema") != expected_result_schema
                or payload.get("result_size_bytes") != output_handle.size_bytes
                or payload.get("result_hash") != output_handle.hash
            ):
                raise SpecialistMemoryQdrantCellClientError(
                    "Qdrant result DataHandle does not match its envelope"
                )
            raw = self._cell_access.data_blocks.read(output_handle.handle_id)
            if (
                len(raw) != output_handle.size_bytes
                or "sha256:" + hashlib.sha256(raw).hexdigest() != output_handle.hash
            ):
                raise SpecialistMemoryQdrantCellClientError(
                    "Qdrant result memfd size or digest is invalid"
                )
            try:
                result = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise SpecialistMemoryQdrantCellClientError(
                    "Qdrant result block is not valid UTF-8 JSON"
                ) from exc
            if (
                not isinstance(result, Mapping)
                or result.get("schema") != expected_result_schema
            ):
                raise SpecialistMemoryQdrantCellClientError(
                    "Qdrant result block has an unsupported schema"
                )
            if dict(result.get("memory_metadata", {})) != dict(memory_metadata):
                raise SpecialistMemoryQdrantCellClientError(
                    "Qdrant result memory scope differs from the request"
                )
            if (
                result.get("embedding_space_ref")
                != memory_metadata["embedding_space_ref"]
            ):
                raise SpecialistMemoryQdrantCellClientError(
                    "Qdrant result embedding space differs from the request"
                )
            return dict(result)
        finally:
            self._cell_access.data_blocks.release(input_handle.handle_id)
            for handle in output_handles:
                self._cell_access.data_blocks.release(handle.handle_id)

    @staticmethod
    def _metadata(
        memory_space: SpecialistMemorySpace,
        profile: SpecialistE5Profile,
    ) -> dict[str, str]:
        if not isinstance(memory_space, SpecialistMemorySpace):
            raise TypeError("memory_space must be SpecialistMemorySpace")
        if not isinstance(profile, SpecialistE5Profile):
            raise TypeError("profile must be SpecialistE5Profile")
        return memory_space.point_metadata_for(profile)

    @staticmethod
    def _pack_vector(
        vector: Sequence[float], profile: SpecialistE5Profile
    ) -> bytes:
        if not isinstance(vector, Sequence) or isinstance(vector, (str, bytes)):
            raise TypeError("E5 vector must be a numeric sequence")
        values = tuple(float(value) for value in vector)
        space = profile.embedding_space
        if len(values) != space.dimension:
            raise ValueError("E5 vector dimension differs from SpecialistE5Profile")
        if any(not math.isfinite(value) for value in values):
            raise ValueError("E5 vector must contain only finite values")
        if space.normalized:
            norm = math.sqrt(sum(value * value for value in values))
            if not math.isclose(norm, 1.0, rel_tol=1e-4, abs_tol=1e-4):
                raise ValueError("E5 vector must be L2-normalized")
        return struct.pack(f"<{space.dimension}f", *values)


def _typed_ref(value: object, prefix: str | None = None) -> bool:
    if not isinstance(value, str) or ":" not in value:
        return False
    actual_prefix, suffix = value.split(":", 1)
    if not actual_prefix or not suffix.strip() or not actual_prefix[0].islower():
        return False
    return prefix is None or value.startswith(prefix)


__all__ = (
    "SpecialistMemoryQdrantCellClient",
    "SpecialistMemoryQdrantCellClientError",
)
