"""Cellular client for one specialist-owned E5 embedding component."""

from __future__ import annotations

import hashlib
import math
import struct
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from contracts.data_handle import DataHandle
from contracts.event import Event, EventType
from contracts.specialist_e5_profile import SpecialistE5Profile
from contracts.specialist_memory_space import SpecialistMemorySpace
from context.specialist_e5_component import (
    SPECIALIST_E5_EMBED_COMMAND_SCHEMA,
    SPECIALIST_E5_EMBED_RESULT_SCHEMA,
    SPECIALIST_E5_TEXT_UTF8_SCHEMA,
    SPECIALIST_E5_VECTOR_F32_SCHEMA,
    SPECIALIST_SDF_E5_COMPONENT_REF,
)
from inference.e5_text import E5Text, detect_e5_role

SPECIALIST_E5_EMBED_COMMAND_KIND = "e5.specialist_memory.embed"
SPECIALIST_E5_MAX_TEXT_BYTES = 256 * 1024


class SpecialistE5CellClientError(RuntimeError):
    """Raised when the E5 component returns an invalid cellular response."""


@dataclass(frozen=True, slots=True)
class SpecialistE5Embedding:
    """Validated embedding plus the exact SQL profile/model provenance."""

    request_ref: str
    role: str
    profile_ref: str
    embedding_space_ref: str
    model_revision: str
    tokenizer_revision: str
    preprocessing_revision: str
    pooling: str
    dimension: int
    normalized: bool
    values: tuple[float, ...]


class SpecialistE5CellClient:
    """Send text and receive vectors over ComponentCellAccess and memfd."""

    def __init__(
        self,
        cell_access: Any,
        *,
        component_ref: str = SPECIALIST_SDF_E5_COMPONENT_REF,
        max_text_bytes: int = SPECIALIST_E5_MAX_TEXT_BYTES,
    ) -> None:
        if not callable(getattr(cell_access, "request_cell", None)):
            raise TypeError("cell_access must expose request_cell()")
        data_blocks = getattr(cell_access, "data_blocks", None)
        if not all(
            callable(getattr(data_blocks, name, None))
            for name in ("create", "read", "release")
        ):
            raise TypeError("cell_access must expose component-scoped memfd access")
        if not isinstance(component_ref, str) or not component_ref.startswith("component:"):
            raise ValueError("component_ref must be a component reference")
        if (
            isinstance(max_text_bytes, bool)
            or not isinstance(max_text_bytes, int)
            or max_text_bytes <= 0
        ):
            raise ValueError("max_text_bytes must be positive")
        self._cell_access = cell_access
        self._component_ref = component_ref
        self._max_text_bytes = max_text_bytes

    async def embed_text(
        self,
        text: str,
        *,
        role: str,
        request_ref: str,
        memory_space: SpecialistMemorySpace,
        profile: SpecialistE5Profile,
        timeout: float,
    ) -> SpecialistE5Embedding:
        if not isinstance(memory_space, SpecialistMemorySpace):
            raise TypeError("memory_space must be SpecialistMemorySpace")
        if not isinstance(profile, SpecialistE5Profile):
            raise TypeError("profile must be SpecialistE5Profile")
        if not _typed_ref(request_ref):
            raise ValueError("request_ref must be a typed reference")
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("E5 request timeout must be finite and positive")
        prefixed_role = detect_e5_role(text) if isinstance(text, str) else None
        if prefixed_role is not None and prefixed_role != role:
            raise ValueError("E5 text prefix conflicts with its declared role")
        normalized_text = E5Text(role=role, content=text).prefixed
        raw_text = normalized_text.encode("utf-8")
        if not raw_text or len(raw_text) > self._max_text_bytes:
            raise ValueError("E5 text is empty or exceeds the configured byte limit")
        memory_metadata = memory_space.point_metadata_for(profile)
        access_context = memory_space.authorization_context_for(profile)
        input_handle = self._cell_access.data_blocks.create(
            raw_text,
            content_schema=SPECIALIST_E5_TEXT_UTF8_SCHEMA,
            zone="specialist-e5-text",
        )
        output_handles: tuple[DataHandle, ...] = ()
        try:
            response = await self._cell_access.request_cell(
                self._component_ref,
                {
                    "kind": SPECIALIST_E5_EMBED_COMMAND_KIND,
                    "schema": SPECIALIST_E5_EMBED_COMMAND_SCHEMA,
                    "operation": "embed",
                    "input_handle_id": input_handle.handle_id,
                    "arguments": {
                        "request_ref": request_ref,
                        "role": role,
                        "memory_metadata": memory_metadata,
                    },
                },
                timeout=timeout,
                metadata={
                    **memory_metadata,
                    "memory_space_access": dict(access_context),
                    "request_ref": request_ref,
                    "role": role,
                    "data_operation": "e5.specialist_memory.embed",
                },
                data_handles=(input_handle,),
            )
            if not isinstance(response, Event):
                raise SpecialistE5CellClientError("E5 response is not a CELL_MESSAGE Event")
            output_handles = tuple(response.data_handles)
            if (
                response.type is not EventType.CELL_MESSAGE
                or response.source != self._component_ref
                or not isinstance(response.payload, Mapping)
            ):
                raise SpecialistE5CellClientError("E5 response envelope is invalid")
            payload = response.payload
            if (
                payload.get("kind") != "e5.specialist_memory.embedding"
                or payload.get("schema") != SPECIALIST_E5_EMBED_RESULT_SCHEMA
                or payload.get("operation") != "embed"
                or payload.get("request_ref") != request_ref
                or payload.get("role") != role
                or payload.get("profile_ref") != profile.profile_ref
                or payload.get("embedding_space_ref") != profile.embedding_space_ref
            ):
                raise SpecialistE5CellClientError("E5 response identity does not match its request")
            expected_identity = profile.embedding_space.to_mapping()
            for field in (
                "model_id",
                "model_revision",
                "tokenizer_id",
                "tokenizer_revision",
                "preprocessing_revision",
                "pooling",
                "dimension",
                "normalized",
                "query_prefix",
                "passage_prefix",
                "max_sequence_length",
                "distance_metric",
            ):
                if payload.get(field) != expected_identity[field]:
                    raise SpecialistE5CellClientError(
                        f"E5 response {field} differs from the SQL profile"
                    )
            if len(output_handles) != 1:
                raise SpecialistE5CellClientError("E5 response must contain one vector DataHandle")
            output_handle = output_handles[0]
            if (
                output_handle.storage != "memfd"
                or output_handle.content_schema != SPECIALIST_E5_VECTOR_F32_SCHEMA
                or payload.get("vector_handle_id") != output_handle.handle_id
                or payload.get("vector_content_schema") != SPECIALIST_E5_VECTOR_F32_SCHEMA
                or payload.get("vector_size_bytes") != output_handle.size_bytes
                or payload.get("vector_hash") != output_handle.hash
            ):
                raise SpecialistE5CellClientError("E5 vector DataHandle does not match its envelope")
            raw_vector = self._cell_access.data_blocks.read(output_handle.handle_id)
            if (
                len(raw_vector) != output_handle.size_bytes
                or "sha256:" + hashlib.sha256(raw_vector).hexdigest() != output_handle.hash
            ):
                raise SpecialistE5CellClientError("E5 vector memfd size or digest is invalid")
            dimension = profile.embedding_space.dimension
            if len(raw_vector) != dimension * 4:
                raise SpecialistE5CellClientError("E5 vector byte length differs from its profile")
            values = tuple(item[0] for item in struct.iter_unpack("<f", raw_vector))
            if len(values) != dimension or any(not math.isfinite(value) for value in values):
                raise SpecialistE5CellClientError("E5 vector contains invalid values")
            norm = math.sqrt(sum(value * value for value in values))
            if profile.embedding_space.normalized and not math.isclose(
                norm, 1.0, rel_tol=1e-4, abs_tol=1e-4
            ):
                raise SpecialistE5CellClientError("E5 vector is not L2-normalized")
            return SpecialistE5Embedding(
                request_ref=request_ref,
                role=role,
                profile_ref=profile.profile_ref,
                embedding_space_ref=profile.embedding_space_ref,
                model_revision=profile.embedding_space.model_revision,
                tokenizer_revision=profile.embedding_space.tokenizer_revision,
                preprocessing_revision=profile.embedding_space.preprocessing_revision,
                pooling=profile.embedding_space.pooling,
                dimension=dimension,
                normalized=profile.embedding_space.normalized,
                values=values,
            )
        finally:
            self._cell_access.data_blocks.release(input_handle.handle_id)
            for handle in output_handles:
                self._cell_access.data_blocks.release(handle.handle_id)


__all__ = (
    "SPECIALIST_E5_EMBED_COMMAND_KIND",
    "SPECIALIST_E5_MAX_TEXT_BYTES",
    "SpecialistE5CellClientError",
    "SpecialistE5Embedding",
    "SpecialistE5CellClient",
)


def _typed_ref(value: object) -> bool:
    if not isinstance(value, str) or ":" not in value:
        return False
    prefix, suffix = value.split(":", 1)
    return bool(prefix and suffix.strip() and prefix[0].islower())
