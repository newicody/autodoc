"""Shared Qdrant component for specialist semantic-memory projections.

The component owns one injected scoped Qdrant binding. Specialist memory spaces
remain logical ownership/scope contracts; they are not Qdrant collections or
runtime components. Query vectors and result batches use the existing
ComponentDataBlockAccess/DataHandle/memfd path.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import math
import re
import struct
from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping
from typing import Any, Protocol

from contracts.component import Component
from contracts.data_handle import DataHandle
from contracts.event import CellMessageResponse, Event, EventType
from inference.qdrant_projection_adapter import (
    QdrantProjectionPoint,
    QdrantProjectionPolicy,
    QdrantProjectionTarget,
    QdrantProjectionWriteResult,
    QdrantRecallQuery,
    QdrantRecallResult,
)

SPECIALIST_MEMORY_QDRANT_COMPONENT_REF = "component:qdrant-specialist-memory"
SPECIALIST_MEMORY_QDRANT_COMMAND_SCHEMA = "missipy.qdrant.specialist_memory_command.v1"
SPECIALIST_MEMORY_QDRANT_RESULT_SCHEMA = "missipy.qdrant.specialist_memory_result.v1"
SPECIALIST_MEMORY_QDRANT_VECTOR_F32_SCHEMA = (
    "missipy.qdrant.specialist_memory_vector.float32le.v1"
)
SPECIALIST_MEMORY_QDRANT_RECALL_RESULT_SCHEMA = "missipy.qdrant.specialist_memory_recall.v1"
SPECIALIST_MEMORY_PROJECTION_RESULT_SCHEMA = (
    "missipy.qdrant.specialist_memory_projection.v1"
)

_ALLOWED_MEMORY_TYPES = frozenset(
    {
        "concepts",
        "methods",
        "evidence",
        "experiences",
        "problems",
        "evaluation",
    }
)
_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s]+$")
_REQUIRED_MEMORY_METADATA = frozenset(
    {
        "memory_space_ref",
        "memory_scope",
        "profile_ref",
        "specialist_ref",
        "memory_type",
        "embedding_space_ref",
    }
)
_ALLOWED_MEMORY_METADATA = _REQUIRED_MEMORY_METADATA | frozenset(
    {"project_ref", "scientist_ref"}
)


class SpecialistMemoryQdrantBinding(Protocol):
    """Narrow view of the existing scoped Qdrant binding."""

    configuration: Any
    executor: Any

    def close(self) -> None: ...


class SpecialistMemoryScopeAuthorizer(Protocol):
    """Verify caller identity and policy for one logical memory-space operation."""

    def authorize_memory_scope(
        self,
        *,
        caller_component_ref: str,
        operation: str,
        memory_metadata: Mapping[str, str],
        memory_access_context: Mapping[str, object],
        message_metadata: Mapping[str, object],
    ) -> bool | Awaitable[bool]: ...


class SpecialistMemoryQdrantComponentError(RuntimeError):
    """Raised when a cellular specialist-memory Qdrant request is invalid."""


class SpecialistMemoryQdrantComponent(Component):
    """One shared Qdrant service reached through CELL_MESSAGE and memfd."""

    name = SPECIALIST_MEMORY_QDRANT_COMPONENT_REF

    def __init__(
        self,
        binding_factory: Callable[[], SpecialistMemoryQdrantBinding],
        *,
        embedding_space_ref: str | None = None,
        scope_authorizer: SpecialistMemoryScopeAuthorizer,
        idle_interval_seconds: float = 30.0,
    ) -> None:
        if not callable(binding_factory):
            raise TypeError("binding_factory must be callable")
        if embedding_space_ref is not None and not _typed_ref(
            embedding_space_ref, "embedding-space:"
        ):
            raise ValueError(
                "embedding_space_ref must be a typed embedding-space reference"
            )
        if not callable(getattr(scope_authorizer, "authorize_memory_scope", None)):
            raise TypeError("scope_authorizer must expose authorize_memory_scope()")
        if idle_interval_seconds <= 0:
            raise ValueError("idle_interval_seconds must be positive")
        self._binding_factory = binding_factory
        self._embedding_space_ref = embedding_space_ref
        self._scope_authorizer = scope_authorizer
        self._idle_interval_seconds = idle_interval_seconds
        self._binding: SpecialistMemoryQdrantBinding | None = None
        self._data_blocks: Any | None = None

    @property
    def binding(self) -> SpecialistMemoryQdrantBinding:
        binding = self._binding
        if binding is None:
            raise SpecialistMemoryQdrantComponentError(
                "Qdrant specialist-memory binding is not initialized"
            )
        return binding

    def bind_data_blocks_access(self, access: Any) -> None:
        if self._data_blocks is not None:
            raise RuntimeError("Qdrant memfd access is already bound")
        self._data_blocks = access

    def bind_cell_access(self, access: Any) -> None:
        """Pass the proxy-owned cellular identity surface to the authorizer."""
        binder = getattr(self._scope_authorizer, "bind_cell_access", None)
        if callable(binder):
            binder(access)

    async def initialize(self) -> None:
        if self._binding is not None:
            raise RuntimeError(
                "Qdrant specialist-memory component is already initialized"
            )
        binding = self._binding_factory()
        close = getattr(binding, "close", None)
        try:
            configuration = getattr(binding, "configuration", None)
            executor = getattr(binding, "executor", None)
            if not callable(close):
                raise TypeError("Qdrant binding must expose close()")
            if configuration is None or executor is None:
                raise TypeError("Qdrant binding must expose configuration and executor")
            if getattr(configuration, "valid", False) is not True:
                raise SpecialistMemoryQdrantComponentError(
                    "Qdrant binding configuration is not valid"
                )
            target = getattr(configuration, "target", None)
            policy = getattr(configuration, "projection_policy", None)
            operations = set(getattr(configuration, "requested_operations", ()))
            gate = getattr(configuration, "effect_gate", None)
            if not isinstance(target, QdrantProjectionTarget):
                raise TypeError("Qdrant binding target is invalid")
            if not isinstance(policy, QdrantProjectionPolicy):
                raise TypeError("Qdrant binding projection policy is invalid")
            if target.vector_dimension <= 0:
                raise SpecialistMemoryQdrantComponentError(
                    "Qdrant target dimension must be positive"
                )
            if "recall" not in operations or not callable(
                getattr(executor, "search_vector", None)
            ):
                raise SpecialistMemoryQdrantComponentError(
                    "Qdrant binding must authorize the recall operation"
                )
            if getattr(gate, "allow_search", False) is not True:
                raise SpecialistMemoryQdrantComponentError(
                    "Qdrant recall effect gate is not enabled"
                )
            if "projection" in operations:
                if not callable(getattr(executor, "upsert_points", None)):
                    raise SpecialistMemoryQdrantComponentError(
                        "Qdrant binding projection operation is unavailable"
                    )
                if getattr(gate, "allow_write", False) is not True:
                    raise SpecialistMemoryQdrantComponentError(
                        "Qdrant projection effect gate is not enabled"
                    )
        except Exception:
            if callable(close):
                close()
            raise
        self._binding = binding

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)
        while True:
            await asyncio.sleep(self._idle_interval_seconds)

    async def on_cell_message(self, event: Event) -> CellMessageResponse:
        if self._data_blocks is None:
            raise SpecialistMemoryQdrantComponentError(
                "Qdrant memfd transport is not bound"
            )
        input_handles = tuple(event.data_handles)
        try:
            if event.type is not EventType.CELL_MESSAGE:
                raise ValueError("Qdrant accepts CELL_MESSAGE requests only")
            if event.dest != self.name:
                raise ValueError(
                    "Qdrant request must target the shared memory component"
                )
            if not isinstance(event.payload, Mapping):
                raise TypeError("Qdrant command must be a mapping")
            payload = event.payload
            if payload.get("kind") != "qdrant.specialist_memory.command":
                raise ValueError("unsupported Qdrant command kind")
            if payload.get("schema") != SPECIALIST_MEMORY_QDRANT_COMMAND_SCHEMA:
                raise ValueError("unsupported Qdrant command schema")
            operation = payload.get("operation")
            if not isinstance(operation, str) or operation not in {"recall", "project"}:
                raise ValueError("unsupported specialist-memory Qdrant operation")
            arguments = payload.get("arguments", {})
            if not isinstance(arguments, Mapping):
                raise TypeError("Qdrant arguments must be a mapping")
            metadata = self._memory_metadata(arguments.get("memory_metadata"))
            access_context = self._memory_access_context(
                event.metadata.get("memory_space_access"),
                metadata,
            )
            authorization = self._scope_authorizer.authorize_memory_scope(
                caller_component_ref=event.source,
                operation=operation,
                memory_metadata=metadata,
                memory_access_context=access_context,
                message_metadata=event.metadata,
            )
            if inspect.isawaitable(authorization):
                authorization = await authorization
            if not isinstance(authorization, bool) or not authorization:
                raise PermissionError(
                    "caller is not authorized for this specialist memory space"
                )
            handle = self._single_input_handle(event, payload)
            vector = self._read_vector(handle)
        finally:
            for input_handle in input_handles:
                self._data_blocks.release(input_handle.handle_id)
        result = await self._execute_without_abandoning_worker(
            str(operation), arguments, metadata, access_context, vector
        )
        result_schema = (
            SPECIALIST_MEMORY_QDRANT_RECALL_RESULT_SCHEMA
            if operation == "recall"
            else SPECIALIST_MEMORY_PROJECTION_RESULT_SCHEMA
        )
        encoded = json.dumps(
            result,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
        output_handle = self._data_blocks.create(
            encoded,
            content_schema=result_schema,
            zone="qdrant-memory-result",
        )
        return CellMessageResponse(
            payload={
                "kind": "qdrant.specialist_memory.result",
                "schema": SPECIALIST_MEMORY_QDRANT_RESULT_SCHEMA,
                "ok": True,
                "operation": operation,
                "result_handle_id": output_handle.handle_id,
                "result_content_schema": output_handle.content_schema,
                "result_size_bytes": output_handle.size_bytes,
                "result_hash": output_handle.hash,
            },
            data_handles=(output_handle,),
        )

    async def _execute_without_abandoning_worker(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        memory_metadata: Mapping[str, str],
        memory_access_context: Mapping[str, object],
        vector: tuple[float, ...],
    ) -> dict[str, object]:
        worker = asyncio.create_task(
            asyncio.to_thread(
                self._execute_operation,
                operation,
                arguments,
                memory_metadata,
                memory_access_context,
                vector,
            )
        )
        try:
            return await asyncio.shield(worker)
        except asyncio.CancelledError:
            drained_worker = asyncio.gather(worker, return_exceptions=True)
            while not drained_worker.done():
                try:
                    await asyncio.shield(drained_worker)
                except asyncio.CancelledError:
                    continue
            raise

    def _execute_operation(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        memory_metadata: Mapping[str, str],
        memory_access_context: Mapping[str, object],
        vector: tuple[float, ...],
    ) -> dict[str, object]:
        binding = self.binding
        configuration = binding.configuration
        target = configuration.target
        policy = configuration.projection_policy
        if operation == "recall":
            if "recall" not in configuration.requested_operations:
                raise SpecialistMemoryQdrantComponentError(
                    "Qdrant recall is not enabled by the binding"
                )
            query_ref = _required_ref(arguments, "query_ref", "qdrant-query:")
            limit = arguments.get("limit", 8)
            if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
                raise ValueError("limit must be a positive integer")
            if limit > policy.max_recall_hits:
                raise ValueError("limit exceeds the configured Qdrant recall policy")
            exact_filters = {
                "memory_space_ref": memory_metadata["memory_space_ref"],
                "memory_scope": memory_metadata["memory_scope"],
                "memory_type": memory_metadata["memory_type"],
                "embedding_space_ref": memory_metadata["embedding_space_ref"],
            }
            if memory_metadata["memory_scope"] == "personal":
                exact_filters["specialist_ref"] = memory_metadata["specialist_ref"]
            if memory_metadata.get("project_ref") is not None:
                exact_filters["project_ref"] = memory_metadata["project_ref"]

            profile_refs = _validated_ref_sequence(
                memory_access_context.get("profile_refs"),
                "profile_refs",
                prefixes=("specialist-e5-profile:",),
            )
            any_filters: dict[str, tuple[str, ...]] = {
                "profile_ref": profile_refs,
            }
            if memory_metadata["memory_scope"] in {"project", "shared"}:
                any_filters["specialist_ref"] = _validated_ref_sequence(
                    memory_access_context.get("member_specialist_refs"),
                    "member_specialist_refs",
                    prefixes=("specialist:",),
                )

            query = QdrantRecallQuery(
                query_ref=query_ref,
                limit=limit,
                role="query",
                payload_filters=tuple(sorted(exact_filters.items())),
                payload_any_filters=tuple(sorted(any_filters.items())),
            )
            recalled = binding.executor.search_vector(
                vector,
                target=target,
                policy=policy,
                query=query,
            )
            if not isinstance(recalled, QdrantRecallResult):
                raise TypeError("Qdrant executor returned an invalid recall result")
            return {
                "schema": SPECIALIST_MEMORY_QDRANT_RECALL_RESULT_SCHEMA,
                "embedding_space_ref": memory_metadata["embedding_space_ref"],
                "memory_metadata": dict(memory_metadata),
                "recall_filters": {
                    "exact": dict(query.payload_filters),
                    "any": {
                        key: list(values)
                        for key, values in query.payload_any_filters
                    },
                },
                "recall": recalled.to_mapping(),
                "authoritative_content_included": False,
                "requires_postgresql_hydration": True,
            }

        if "projection" not in configuration.requested_operations:
            raise SpecialistMemoryQdrantComponentError(
                "Qdrant projection is not enabled by the binding"
            )
        point = QdrantProjectionPoint(
            point_id=_required_ref(arguments, "point_id", "qdrant-point:"),
            embedding_ref=_required_ref(arguments, "embedding_ref", "embedding:"),
            source_ref=_required_ref(arguments, "source_ref", None),
            sql_context_ref=_required_ref(arguments, "sql_context_ref", "sql:"),
            vector=vector,
            payload=tuple(sorted(memory_metadata.items())),
        )
        written = binding.executor.upsert_points(
            (point,),
            target=target,
            policy=policy,
        )
        if not isinstance(written, QdrantProjectionWriteResult):
            raise TypeError("Qdrant executor returned an invalid projection receipt")
        return {
            "schema": SPECIALIST_MEMORY_PROJECTION_RESULT_SCHEMA,
            "embedding_space_ref": memory_metadata["embedding_space_ref"],
            "memory_metadata": dict(memory_metadata),
            "projection": written.to_mapping(),
            "authoritative_content_included": False,
        }

    def _single_input_handle(
        self, event: Event, payload: Mapping[str, Any]
    ) -> DataHandle:
        if len(event.data_handles) != 1:
            raise ValueError(
                "specialist-memory Qdrant requests require one memfd vector block"
            )
        handle = event.data_handles[0]
        if handle.storage != "memfd":
            raise ValueError("specialist-memory Qdrant vectors must use memfd")
        if handle.content_schema != SPECIALIST_MEMORY_QDRANT_VECTOR_F32_SCHEMA:
            raise ValueError("unsupported specialist-memory vector block schema")
        expected_id = payload.get("input_handle_id")
        if not isinstance(expected_id, str) or handle.handle_id != expected_id:
            raise ValueError("memfd vector handle does not match input_handle_id")
        return handle

    def _read_vector(self, handle: DataHandle) -> tuple[float, ...]:
        raw = self._data_blocks.read(handle.handle_id)
        dimension = self.binding.configuration.target.vector_dimension
        expected_size = dimension * 4
        if handle.size_bytes != expected_size or len(raw) != expected_size:
            raise ValueError(
                "memfd vector size does not match the configured dimension"
            )
        vector = tuple(value[0] for value in struct.iter_unpack("<f", raw))
        if len(vector) != dimension or any(
            not math.isfinite(value) for value in vector
        ):
            raise ValueError("memfd vector contains invalid values or dimension")
        if self.binding.configuration.projection_policy.require_normalized_vectors:
            norm = math.sqrt(sum(value * value for value in vector))
            tolerance = (
                self.binding.configuration.projection_policy.normalization_tolerance
            )
            if not math.isclose(norm, 1.0, rel_tol=tolerance, abs_tol=tolerance):
                raise ValueError("memfd E5 vector must be L2-normalized")
        return vector

    def _memory_metadata(self, raw: object) -> dict[str, str]:
        if not isinstance(raw, Mapping):
            raise TypeError("memory_metadata must be a mapping")
        if any(
            not isinstance(key, str) or not isinstance(value, str)
            for key, value in raw.items()
        ):
            raise TypeError("memory_metadata keys and values must be strings")
        metadata = dict(raw)
        missing = _REQUIRED_MEMORY_METADATA.difference(metadata)
        unknown = set(metadata).difference(_ALLOWED_MEMORY_METADATA)
        if missing:
            raise ValueError(
                "memory_metadata is missing: " + ", ".join(sorted(missing))
            )
        if unknown:
            raise ValueError(
                "memory_metadata contains unsupported fields: "
                + ", ".join(sorted(unknown))
            )
        for key in (
            "memory_space_ref",
            "profile_ref",
            "specialist_ref",
            "embedding_space_ref",
        ):
            if not _typed_ref(metadata[key]):
                raise ValueError(f"{key} must be a typed reference")
        if not metadata["memory_space_ref"].startswith("specialist-memory-space:"):
            raise ValueError("memory_space_ref must identify a specialist memory space")
        if not metadata["profile_ref"].startswith("specialist-e5-profile:"):
            raise ValueError("profile_ref must identify a SpecialistE5Profile")
        if not metadata["specialist_ref"].startswith("specialist:"):
            raise ValueError("specialist_ref must identify a specialist")
        if (
            self._embedding_space_ref is not None
            and metadata["embedding_space_ref"] != self._embedding_space_ref
        ):
            raise ValueError(
                "embedding_space_ref does not match this Qdrant collection binding"
            )
        if metadata["memory_scope"] not in {"personal", "project", "shared"}:
            raise ValueError("memory_scope must be personal, project, or shared")
        if metadata["memory_type"] not in _ALLOWED_MEMORY_TYPES:
            raise ValueError("memory_type is not a supported E5 memory role")
        project_ref = metadata.get("project_ref")
        if metadata["memory_scope"] == "project":
            if not isinstance(project_ref, str) or not _typed_ref(
                project_ref
            ) or not project_ref.startswith(("project:", "research-work-package:")):
                raise ValueError("project memory requires a typed project_ref")
        elif project_ref is not None:
            if not _typed_ref(project_ref) or not project_ref.startswith(
                ("project:", "research-work-package:")
            ):
                raise ValueError("project_ref must be a typed project reference")
            if metadata["memory_scope"] == "shared":
                raise ValueError("shared memory space cannot carry project_ref")
        scientist_ref = metadata.get("scientist_ref")
        if scientist_ref is not None:
            if not scientist_ref.startswith("research-scientist:"):
                raise ValueError("scientist_ref must identify a ResearchScientist")
            if metadata["memory_scope"] != "personal":
                raise ValueError("scientist_ref is only valid for personal memory")
        return metadata

    def _memory_access_context(
        self,
        raw: object,
        memory_metadata: Mapping[str, str],
    ) -> dict[str, object]:
        if not isinstance(raw, Mapping):
            raise TypeError("CELL_MESSAGE memory_space_access metadata is required")
        context = dict(raw)
        required = {
            "memory_space_ref",
            "memory_scope",
            "owner_specialist_ref",
            "owner_scientist_ref",
            "project_ref",
            "member_specialist_refs",
            "access_policy_refs",
            "profile_refs",
            "profile_ref",
            "specialist_ref",
            "memory_type",
            "embedding_space_ref",
            "point_metadata",
        }
        missing = required.difference(context)
        unknown = set(context).difference(required)
        if missing or unknown:
            raise ValueError(
                "memory-space access context fields are invalid; "
                f"missing={sorted(missing)}, unknown={sorted(unknown)}"
            )
        expected = {
            "memory_space_ref": memory_metadata["memory_space_ref"],
            "memory_scope": memory_metadata["memory_scope"],
            "profile_ref": memory_metadata["profile_ref"],
            "specialist_ref": memory_metadata["specialist_ref"],
            "memory_type": memory_metadata["memory_type"],
            "embedding_space_ref": memory_metadata["embedding_space_ref"],
            "project_ref": memory_metadata.get("project_ref"),
            "owner_scientist_ref": memory_metadata.get("scientist_ref"),
            "point_metadata": dict(memory_metadata),
        }
        for key, value in expected.items():
            if context.get(key) != value:
                raise ValueError(
                    f"memory-space access context conflicts with {key}"
                )

        owner = context.get("owner_specialist_ref")
        scientist = context.get("owner_scientist_ref")
        project_ref = context.get("project_ref")
        members = _validated_ref_sequence(
            context.get("member_specialist_refs"),
            "member_specialist_refs",
            prefixes=("specialist:",),
            allow_empty=memory_metadata["memory_scope"] == "personal",
        )
        policies = _validated_ref_sequence(
            context.get("access_policy_refs"),
            "access_policy_refs",
            prefixes=("policy:", "access-policy:"),
            allow_empty=memory_metadata["memory_scope"] == "personal",
        )
        profile_refs = _validated_ref_sequence(
            context.get("profile_refs"),
            "profile_refs",
            prefixes=("specialist-e5-profile:",),
        )
        if memory_metadata["profile_ref"] not in profile_refs:
            raise ValueError("active profile is not attached to this memory space")
        context["member_specialist_refs"] = members
        context["access_policy_refs"] = policies
        context["profile_refs"] = profile_refs
        if owner is not None and not _typed_ref(owner, "specialist:"):
            raise ValueError("memory-space owner specialist reference is invalid")
        if scientist is not None and not _typed_ref(
            scientist, "research-scientist:"
        ):
            raise ValueError("memory-space owner scientist reference is invalid")
        if project_ref is not None and not _typed_ref(
            project_ref
        ):
            raise ValueError("memory-space project reference is invalid")
        scope = memory_metadata["memory_scope"]
        specialist_ref = memory_metadata["specialist_ref"]
        if scope == "personal":
            if owner != specialist_ref or members or policies:
                raise ValueError(
                    "personal memory-space ownership context is incoherent"
                )
        elif scope == "project":
            if (
                owner is not None
                or project_ref != memory_metadata.get("project_ref")
                or specialist_ref not in members
                or not policies
            ):
                raise ValueError("project memory-space access context is incomplete")
        elif scope == "shared":
            if (
                owner is not None
                or project_ref is not None
                or specialist_ref not in members
                or not policies
            ):
                raise ValueError("shared memory-space access context is incomplete")
        else:
            raise ValueError("unsupported memory-space access scope")
        return context

    async def context(self) -> dict[str, Any]:
        binding = self._binding
        configuration = binding.configuration if binding is not None else None
        return {
            "status": "uninitialized" if binding is None else "ready",
            "component_ref": self.name,
            "embedding_space_ref": self._embedding_space_ref,
            "collection_name": (
                configuration.target.collection_name
                if configuration is not None
                else None
            ),
            "vector_dimension": (
                configuration.target.vector_dimension
                if configuration is not None
                else None
            ),
            "requested_operations": (
                list(configuration.requested_operations)
                if configuration is not None
                else []
            ),
            "cellular_memfd_transport_bound": self._data_blocks is not None,
            "scope_authorizer_bound": callable(
                getattr(self._scope_authorizer, "authorize_memory_scope", None)
            ),
            "sql_authority_ref": (
                configuration.sql_authority_scope.authority_ref
                if configuration is not None
                else None
            ),
            "sql_rehydration_required": True,
        }

    async def finalize(self) -> None:
        binding = self._binding
        self._binding = None
        if binding is not None:
            binding.close()


def _validated_ref_sequence(
    value: object,
    name: str,
    *,
    prefixes: tuple[str, ...],
    allow_empty: bool = False,
) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        raise TypeError(f"{name} must be a sequence of typed references")
    refs: list[str] = []
    for item in value:
        if not isinstance(item, str) or not any(
            _typed_ref(item, prefix) for prefix in prefixes
        ):
            raise ValueError(f"{name} contains an invalid typed reference")
        refs.append(item)
    if not refs and not allow_empty:
        raise ValueError(f"{name} must not be empty")
    if len(refs) != len(set(refs)):
        raise ValueError(f"{name} must be unique")
    return tuple(sorted(refs))


def _required_ref(
    arguments: Mapping[str, Any],
    name: str,
    prefix: str | None,
) -> str:
    value = arguments.get(name)
    if not isinstance(value, str) or not value.strip() or not _typed_ref(value):
        raise ValueError(f"{name} must be a typed reference")
    if prefix is not None and not value.startswith(prefix):
        raise ValueError(f"{name} must start with {prefix}")
    return value


def _typed_ref(value: object, prefix: str | None = None) -> bool:
    if not isinstance(value, str) or not _TYPED_REF_RE.fullmatch(value):
        return False
    return prefix is None or value.startswith(prefix)


__all__ = (
    "SPECIALIST_MEMORY_PROJECTION_RESULT_SCHEMA",
    "SPECIALIST_MEMORY_QDRANT_COMMAND_SCHEMA",
    "SPECIALIST_MEMORY_QDRANT_COMPONENT_REF",
    "SPECIALIST_MEMORY_QDRANT_RECALL_RESULT_SCHEMA",
    "SPECIALIST_MEMORY_QDRANT_RESULT_SCHEMA",
    "SPECIALIST_MEMORY_QDRANT_VECTOR_F32_SCHEMA",
    "SpecialistMemoryQdrantBinding",
    "SpecialistMemoryQdrantComponent",
    "SpecialistMemoryQdrantComponentError",
    "SpecialistMemoryScopeAuthorizer",
)
