"""Canonical, fully validating mappings for durable SDF contracts.

The nested specialist task plan codec remains the single source of truth for
SpecialistTaskPlan validation. This module adds no persistence or transport.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from context.specialist_multitask_model_0287 import (
    SpecialistTaskPlan,
    specialist_task_plan_from_mapping,
)
from contracts.sdf_specialist import (
    SDF_ASSESSMENT_SCHEMA,
    SDF_CANDIDATE_SCHEMA,
    SDF_CONSULTATION_SCHEMA,
    SDF_SCORE_SCHEMA,
    SDF_SEARCH_BUDGET_SCHEMA,
    SDF_SEARCH_REPORT_SCHEMA,
    SDFCandidateAssessment,
    SDFConsultation,
    SDFMetricScore,
    SDFPlanCandidate,
    SDFSearchBudget,
    SDFSearchReport,
)


def _mapping(value: object, name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise TypeError(f"{name} must be a mapping")
    return value


def _sequence(value: object, name: str) -> tuple[Any, ...]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        raise ValueError(f"{name} must be a sequence")
    return tuple(value)


def _required(mapping: Mapping[str, Any], key: str) -> Any:
    if key not in mapping:
        raise ValueError(f"missing required SDF field: {key}")
    return mapping[key]


def sdf_metric_score_to_mapping(value: SDFMetricScore) -> dict[str, object]:
    if not isinstance(value, SDFMetricScore):
        raise TypeError("value must be SDFMetricScore")
    return {
        "schema": value.schema,
        "dimension_ref": value.dimension_ref,
        "value": value.value,
        "direction": value.direction,
        "confidence": value.confidence,
        "assessor_ref": value.assessor_ref,
        "method_ref": value.method_ref,
        "assessed_at": value.assessed_at,
        "evidence_refs": list(value.evidence_refs),
        "rationale": value.rationale,
    }


def sdf_metric_score_from_mapping(value: Mapping[str, Any]) -> SDFMetricScore:
    item = _mapping(value, "SDF metric score")
    if item.get("schema") != SDF_SCORE_SCHEMA:
        raise ValueError("unsupported SDF metric score schema")
    return SDFMetricScore(
        schema=_required(item, "schema"),
        dimension_ref=_required(item, "dimension_ref"),
        value=_required(item, "value"),
        direction=_required(item, "direction"),
        confidence=_required(item, "confidence"),
        assessor_ref=_required(item, "assessor_ref"),
        method_ref=_required(item, "method_ref"),
        assessed_at=_required(item, "assessed_at"),
        evidence_refs=_sequence(_required(item, "evidence_refs"), "evidence_refs"),
        rationale=_required(item, "rationale"),
    )


def sdf_plan_candidate_to_mapping(value: SDFPlanCandidate) -> dict[str, object]:
    if not isinstance(value, SDFPlanCandidate):
        raise TypeError("value must be SDFPlanCandidate")
    return {
        "schema": value.schema,
        "candidate_ref": value.candidate_ref,
        "source_proposal_ref": value.source_proposal_ref,
        "work_package_ref": value.work_package_ref,
        "created_at": value.created_at,
        "depth": value.depth,
        "plans": [item.to_mapping() for item in value.plans],
        "rationale": value.rationale,
        "parent_candidate_ref": value.parent_candidate_ref,
        "context_refs": list(value.context_refs),
        "evidence_refs": list(value.evidence_refs),
    }


def sdf_plan_candidate_from_mapping(value: Mapping[str, Any]) -> SDFPlanCandidate:
    item = _mapping(value, "SDF plan candidate")
    if item.get("schema") != SDF_CANDIDATE_SCHEMA:
        raise ValueError("unsupported SDF plan candidate schema")
    raw_plans = _sequence(_required(item, "plans"), "plans")
    plans = tuple(specialist_task_plan_from_mapping(_mapping(plan, "specialist task plan")) for plan in raw_plans)
    return SDFPlanCandidate(
        schema=_required(item, "schema"),
        candidate_ref=_required(item, "candidate_ref"),
        source_proposal_ref=_required(item, "source_proposal_ref"),
        work_package_ref=_required(item, "work_package_ref"),
        created_at=_required(item, "created_at"),
        depth=_required(item, "depth"),
        plans=plans,
        rationale=_required(item, "rationale"),
        parent_candidate_ref=item.get("parent_candidate_ref"),
        context_refs=_sequence(item.get("context_refs", ()), "context_refs"),
        evidence_refs=_sequence(item.get("evidence_refs", ()), "evidence_refs"),
    )


def sdf_candidate_assessment_to_mapping(value: SDFCandidateAssessment) -> dict[str, object]:
    if not isinstance(value, SDFCandidateAssessment):
        raise TypeError("value must be SDFCandidateAssessment")
    return {
        "schema": value.schema,
        "assessment_ref": value.assessment_ref,
        "candidate_ref": value.candidate_ref,
        "assessed_at": value.assessed_at,
        "scores": [sdf_metric_score_to_mapping(score) for score in value.scores],
        "evidence_refs": list(value.evidence_refs),
        "summary": value.summary,
        "model_call_count": value.model_call_count,
        "tool_call_count": value.tool_call_count,
    }


def sdf_candidate_assessment_from_mapping(value: Mapping[str, Any]) -> SDFCandidateAssessment:
    item = _mapping(value, "SDF candidate assessment")
    if item.get("schema") != SDF_ASSESSMENT_SCHEMA:
        raise ValueError("unsupported SDF candidate assessment schema")
    scores = tuple(
        sdf_metric_score_from_mapping(_mapping(score, "SDF metric score"))
        for score in _sequence(_required(item, "scores"), "scores")
    )
    return SDFCandidateAssessment(
        schema=_required(item, "schema"),
        assessment_ref=_required(item, "assessment_ref"),
        candidate_ref=_required(item, "candidate_ref"),
        assessed_at=_required(item, "assessed_at"),
        scores=scores,
        evidence_refs=_sequence(_required(item, "evidence_refs"), "evidence_refs"),
        summary=_required(item, "summary"),
        model_call_count=item.get("model_call_count", 0),
        tool_call_count=item.get("tool_call_count", 0),
    )


def sdf_consultation_to_mapping(value: SDFConsultation) -> dict[str, object]:
    if not isinstance(value, SDFConsultation):
        raise TypeError("value must be SDFConsultation")
    return {
        "schema": value.schema,
        "consultation_ref": value.consultation_ref,
        "candidate_ref": value.candidate_ref,
        "source_ref": value.source_ref,
        "source_kind": value.source_kind,
        "received_at": value.received_at,
        "method_ref": value.method_ref,
        "recommendation": value.recommendation,
        "constraints": list(value.constraints),
        "evidence_refs": list(value.evidence_refs),
        "scores": [sdf_metric_score_to_mapping(score) for score in value.scores],
    }


def sdf_consultation_from_mapping(value: Mapping[str, Any]) -> SDFConsultation:
    item = _mapping(value, "SDF consultation")
    if item.get("schema") != SDF_CONSULTATION_SCHEMA:
        raise ValueError("unsupported SDF consultation schema")
    scores = tuple(
        sdf_metric_score_from_mapping(_mapping(score, "SDF metric score"))
        for score in _sequence(item.get("scores", ()), "scores")
    )
    return SDFConsultation(
        schema=_required(item, "schema"),
        consultation_ref=_required(item, "consultation_ref"),
        candidate_ref=_required(item, "candidate_ref"),
        source_ref=_required(item, "source_ref"),
        source_kind=_required(item, "source_kind"),
        received_at=_required(item, "received_at"),
        method_ref=_required(item, "method_ref"),
        recommendation=_required(item, "recommendation"),
        constraints=_sequence(_required(item, "constraints"), "constraints"),
        evidence_refs=_sequence(_required(item, "evidence_refs"), "evidence_refs"),
        scores=scores,
    )


def sdf_search_budget_to_mapping(value: SDFSearchBudget) -> dict[str, object]:
    if not isinstance(value, SDFSearchBudget):
        raise TypeError("value must be SDFSearchBudget")
    return {
        "schema": value.schema,
        "max_candidates": value.max_candidates,
        "max_depth": value.max_depth,
        "max_model_calls": value.max_model_calls,
        "max_consultations": value.max_consultations,
        "max_tool_calls": value.max_tool_calls,
    }


def sdf_search_budget_from_mapping(value: Mapping[str, Any]) -> SDFSearchBudget:
    item = _mapping(value, "SDF search budget")
    if item.get("schema") != SDF_SEARCH_BUDGET_SCHEMA:
        raise ValueError("unsupported SDF search budget schema")
    return SDFSearchBudget(
        schema=_required(item, "schema"),
        max_candidates=_required(item, "max_candidates"),
        max_depth=_required(item, "max_depth"),
        max_model_calls=_required(item, "max_model_calls"),
        max_consultations=_required(item, "max_consultations"),
        max_tool_calls=_required(item, "max_tool_calls"),
    )


def sdf_search_report_to_mapping(value: SDFSearchReport) -> dict[str, object]:
    if not isinstance(value, SDFSearchReport):
        raise TypeError("value must be SDFSearchReport")
    return {
        "schema": value.schema,
        "report_ref": value.report_ref,
        "source_proposal_ref": value.source_proposal_ref,
        "scientist_ref": value.scientist_ref,
        "started_at": value.started_at,
        "finished_at": value.finished_at,
        "candidate_refs": list(value.candidate_refs),
        "assessment_refs": list(value.assessment_refs),
        "consultation_refs": list(value.consultation_refs),
        "pareto_candidate_refs": list(value.pareto_candidate_refs),
        "model_calls_used": value.model_calls_used,
        "consultations_used": value.consultations_used,
        "tool_calls_used": value.tool_calls_used,
        "stop_reason": value.stop_reason,
    }


def sdf_search_report_from_mapping(value: Mapping[str, Any]) -> SDFSearchReport:
    item = _mapping(value, "SDF search report")
    if item.get("schema") != SDF_SEARCH_REPORT_SCHEMA:
        raise ValueError("unsupported SDF search report schema")
    return SDFSearchReport(
        schema=_required(item, "schema"),
        report_ref=_required(item, "report_ref"),
        source_proposal_ref=_required(item, "source_proposal_ref"),
        scientist_ref=_required(item, "scientist_ref"),
        started_at=_required(item, "started_at"),
        finished_at=_required(item, "finished_at"),
        candidate_refs=_sequence(_required(item, "candidate_refs"), "candidate_refs"),
        assessment_refs=_sequence(_required(item, "assessment_refs"), "assessment_refs"),
        consultation_refs=_sequence(_required(item, "consultation_refs"), "consultation_refs"),
        pareto_candidate_refs=_sequence(_required(item, "pareto_candidate_refs"), "pareto_candidate_refs"),
        model_calls_used=_required(item, "model_calls_used"),
        consultations_used=_required(item, "consultations_used"),
        tool_calls_used=_required(item, "tool_calls_used"),
        stop_reason=_required(item, "stop_reason"),
    )


__all__ = (
    "sdf_candidate_assessment_from_mapping",
    "sdf_candidate_assessment_to_mapping",
    "sdf_consultation_from_mapping",
    "sdf_consultation_to_mapping",
    "sdf_metric_score_from_mapping",
    "sdf_metric_score_to_mapping",
    "sdf_plan_candidate_from_mapping",
    "sdf_plan_candidate_to_mapping",
    "sdf_search_budget_from_mapping",
    "sdf_search_budget_to_mapping",
    "sdf_search_report_from_mapping",
    "sdf_search_report_to_mapping",
)
