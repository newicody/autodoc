"""Versioned mappings for SDF specialist execution results.

This codec composes the contract codecs and preserves the existing portable
ResearchScientist identity contract. It does not define persistence or replay.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from contracts.research_scientist import ResearchScientist, ResearchScientistStatus
from contracts.sdf_specialist_codec import (
    sdf_candidate_assessment_from_mapping,
    sdf_candidate_assessment_to_mapping,
    sdf_consultation_from_mapping,
    sdf_consultation_to_mapping,
    sdf_plan_candidate_from_mapping,
    sdf_plan_candidate_to_mapping,
    sdf_search_report_from_mapping,
    sdf_search_report_to_mapping,
)
from experts.sdf_research_specialist import SDFResearchResult, SDFVariantBatch

SDF_VARIANT_BATCH_SCHEMA = "missipy.research.sdf_variant_batch.v1"
SDF_RESEARCH_RESULT_SCHEMA = "missipy.research.sdf_research_result.v1"


def _mapping(value: object, name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise TypeError(f"{name} must be a mapping")
    return value


def _sequence(value: object, name: str) -> tuple[Any, ...]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        raise TypeError(f"{name} must be a sequence")
    return tuple(value)


def _required(item: Mapping[str, Any], key: str) -> Any:
    if key not in item:
        raise ValueError(f"missing required SDF result field: {key}")
    return item[key]


def _scientist_from_mapping(value: object) -> ResearchScientist:
    item = _mapping(value, "research scientist")
    if item.get("schema") != "missipy.research.scientist.v1":
        raise ValueError("unsupported research scientist schema")
    if item.get("laboratory_owner_ref") is not None:
        raise ValueError("portable scientist cannot have a laboratory owner")
    status = ResearchScientistStatus(_required(item, "status"))
    predecessor = item.get("predecessor_ref")
    if predecessor is not None and not isinstance(predecessor, str):
        raise TypeError("predecessor_ref must be a string or null")
    scientist = ResearchScientist(
        scientist_ref=_required(item, "scientist_ref"),
        display_name=_required(item, "display_name"),
        created_at=_required(item, "created_at"),
        status=status,
        predecessor_ref=predecessor,
    )
    if scientist.to_mapping() != dict(item):
        raise ValueError("research scientist mapping is not canonical")
    return scientist


def sdf_variant_batch_to_mapping(value: SDFVariantBatch) -> dict[str, object]:
    if not isinstance(value, SDFVariantBatch):
        raise TypeError("value must be SDFVariantBatch")
    return {
        "schema": SDF_VARIANT_BATCH_SCHEMA,
        "candidates": [sdf_plan_candidate_to_mapping(item) for item in value.candidates],
        "model_calls_used": value.model_calls_used,
        "tool_calls_used": value.tool_calls_used,
    }


def sdf_variant_batch_from_mapping(value: Mapping[str, Any]) -> SDFVariantBatch:
    item = _mapping(value, "SDF variant batch")
    if item.get("schema") != SDF_VARIANT_BATCH_SCHEMA:
        raise ValueError("unsupported SDF variant batch schema")
    candidates = tuple(
        sdf_plan_candidate_from_mapping(_mapping(candidate, "SDF candidate"))
        for candidate in _sequence(_required(item, "candidates"), "candidates")
    )
    return SDFVariantBatch(
        candidates=candidates,
        model_calls_used=item.get("model_calls_used", 0),
        tool_calls_used=item.get("tool_calls_used", 0),
    )


def sdf_research_result_to_mapping(value: SDFResearchResult) -> dict[str, object]:
    if not isinstance(value, SDFResearchResult):
        raise TypeError("value must be SDFResearchResult")
    return {
        "schema": SDF_RESEARCH_RESULT_SCHEMA,
        "scientist": value.scientist.to_mapping(),
        "report": sdf_search_report_to_mapping(value.report),
        "pareto_candidates": [
            sdf_plan_candidate_to_mapping(item) for item in value.pareto_candidates
        ],
        "candidates": [sdf_plan_candidate_to_mapping(item) for item in value.candidates],
        "assessments": [
            sdf_candidate_assessment_to_mapping(item) for item in value.assessments
        ],
        "consultations": [
            sdf_consultation_to_mapping(item) for item in value.consultations
        ],
    }


def sdf_research_result_from_mapping(value: Mapping[str, Any]) -> SDFResearchResult:
    item = _mapping(value, "SDF research result")
    if item.get("schema") != SDF_RESEARCH_RESULT_SCHEMA:
        raise ValueError("unsupported SDF research result schema")
    return SDFResearchResult(
        scientist=_scientist_from_mapping(_required(item, "scientist")),
        report=sdf_search_report_from_mapping(_mapping(_required(item, "report"), "SDF report")),
        pareto_candidates=tuple(
            sdf_plan_candidate_from_mapping(_mapping(candidate, "SDF candidate"))
            for candidate in _sequence(_required(item, "pareto_candidates"), "pareto_candidates")
        ),
        candidates=tuple(
            sdf_plan_candidate_from_mapping(_mapping(candidate, "SDF candidate"))
            for candidate in _sequence(_required(item, "candidates"), "candidates")
        ),
        assessments=tuple(
            sdf_candidate_assessment_from_mapping(_mapping(assessment, "SDF assessment"))
            for assessment in _sequence(_required(item, "assessments"), "assessments")
        ),
        consultations=tuple(
            sdf_consultation_from_mapping(_mapping(consultation, "SDF consultation"))
            for consultation in _sequence(_required(item, "consultations"), "consultations")
        ),
    )


__all__ = (
    "SDF_RESEARCH_RESULT_SCHEMA",
    "SDF_VARIANT_BATCH_SCHEMA",
    "sdf_research_result_from_mapping",
    "sdf_research_result_to_mapping",
    "sdf_variant_batch_from_mapping",
    "sdf_variant_batch_to_mapping",
)
