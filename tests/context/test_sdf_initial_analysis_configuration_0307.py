from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from context.sdf_research_specialist_component_0301 import (
    _initial_analysis_settings,
    SDFResearchSpecialistComponent,
)


BINDINGS = (("model:qwen3-1.7b-int4-ov", "component:llm-access", "experimental"),)


def _settings(**overrides: object) -> dict[str, object]:
    return {
        "enabled": True,
        "model_ref": "model:qwen3-1.7b-int4-ov",
        "allow_experimental": True,
        "timeout_seconds": 180,
        "max_calls_per_invocation": 1,
        "max_prompt_chars": 32768,
        **overrides,
    }


def test_initial_analysis_is_disabled_without_explicit_configuration() -> None:
    assert _initial_analysis_settings(None, BINDINGS) is None
    assert _initial_analysis_settings({"enabled": False}, BINDINGS) is None


def test_initial_analysis_requires_explicit_experimental_model_opt_in() -> None:
    with pytest.raises(ValueError, match="allow_experimental=true"):
        _initial_analysis_settings(
            _settings(allow_experimental=False),
            BINDINGS,
        )


def test_initial_analysis_requires_one_bounded_call_and_a_configured_timeout() -> None:
    with pytest.raises(ValueError, match="must equal one"):
        _initial_analysis_settings(
            _settings(max_calls_per_invocation=2),
            BINDINGS,
        )

    with pytest.raises(ValueError, match="timeout_seconds"):
        _initial_analysis_settings(
            _settings(timeout_seconds=0),
            BINDINGS,
        )

    with pytest.raises(TypeError, match="must be an integer"):
        _initial_analysis_settings(
            _settings(max_calls_per_invocation=True),
            BINDINGS,
        )

    with pytest.raises(ValueError, match="must be an integer"):
        _initial_analysis_settings(
            _settings(max_calls_per_invocation=1.5),
            BINDINGS,
        )

    with pytest.raises(ValueError, match="must be an integer"):
        _initial_analysis_settings(
            _settings(max_prompt_chars=32768.5),
            BINDINGS,
        )


def test_missing_model_binding_does_not_disable_the_sdf_component() -> None:
    settings = _initial_analysis_settings(
        _settings(model_ref="model:unknown"),
        BINDINGS,
    )

    assert settings is not None
    assert settings.model_ref == "model:unknown"


def test_unbound_llm_keeps_sdf_component_available_but_not_ready() -> None:
    component = SDFResearchSpecialistComponent(
        llm_access_bindings=BINDINGS,
        initial_analysis_settings=_settings(model_ref="model:unknown"),
    )

    context = asyncio.run(component.context())

    assert context["sdf_engine"] == "waiting_model_binding"
    assert context["research_analysis"] == "waiting_model_binding"
    assert context["generation_backend"] == "not_configured"
    assert context["scheduler_admission_authority"] == "scheduler"


def test_memory_recall_without_qdrant_is_optional_and_non_blocking() -> None:
    component = SDFResearchSpecialistComponent()
    result = asyncio.run(
        component._recall_problem_memory_for_initial_analysis(
            request=SimpleNamespace(suffix="optional-memory-test"),
            objective="Étudier un matériau.",
            exclude_source_ref=None,
        )
    )

    assert result == {"status": "not_configured", "results": []}
    assert component._last_problem_memory_recall_error_type is None
    assert component._last_problem_memory_recall_status == "not_configured"


def test_problem_memory_recall_uses_sql_sources_and_excludes_current_passage(
) -> None:
    component = SDFResearchSpecialistComponent(qdrant_memory_enabled=True)
    component._qdrant_client = object()
    component._memory_space_ref = "specialist-memory-space:sdf"
    component._memory_profile_refs = (
        "specialist-e5-profile:sdf-problems-v1",
    )
    calls: dict[str, object] = {}

    async def recall(**kwargs: object) -> dict[str, object]:
        calls.update(kwargs)
        return {
            "schema": "missipy.sdf.specialist_memory_recall.v1",
            "query_ref": kwargs["query_ref"],
            "candidate_count": 2,
            "rejected_candidate_count": 0,
            "sql_rehydrated": True,
            "qdrant_authoritative_content_included": False,
            "results": [
                {
                    "source_ref": "sdf-memory-passage:prior",
                    "revision_ref": "context-revision:prior",
                    "content_digest": "sha256:" + "a" * 64,
                    "score": 0.9,
                    "body": "Expérience antérieure pertinente.",
                },
                {
                    "source_ref": "sdf-memory-passage:current",
                    "revision_ref": "context-revision:current",
                    "content_digest": "sha256:" + "b" * 64,
                    "score": 1.0,
                    "body": "Passage de l'invocation courante.",
                },
            ],
        }

    component.recall_specialist_memory_passages = recall
    result = asyncio.run(
        component._recall_problem_memory_for_initial_analysis(
            request=SimpleNamespace(suffix="recall-test"),
            objective="Étudier un matériau.",
            exclude_source_ref="sdf-memory-passage:current",
        )
    )

    assert result["status"] == "recalled"
    assert len(result["results"]) == 1
    assert result["results"][0]["source_ref"] == "sdf-memory-passage:prior"
    assert calls["limit"] == 4
    assert calls["text"] == "Étudier un matériau."
    assert component._last_problem_memory_recall_receipt["sql_rehydrated"] is True


def test_problem_memory_recall_failure_is_recorded_without_raising() -> None:
    component = SDFResearchSpecialistComponent(qdrant_memory_enabled=True)
    component._qdrant_client = object()
    component._memory_space_ref = "specialist-memory-space:sdf"
    component._memory_profile_refs = (
        "specialist-e5-profile:sdf-problems-v1",
    )

    async def recall(**kwargs: object) -> dict[str, object]:
        del kwargs
        raise TimeoutError("Qdrant unavailable")

    component.recall_specialist_memory_passages = recall
    result = asyncio.run(
        component._recall_problem_memory_for_initial_analysis(
            request=SimpleNamespace(suffix="recall-timeout"),
            objective="Étudier un matériau.",
            exclude_source_ref=None,
        )
    )

    assert result["status"] == "unavailable"
    assert component._last_problem_memory_recall_error_type == "TimeoutError"


def test_sdf_context_exposes_optional_pre_admission_analysis() -> None:
    component = SDFResearchSpecialistComponent(
        llm_access_bindings=BINDINGS,
        initial_analysis_settings=_settings(),
    )

    context = asyncio.run(component.context())

    assert context["sdf_engine"] == "not_started"
    assert context["research_analysis"] == "ready"
    assert context["generation_backend"] == "model:qwen3-1.7b-int4-ov"
    assert context["consultation_targets"] == ()

    component._initial_analysis_status = "started"
    completed_context = asyncio.run(component.context())
    assert completed_context["sdf_engine"] == "pre_admission_initial_analysis"
    assert completed_context["generation_backend"] == "model:qwen3-1.7b-int4-ov"
    assert context["initial_analysis_configuration"] == "enabled"
    assert context["scheduler_admission_authority"] == "scheduler"
