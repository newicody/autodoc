"""One globally composed cellular access component per configured LLM model."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import AsyncGenerator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from contracts.component import Component
from contracts.event import CellMessageResponse, Event, EventType
from contracts.inference import InferenceRequest, InferenceResult
from contracts.llm_access import (
    LLM_PROMPT_TEXT_SCHEMA,
    LLM_RESULT_TEXT_SCHEMA,
    LLMAccessCommand,
    LLMAccessResult,
)
from inference.adapter import InferenceAdapter
from inference.openvino_genai_runtime import (
    OpenVINOGenAIModelConfig,
    OpenVINOGenAIRuntime,
)
from inference.registry import BackendRegistry


class LLMAccessRuntime(Protocol):
    """Minimal real/fake backend surface accepted by the access component."""

    name: str

    async def infer(self, request: InferenceRequest) -> InferenceResult: ...

    def close(self) -> None: ...

    def state(self) -> Any: ...


class LLMAccessComponentError(RuntimeError):
    """Raised when a configured model cannot service a cellular request."""


@dataclass(frozen=True, slots=True)
class LLMAccessModelBinding:
    """One configured model hosted by the global LLM access component."""

    model_ref: str
    runtime: LLMAccessRuntime
    qualification: str
    model_revision: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.model_ref, str)
            or not self.model_ref.startswith("model:")
            or any(character.isspace() for character in self.model_ref)
        ):
            raise ValueError("model_ref must be a valid model reference")
        if getattr(self.runtime, "name", None) != self.model_ref:
            raise ValueError("runtime name must equal model_ref")
        if self.qualification not in {"experimental", "qualified"}:
            raise ValueError("qualification must be experimental or qualified")
        if not isinstance(self.model_revision, str) or not self.model_revision.strip():
            raise ValueError("model_revision must be non-empty text")


class LLMAccessComponentError(RuntimeError):
    """Raised when a configured model cannot service a cellular request."""


class LLMAccessComponent(Component):
    """One global cell boundary routes requests to all configured LLM models."""

    def __init__(
        self,
        *,
        component_ref: str,
        model_bindings: tuple[LLMAccessModelBinding, ...],
        allowed_caller_component_refs: tuple[str, ...],
        max_prompt_chars: int,
    ) -> None:
        if (
            not isinstance(component_ref, str)
            or not component_ref.startswith("component:")
            or any(character.isspace() for character in component_ref)
        ):
            raise ValueError("component_ref must be a valid component reference")
        bindings = tuple(model_bindings)
        if not bindings or any(
            not isinstance(item, LLMAccessModelBinding) for item in bindings
        ):
            raise ValueError("global LLM component requires model bindings")
        model_refs = tuple(item.model_ref for item in bindings)
        if len(model_refs) != len(set(model_refs)):
            raise ValueError("global LLM model references must be unique")
        callers = tuple(allowed_caller_component_refs)
        if not callers or any(
            not isinstance(item, str)
            or not item.startswith("component:")
            or any(character.isspace() for character in item)
            for item in callers
        ):
            raise ValueError("an explicit specialist caller allowlist is required")
        if len(callers) != len(set(callers)):
            raise ValueError("allowed specialist caller references must be unique")
        if (
            isinstance(max_prompt_chars, bool)
            or not isinstance(max_prompt_chars, int)
            or max_prompt_chars <= 0
        ):
            raise ValueError("max_prompt_chars must be a positive integer")

        self.name = component_ref
        self.allowed_caller_component_refs = callers
        self.max_prompt_chars = max_prompt_chars
        self._model_bindings = {item.model_ref: item for item in bindings}
        self._backend_registry = BackendRegistry()
        for binding in bindings:
            self._backend_registry.register(binding.runtime)
        self._inference_adapter = InferenceAdapter(self._backend_registry)
        self._data_blocks: Any | None = None
        self._status = "created"
        self._model_statuses = {
            model_ref: "created" for model_ref in self._model_bindings
        }
        self._generation_count = 0
        self._failed_count = 0
        self._generation_count_by_model = {
            model_ref: 0 for model_ref in self._model_bindings
        }
        self._last_request_ref: str | None = None
        self._last_model_ref: str | None = None

    @property
    def model_bindings(self) -> tuple[tuple[str, str, str], ...]:
        """Bindings exposed to specialist-side clients."""
        return tuple(
            (model_ref, self.name, binding.qualification)
            for model_ref, binding in sorted(self._model_bindings.items())
        )

    def bind_data_blocks_access(self, access: Any) -> None:
        if self._data_blocks is not None:
            raise RuntimeError("LLM component memfd access is already bound")
        if not all(
            callable(getattr(access, name, None))
            for name in ("read", "create", "release")
        ):
            raise TypeError("LLM component requires read/create/release data-block access")
        self._data_blocks = access

    async def initialize(self) -> None:
        for model_ref, binding in self._model_bindings.items():
            model_path = getattr(
                getattr(binding.runtime, "config", None), "model_path", ""
            )
            self._model_statuses[model_ref] = (
                "ready"
                if isinstance(model_path, str) and Path(model_path).is_dir()
                else "model_unavailable"
            )
        self._status = (
            "ready"
            if any(state == "ready" for state in self._model_statuses.values())
            else "models_unavailable"
        )

    async def finalize(self) -> None:
        failure: Exception | None = None
        for binding in self._model_bindings.values():
            try:
                binding.runtime.close()
            except Exception as exc:
                failure = failure or exc
        self._status = "stopped"
        if failure is not None:
            raise failure

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)
        await asyncio.Event().wait()

    async def context(self) -> dict[str, Any]:
        models = tuple(
            {
                "model_ref": model_ref,
                "model_revision": binding.model_revision,
                "qualification": binding.qualification,
                "production_qualified": binding.qualification == "qualified",
                "status": self._model_statuses[model_ref],
                "runtime_loaded": bool(
                    getattr(binding.runtime.state(), "loaded", False)
                ),
                "generation_count": self._generation_count_by_model[model_ref],
            }
            for model_ref, binding in sorted(self._model_bindings.items())
        )
        return {
            "schema": "missipy.llm.access_component_context.v2",
            "component_ref": self.name,
            "status": self._status,
            "models": models,
            "model_count": len(models),
            "generation_count": self._generation_count,
            "failed_count": self._failed_count,
            "last_request_ref": self._last_request_ref,
            "last_model_ref": self._last_model_ref,
            "allowed_caller_component_refs": self.allowed_caller_component_refs,
            "capabilities": ("llm.generate.text",),
            "scheduler_authority": "scheduler",
        }

    async def on_cell_message(self, event: Event) -> CellMessageResponse:
        if self._data_blocks is None:
            raise RuntimeError("LLM component memfd access is not bound")
        input_handles = tuple(event.data_handles)
        try:
            if event.type is not EventType.CELL_MESSAGE or event.dest != self.name:
                raise ValueError("LLM access accepts CELL_MESSAGE requests for itself only")
            if event.source not in self.allowed_caller_component_refs:
                raise PermissionError("caller is not allowed to use this LLM component")
            if not isinstance(event.payload, Mapping):
                raise TypeError("LLM access command must be a mapping")
            command = LLMAccessCommand.from_mapping(event.payload)
            if (
                event.metadata.get("llm_request_ref") != command.request_ref
                or event.metadata.get("llm_model_ref") != command.model_ref
                or event.metadata.get("operation") != "llm.access.generate"
            ):
                raise PermissionError("LLM access request identity or metadata mismatch")
            binding = self._model_bindings.get(command.model_ref)
            if binding is None:
                raise PermissionError(
                    f"model is not configured in the global LLM component: "
                    f"{command.model_ref}"
                )
            if self._model_statuses[command.model_ref] != "ready":
                raise LLMAccessComponentError(
                    f"configured LLM model is unavailable: {command.model_ref}"
                )
            if len(input_handles) != 1:
                raise ValueError("LLM access requires exactly one prompt DataHandle")

            handle = input_handles[0]
            if (
                handle.storage != "memfd"
                or handle.content_schema != LLM_PROMPT_TEXT_SCHEMA
                or handle.handle_id != command.prompt_handle_id
                or handle.producer != event.source
            ):
                raise ValueError("LLM prompt DataHandle does not match the command")
            raw_prompt = self._data_blocks.read(handle.handle_id)
            if (
                len(raw_prompt) != handle.size_bytes
                or "sha256:" + hashlib.sha256(raw_prompt).hexdigest() != handle.hash
            ):
                raise ValueError("LLM prompt DataHandle size or digest mismatch")
            prompt = raw_prompt.decode("utf-8", errors="strict")
            if not prompt.strip() or len(prompt) > self.max_prompt_chars:
                raise ValueError("LLM prompt is empty or exceeds its configured limit")

            result = await self._inference_adapter.infer(
                InferenceRequest(
                    prompt=prompt,
                    context=command.context,
                    model=command.model_ref,
                    metadata={
                        "request_ref": command.request_ref,
                        "component_ref": self.name,
                        "model_revision": binding.model_revision,
                    },
                )
            )
            if not isinstance(result, InferenceResult) or not result.text:
                raise TypeError("inference backend returned an empty or invalid result")
            result_metadata = dict(result.metadata)
            json.dumps(
                result_metadata,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            )
            output_handle = self._data_blocks.create(
                result.text.encode("utf-8"),
                content_schema=LLM_RESULT_TEXT_SCHEMA,
                zone="llm-result",
            )
            receipt = LLMAccessResult(
                request_ref=command.request_ref,
                model_ref=command.model_ref,
                backend=result.backend,
                prompt_digest=handle.hash,
                output_handle_id=output_handle.handle_id,
                output_digest=output_handle.hash,
                output_size_bytes=output_handle.size_bytes,
                metadata={
                    **result_metadata,
                    "model_revision": binding.model_revision,
                    "qualification": binding.qualification,
                    "production_qualified": binding.qualification == "qualified",
                },
            )
            self._generation_count += 1
            self._generation_count_by_model[command.model_ref] += 1
            self._last_request_ref = command.request_ref
            self._last_model_ref = command.model_ref
            return CellMessageResponse(
                payload=receipt.to_mapping(),
                data_handles=(output_handle,),
            )
        except Exception:
            self._failed_count += 1
            raise
        finally:
            for handle in input_handles:
                self._data_blocks.release(handle.handle_id)




class LLMAccessCellClient:
    """SDF-owned client adapter for one globally composed LLM component."""

    def __init__(
        self,
        cell_access: Any,
        *,
        component_ref: str,
        model_ref: str,
    ) -> None:
        if not callable(getattr(cell_access, "request_cell", None)):
            raise TypeError("cell_access must expose request_cell()")
        data_blocks = getattr(cell_access, "data_blocks", None)
        if not all(
            callable(getattr(data_blocks, name, None))
            for name in ("create", "read", "release")
        ):
            raise TypeError("cell access must expose create/read/release data blocks")
        if not component_ref.startswith("component:") or not model_ref.startswith("model:"):
            raise ValueError("LLM client component_ref and model_ref must be typed")
        self._cell_access = cell_access
        self.component_ref = component_ref
        self.model_ref = model_ref

    async def generate(
        self,
        *,
        request_ref: str,
        prompt: str,
        context: Mapping[str, Any] | None = None,
        timeout: float,
    ) -> InferenceResult:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must be non-empty text")
        prompt_handle = self._cell_access.data_blocks.create(
            prompt.encode("utf-8"),
            content_schema=LLM_PROMPT_TEXT_SCHEMA,
            zone="llm-prompt",
        )
        output_handles: tuple[Any, ...] = ()
        try:
            if prompt_handle.producer != self._cell_access.component_ref:
                raise LLMAccessComponentError("prompt DataHandle producer is not the SDF caller")
            command = LLMAccessCommand(
                request_ref=request_ref,
                model_ref=self.model_ref,
                prompt_handle_id=prompt_handle.handle_id,
                context={} if context is None else context,
            )
            response = await self._cell_access.request_cell(
                self.component_ref,
                command.to_mapping(),
                timeout=timeout,
                metadata={
                    "operation": "llm.access.generate",
                    "llm_request_ref": request_ref,
                    "llm_model_ref": self.model_ref,
                },
                data_handles=(prompt_handle,),
            )
            if not isinstance(response, Event):
                raise LLMAccessComponentError("LLM cellular response is not an Event")
            output_handles = tuple(response.data_handles)
            payload = response.payload
            if (
                response.type is not EventType.CELL_MESSAGE
                or response.source != self.component_ref
                or response.dest != self._cell_access.component_ref
                or not isinstance(payload, Mapping)
                or payload.get("kind") != "llm.access.result"
                or payload.get("schema") != "missipy.llm.access.result.v1"
                or payload.get("request_ref") != request_ref
                or payload.get("model_ref") != self.model_ref
                or len(output_handles) != 1
            ):
                raise LLMAccessComponentError("LLM cellular response is not correlated")
            output_handle = output_handles[0]
            if (
                output_handle.storage != "memfd"
                or output_handle.producer != self.component_ref
                or output_handle.content_schema != LLM_RESULT_TEXT_SCHEMA
                or payload.get("output_handle_id") != output_handle.handle_id
                or payload.get("output_digest") != output_handle.hash
                or payload.get("output_size_bytes") != output_handle.size_bytes
            ):
                raise LLMAccessComponentError("LLM result DataHandle does not match its receipt")
            raw_output = self._cell_access.data_blocks.read(output_handle.handle_id)
            if (
                len(raw_output) != output_handle.size_bytes
                or "sha256:" + hashlib.sha256(raw_output).hexdigest() != output_handle.hash
            ):
                raise LLMAccessComponentError("LLM result DataHandle digest mismatch")
            if (
                payload.get("prompt_digest") != prompt_handle.hash
                or not isinstance(payload.get("metadata"), Mapping)
                or not isinstance(payload.get("backend"), str)
                or not payload.get("backend", "").strip()
            ):
                raise LLMAccessComponentError("LLM result metadata differs from the request")
            text = raw_output.decode("utf-8", errors="strict")
            return InferenceResult(
                text=text,
                backend=str(payload.get("backend", "")),
                metadata=dict(payload.get("metadata", {})),
            )
        finally:
            self._cell_access.data_blocks.release(prompt_handle.handle_id)
            for handle in output_handles:
                self._cell_access.data_blocks.release(handle.handle_id)


def build_llm_access_components(
    application_configuration: Any,
) -> tuple[LLMAccessComponent, ...]:
    """Build one global access component for each explicitly enabled LLM model."""

    catalogue = getattr(application_configuration, "language_models", None)
    paths = getattr(application_configuration, "paths", None)
    if not isinstance(catalogue, Mapping) or not isinstance(paths, Mapping):
        raise TypeError("application configuration must expose language_models and paths")

    components: list[LLMAccessComponent] = []
    for catalogue_name, raw in sorted(catalogue.items()):
        if not isinstance(raw, Mapping):
            raise TypeError(f"language model {catalogue_name!r} must be a mapping")
        if str(raw.get("task", "")).strip().casefold() != "generation":
            continue
        if not _config_bool(raw.get("enabled", False), field="enabled"):
            continue
        backend = str(raw.get("backend", "")).strip().casefold()
        if backend != "openvino-genai":
            raise ValueError(
                f"enabled generation model {catalogue_name!r} has unsupported backend {backend!r}"
            )
        model_ref = str(raw.get("ref", "")).strip()
        component_ref = str(raw.get("component_ref", "")).strip()
        path_key = str(raw.get("path_key", "")).strip()
        model_path = str(paths.get(path_key, "")).strip() if path_key else ""
        if not model_ref.startswith("model:"):
            raise ValueError(f"enabled generation model {catalogue_name!r} requires ref=model:...")
        if not component_ref.startswith("component:"):
            raise ValueError(
                f"enabled generation model {catalogue_name!r} requires component_ref"
            )
        if not path_key or not model_path:
            raise ValueError(
                f"enabled generation model {catalogue_name!r} requires a configured paths.ini path_key"
            )
        callers = _string_tuple(raw.get("allowed_callers"))
        qualification = str(raw.get("qualification", "")).strip().casefold()
        model_revision = str(raw.get("model_revision", "")).strip()
        if not model_revision:
            raise ValueError(
                f"enabled generation model {catalogue_name!r} requires model_revision"
            )
        if not callers:
            raise ValueError(
                f"enabled generation model {catalogue_name!r} requires allowed_callers"
            )
        if qualification not in {"experimental", "qualified"}:
            raise ValueError(
                f"enabled generation model {catalogue_name!r} requires qualification"
            )
        max_prompt_chars = _config_positive_int(
            raw.get("max_prompt_chars", 32768),
            field="max_prompt_chars",
        )
        runtime = OpenVINOGenAIRuntime(
            OpenVINOGenAIModelConfig(
                model_ref=model_ref,
                model_path=model_path,
                device=str(raw.get("device", "CPU")).strip(),
                max_new_tokens=_config_positive_int(
                    raw.get("max_new_tokens", 512),
                    field="max_new_tokens",
                ),
                do_sample=_config_bool(raw.get("do_sample", False), field="do_sample"),
                use_chat_template=_config_bool(
                    raw.get("use_chat_template", False),
                    field="use_chat_template",
                ),
                enable_thinking=_config_bool(
                    raw.get("enable_thinking", False),
                    field="enable_thinking",
                ),
                metadata={
                    "catalogue_name": str(catalogue_name),
                    "model_revision": str(raw.get("model_revision", "")).strip(),
                    "qualification": qualification,
                },
            )
        )
        components.append(
            LLMAccessComponent(
                component_ref=component_ref,
                model_ref=model_ref,
                runtime=runtime,
                allowed_caller_component_refs=callers,
                qualification=qualification,
                model_revision=model_revision,
                max_prompt_chars=max_prompt_chars,
            )
        )
    refs = tuple(item.name for item in components)
    if len(refs) != len(set(refs)):
        raise ValueError("enabled LLM models produce duplicate component references")
    return tuple(components)


def _config_bool(value: object, *, field: str) -> bool:
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().casefold()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{field} must be boolean")


def _config_positive_int(value: object, *, field: str) -> int:
    if isinstance(value, bool):
        raise TypeError(f"{field} must be an integer")
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be an integer") from exc
    if result <= 0:
        raise ValueError(f"{field} must be positive")
    return result


def _string_tuple(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        result = tuple(item.strip() for item in value.split(",") if item.strip())
    elif isinstance(value, (tuple, list)):
        result = tuple(value)
    else:
        raise TypeError("allowed_callers must be a string or sequence")
    if any(not isinstance(item, str) or not item.startswith("component:") for item in result):
        raise ValueError("allowed_callers must contain component references")
    return result


__all__ = (
    "LLMAccessCellClient",
    "LLMAccessComponent",
    "LLMAccessComponentError",
    "build_llm_access_components",
)
