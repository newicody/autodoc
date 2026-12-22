"""Typed cellular request/result contract for the global multi-model LLM component."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

LLM_ACCESS_COMMAND_KIND = "llm.access.generate"
LLM_ACCESS_COMMAND_SCHEMA = "missipy.llm.access.command.v1"
LLM_ACCESS_RESULT_KIND = "llm.access.result"
LLM_ACCESS_RESULT_SCHEMA = "missipy.llm.access.result.v1"
LLM_PROMPT_TEXT_SCHEMA = "missipy.llm.prompt.utf8.v1"
LLM_RESULT_TEXT_SCHEMA = "missipy.llm.result.utf8.v1"


def _require_ref(name: str, value: object, prefix: str) -> str:
    if (
        not isinstance(value, str)
        or not value.startswith(prefix)
        or not value[len(prefix):].strip()
        or any(character.isspace() for character in value)
    ):
        raise ValueError(f"{name} must be a typed {prefix} reference")
    return value


def _is_sha256_ref(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 71
        and value.startswith("sha256:")
        and all(character in "0123456789abcdef" for character in value[7:])
    )


@dataclass(frozen=True, slots=True)
class LLMAccessCommand:
    """One generation request; prompt bytes remain in a separate DataHandle."""

    request_ref: str
    model_ref: str
    prompt_handle_id: str
    context: Mapping[str, Any]

    def __post_init__(self) -> None:
        _require_ref("request_ref", self.request_ref, "llm-request:")
        _require_ref("model_ref", self.model_ref, "model:")
        _require_ref("prompt_handle_id", self.prompt_handle_id, "block:")
        if not isinstance(self.context, Mapping):
            raise TypeError("context must be a mapping")
        normalized = dict(self.context)
        json.dumps(
            normalized,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
        object.__setattr__(self, "context", MappingProxyType(normalized))

    def to_mapping(self) -> dict[str, object]:
        return {
            "kind": LLM_ACCESS_COMMAND_KIND,
            "schema": LLM_ACCESS_COMMAND_SCHEMA,
            "request_ref": self.request_ref,
            "model_ref": self.model_ref,
            "prompt_handle_id": self.prompt_handle_id,
            "context": dict(self.context),
        }

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> LLMAccessCommand:
        if (
            value.get("kind") != LLM_ACCESS_COMMAND_KIND
            or value.get("schema") != LLM_ACCESS_COMMAND_SCHEMA
        ):
            raise ValueError("unsupported LLM access command")
        context = value.get("context", {})
        if not isinstance(context, Mapping):
            raise TypeError("LLM access context must be a mapping")
        return cls(
            request_ref=value.get("request_ref"),
            model_ref=value.get("model_ref"),
            prompt_handle_id=value.get("prompt_handle_id"),
            context=context,
        )


@dataclass(frozen=True, slots=True)
class LLMAccessResult:
    """Small result envelope; generated text is returned through a DataHandle."""

    request_ref: str
    model_ref: str
    backend: str
    prompt_digest: str
    output_handle_id: str
    output_digest: str
    output_size_bytes: int
    metadata: Mapping[str, Any]

    def __post_init__(self) -> None:
        _require_ref("request_ref", self.request_ref, "llm-request:")
        _require_ref("model_ref", self.model_ref, "model:")
        if not isinstance(self.backend, str) or not self.backend.strip():
            raise ValueError("backend must be non-empty text")
        if not _is_sha256_ref(self.prompt_digest):
            raise ValueError("prompt_digest must be a sha256 reference")
        _require_ref("output_handle_id", self.output_handle_id, "block:")
        if not _is_sha256_ref(self.output_digest):
            raise ValueError("output_digest must be a sha256 reference")
        if (
            isinstance(self.output_size_bytes, bool)
            or not isinstance(self.output_size_bytes, int)
            or self.output_size_bytes <= 0
        ):
            raise ValueError("output_size_bytes must be a positive integer")
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping")
        normalized = dict(self.metadata)
        json.dumps(
            normalized,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
        object.__setattr__(self, "metadata", MappingProxyType(normalized))

    def to_mapping(self) -> dict[str, object]:
        return {
            "kind": LLM_ACCESS_RESULT_KIND,
            "schema": LLM_ACCESS_RESULT_SCHEMA,
            "request_ref": self.request_ref,
            "model_ref": self.model_ref,
            "backend": self.backend,
            "prompt_digest": self.prompt_digest,
            "output_handle_id": self.output_handle_id,
            "output_digest": self.output_digest,
            "output_size_bytes": self.output_size_bytes,
            "metadata": dict(self.metadata),
        }


__all__ = (
    "LLM_ACCESS_COMMAND_KIND",
    "LLM_ACCESS_COMMAND_SCHEMA",
    "LLM_ACCESS_RESULT_KIND",
    "LLM_ACCESS_RESULT_SCHEMA",
    "LLM_PROMPT_TEXT_SCHEMA",
    "LLM_RESULT_TEXT_SCHEMA",
    "LLMAccessCommand",
    "LLMAccessResult",
)
