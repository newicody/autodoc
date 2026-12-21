"""Lazy, single-profile OpenVINO GenAI runtime for text generation."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any

from contracts.inference import InferenceRequest, InferenceResult


@dataclass(frozen=True, slots=True)
class OpenVINOGenAIModelConfig:
    """One explicit model profile; model paths are supplied by configuration."""

    model_ref: str
    model_path: str
    device: str = "CPU"
    max_new_tokens: int = 512
    do_sample: bool = False
    use_chat_template: bool = False
    enable_thinking: bool = False
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("model_ref", "model_path", "device"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} must not be empty")
        if self.max_new_tokens <= 0:
            raise ValueError("max_new_tokens must be > 0")
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True, slots=True)
class OpenVINOGenAIRuntimeState:
    available: bool
    loaded: bool
    model_ref: str | None
    device: str | None
    generation_count: int
    metadata: Mapping[str, Any] = field(default_factory=dict)


class OpenVINOGenAIRuntimeError(RuntimeError):
    """Stable error boundary for GenAI loading and generation."""


class OpenVINOGenAIRuntimeUnavailable(OpenVINOGenAIRuntimeError):
    """Raised when an optional inference dependency is unavailable."""


class OpenVINOGenAIRuntime:
    """Runtime bound to one model; select other models via BackendRegistry.

    Loading is lazy and only one pipeline is retained by an instance. This
    avoids loading every configured model at startup or creating a second
    model registry.
    """

    is_real_openvino_genai_runtime = True

    def __init__(
        self,
        config: OpenVINOGenAIModelConfig,
        *,
        genai_module: Any | None = None,
        tokenizer_factory: Callable[[str], Any] | None = None,
    ) -> None:
        self.config = config
        self._genai = genai_module
        self._tokenizer_factory = tokenizer_factory
        self._pipeline: Any | None = None
        self._tokenizer: Any | None = None
        self._generation_count = 0

    @classmethod
    def with_imported_runtime(
        cls,
        config: OpenVINOGenAIModelConfig,
        *,
        tokenizer_factory: Callable[[str], Any] | None = None,
    ) -> OpenVINOGenAIRuntime:
        return cls(
            config,
            genai_module=_load_genai(),
            tokenizer_factory=tokenizer_factory,
        )

    @property
    def name(self) -> str:
        """Expose the configured model reference to BackendRegistry."""
        return self.config.model_ref

    def state(self) -> OpenVINOGenAIRuntimeState:
        return OpenVINOGenAIRuntimeState(
            available=self._genai is not None,
            loaded=self._pipeline is not None,
            model_ref=self.config.model_ref if self._pipeline is not None else None,
            device=self.config.device if self._pipeline is not None else None,
            generation_count=self._generation_count,
            metadata=MappingProxyType(
                {"model_path": self.config.model_path, "runtime": type(self).__name__}
            ),
        )

    async def infer(self, request: InferenceRequest) -> InferenceResult:
        return await asyncio.to_thread(self._infer_sync, request)

    def close(self) -> None:
        self._pipeline = None
        self._tokenizer = None

    def _infer_sync(self, request: InferenceRequest) -> InferenceResult:
        pipeline = self._pipeline_instance()
        prompt = self._prompt(request)
        module = self._genai or _load_genai()
        try:
            generation = module.GenerationConfig()
            generation.max_new_tokens = self.config.max_new_tokens
            generation.do_sample = self.config.do_sample
            output = pipeline.generate(prompt, generation)
        except Exception as exc:
            raise OpenVINOGenAIRuntimeError(
                f"generation failed for {self.config.model_ref!r}: {exc}"
            ) from exc
        self._generation_count += 1
        output_text = str(output)
        return InferenceResult(
            text=output_text,
            backend="openvino-genai",
            metadata=MappingProxyType(
                {
                    "model_ref": self.config.model_ref,
                    "model_path": self.config.model_path,
                    "device": self.config.device,
                    "generation_count": self._generation_count,
                    "reasoning_marker_present": "<think>" in output_text,
                    **dict(self.config.metadata),
                }
            ),
        )

    def _pipeline_instance(self) -> Any:
        if self._pipeline is not None:
            return self._pipeline
        if not Path(self.config.model_path).is_dir():
            raise OpenVINOGenAIRuntimeError(
                f"model directory does not exist: {self.config.model_path}"
            )
        module = self._genai or _load_genai()
        try:
            self._pipeline = module.LLMPipeline(
                self.config.model_path, self.config.device
            )
        except Exception as exc:
            raise OpenVINOGenAIRuntimeError(
                f"model load failed for {self.config.model_ref!r}: {exc}"
            ) from exc
        self._genai = module
        return self._pipeline

    def _prompt(self, request: InferenceRequest) -> str:
        if not self.config.use_chat_template:
            return request.prompt
        messages = request.context.get("messages")
        if not isinstance(messages, Sequence) or isinstance(messages, str):
            raise OpenVINOGenAIRuntimeError(
                "chat-template generation requires context['messages']"
            )
        if self._tokenizer is None:
            factory = self._tokenizer_factory or _load_tokenizer
            try:
                self._tokenizer = factory(self.config.model_path)
            except Exception as exc:
                raise OpenVINOGenAIRuntimeUnavailable(
                    f"tokenizer load failed for {self.config.model_ref!r}: {exc}"
                ) from exc
        try:
            return self._tokenizer.apply_chat_template(
                list(messages),
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=self.config.enable_thinking,
            )
        except Exception as exc:
            raise OpenVINOGenAIRuntimeError(f"chat template failed: {exc}") from exc


def _load_genai() -> Any:
    try:
        import openvino_genai
    except ModuleNotFoundError as exc:
        raise OpenVINOGenAIRuntimeUnavailable(
            "openvino-genai is required for this backend"
        ) from exc
    return openvino_genai


def _load_tokenizer(model_path: str) -> Any:
    try:
        from transformers import AutoTokenizer
    except ModuleNotFoundError as exc:
        raise OpenVINOGenAIRuntimeUnavailable(
            "transformers is required when chat templates are enabled"
        ) from exc
    return AutoTokenizer.from_pretrained(model_path, local_files_only=True)
