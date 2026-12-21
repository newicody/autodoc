from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from contracts.inference import InferenceRequest
from inference.openvino_genai_runtime import (
    OpenVINOGenAIModelConfig,
    OpenVINOGenAIRuntime,
    OpenVINOGenAIRuntimeError,
)


class FakePipeline:
    def __init__(self) -> None:
        self.calls: list[tuple[str, object]] = []

    def generate(self, prompt: str, config: object) -> str:
        self.calls.append((prompt, config))
        return "Réponse technique."


class FakeGenAI:
    def __init__(self) -> None:
        self.pipeline = FakePipeline()
        self.loads: list[tuple[str, str]] = []

    def LLMPipeline(self, path: str, device: str) -> FakePipeline:
        self.loads.append((path, device))
        return self.pipeline

    @staticmethod
    def GenerationConfig() -> SimpleNamespace:
        return SimpleNamespace(max_new_tokens=0, do_sample=True)


class FakeTokenizer:
    def __init__(self) -> None:
        self.kwargs: dict[str, object] = {}

    def apply_chat_template(self, messages: list[object], **kwargs: object) -> str:
        self.kwargs = kwargs
        return "chat prompt"


@pytest.mark.asyncio
async def test_runtime_loads_lazily_and_reuses_one_pipeline(tmp_path: Path) -> None:
    model = tmp_path / "model"
    model.mkdir()
    genai = FakeGenAI()
    runtime = OpenVINOGenAIRuntime(
        OpenVINOGenAIModelConfig("model:test", str(model), max_new_tokens=80),
        genai_module=genai,
    )
    assert runtime.state().loaded is False
    assert runtime.name == "model:test"

    first = await runtime.infer(InferenceRequest(prompt="first"))
    second = await runtime.infer(InferenceRequest(prompt="second"))

    assert first.text == "Réponse technique."
    assert first.backend == "openvino-genai"
    assert second.metadata["generation_count"] == 2
    assert genai.loads == [(str(model), "CPU")]
    assert len(genai.pipeline.calls) == 2
    assert genai.pipeline.calls[0][1].max_new_tokens == 80
    assert genai.pipeline.calls[0][1].do_sample is False


@pytest.mark.asyncio
async def test_runtime_renders_chat_template_and_marks_reasoning(tmp_path: Path) -> None:
    model = tmp_path / "model"
    model.mkdir()
    tokenizer = FakeTokenizer()
    runtime = OpenVINOGenAIRuntime(
        OpenVINOGenAIModelConfig(
            "model:test", str(model), use_chat_template=True, enable_thinking=False
        ),
        genai_module=FakeGenAI(),
        tokenizer_factory=lambda _path: tokenizer,
    )
    result = await runtime.infer(
        InferenceRequest(
            prompt="ignored",
            context={"messages": [{"role": "user", "content": "question"}]},
        )
    )
    assert result.text == "Réponse technique."
    assert tokenizer.kwargs["enable_thinking"] is False
    assert tokenizer.kwargs["add_generation_prompt"] is True


@pytest.mark.asyncio
async def test_chat_template_requires_message_sequence(tmp_path: Path) -> None:
    model = tmp_path / "model"
    model.mkdir()
    runtime = OpenVINOGenAIRuntime(
        OpenVINOGenAIModelConfig("model:test", str(model), use_chat_template=True),
        genai_module=FakeGenAI(),
        tokenizer_factory=lambda _path: FakeTokenizer(),
    )
    with pytest.raises(OpenVINOGenAIRuntimeError, match="context"):
        await runtime.infer(InferenceRequest(prompt="question"))


def test_close_releases_pipeline_reference(tmp_path: Path) -> None:
    model = tmp_path / "model"
    model.mkdir()
    runtime = OpenVINOGenAIRuntime(
        OpenVINOGenAIModelConfig("model:test", str(model)),
        genai_module=FakeGenAI(),
    )
    runtime._pipeline_instance()
    assert runtime.state().loaded is True
    runtime.close()
    assert runtime.state().loaded is False


def test_missing_model_directory_is_rejected(tmp_path: Path) -> None:
    runtime = OpenVINOGenAIRuntime(
        OpenVINOGenAIModelConfig("model:missing", str(tmp_path / "missing")),
        genai_module=FakeGenAI(),
    )
    with pytest.raises(OpenVINOGenAIRuntimeError, match="does not exist"):
        runtime._pipeline_instance()


def test_model_config_rejects_non_positive_generation_limit() -> None:
    with pytest.raises(ValueError, match="max_new_tokens"):
        OpenVINOGenAIModelConfig("model:test", "models/test", max_new_tokens=0)
