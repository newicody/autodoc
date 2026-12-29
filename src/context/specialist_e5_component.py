"""Independent, specialist-owned E5 embedding component.

The component reuses the established multilingual-E5-small OpenVINO pipeline.
It receives text and returns a float32 vector through the owning ComponentProxy's
CELL_MESSAGE and DataHandle/memfd interfaces. The model is loaded lazily so an
unused local model cannot prevent the canonical Scheduler from starting.
"""

from __future__ import annotations

import asyncio
import hashlib
import math
import struct
from collections.abc import AsyncGenerator, Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from context.sdf_component_models import SPECIALIST_E5_COMPONENT_MODEL
from context.specialist_memory_scope_authorizer import (
    PostgreSqlSpecialistMemoryScopeAuthorizer,
)
from contracts.component import Component
from contracts.data_handle import DataHandle
from contracts.event import CellMessageResponse, Event, EventType
from contracts.specialist_e5_profile import SpecialistE5Profile
from contracts.specialist_memory_space import SpecialistMemorySpace
from inference.e5_pipeline import (
    MultilingualE5SmallPipelineConfig,
    MultilingualE5SmallPipelineFactory,
)
from inference.e5_profile import (
    MULTILINGUAL_E5_SMALL_TOKENIZER_NAME,
    MultilingualE5SmallLocalConfig,
)
from inference.e5_text import E5Text, detect_e5_role
from inference.transformers_tokenizer import TransformersAutoTokenizer

SPECIALIST_SDF_E5_COMPONENT_REF = "component:specialist-sdf-e5"
SPECIALIST_E5_EMBED_COMMAND_SCHEMA = "missipy.e5.specialist_memory_embed_command.v1"
SPECIALIST_E5_EMBED_RESULT_SCHEMA = "missipy.e5.specialist_memory_embed_result.v1"
SPECIALIST_E5_TEXT_UTF8_SCHEMA = "missipy.e5.specialist_memory_text.utf8.v1"
SPECIALIST_E5_VECTOR_F32_SCHEMA = "missipy.e5.embedding.float32le.v1"
SPECIALIST_E5_EMBED_REQUEST_CONTRACT_REF = (
    f"contract:{SPECIALIST_E5_EMBED_COMMAND_SCHEMA}"
)
SPECIALIST_E5_EMBED_RESULT_CONTRACT_REF = (
    f"contract:{SPECIALIST_E5_EMBED_RESULT_SCHEMA}"
)
SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_KIND = "e5.specialist_memory.runtime_identity"
SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_KIND = (
    "e5.specialist_memory.runtime_identity.result"
)
SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_SCHEMA = (
    "missipy.e5.specialist_memory_runtime_identity_command.v1"
)
SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_SCHEMA = (
    "missipy.e5.specialist_memory_runtime_identity_result.v1"
)
SPECIALIST_E5_RUNTIME_IDENTITY_REQUEST_CONTRACT_REF = (
    f"contract:{SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_SCHEMA}"
)
SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_CONTRACT_REF = (
    f"contract:{SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_SCHEMA}"
)
_MAX_TEXT_BYTES = 256 * 1024
_TOKENIZER_ARTIFACT_NAMES = frozenset(
    {
        "added_tokens.json",
        "config.json",
        "merges.txt",
        "sentencepiece.bpe.model",
        "special_tokens_map.json",
        "spiece.model",
        "tokenizer.json",
        "tokenizer_config.json",
        "tokenizer.model",
        "vocab.json",
        "vocab.txt",
    }
)
_TOKENIZER_MODEL_ARTIFACT_NAMES = frozenset(
    {
        "sentencepiece.bpe.model",
        "spiece.model",
        "tokenizer.json",
        "tokenizer.model",
        "vocab.json",
        "vocab.txt",
    }
)


class SpecialistE5ComponentError(RuntimeError):
    """Raised when an E5 cellular request or local runtime is invalid."""


class AsyncE5EmbeddingPipeline(Protocol):
    async def embed_text(self, text: str) -> Any:
        """Embed exactly one already-prefixed text."""


class SpecialistE5MemorySpaceReader(Protocol):
    async def get_specialist_memory_space(self, memory_space_ref: str) -> Any:
        """Return the SQL-authoritative memory-space/profile snapshot."""


class SpecialistE5ScopeAuthorizer(Protocol):
    def authorize_memory_scope(
        self,
        *,
        caller_component_ref: str,
        operation: str,
        memory_metadata: Mapping[str, str],
        memory_access_context: Mapping[str, object],
        message_metadata: Mapping[str, object],
    ) -> bool | Any:
        """Authorize a specialist-owned E5 operation against SQL and Registry."""


@dataclass(frozen=True, slots=True)
class SpecialistE5RuntimeIdentity:
    """Immutable compatibility identity of the locally installed E5 artifacts."""

    model_id: str
    model_revision: str
    tokenizer_id: str
    tokenizer_revision: str
    preprocessing_revision: str
    pooling: str
    dimension: int
    normalized: bool
    query_prefix: str
    passage_prefix: str
    max_sequence_length: int
    distance_metric: str

    def __post_init__(self) -> None:
        for name in (
            "model_id",
            "model_revision",
            "tokenizer_id",
            "tokenizer_revision",
            "preprocessing_revision",
            "pooling",
            "query_prefix",
            "passage_prefix",
            "distance_metric",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be non-empty text")
        if not self.model_revision.startswith("sha256:"):
            raise ValueError("model_revision must be derived from local model artifacts")
        if not self.tokenizer_revision.startswith("sha256:"):
            raise ValueError("tokenizer_revision must be derived from local tokenizer artifacts")
        if self.pooling != "mean" or self.dimension != 384 or self.normalized is not True:
            raise ValueError("installed multilingual-e5-small requires mean/384/normalized")
        if self.query_prefix != "query:" or self.passage_prefix != "passage:":
            raise ValueError("installed multilingual-e5-small requires query:/passage:")
        if self.max_sequence_length <= 0 or self.distance_metric != "cosine":
            raise ValueError("installed multilingual-e5-small profile is unsupported")

    def compatible_with(self, profile: SpecialistE5Profile) -> bool:
        if not isinstance(profile, SpecialistE5Profile):
            return False
        space = profile.embedding_space
        return (
            space.model_id == self.model_id
            and space.model_revision == self.model_revision
            and space.tokenizer_id == self.tokenizer_id
            and space.tokenizer_revision == self.tokenizer_revision
            and space.preprocessing_revision == self.preprocessing_revision
            and space.pooling == self.pooling
            and space.dimension == self.dimension
            and space.normalized is self.normalized
            and space.query_prefix == self.query_prefix
            and space.passage_prefix == self.passage_prefix
            and space.max_sequence_length == self.max_sequence_length
            and space.distance_metric == self.distance_metric
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "model_id": self.model_id,
            "model_revision": self.model_revision,
            "tokenizer_id": self.tokenizer_id,
            "tokenizer_revision": self.tokenizer_revision,
            "preprocessing_revision": self.preprocessing_revision,
            "pooling": self.pooling,
            "dimension": self.dimension,
            "normalized": self.normalized,
            "query_prefix": self.query_prefix,
            "passage_prefix": self.passage_prefix,
            "max_sequence_length": self.max_sequence_length,
            "distance_metric": self.distance_metric,
        }


@dataclass(frozen=True, slots=True)
class SpecialistE5Runtime:
    """One loaded pipeline and its measured local artifact identity."""

    pipeline: AsyncE5EmbeddingPipeline
    identity: SpecialistE5RuntimeIdentity

    def __post_init__(self) -> None:
        if not callable(getattr(self.pipeline, "embed_text", None)):
            raise TypeError("E5 pipeline must expose async embed_text()")
        if not isinstance(self.identity, SpecialistE5RuntimeIdentity):
            raise TypeError("E5 runtime identity must be SpecialistE5RuntimeIdentity")


class SpecialistE5EmbeddingComponent(Component):
    """One independent E5 embedding runtime dedicated to one specialist."""

    __component_model_spec__ = SPECIALIST_E5_COMPONENT_MODEL

    def __init__(
        self,
        *,
        component_ref: str,
        specialist_ref: str,
        runtime_factory: Callable[[], SpecialistE5Runtime],
        scope_authorizer: SpecialistE5ScopeAuthorizer,
        memory_space_reader: SpecialistE5MemorySpaceReader | None = None,
        max_text_bytes: int = _MAX_TEXT_BYTES,
    ) -> None:
        if not _typed_ref(component_ref, "component:"):
            raise ValueError("component_ref must be a typed component reference")
        if not _typed_ref(specialist_ref, "specialist:"):
            raise ValueError("specialist_ref must be a typed specialist reference")
        if not callable(runtime_factory):
            raise TypeError("runtime_factory must be callable")
        if not callable(getattr(scope_authorizer, "authorize_memory_scope", None)):
            raise TypeError("scope_authorizer must expose authorize_memory_scope()")
        if (
            isinstance(max_text_bytes, bool)
            or not isinstance(max_text_bytes, int)
            or max_text_bytes <= 0
        ):
            raise ValueError("max_text_bytes must be a positive integer")
        if memory_space_reader is not None and not callable(
            getattr(memory_space_reader, "get_specialist_memory_space", None)
        ):
            raise TypeError("memory_space_reader must expose get_specialist_memory_space()")
        self.name = component_ref
        self.specialist_ref = specialist_ref
        self._runtime_factory = runtime_factory
        self._scope_authorizer = scope_authorizer
        self._memory_space_reader = memory_space_reader
        self._data_blocks: Any | None = None
        self._cell_access: Any | None = None
        self._runtime: SpecialistE5Runtime | None = None
        self._runtime_error: Exception | None = None
        self._runtime_lock = asyncio.Lock()
        self._runtime_status = "not_loaded"
        self._status = "created"
        self._max_text_bytes = max_text_bytes
        self._received = 0
        self._completed = 0
        self._failed = 0
        self._last_request_ref: str | None = None
        self._last_role: str | None = None

    def bind_data_blocks_access(self, access: Any) -> None:
        if self._data_blocks is not None:
            raise RuntimeError("E5 memfd access is already bound")
        if not callable(getattr(access, "create", None)) or not callable(
            getattr(access, "read", None)
        ) or not callable(getattr(access, "release", None)):
            raise TypeError("E5 data-block access must expose create/read/release")
        self._data_blocks = access

    def bind_cell_access(self, access: Any) -> None:
        if self._cell_access is not None:
            raise RuntimeError("E5 cell access is already bound")
        if not callable(getattr(access, "request_cell", None)) or not callable(
            getattr(access, "specialist_ref_for", None)
        ):
            raise TypeError("E5 cell access must expose request_cell() and specialist_ref_for()")
        binder = getattr(self._scope_authorizer, "bind_cell_access", None)
        if callable(binder):
            binder(access)
        if self._memory_space_reader is None:
            self._memory_space_reader = PostgreSqlCellClient(access)
        self._cell_access = access

    async def initialize(self) -> None:
        if self._status != "created":
            raise RuntimeError("E5 component is already initialized")
        if self._data_blocks is None or self._memory_space_reader is None:
            raise SpecialistE5ComponentError(
                "E5 component requires its ComponentProxy data and cell access"
            )
        self._status = "ready"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)
        while True:
            await asyncio.sleep(30.0)

    async def context(self) -> dict[str, object]:
        identity = self._runtime.identity if self._runtime is not None else None
        return {
            "schema": "missipy.specialist.e5_component_context.v1",
            "component_ref": self.name,
            "specialist_ref": self.specialist_ref,
            "status": self._status,
            "runtime_status": self._runtime_status,
            "runtime_identity": identity.to_mapping() if identity is not None else None,
            "capabilities": (
                "embedding.query",
                "embedding.passage",
                "runtime.identity.specialist",
            ),
            "received_requests": self._received,
            "completed_requests": self._completed,
            "failed_requests": self._failed,
            "last_request_ref": self._last_request_ref,
            "last_role": self._last_role,
            "pipeline_loaded": self._runtime is not None,
            "cloud_fallback": False,
        }

    async def on_cell_message(self, event: Event) -> CellMessageResponse:
        if self._data_blocks is None or self._memory_space_reader is None:
            raise SpecialistE5ComponentError("E5 component cellular access is not bound")
        input_handles = tuple(event.data_handles)
        try:
            if event.type is not EventType.CELL_MESSAGE or event.dest != self.name:
                raise ValueError("E5 accepts CELL_MESSAGE requests addressed to itself")
            payload = event.payload
            if not isinstance(payload, Mapping):
                raise TypeError("E5 command must be a mapping")
            if payload.get("kind") == SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_KIND:
                return await self._handle_runtime_identity_request(event, payload)
            if (
                payload.get("kind") != "e5.specialist_memory.embed"
                or payload.get("schema") != SPECIALIST_E5_EMBED_COMMAND_SCHEMA
                or payload.get("operation") != "embed"
            ):
                raise ValueError("unsupported E5 command kind, schema or operation")
            arguments = payload.get("arguments")
            if not isinstance(arguments, Mapping):
                raise TypeError("E5 arguments must be a mapping")
            memory_metadata = _string_mapping(arguments.get("memory_metadata"))
            access_context = event.metadata.get("memory_space_access")
            if not isinstance(access_context, Mapping):
                raise TypeError("E5 request requires memory_space_access metadata")
            request_ref = arguments.get("request_ref")
            role = arguments.get("role")
            if not _typed_ref(request_ref):
                raise ValueError("request_ref must be a typed reference")
            if role not in {"query", "passage"}:
                raise ValueError("E5 role must be query or passage")
            if (
                event.metadata.get("request_ref") != request_ref
                or event.metadata.get("role") != role
                or event.metadata.get("data_operation") != "e5.specialist_memory.embed"
            ):
                raise PermissionError("E5 request metadata does not match its command")

            authorization = self._scope_authorizer.authorize_memory_scope(
                caller_component_ref=event.source,
                operation="embed",
                memory_metadata=memory_metadata,
                memory_access_context=access_context,
                message_metadata=event.metadata,
            )
            if hasattr(authorization, "__await__"):
                authorization = await authorization
            if authorization is not True:
                raise PermissionError("caller is not authorized for this specialist E5 profile")

            snapshot = await self._memory_space_reader.get_specialist_memory_space(
                memory_metadata["memory_space_ref"]
            )
            if snapshot is None:
                raise PermissionError("specialist memory-space profile is absent from PostgreSQL")
            memory_space = getattr(snapshot, "memory_space", None)
            profiles = tuple(getattr(snapshot, "profiles", ()))
            revision = getattr(snapshot, "revision", None)
            if (
                not isinstance(memory_space, SpecialistMemorySpace)
                or memory_space.scope != "personal"
                or memory_space.owner_specialist_ref != self.specialist_ref
                or memory_space.owner_scientist_ref is not None
                or getattr(revision, "validation_status", None) != "accepted"
            ):
                raise PermissionError("E5 requires an accepted personal memory space owned by its specialist")
            memory_space.validate_profiles(profiles)
            profile = next(
                (
                    item for item in profiles
                    if isinstance(item, SpecialistE5Profile)
                    and item.profile_ref == memory_metadata.get("profile_ref")
                ),
                None,
            )
            if profile is None or profile.specialist_ref != self.specialist_ref:
                raise PermissionError("E5 profile is not owned by this specialist")
            if memory_space.point_metadata_for(profile) != memory_metadata:
                raise PermissionError("E5 memory metadata differs from its SQL profile")

            handle = _single_input_handle(event, payload)
            if handle.size_bytes > self._max_text_bytes:
                raise ValueError("E5 text memfd exceeds the configured byte limit")
            raw_text = self._data_blocks.read(handle.handle_id)
            if (
                len(raw_text) != handle.size_bytes
                or "sha256:" + hashlib.sha256(raw_text).hexdigest() != handle.hash
            ):
                raise ValueError("E5 text memfd size or digest is invalid")
            try:
                text = raw_text.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ValueError("E5 text memfd must contain UTF-8") from exc
            prefixed_role = detect_e5_role(text)
            if prefixed_role is not None and prefixed_role != role:
                raise ValueError("E5 text prefix conflicts with its declared role")
            e5_text = E5Text(role=role, content=text)

            runtime = await self._ensure_runtime()
            if not runtime.identity.compatible_with(profile):
                raise SpecialistE5ComponentError(
                    "SQL E5 profile is incompatible with the loaded local model/tokenizer/preprocessing identity"
                )
            result = await runtime.pipeline.embed_text(e5_text.prefixed)
            vector = getattr(result, "vector", None)
            values = tuple(getattr(vector, "values", ()))
            dimension = getattr(vector, "dimension", 0)
            normalized = getattr(vector, "normalized", False)
            pooling = getattr(vector, "pooling", None)
            if (
                dimension != runtime.identity.dimension
                or len(values) != runtime.identity.dimension
                or pooling != runtime.identity.pooling
                or normalized is not runtime.identity.normalized
                or any(not math.isfinite(float(value)) for value in values)
            ):
                raise SpecialistE5ComponentError(
                    "OpenVINO E5 pipeline result differs from the attested embedding identity"
                )
            norm = math.sqrt(sum(float(value) * float(value) for value in values))
            if not math.isclose(norm, 1.0, rel_tol=1e-4, abs_tol=1e-4):
                raise SpecialistE5ComponentError("OpenVINO E5 result is not L2-normalized")
            vector_bytes = struct.pack(
                f"<{runtime.identity.dimension}f",
                *(float(value) for value in values),
            )
            output_handle = self._data_blocks.create(
                vector_bytes,
                content_schema=SPECIALIST_E5_VECTOR_F32_SCHEMA,
                zone="specialist-e5-vector",
            )
            self._received += 1
            self._completed += 1
            self._last_request_ref = request_ref
            self._last_role = role
            return CellMessageResponse(
                payload={
                    "kind": "e5.specialist_memory.embedding",
                    "schema": SPECIALIST_E5_EMBED_RESULT_SCHEMA,
                    "operation": "embed",
                    "request_ref": request_ref,
                    "role": role,
                    "profile_ref": profile.profile_ref,
                    "embedding_space_ref": profile.embedding_space_ref,
                    **runtime.identity.to_mapping(),
                    "vector_handle_id": output_handle.handle_id,
                    "vector_content_schema": output_handle.content_schema,
                    "vector_size_bytes": output_handle.size_bytes,
                    "vector_hash": output_handle.hash,
                },
                data_handles=(output_handle,),
            )
        except Exception:
            self._failed += 1
            raise
        finally:
            for handle in input_handles:
                self._data_blocks.release(handle.handle_id)

    async def _handle_runtime_identity_request(
        self,
        event: Event,
        payload: Mapping[str, object],
    ) -> CellMessageResponse:
        """Expose the loaded artifact identity only to this specialist's registered root."""
        if (
            payload.get("schema") != SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_SCHEMA
            or payload.get("operation") != "runtime_identity"
            or set(payload) != {"kind", "schema", "operation"}
            or event.data_handles
        ):
            raise ValueError("invalid E5 runtime-identity command")
        if (
            event.metadata.get("request_purpose") != "specialist_memory_profile_provisioning"
            or event.metadata.get("data_operation")
            != "e5.specialist_memory.runtime_identity"
        ):
            raise PermissionError("E5 runtime identity is restricted to specialist memory provisioning")
        access = self._cell_access
        if access is None:
            raise SpecialistE5ComponentError("E5 component cell identity access is not bound")
        hierarchy = getattr(access, "component_hierarchy", None)
        specialist_ref_for = getattr(access, "specialist_ref_for", None)
        if not callable(specialist_ref_for) or hierarchy is None:
            raise PermissionError("E5 cannot verify the runtime-identity caller")
        try:
            hierarchy.placement_for(event.source)
        except (KeyError, ValueError) as exc:
            raise PermissionError("E5 runtime-identity caller is not registered") from exc
        if specialist_ref_for(event.source) != self.specialist_ref:
            raise PermissionError("E5 runtime identity is restricted to its owning specialist")
        runtime = await self._ensure_runtime()
        self._received += 1
        self._completed += 1
        return CellMessageResponse(
            payload={
                "kind": SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_KIND,
                "schema": SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_SCHEMA,
                "specialist_ref": self.specialist_ref,
                "runtime_identity": runtime.identity.to_mapping(),
                "cloud_fallback": False,
            }
        )

    async def _ensure_runtime(self) -> SpecialistE5Runtime:
        if self._runtime is not None:
            return self._runtime
        if self._runtime_error is not None:
            raise SpecialistE5ComponentError(
                "local E5 runtime initialization previously failed; restart the component after repairing the installation"
            ) from self._runtime_error
        async with self._runtime_lock:
            if self._runtime is not None:
                return self._runtime
            if self._runtime_error is not None:
                raise SpecialistE5ComponentError(
                    "local E5 runtime initialization previously failed; restart the component after repairing the installation"
                ) from self._runtime_error
            self._runtime_status = "loading"
            try:
                runtime = await asyncio.to_thread(self._runtime_factory)
                if not isinstance(runtime, SpecialistE5Runtime):
                    raise TypeError("runtime_factory must return SpecialistE5Runtime")
            except Exception as exc:
                self._runtime_error = exc
                self._runtime_status = "failed"
                raise SpecialistE5ComponentError(
                    "local OpenVINO multilingual-e5-small runtime could not be loaded"
                ) from exc
            self._runtime = runtime
            self._runtime_status = "loaded"
            return runtime


def build_specialist_e5_component(
    application_configuration: Any,
    *,
    component_ref: str,
    specialist_ref: str,
    runtime_factory: Callable[[], SpecialistE5Runtime] | None = None,
    scope_authorizer: SpecialistE5ScopeAuthorizer | None = None,
) -> SpecialistE5EmbeddingComponent:
    """Build one configured specialist-owned E5 component without loading its model."""
    if not _typed_ref(component_ref, "component:"):
        raise ValueError("component_ref must be a typed component reference")
    if not _typed_ref(specialist_ref, "specialist:"):
        raise ValueError("specialist_ref must be a typed specialist reference")
    manual = application_configuration.manual_runtime_settings
    selected_model = next(
        (
            item for item in application_configuration.language_models.values()
            if isinstance(item, Mapping)
            and str(item.get("ref", "")).strip() == manual.model_ref
        ),
        None,
    )
    if selected_model is None:
        raise ValueError("the installed E5 model must be present in language_models.ini")
    if runtime_factory is None:
        runtime_factory = _build_local_e5_runtime_factory(manual, selected_model)
    return SpecialistE5EmbeddingComponent(
        component_ref=component_ref,
        specialist_ref=specialist_ref,
        runtime_factory=runtime_factory,
        scope_authorizer=scope_authorizer or PostgreSqlSpecialistMemoryScopeAuthorizer(),
    )


def build_configured_specialist_e5_component(
    application_configuration: Any,
    *,
    specialist_key: str,
    runtime_factory: Callable[[], SpecialistE5Runtime] | None = None,
    scope_authorizer: SpecialistE5ScopeAuthorizer | None = None,
) -> SpecialistE5EmbeddingComponent:
    """Build the dedicated E5 declared by one specialist section in components.ini."""
    if not isinstance(specialist_key, str):
        raise TypeError("specialist_key must be text")
    specialist_key = specialist_key.strip()
    if not specialist_key:
        raise ValueError("specialist_key must be non-empty")

    components = getattr(application_configuration, "components", None)
    specialists = (
        components.get("specialists")
        if isinstance(components, Mapping)
        else None
    )
    if not isinstance(specialists, Mapping):
        raise TypeError("components.ini requires a [specialists] mapping")

    settings = specialists.get(specialist_key)
    if not isinstance(settings, Mapping):
        raise ValueError(
            f"components.ini requires [specialists][{specialist_key}]"
        )

    specialist_ref = str(settings.get("ref", "")).strip()
    specialist_component_ref = str(settings.get("component_ref", "")).strip()
    e5_component_ref = str(settings.get("e5_component_ref", "")).strip()
    if not _typed_ref(specialist_ref, "specialist:"):
        raise ValueError(
            f"[specialists][{specialist_key}].ref must be a typed specialist reference"
        )
    if not _typed_ref(specialist_component_ref, "component:"):
        raise ValueError(
            f"[specialists][{specialist_key}].component_ref must be a typed component reference"
        )
    if not _typed_ref(e5_component_ref, "component:"):
        raise ValueError(
            f"[specialists][{specialist_key}].e5_component_ref must be a stable typed component reference"
        )
    if specialist_component_ref == e5_component_ref:
        raise ValueError("a specialist root and its E5 component need distinct identities")

    for other_key, other_settings in specialists.items():
        if other_key == specialist_key or not isinstance(other_settings, Mapping):
            continue
        other_specialist_ref = str(other_settings.get("ref", "")).strip()
        other_component_ref = str(other_settings.get("component_ref", "")).strip()
        other_e5_component_ref = str(other_settings.get("e5_component_ref", "")).strip()
        if other_specialist_ref and other_specialist_ref == specialist_ref:
            raise ValueError(
                f"specialist identity {specialist_ref} is declared more than once"
            )
        if other_component_ref and other_component_ref in {
            specialist_component_ref,
            e5_component_ref,
        }:
            raise ValueError(
                f"specialist component identity collides with [{other_key}]"
            )
        if other_e5_component_ref and other_e5_component_ref in {
            specialist_component_ref,
            e5_component_ref,
        }:
            raise ValueError(
                f"E5 component identity collides with [{other_key}]"
            )

    return build_specialist_e5_component(
        application_configuration,
        component_ref=e5_component_ref,
        specialist_ref=specialist_ref,
        runtime_factory=runtime_factory,
        scope_authorizer=scope_authorizer,
    )


def _build_local_e5_runtime_factory(
    manual: Any,
    model_settings: Mapping[str, Any],
) -> Callable[[], SpecialistE5Runtime]:
    openvino = manual.openvino
    model_dir = Path(openvino.model_dir).expanduser().resolve()
    model_xml = Path(openvino.model_xml).expanduser().resolve()
    if model_xml.parent != model_dir or model_xml.name != "openvino_model.xml":
        raise ValueError("installed E5 model XML must be model_dir/openvino_model.xml")

    model_id = _required_setting(model_settings, "model_id")
    tokenizer_id = _required_setting(model_settings, "tokenizer_id")
    preprocessing_revision = _required_setting(model_settings, "preprocessing_revision")
    pooling = _required_setting(model_settings, "pooling")
    distance_metric = _required_setting(model_settings, "qdrant_distance")
    dimension = _positive_int_setting(model_settings, "dimension")
    max_sequence_length = _positive_int_setting(model_settings, "max_sequence_length")
    normalized = _boolean_setting(model_settings, "normalized")
    query_prefix = _required_setting(model_settings, "query_prefix")
    passage_prefix = _required_setting(model_settings, "passage_prefix")
    device = _required_setting(model_settings, "device")
    if (
        dimension != openvino.dimension
        or query_prefix != openvino.query_prefix
        or passage_prefix != openvino.passage_prefix
        or device.casefold() != openvino.device.casefold()
        or pooling != "mean"
        or distance_metric.casefold() != "cosine"
        or normalized is not True
    ):
        raise ValueError("language_models.ini and installed E5 runtime settings differ")
    tokenizer_name = str(model_settings.get("tokenizer", "")).strip()
    if tokenizer_name != MULTILINGUAL_E5_SMALL_TOKENIZER_NAME:
        raise ValueError("the installed E5 tokenizer adapter is unsupported")

    def build_runtime() -> SpecialistE5Runtime:
        model_revision = _digest_required_files((model_xml, model_xml.with_suffix(".bin")))
        tokenizer_paths = tuple(
            model_dir / name
            for name in sorted(_TOKENIZER_ARTIFACT_NAMES)
            if (model_dir / name).is_file()
        )
        if not any(path.name in _TOKENIZER_MODEL_ARTIFACT_NAMES for path in tokenizer_paths):
            raise FileNotFoundError("local E5 tokenizer artifacts are incomplete")
        tokenizer_revision = _digest_required_files(tokenizer_paths)
        identity = SpecialistE5RuntimeIdentity(
            model_id=model_id,
            model_revision=model_revision,
            tokenizer_id=tokenizer_id,
            tokenizer_revision=tokenizer_revision,
            preprocessing_revision=preprocessing_revision,
            pooling=pooling,
            dimension=dimension,
            normalized=normalized,
            query_prefix=query_prefix,
            passage_prefix=passage_prefix,
            max_sequence_length=max_sequence_length,
            distance_metric=distance_metric.casefold(),
        )
        local = MultilingualE5SmallLocalConfig(
            model_dir=str(model_dir),
            tokenizer_name=tokenizer_name,
            device=device,
            max_length=max_sequence_length,
            metadata={
                "model_id": model_id,
                "model_revision": model_revision,
                "tokenizer_id": tokenizer_id,
                "tokenizer_revision": tokenizer_revision,
                "preprocessing_revision": preprocessing_revision,
            },
        )
        pipeline_bundle = MultilingualE5SmallPipelineFactory(
            tokenizer_factory=lambda config: TransformersAutoTokenizer.from_pretrained(
                config,
                local_files_only=True,
            )
        ).build(
            MultilingualE5SmallPipelineConfig(
                local=local,
                require_model_exists=True,
                metadata={
                    "model_id": model_id,
                    "model_revision": model_revision,
                    "tokenizer_id": tokenizer_id,
                    "tokenizer_revision": tokenizer_revision,
                    "preprocessing_revision": preprocessing_revision,
                },
            )
        )
        return SpecialistE5Runtime(
            pipeline=pipeline_bundle.pipeline,
            identity=identity,
        )

    return build_runtime


def _digest_required_files(paths: tuple[Path, ...]) -> str:
    if not paths:
        raise FileNotFoundError("E5 artifact set is empty")
    digest = hashlib.sha256()
    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(f"required local E5 artifact is missing: {path.name}")
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def _required_setting(settings: Mapping[str, Any], key: str) -> str:
    value = str(settings.get(key, "")).strip()
    if not value:
        raise ValueError(f"language_models.ini requires E5 setting {key}")
    return value


def _positive_int_setting(settings: Mapping[str, Any], key: str) -> int:
    try:
        value = int(settings.get(key, ""))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"language_models.ini E5 setting {key} must be an integer") from exc
    if value <= 0:
        raise ValueError(f"language_models.ini E5 setting {key} must be positive")
    return value


def _boolean_setting(settings: Mapping[str, Any], key: str) -> bool:
    value = str(settings.get(key, "")).strip().casefold()
    if value not in {"true", "false"}:
        raise ValueError(f"language_models.ini E5 setting {key} must be true or false")
    return value == "true"


def _single_input_handle(event: Event, payload: Mapping[str, object]) -> DataHandle:
    if len(event.data_handles) != 1:
        raise ValueError("E5 embed requires exactly one text memfd block")
    handle = event.data_handles[0]
    if (
        handle.storage != "memfd"
        or handle.content_schema != SPECIALIST_E5_TEXT_UTF8_SCHEMA
        or payload.get("input_handle_id") != handle.handle_id
    ):
        raise ValueError("E5 text DataHandle does not match its command")
    return handle


def _string_mapping(value: object) -> dict[str, str]:
    if not isinstance(value, Mapping) or any(
        not isinstance(key, str) or not isinstance(item, str)
        for key, item in value.items()
    ):
        raise TypeError("memory_metadata must be a string mapping")
    return dict(value)


def _typed_ref(value: object, prefix: str | None = None) -> bool:
    if not isinstance(value, str) or ":" not in value:
        return False
    actual_prefix, suffix = value.split(":", 1)
    if not actual_prefix or not suffix.strip() or not actual_prefix[0].islower():
        return False
    return prefix is None or value.startswith(prefix)


__all__ = (
    "SPECIALIST_E5_EMBED_COMMAND_SCHEMA",
    "SPECIALIST_E5_EMBED_REQUEST_CONTRACT_REF",
    "SPECIALIST_E5_EMBED_RESULT_CONTRACT_REF",
    "SPECIALIST_E5_EMBED_RESULT_SCHEMA",
    "SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_KIND",
    "SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_SCHEMA",
    "SPECIALIST_E5_RUNTIME_IDENTITY_REQUEST_CONTRACT_REF",
    "SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_CONTRACT_REF",
    "SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_KIND",
    "SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_SCHEMA",
    "SPECIALIST_E5_TEXT_UTF8_SCHEMA",
    "SPECIALIST_E5_VECTOR_F32_SCHEMA",
    "SPECIALIST_SDF_E5_COMPONENT_REF",
    "SpecialistE5ComponentError",
    "SpecialistE5EmbeddingComponent",
    "SpecialistE5Runtime",
    "SpecialistE5RuntimeIdentity",
    "build_specialist_e5_component",
    "build_configured_specialist_e5_component",
)
