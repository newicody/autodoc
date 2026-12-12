"""Deterministic probabilistic portfolio policy consumed by Scheduler admission.

This module ranks existing Scheduler task candidates. It creates no tasks,
launches no solvers, persists nothing and owns no queue or resource manager.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, replace

from contracts.research_planning import ResearchProbabilityAssessment
from kernel.scheduler_task_admission import SchedulerTaskAdmissionCandidate

_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")
POLICY_SCHEMA = "missipy.research.portfolio_policy.v1"
PLAN_SCHEMA = "missipy.research.portfolio_plan.v1"


class ResearchPortfolioPolicyError(ValueError):
    """Raised when a probabilistic portfolio cannot be evaluated safely."""


@dataclass(frozen=True, slots=True)
class ResearchPortfolioPolicy:
    """Bounded policy weights; Scheduler remains the decision authority."""

    policy_ref: str
    exploitation_weight: float = 1.0
    exploration_weight: float = 1.0
    uncertainty_weight: float = 0.35
    novelty_weight: float = 0.35
    diversity_weight: float = 0.30
    low_probability_weight: float = 0.20
    exploration_weight_floor: float = 0.10
    maximum_priority_adjustment: int = 10

    def __post_init__(self) -> None:
        _typed_ref("policy_ref", self.policy_ref, "research-policy:")
        for name in (
            "exploitation_weight",
            "exploration_weight",
            "uncertainty_weight",
            "novelty_weight",
            "diversity_weight",
            "low_probability_weight",
        ):
            value = getattr(self, name)
            _finite(name, value)
            if value < 0:
                raise ResearchPortfolioPolicyError(f"{name} must be non-negative")
        _probability("exploration_weight_floor", self.exploration_weight_floor)
        if (
            isinstance(self.maximum_priority_adjustment, bool)
            or not isinstance(self.maximum_priority_adjustment, int)
            or not 0 <= self.maximum_priority_adjustment <= 50
        ):
            raise ResearchPortfolioPolicyError(
                "maximum_priority_adjustment must be between 0 and 50"
            )

    def evaluate(
        self,
        *,
        assessments: tuple[ResearchProbabilityAssessment, ...],
        evaluated_at: str,
        available_resource_fraction: float,
    ) -> ResearchPortfolioPlan:
        _utc("evaluated_at", evaluated_at)
        _probability("available_resource_fraction", available_resource_fraction)
        values = tuple(assessments)
        if not values:
            raise ResearchPortfolioPolicyError("assessments must not be empty")
        if not all(isinstance(item, ResearchProbabilityAssessment) for item in values):
            raise TypeError("assessments must contain ResearchProbabilityAssessment")
        if len({item.task_ref for item in values}) != len(values):
            raise ResearchPortfolioPolicyError(
                "one assessment per task_ref is required"
            )
        package_refs = {item.work_package_ref for item in values}
        revisions = {item.ticket_revision_id for item in values}
        calibration_refs = {item.calibration_ref for item in values}
        utility_contract_refs = {item.utility_contract_ref for item in values}
        cost_units = {item.resource_cost_unit for item in values}
        interval_coverages = {item.interval_coverage for item in values}
        if len(package_refs) != 1 or len(revisions) != 1:
            raise ResearchPortfolioPolicyError(
                "one portfolio must target one work package revision"
            )
        if (
            len(calibration_refs) != 1
            or len(utility_contract_refs) != 1
            or len(cost_units) != 1
            or len(interval_coverages) != 1
        ):
            raise ResearchPortfolioPolicyError(
                "portfolio assessments must share calibration, utility contract, "
                "cost unit and interval coverage"
            )

        resource_multiplier = self.exploration_weight_floor + (
            1.0 - self.exploration_weight_floor
        ) * available_resource_fraction
        raw_scores: list[tuple[ResearchProbabilityAssessment, float, float]] = []
        for item in values:
            cost = max(item.estimated_resource_cost, 1e-9)
            exploitation = item.expected_utility / cost
            low_probability_novelty = (
                (1.0 - item.posterior_probability)
                * max(item.novelty, item.diversity_contribution)
            )
            exploration = (
                self.uncertainty_weight * item.uncertainty
                + self.novelty_weight * item.novelty
                + self.diversity_weight * item.diversity_contribution
                + self.low_probability_weight * low_probability_novelty
            )
            raw_scores.append((item, exploitation, exploration))

        exploitation_values = tuple(item[1] for item in raw_scores)
        exploration_values = tuple(item[2] for item in raw_scores)
        exploitation_min = min(exploitation_values)
        exploitation_max = max(exploitation_values)
        exploration_min = min(exploration_values)
        exploration_max = max(exploration_values)
        contributions: list[
            tuple[ResearchProbabilityAssessment, float, float, float]
        ] = []
        for assessment, exploitation_raw, exploration_raw in raw_scores:
            exploitation = _normalize(
                exploitation_raw, exploitation_min, exploitation_max
            )
            exploration = _normalize(
                exploration_raw, exploration_min, exploration_max
            )
            exploitation_contribution = self.exploitation_weight * exploitation
            exploration_contribution = (
                self.exploration_weight * resource_multiplier * exploration
            )
            combined = exploitation_contribution + exploration_contribution
            contributions.append(
                (
                    assessment,
                    exploitation_contribution,
                    exploration_contribution,
                    combined,
                )
            )

        minimum = min(item[3] for item in contributions)
        maximum = max(item[3] for item in contributions)
        span = maximum - minimum
        recommendations: list[ResearchPortfolioRecommendation] = []
        for assessment, exploitation, exploration, combined in contributions:
            normalized = 0.5 if span <= 1e-12 else (combined - minimum) / span
            adjustment = round(
                (normalized * 2.0 - 1.0) * self.maximum_priority_adjustment
            )
            # At full idle capacity, Scheduler can sustain both strategies:
            # the task recommendation describes a balanced portfolio, while
            # the individual priority adjustment still ranks its candidates.
            mode = (
                "balanced"
                if available_resource_fraction == 1.0
                else "explore"
                if exploration > exploitation
                else "exploit"
                if exploitation > exploration
                else "balanced"
            )
            recommendations.append(
                ResearchPortfolioRecommendation(
                    task_ref=assessment.task_ref,
                    assessment_ref=assessment.assessment_ref,
                    exploitation_score=exploitation,
                    exploration_score=exploration,
                    combined_score=combined,
                    priority_adjustment=adjustment,
                    mode=mode,
                )
            )
        ordered = tuple(
            sorted(
                recommendations,
                key=lambda item: (-item.priority_adjustment, item.task_ref),
            )
        )
        return ResearchPortfolioPlan.create(
            policy_ref=self.policy_ref,
            work_package_ref=next(iter(package_refs)),
            ticket_revision_id=next(iter(revisions)),
            calibration_ref=next(iter(calibration_refs)),
            interval_coverage=next(iter(interval_coverages)),
            utility_contract_ref=next(iter(utility_contract_refs)),
            resource_cost_unit=next(iter(cost_units)),
            evaluated_at=evaluated_at,
            available_resource_fraction=available_resource_fraction,
            exploration_weight_floor=self.exploration_weight_floor,
            recommendations=ordered,
        )


@dataclass(frozen=True, slots=True)
class ResearchPortfolioRecommendation:
    """One bounded priority hint for an already existing Scheduler task."""

    task_ref: str
    assessment_ref: str
    exploitation_score: float
    exploration_score: float
    combined_score: float
    priority_adjustment: int
    mode: str

    def __post_init__(self) -> None:
        _typed_ref("task_ref", self.task_ref, "scheduler-task:")
        _typed_ref("assessment_ref", self.assessment_ref, "research-probability:")
        for name in ("exploitation_score", "exploration_score", "combined_score"):
            _finite(name, getattr(self, name))
        if (
            isinstance(self.priority_adjustment, bool)
            or not isinstance(self.priority_adjustment, int)
            or not -50 <= self.priority_adjustment <= 50
        ):
            raise ResearchPortfolioPolicyError("priority_adjustment is out of range")
        if self.mode not in {"explore", "exploit", "balanced"}:
            raise ResearchPortfolioPolicyError("unsupported recommendation mode")

    def to_mapping(self) -> dict[str, object]:
        return {
            "task_ref": self.task_ref,
            "assessment_ref": self.assessment_ref,
            "exploitation_score": self.exploitation_score,
            "exploration_score": self.exploration_score,
            "combined_score": self.combined_score,
            "priority_adjustment": self.priority_adjustment,
            "mode": self.mode,
        }


@dataclass(frozen=True, slots=True)
class ResearchPortfolioPlan:
    """Immutable, auditable recommendations for one work-package revision."""

    schema: str
    plan_ref: str
    policy_ref: str
    work_package_ref: str
    ticket_revision_id: str
    calibration_ref: str
    interval_coverage: float
    utility_contract_ref: str
    resource_cost_unit: str
    evaluated_at: str
    available_resource_fraction: float
    exploration_weight_floor: float
    recommendations: tuple[ResearchPortfolioRecommendation, ...]
    plan_digest: str

    def __post_init__(self) -> None:
        if self.schema != PLAN_SCHEMA:
            raise ResearchPortfolioPolicyError("unsupported portfolio plan schema")
        _typed_ref("plan_ref", self.plan_ref, "research-portfolio-plan:")
        _typed_ref("policy_ref", self.policy_ref, "research-policy:")
        _typed_ref("work_package_ref", self.work_package_ref, "research-work-package:")
        _text("ticket_revision_id", self.ticket_revision_id)
        _typed_ref("calibration_ref", self.calibration_ref, "research-calibration:")
        _probability("interval_coverage", self.interval_coverage)
        if not 0.0 < self.interval_coverage < 1.0:
            raise ResearchPortfolioPolicyError(
                "interval_coverage must be strictly between 0 and 1"
            )
        _typed_ref("utility_contract_ref", self.utility_contract_ref, "contract:")
        _text("resource_cost_unit", self.resource_cost_unit)
        _utc("evaluated_at", self.evaluated_at)
        _probability("available_resource_fraction", self.available_resource_fraction)
        _probability("exploration_weight_floor", self.exploration_weight_floor)
        values = tuple(self.recommendations)
        if not values or len({item.task_ref for item in values}) != len(values):
            raise ResearchPortfolioPolicyError(
                "recommendations must be non-empty with unique task refs"
            )
        object.__setattr__(self, "recommendations", values)
        _digest("plan_digest", self.plan_digest)
        expected = _plan_digest(
            policy_ref=self.policy_ref,
            work_package_ref=self.work_package_ref,
            ticket_revision_id=self.ticket_revision_id,
            calibration_ref=self.calibration_ref,
            interval_coverage=self.interval_coverage,
            utility_contract_ref=self.utility_contract_ref,
            resource_cost_unit=self.resource_cost_unit,
            evaluated_at=self.evaluated_at,
            available_resource_fraction=self.available_resource_fraction,
            exploration_weight_floor=self.exploration_weight_floor,
            recommendations=values,
        )
        if self.plan_digest != expected:
            raise ResearchPortfolioPolicyError("plan_digest mismatch")
        if self.plan_ref != f"research-portfolio-plan:{expected[:24]}":
            raise ResearchPortfolioPolicyError("plan_ref mismatch")

    @classmethod
    def create(
        cls,
        *,
        policy_ref: str,
        work_package_ref: str,
        ticket_revision_id: str,
        calibration_ref: str,
        interval_coverage: float,
        utility_contract_ref: str,
        resource_cost_unit: str,
        evaluated_at: str,
        available_resource_fraction: float,
        exploration_weight_floor: float,
        recommendations: tuple[ResearchPortfolioRecommendation, ...],
    ) -> ResearchPortfolioPlan:
        digest = _plan_digest(
            policy_ref=policy_ref,
            work_package_ref=work_package_ref,
            ticket_revision_id=ticket_revision_id,
            calibration_ref=calibration_ref,
            interval_coverage=interval_coverage,
            utility_contract_ref=utility_contract_ref,
            resource_cost_unit=resource_cost_unit,
            evaluated_at=evaluated_at,
            available_resource_fraction=available_resource_fraction,
            exploration_weight_floor=exploration_weight_floor,
            recommendations=recommendations,
        )
        return cls(
            schema=PLAN_SCHEMA,
            plan_ref=f"research-portfolio-plan:{digest[:24]}",
            policy_ref=policy_ref,
            work_package_ref=work_package_ref,
            ticket_revision_id=ticket_revision_id,
            calibration_ref=calibration_ref,
            interval_coverage=interval_coverage,
            utility_contract_ref=utility_contract_ref,
            resource_cost_unit=resource_cost_unit,
            evaluated_at=evaluated_at,
            available_resource_fraction=available_resource_fraction,
            exploration_weight_floor=exploration_weight_floor,
            recommendations=recommendations,
            plan_digest=digest,
        )

    def recommendation_for(self, task_ref: str) -> ResearchPortfolioRecommendation:
        for item in self.recommendations:
            if item.task_ref == task_ref:
                return item
        raise ResearchPortfolioPolicyError(f"task not present in plan: {task_ref}")

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "plan_ref": self.plan_ref,
            "policy_ref": self.policy_ref,
            "work_package_ref": self.work_package_ref,
            "ticket_revision_id": self.ticket_revision_id,
            "calibration_ref": self.calibration_ref,
            "interval_coverage": self.interval_coverage,
            "utility_contract_ref": self.utility_contract_ref,
            "resource_cost_unit": self.resource_cost_unit,
            "evaluated_at": self.evaluated_at,
            "available_resource_fraction": self.available_resource_fraction,
            "exploration_weight_floor": self.exploration_weight_floor,
            "recommendations": [item.to_mapping() for item in self.recommendations],
            "plan_digest": self.plan_digest,
            "scheduler_admission_decided": False,
        }


def apply_research_recommendation(
    candidate: SchedulerTaskAdmissionCandidate,
    plan: ResearchPortfolioPlan,
    recommendation: ResearchPortfolioRecommendation,
) -> SchedulerTaskAdmissionCandidate:
    """Attach one plan-bound policy hint to an existing admission candidate."""

    if not isinstance(candidate, SchedulerTaskAdmissionCandidate):
        raise TypeError("candidate must be SchedulerTaskAdmissionCandidate")
    if not isinstance(plan, ResearchPortfolioPlan):
        raise TypeError("plan must be ResearchPortfolioPlan")
    if not isinstance(recommendation, ResearchPortfolioRecommendation):
        raise TypeError("recommendation must be ResearchPortfolioRecommendation")
    if candidate.task.task_ref != recommendation.task_ref:
        raise ResearchPortfolioPolicyError(
            "recommendation task_ref does not match admission candidate"
        )
    if plan.recommendation_for(candidate.task.task_ref) != recommendation:
        raise ResearchPortfolioPolicyError(
            "recommendation does not belong to the supplied portfolio plan"
        )
    return replace(
        candidate,
        research_priority_adjustment=recommendation.priority_adjustment,
        research_assessment_ref=recommendation.assessment_ref,
        research_portfolio_plan_ref=plan.plan_ref,
    )


def _normalize(value: float, minimum: float, maximum: float) -> float:
    if maximum - minimum <= 1e-12:
        return 0.5
    return (value - minimum) / (maximum - minimum)


def _plan_digest(
    *,
    policy_ref: str,
    work_package_ref: str,
    ticket_revision_id: str,
    calibration_ref: str,
    interval_coverage: float,
    utility_contract_ref: str,
    resource_cost_unit: str,
    evaluated_at: str,
    available_resource_fraction: float,
    exploration_weight_floor: float,
    recommendations: tuple[ResearchPortfolioRecommendation, ...],
) -> str:
    payload = {
        "schema": PLAN_SCHEMA,
        "policy_ref": policy_ref,
        "work_package_ref": work_package_ref,
        "ticket_revision_id": ticket_revision_id,
        "calibration_ref": calibration_ref,
        "interval_coverage": interval_coverage,
        "utility_contract_ref": utility_contract_ref,
        "resource_cost_unit": resource_cost_unit,
        "evaluated_at": evaluated_at,
        "available_resource_fraction": available_resource_fraction,
        "exploration_weight_floor": exploration_weight_floor,
        "recommendations": [item.to_mapping() for item in recommendations],
    }
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _typed_ref(name: str, value: str, prefix: str) -> None:
    if (
        not isinstance(value, str)
        or not value.startswith(prefix)
        or not _TYPED_REF_RE.fullmatch(value)
    ):
        raise ResearchPortfolioPolicyError(f"{name} must be a typed {prefix} reference")


def _text(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ResearchPortfolioPolicyError(f"{name} must not be empty")


def _finite(name: str, value: float) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ResearchPortfolioPolicyError(f"{name} must be finite")


def _probability(name: str, value: float) -> None:
    _finite(name, value)
    if not 0.0 <= value <= 1.0:
        raise ResearchPortfolioPolicyError(f"{name} must be between 0 and 1")


def _utc(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.endswith(("Z", "+00:00")):
        raise ResearchPortfolioPolicyError(f"{name} must be explicit UTC")


def _digest(name: str, value: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ResearchPortfolioPolicyError(f"{name} must be a SHA-256 digest")


__all__ = (
    "ResearchPortfolioPlan",
    "ResearchPortfolioPolicy",
    "ResearchPortfolioPolicyError",
    "ResearchPortfolioRecommendation",
    "apply_research_recommendation",
)
