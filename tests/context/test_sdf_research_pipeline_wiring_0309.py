from __future__ import annotations

import asyncio

import pytest

from context.sdf_laboratory_catalog_0303 import SDF_LABORATORY_COMPONENT_REFS
from context.sdf_research_specialist_component_0301 import (
    SDFResearchSpecialistComponent,
    _sdf_search_budget_settings,
)


def test_search_budget_is_optional_but_never_defaulted() -> None:
    assert _sdf_search_budget_settings(None) is None
    with pytest.raises(ValueError, match="five SDFSearchBudget limits"):
        _sdf_search_budget_settings({"max_candidates": "4"})

    budget = _sdf_search_budget_settings(
        {
            "max_candidates": "4",
            "max_depth": "2",
            "max_model_calls": "8",
            "max_consultations": "10",
            "max_tool_calls": "3",
        }
    )
    assert budget is not None
    assert (
        budget.max_candidates,
        budget.max_depth,
        budget.max_model_calls,
        budget.max_consultations,
        budget.max_tool_calls,
    ) == (4, 2, 8, 10, 3)


def test_component_exposes_lab_targets_without_inventing_search_budget() -> None:
    component = SDFResearchSpecialistComponent(
        llm_access_bindings=(
            ("model:sdf-test", "component:llm-sdf-test", "qualified"),
        ),
        initial_analysis_settings={
            "enabled": True,
            "model_ref": "model:sdf-test",
            "allow_experimental": False,
            "timeout_seconds": 180,
            "max_calls_per_invocation": 1,
            "max_prompt_chars": 16000,
        },
    )
    context = asyncio.run(component.context())

    assert context["consultation_targets"] == SDF_LABORATORY_COMPONENT_REFS
    assert context["research_budget_configured"] is False
    assert context["research_status"] == "waiting_budget_configuration"



def test_research_budget_parser_rejects_non_positive_values() -> None:
    with pytest.raises(ValueError, match="max_consultations"):
        _sdf_search_budget_settings(
            {
                "max_candidates": "1",
                "max_depth": "1",
                "max_model_calls": "1",
                "max_consultations": "0",
                "max_tool_calls": "1",
            }
        )



def test_sdf_uses_the_versioned_laboratory_consultation_message() -> None:
    from contracts.laboratory_research_consultation import (
        LABORATORY_RESEARCH_CONSULTATION_KIND,
        LABORATORY_RESEARCH_CONSULTATION_REQUEST_SCHEMA,
    )

    assert LABORATORY_RESEARCH_CONSULTATION_KIND == "laboratory.research.consult"
    assert (
        LABORATORY_RESEARCH_CONSULTATION_REQUEST_SCHEMA
        == "missipy.laboratory.research_consultation_request.v1"
    )
