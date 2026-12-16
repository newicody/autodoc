"""Immutable contracts for the first SDF research specialist.

SDF performs initial scientific plan analysis only. It may consult domain
specialists and laboratories through an injected cellular gateway, but these
contracts create no Scheduler, persistence store, registry, queue or transport.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Literal

from context.specialist_multitask_model_0287 import SpecialistTaskPlan

SDF_CANDIDATE_SCHEMA = "missipy.research.sdf_plan_candidate.v1"
SDF_SCORE_SCHEMA = "missipy.research.sdf_metric_score.v1"
SDF_ASSESSMENT_SCHEMA = "missipy.research.sdf_candidate_assessment.v1"
SDF_CONSULTATION_SCHEMA = "missipy.research.sdf_consultation.v1"
SDF_SEARCH_BUDGET_SCHEMA = "missipy.research.sdf_search_budget.v1"
SDF_SEARCH_REPORT_SCHEMA = "missipy.research.sdf_search_report.v1"

_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\\s].*$")
_SCORE_DIRECTIONS = frozenset({"maximize", "minimize"})
_STOP_REASONS = frozenset(
    {"frontier_exhausted", "candidate_budget", "depth_budget", "model_budget", "tool_budget", "consultation_budget"}
)


class SDFContractError(ValueError):
    """Raised when an SDF plan, score or bounded-search contract is invalid."""


def _ref(name: str, value: str, prefix: str | None = None) -> None:
    if (
        not isinstance(value, str)
        or not _TYPED_REF_RE.fullmatch(value)
        or (prefix is not None and not value.startswith(prefix))
    ):
        suffix = "" if prefix is None else f" with prefix {prefix}"
        raise SDFContractError(f"{name} must be a typed reference{suffix}")


def _text(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise SDFContractError(f"{name} must not be empty")


def _utc(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise SDFContractError(f"{name} must be an explicit UTC timestamp")


def _unique_refs(name: str, values: tuple[str, ...]) -> tuple[str, ...]:
    refs = tuple(values)
    for value in refs:
        _ref(name, value)
    if len(refs) != len(set(refs)):
        raise SDFContractError(f"{name} must be unique")
    return refs


def _positive_int(name: str, value: int, maximum: int = 1_000_000) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= maximum:
        raise SDFContractError(f"{name} must be between 1 and {maximum}")


@dataclass(frozen=True, slots=True)
class SDFPlanCandidate:
    """One immutable candidate containing one or more specialist task plans."""

    schema: str
    candidate_ref: str
    source_proposal_ref: str
    work_package_ref: str
    created_at: str
    depth: int
    plans: tuple[SpecialistTaskPlan, ...]
    rationale: str
    parent_candidate_ref: str | None = None
    context_refs: tuple[str, ...] = ()
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.schema != SDF_CANDIDATE_SCHEMA:
            raise SDFContractError("unsupported SDF candidate schema")
        _ref("candidate_ref", self.candidate_ref, "sdf-candidate:")
        _ref("source_proposal_ref", self.source_proposal_ref)
        _ref("work_package_ref", self.work_package_ref, "research-work-package:")
        _utc("created_at", self.created_at)
        if isinstance(self.depth, bool) or not isinstance(self.depth, int) or self.depth < 0:
            raise SDFContractError("depth must be a non-negative integer")
        if self.parent_candidate_ref is not None:
            _ref("parent_candidate_ref", self.parent_candidate_ref, "sdf-candidate:")
            if self.parent_candidate_ref == self.candidate_ref:
                raise SDFContractError("candidate cannot be its own parent")
            if self.depth == 0:
                raise SDFContractError("a root candidate cannot have a parent")
        elif self.depth != 0:
            raise SDFContractError("a non-root candidate must identify its parent")
        plans = tuple(self.plans)
        if not plans or not all(isinstance(item, SpecialistTaskPlan) for item in plans):
            raise SDFContractError("plans must contain SpecialistTaskPlan values")
        plan_refs = tuple(item.plan_ref for item in plans)
        if len(plan_refs) != len(set(plan_refs)):
            raise SDFContractError("plan references must be unique within a candidate")
        object.__setattr__(self, "plans", plans)
        _text("rationale", self.rationale)
        object.__setattr__(self, "context_refs", _unique_refs("context_refs", self.context_refs))
        object.__setattr__(self, "evidence_refs", _unique_refs("evidence_refs", self.evidence_refs))


@dataclass(frozen=True, slots=True)
class SDFMetricScore:
    """One normalized objective score with explicit direction and provenance."""

    schema: str
    dimension_ref: str
    value: float
    direction: Literal["maximize", "minimize"]
    confidence: float
    assessor_ref: str
    method_ref: str
    assessed_at: str
    evidence_refs: tuple[str, ...]
    rationale: str

    def __post_init__(self) -> None:
        if self.schema != SDF_SCORE_SCHEMA:
            raise SDFContractError("unsupported SDF metric score schema")
        _ref("dimension_ref", self.dimension_ref, "sdf-dimension:")
        for name, value in (("value", self.value), ("confidence", self.confidence)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or not 0.0 <= value <= 1.0:
                raise SDFContractError(f"{name} must be finite and between 0 and 1")
        if self.direction not in _SCORE_DIRECTIONS:
            raise SDFContractError("unsupported score direction")
        _ref("assessor_ref", self.assessor_ref)
        _ref("method_ref", self.method_ref)
        _utc("assessed_at", self.assessed_at)
        object.__setattr__(self, "evidence_refs", _unique_refs("evidence_refs", self.evidence_refs))
        _text("rationale", self.rationale)


@dataclass(frozen=True, slots=True)
class SDFCandidateAssessment:
    """Comparable multidimensional assessment; never an opaque aggregate score."""

    schema: str
    assessment_ref: str
    candidate_ref: str
    assessed_at: str
    scores: tuple[SDFMetricScore, ...]
    evidence_refs: tuple[str, ...]
    summary: str
    model_call_count: int = 0
    tool_call_count: int = 0

    def __post_init__(self) -> None:
        if self.schema != SDF_ASSESSMENT_SCHEMA:
            raise SDFContractError("unsupported SDF assessment schema")
        _ref("assessment_ref", self.assessment_ref, "sdf-assessment:")
        _ref("candidate_ref", self.candidate_ref, "sdf-candidate:")
        _utc("assessed_at", self.assessed_at)
        scores = tuple(self.scores)
        if not scores or not all(isinstance(item, SDFMetricScore) for item in scores):
            raise SDFContractError("scores must contain SDFMetricScore values")
        dimensions = tuple(item.dimension_ref for item in scores)
        if len(dimensions) != len(set(dimensions)):
            raise SDFContractError("one assessment must contain one score per dimension")
        directions: dict[str, str] = {}
        for score in scores:
            previous = directions.setdefault(score.dimension_ref, score.direction)
            if previous != score.direction:
                raise SDFContractError("a score dimension cannot change direction")
        object.__setattr__(self, "scores", scores)
        object.__setattr__(self, "evidence_refs", _unique_refs("evidence_refs", self.evidence_refs))
        _text("summary", self.summary)
        for name in ("model_call_count", "tool_call_count"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise SDFContractError(f"{name} must be a non-negative integer")


@dataclass(frozen=True, slots=True)
class SDFConsultation:
    """Provenanced response from one laboratory or specialist consultation."""

    schema: str
    consultation_ref: str
    candidate_ref: str
    source_ref: str
    source_kind: Literal["laboratory", "specialist"]
    received_at: str
    method_ref: str
    recommendation: str
    constraints: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    scores: tuple[SDFMetricScore, ...] = ()

    def __post_init__(self) -> None:
        if self.schema != SDF_CONSULTATION_SCHEMA:
            raise SDFContractError("unsupported SDF consultation schema")
        _ref("consultation_ref", self.consultation_ref, "sdf-consultation:")
        _ref("candidate_ref", self.candidate_ref, "sdf-candidate:")
        _ref("source_ref", self.source_ref, "laboratory:" if self.source_kind == "laboratory" else "specialist:")
        if self.source_kind not in {"laboratory", "specialist"}:
            raise SDFContractError("source_kind must be laboratory or specialist")
        _utc("received_at", self.received_at)
        _ref("method_ref", self.method_ref)
        _text("recommendation", self.recommendation)
        constraints = tuple(self.constraints)
        for item in constraints:
            _text("constraint", item)
        object.__setattr__(self, "constraints", constraints)
        object.__setattr__(self, "evidence_refs", _unique_refs("evidence_refs", self.evidence_refs))
        scores = tuple(self.scores)
        if not all(isinstance(item, SDFMetricScore) for item in scores):
            raise SDFContractError("scores must contain SDFMetricScore values")
        object.__setattr__(self, "scores", scores)


@dataclass(frozen=True, slots=True)
class SDFSearchBudget:
    """Hard limits for the SDF pre-admission exploration only."""

    schema: str
    max_candidates: int
    max_depth: int
    max_model_calls: int
    max_consultations: int
    max_tool_calls: int

    def __post_init__(self) -> None:
        if self.schema != SDF_SEARCH_BUDGET_SCHEMA:
            raise SDFContractError("unsupported SDF search budget schema")
        _positive_int("max_candidates", self.max_candidates, 10_000)
        _positive_int("max_depth", self.max_depth, 128)
        _positive_int("max_model_calls", self.max_model_calls, 100_000)
        _positive_int("max_consultations", self.max_consultations, 100_000)
        _positive_int("max_tool_calls", self.max_tool_calls, 100_000)


@dataclass(frozen=True, slots=True)
class SDFSearchReport:
    """Auditable outcome of one bounded pre-admission search."""

    schema: str
    report_ref: str
    source_proposal_ref: str
    scientist_ref: str
    started_at: str
    finished_at: str
    candidate_refs: tuple[str, ...]
    assessment_refs: tuple[str, ...]
    consultation_refs: tuple[str, ...]
    pareto_candidate_refs: tuple[str, ...]
    model_calls_used: int
    consultations_used: int
    tool_calls_used: int
    stop_reason: Literal["frontier_exhausted", "candidate_budget", "depth_budget", "model_budget", "tool_budget", "consultation_budget"]

    def __post_init__(self) -> None:
        if self.schema != SDF_SEARCH_REPORT_SCHEMA:
            raise SDFContractError("unsupported SDF search report schema")
        _ref("report_ref", self.report_ref, "sdf-search-report:")
        _ref("source_proposal_ref", self.source_proposal_ref)
        _ref("scientist_ref", self.scientist_ref, "research-scientist:")
        _utc("started_at", self.started_at)
        _utc("finished_at", self.finished_at)
        for name in ("candidate_refs", "assessment_refs", "consultation_refs", "pareto_candidate_refs"):
            object.__setattr__(self, name, _unique_refs(name, getattr(self, name)))
        if not self.candidate_refs or not self.assessment_refs or not self.pareto_candidate_refs:
            raise SDFContractError("search report must retain candidates, assessments and a Pareto frontier")
        if not set(self.pareto_candidate_refs).issubset(self.candidate_refs):
            raise SDFContractError("Pareto frontier must refer to evaluated candidates")
        for name in ("model_calls_used", "consultations_used", "tool_calls_used"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise SDFContractError(f"{name} must be a non-negative integer")
        if self.stop_reason not in _STOP_REASONS:
            raise SDFContractError("unsupported SDF stop reason")


__all__ = (
    "SDF_ASSESSMENT_SCHEMA",
    "SDF_CANDIDATE_SCHEMA",
    "SDF_CONSULTATION_SCHEMA",
    "SDF_SEARCH_BUDGET_SCHEMA",
    "SDF_SEARCH_REPORT_SCHEMA",
    "SDF_SCORE_SCHEMA",
    "SDFCandidateAssessment",
    "SDFConsultation",
    "SDFContractError",
    "SDFMetricScore",
    "SDFPlanCandidate",
    "SDFSearchBudget",
    "SDFSearchReport",
)
