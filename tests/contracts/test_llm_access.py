from __future__ import annotations

import pytest

from contracts.llm_access import (
    LLM_ACCESS_COMMAND_KIND,
    LLM_ACCESS_COMMAND_SCHEMA,
    LLMAccessCommand,
)


def test_llm_access_command_round_trips_as_typed_data() -> None:
    command = LLMAccessCommand(
        request_ref="llm-request:one",
        model_ref="model:qwen3",
        prompt_handle_id="block:prompt-one",
        context={
            "language": "fr",
            "messages": [{"role": "user", "content": "bonjour"}],
        },
    )

    restored = LLMAccessCommand.from_mapping(command.to_mapping())

    assert restored == command
    assert restored.to_mapping()["kind"] == LLM_ACCESS_COMMAND_KIND
    assert restored.to_mapping()["schema"] == LLM_ACCESS_COMMAND_SCHEMA


def test_llm_access_command_rejects_non_json_context() -> None:
    with pytest.raises(TypeError):
        LLMAccessCommand(
            request_ref="llm-request:one",
            model_ref="model:qwen3",
            prompt_handle_id="block:prompt-one",
            context={"value": object()},
        )


def test_llm_access_command_rejects_wrong_command_schema() -> None:
    with pytest.raises(ValueError, match="unsupported"):
        LLMAccessCommand.from_mapping(
            {
                "kind": LLM_ACCESS_COMMAND_KIND,
                "schema": "missipy.llm.access.command.v999",
            }
        )
