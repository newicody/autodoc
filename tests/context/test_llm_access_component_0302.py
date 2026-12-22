from __future__ import annotations

import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from context.llm_access_component_0302 import (
    LLMAccessComponent,
    build_llm_access_components,
)
from contracts.data_handle import DATA_HANDLE_SCHEMA, DataHandle
from contracts.event import Event, EventType
from contracts.inference import InferenceRequest, InferenceResult
from contracts.llm_access import (
    LLM_PROMPT_TEXT_SCHEMA,
    LLM_RESULT_TEXT_SCHEMA,
    LLMAccessCommand,
)


class _MemoryBlocks:
    def __init__(self) -> None:
        self.values: dict[str, bytes] = {}
        self._counter = 0

    def create(
        self,
        data: bytes,
        *,
        content_schema: str,
        zone: str,
    ) -> DataHandle:
        self._counter += 1
        handle_id = f"block:test-{self._counter}"
        raw = bytes(data)
        handle = DataHandle(
            schema=DATA_HANDLE_SCHEMA,
            handle_id=handle_id,
            storage="memfd",
            uri=f"memfd://{handle_id}",
            content_schema=content_schema,
            size_bytes=len(raw),
            hash="sha256:" + hashlib.sha256(raw).hexdigest(),
            producer="component:sdf-research-specialist",
            zone=zone,
            created_at="2026-12-21T00:00:00Z",
        )
        self.values[handle_id] = raw
        return handle

    def read(self, handle_id: str) -> bytes:
        return self.values[handle_id]

    def release(self, handle_id: str) -> None:
        self.values.pop(handle_id)


class _FakeRuntime:
    def __init__(self, model_ref: str, model_path: Path) -> None:
        self.name = model_ref
        self.config = SimpleNamespace(model_path=str(model_path))
        self.closed = False
        self.requests: list[InferenceRequest] = []

    async def infer(self, request: InferenceRequest) -> InferenceResult:
        self.requests.append(request)
        return InferenceResult(
            text=f"generated:{request.prompt}",
            backend="fake-inference-test",
            metadata={"request_ref": request.metadata["request_ref"]},
        )

    def close(self) -> None:
        self.closed = True

    def state(self) -> SimpleNamespace:
        return SimpleNamespace(loaded=True)


@pytest.mark.asyncio
async def test_llm_access_component_uses_backend_and_returns_text_by_datahandle(
    tmp_path: Path,
) -> None:
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    model_ref = "model:test-generation"
    runtime = _FakeRuntime(model_ref, model_dir)
    component = LLMAccessComponent(
        component_ref="component:llm-access-test",
        model_ref=model_ref,
        runtime=runtime,
        allowed_caller_component_refs=("component:sdf-research-specialist",),
        qualification="experimental",
        model_revision="test-revision",
        max_prompt_chars=128,
    )
    blocks = _MemoryBlocks()
    component.bind_data_blocks_access(blocks)
    await component.initialize()
    prompt_handle = blocks.create(
        "étudie cette demande".encode(),
        content_schema=LLM_PROMPT_TEXT_SCHEMA,
        zone="llm-prompt",
    )
    command = LLMAccessCommand(
        request_ref="llm-request:test-001",
        model_ref=model_ref,
        prompt_handle_id=prompt_handle.handle_id,
        context={"language": "fr"},
    )

    response = await component.on_cell_message(
        Event(
            type=EventType.CELL_MESSAGE,
            source="component:sdf-research-specialist",
            dest=component.name,
            payload=command.to_mapping(),
            metadata={
                "operation": "llm.access.generate",
                "llm_request_ref": command.request_ref,
                "llm_model_ref": model_ref,
            },
            data_handles=(prompt_handle,),
        )
    )

    assert response.payload["kind"] == "llm.access.result"
    assert response.payload["request_ref"] == command.request_ref
    assert response.payload["metadata"]["production_qualified"] is False
    assert response.payload["metadata"]["model_revision"] == "test-revision"
    assert len(response.data_handles) == 1
    output_handle = response.data_handles[0]
    assert output_handle.content_schema == LLM_RESULT_TEXT_SCHEMA
    assert blocks.read(output_handle.handle_id).decode("utf-8") == (
        "generated:étudie cette demande"
    )
    assert prompt_handle.handle_id not in blocks.values
    assert runtime.requests[0].context == {"language": "fr"}
    await component.finalize()
    assert runtime.closed is True


@pytest.mark.asyncio
async def test_llm_access_component_releases_input_when_caller_is_denied(
    tmp_path: Path,
) -> None:
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    runtime = _FakeRuntime("model:test-generation", model_dir)
    component = LLMAccessComponent(
        component_ref="component:llm-access-test",
        model_ref="model:test-generation",
        runtime=runtime,
        allowed_caller_component_refs=("component:sdf-research-specialist",),
        qualification="experimental",
        model_revision="test-revision",
        max_prompt_chars=128,
    )
    blocks = _MemoryBlocks()
    component.bind_data_blocks_access(blocks)
    await component.initialize()
    prompt_handle = blocks.create(
        b"unauthorized",
        content_schema=LLM_PROMPT_TEXT_SCHEMA,
        zone="llm-prompt",
    )
    command = LLMAccessCommand(
        request_ref="llm-request:test-002",
        model_ref="model:test-generation",
        prompt_handle_id=prompt_handle.handle_id,
        context={},
    )

    with pytest.raises(PermissionError, match="not allowed"):
        await component.on_cell_message(
            Event(
                type=EventType.CELL_MESSAGE,
                source="component:untrusted",
                dest=component.name,
                payload=command.to_mapping(),
                metadata={
                    "llm_request_ref": command.request_ref,
                    "llm_model_ref": command.model_ref,
                },
                data_handles=(prompt_handle,),
            )
        )
    assert prompt_handle.handle_id not in blocks.values


def test_builder_creates_one_global_component_per_enabled_generation_model(
    tmp_path: Path,
) -> None:
    model_dir = tmp_path / "qwen"
    model_dir.mkdir()
    configuration = SimpleNamespace(
        language_models={
            "multilingual-e5-small": {
                "ref": "model:multilingual-e5-small",
                "backend": "openvino",
                "task": "embedding",
            },
            "qwen3": {
                "ref": "model:qwen3-test",
                "backend": "openvino-genai",
                "task": "generation",
                "path_key": "qwen3_model_dir",
                "component_ref": "component:llm-access-qwen3",
                "device": "CPU",
                "enabled": True,
                "qualification": "experimental",
                "model_revision": "test-revision",
                "allowed_callers": ["component:sdf-research-specialist"],
            },
            "disabled": {
                "ref": "model:disabled",
                "backend": "openvino-genai",
                "task": "generation",
                "enabled": False,
            },
        },
        paths={"qwen3_model_dir": str(model_dir)},
    )

    components = build_llm_access_components(configuration)

    assert len(components) == 1
    assert components[0].name == "component:llm-access-qwen3"
    assert components[0].model_ref == "model:qwen3-test"
    assert components[0].qualification == "experimental"
    assert components[0].production_qualified is False


class _SdfDataBlocks:
    def iter_chunks(self, _handle_id: str):
        return iter(())

    def create(self, *_args, **_kwargs):
        raise AssertionError("experimental model was not authorized")

    def read(self, *_args, **_kwargs):
        raise AssertionError("experimental model was not authorized")

    def release(self, *_args, **_kwargs) -> None:
        return None


class _SdfCellAccess:
    component_ref = "component:sdf-research-specialist"
    data_blocks = _SdfDataBlocks()

    def __init__(self) -> None:
        self.requests = 0

    async def request_cell(self, *_args, **_kwargs):
        self.requests += 1
        raise AssertionError("experimental model was not authorized")


@pytest.mark.asyncio
async def test_sdf_rejects_experimental_llm_without_explicit_opt_in() -> None:
    from context.sdf_research_specialist_component_0301 import (
        SDFResearchSpecialistComponent,
    )

    sdf = SDFResearchSpecialistComponent(
        llm_access_bindings=(
            (
                "model:qwen3-1.7b-int4-ov",
                "component:llm-access-qwen3-1-7b-int4-ov",
                "experimental",
            ),
        )
    )
    access = _SdfCellAccess()
    sdf.bind_cell_access(access)

    with pytest.raises(PermissionError, match="not production-qualified"):
        await sdf.generate_with_llm(
            model_ref="model:qwen3-1.7b-int4-ov",
            request_ref="llm-request:sdf-gate-test",
            prompt="Évalue cette demande.",
            timeout=1.0,
        )

    assert access.requests == 0
