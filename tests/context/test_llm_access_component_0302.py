from __future__ import annotations

import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from context.llm_access_component_0302 import (
    LLMAccessComponent,
    LLMAccessModelBinding,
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
        self.default_producer = "component:llm-access"

    def create(
        self,
        data: bytes,
        *,
        content_schema: str,
        zone: str,
        producer: str | None = None,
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
            producer=self.default_producer if producer is None else producer,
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
            backend=f"fake:{self.name}",
            metadata={"request_ref": request.metadata["request_ref"]},
        )

    def close(self) -> None:
        self.closed = True

    def state(self) -> SimpleNamespace:
        return SimpleNamespace(loaded=True)


def _model_binding(
    model_ref: str,
    model_path: Path,
    *,
    qualification: str = "experimental",
) -> LLMAccessModelBinding:
    return LLMAccessModelBinding(
        model_ref=model_ref,
        runtime=_FakeRuntime(model_ref, model_path),
        qualification=qualification,
        model_revision=f"revision:{model_ref}",
    )


@pytest.mark.asyncio
async def test_each_model_has_its_own_component_and_registry(
    tmp_path: Path,
) -> None:
    first_dir = tmp_path / "model-a"
    second_dir = tmp_path / "model-b"
    first_dir.mkdir()
    second_dir.mkdir()
    first = _model_binding("model:test-a", first_dir, qualification="experimental")
    second = _model_binding("model:test-b", second_dir, qualification="qualified")
    callers = (
        "component:sdf-research-specialist",
        "component:specialist-other",
    )
    components = (
        LLMAccessComponent(
            component_ref="component:llm-a",
            model_binding=first,
            allowed_caller_component_refs=callers,
            max_prompt_chars=128,
        ),
        LLMAccessComponent(
            component_ref="component:llm-b",
            model_binding=second,
            allowed_caller_component_refs=callers,
            max_prompt_chars=128,
        ),
    )
    blocks = _MemoryBlocks()
    for component in components:
        component.bind_data_blocks_access(blocks)
        await component.initialize()

    assert components[0]._backend_registry is not components[1]._backend_registry
    assert components[0]._inference_adapter is not components[1]._inference_adapter

    for index, (caller, binding, component) in enumerate((
        ("component:sdf-research-specialist", first, components[0]),
        ("component:specialist-other", second, components[1]),
    )):
        blocks.default_producer = component.name
        prompt_handle = blocks.create(
            f"prompt-{index}".encode(),
            content_schema=LLM_PROMPT_TEXT_SCHEMA,
            zone="llm-prompt",
            producer=caller,
        )
        command = LLMAccessCommand(
            request_ref=f"llm-request:test-{index}",
            model_ref=binding.model_ref,
            prompt_handle_id=prompt_handle.handle_id,
            context={"language": "fr"},
        )
        response = await component.on_cell_message(
            Event(
                type=EventType.CELL_MESSAGE,
                source=caller,
                dest=component.name,
                payload=command.to_mapping(),
                metadata={
                    "operation": "llm.access.generate",
                    "llm_request_ref": command.request_ref,
                    "llm_model_ref": binding.model_ref,
                },
                data_handles=(prompt_handle,),
            )
        )
        assert response.payload["kind"] == "llm.access.result"
        assert response.payload["model_ref"] == binding.model_ref
        assert response.payload["metadata"]["qualification"] == binding.qualification
        output_handle = response.data_handles[0]
        assert output_handle.content_schema == LLM_RESULT_TEXT_SCHEMA
        assert output_handle.producer == component.name
        assert blocks.read(output_handle.handle_id).decode() == (
            f"generated:prompt-{index}"
        )
        assert prompt_handle.handle_id not in blocks.values
        assert binding.runtime.requests[0].model == binding.model_ref
        assert binding.runtime.requests[0].context == {"language": "fr"}
        context = await component.context()
        assert context["model_ref"] == binding.model_ref
        assert context["generation_count"] == 1

    for component in components:
        await component.finalize()
    assert first.runtime.closed is True
    assert second.runtime.closed is True


@pytest.mark.asyncio
async def test_model_component_rejects_a_request_for_another_model(
    tmp_path: Path,
) -> None:
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    binding = _model_binding("model:test-only", model_dir)
    component = LLMAccessComponent(
        component_ref="component:llm-only",
        model_binding=binding,
        allowed_caller_component_refs=("component:sdf-research-specialist",),
        max_prompt_chars=128,
    )
    blocks = _MemoryBlocks()
    component.bind_data_blocks_access(blocks)
    await component.initialize()
    prompt_handle = blocks.create(
        b"wrong model",
        content_schema=LLM_PROMPT_TEXT_SCHEMA,
        zone="llm-prompt",
        producer="component:sdf-research-specialist",
    )
    command = LLMAccessCommand(
        request_ref="llm-request:wrong-model",
        model_ref="model:other",
        prompt_handle_id=prompt_handle.handle_id,
        context={},
    )
    with pytest.raises(PermissionError, match="does not match"):
        await component.on_cell_message(
            Event(
                type=EventType.CELL_MESSAGE,
                source="component:sdf-research-specialist",
                dest=component.name,
                payload=command.to_mapping(),
                metadata={
                    "operation": "llm.access.generate",
                    "llm_request_ref": command.request_ref,
                    "llm_model_ref": command.model_ref,
                },
                data_handles=(prompt_handle,),
            )
        )
    assert binding.runtime.requests == []
    assert prompt_handle.handle_id not in blocks.values


@pytest.mark.asyncio
async def test_model_component_releases_input_when_caller_is_not_a_gare_specialist(
    tmp_path: Path,
) -> None:
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    binding = _model_binding("model:test-generation", model_dir)
    component = LLMAccessComponent(
        component_ref="component:llm-access",
        model_binding=binding,
        allowed_caller_component_refs=("component:sdf-research-specialist",),
        max_prompt_chars=128,
    )
    blocks = _MemoryBlocks()
    component.bind_data_blocks_access(blocks)
    await component.initialize()
    prompt_handle = blocks.create(
        b"unauthorized",
        content_schema=LLM_PROMPT_TEXT_SCHEMA,
        zone="llm-prompt",
        producer="component:untrusted",
    )
    command = LLMAccessCommand(
        request_ref="llm-request:test-denied",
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
                    "operation": "llm.access.generate",
                    "llm_request_ref": command.request_ref,
                    "llm_model_ref": command.model_ref,
                },
                data_handles=(prompt_handle,),
            )
        )
    assert prompt_handle.handle_id not in blocks.values


def test_builder_creates_one_component_per_enabled_generation_model(
    tmp_path: Path,
) -> None:
    first_dir = tmp_path / "qwen"
    second_dir = tmp_path / "alternative"
    first_dir.mkdir()
    second_dir.mkdir()
    configuration = SimpleNamespace(
        language_models={
            "max_prompt_chars": 4096,
            "multilingual-e5-small": {
                "ref": "model:multilingual-e5-small",
                "backend": "openvino",
                "task": "embedding",
            },
            "qwen3": {
                "ref": "model:qwen3-test",
                "component_ref": "component:llm-qwen3",
                "backend": "openvino-genai",
                "task": "generation",
                "path_key": "qwen3_model_dir",
                "device": "CPU",
                "enabled": True,
                "qualification": "experimental",
                "model_revision": "qwen-revision",
            },
            "alternative": {
                "ref": "model:alternative-test",
                "component_ref": "component:llm-alternative",
                "backend": "openvino-genai",
                "task": "generation",
                "path_key": "alternative_model_dir",
                "device": "CPU",
                "enabled": True,
                "qualification": "qualified",
                "model_revision": "alternative-revision",
            },
            "disabled": {
                "ref": "model:disabled",
                "component_ref": "component:llm-disabled",
                "backend": "openvino-genai",
                "task": "generation",
                "path_key": "disabled_model_dir",
                "enabled": False,
            },
        },
        paths={
            "qwen3_model_dir": str(first_dir),
            "alternative_model_dir": str(second_dir),
        },
    )
    components = build_llm_access_components(
        configuration,
        allowed_caller_component_refs=(
            "component:sdf-research-specialist",
            "component:specialist-other",
        ),
    )
    assert tuple(component.name for component in components) == (
        "component:llm-alternative",
        "component:llm-qwen3",
    )
    assert tuple(component.cell_binding for component in components) == (
        ("model:alternative-test", "component:llm-alternative", "qualified"),
        ("model:qwen3-test", "component:llm-qwen3", "experimental"),
    )
    assert all(
        component.allowed_caller_component_refs
        == ("component:sdf-research-specialist", "component:specialist-other")
        for component in components
    )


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
async def test_sdf_binds_multiple_models_to_their_own_components() -> None:
    from context.sdf_research_specialist_component_0301 import (
        SDFResearchSpecialistComponent,
    )

    sdf = SDFResearchSpecialistComponent(
        llm_access_bindings=(
            (
                "model:qwen3-1.7b-int4-ov",
                "component:llm-qwen3",
                "experimental",
            ),
            (
                "model:other-generation",
                "component:llm-other",
                "qualified",
            ),
        )
    )
    access = _SdfCellAccess()
    sdf.bind_cell_access(access)
    assert len(sdf._llm_access_clients) == 2


@pytest.mark.asyncio
async def test_sdf_rejects_experimental_llm_without_explicit_opt_in() -> None:
    from context.sdf_research_specialist_component_0301 import (
        SDFResearchSpecialistComponent,
    )

    sdf = SDFResearchSpecialistComponent(
        llm_access_bindings=(
            (
                "model:qwen3-1.7b-int4-ov",
                "component:llm-access",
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
