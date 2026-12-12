"""Research-project bindings and probabilistic evidence for Scheduler tasks.

The contracts reuse the existing correlated work package and laboratory visit
identities, binding them to Scheduler tasks and attempts. They do not schedule,
persist or make admission decisions.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")
_SHA256_RE = re.compile(r"^(?:sha256:)?[0-9a-f]{64}$")


class ResearchPlanningContractError(ValueError):
    """Raised when a research planning contract is inconsistent."""


def _typed_ref(name: str, value: str, prefixes: tuple[str, ...]) -> None:
    if (
        not isinstance(value, str)
        or not _TYPED_REF_RE.fullmatch(value)
        or not value.startswith(prefixes)
    ):
        raise ResearchPlanningContractError(
            f"{name} must use one of the typed prefixes: {', '.join(prefixes)}"
        )


def _digest(name: str, value: str) -> None:
    if not isinstance(value, str) or not _SHA256_RE.fullmatch(
        value.removeprefix("sha256:")
    ):
        raise ResearchPlanningContractError(f"{name} must be a SHA-256 digest")


def _text(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ResearchPlanningContractError(f"{name} must not be empty")


def _finite(name: str, value: float) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ResearchPlanningContractError(f"{name} must be finite")


def _probability(name: str, value: float) -> None:
    _finite(name, value)
    if not 0.0 <= value <= 1.0:
        raise ResearchPlanningContractError(f"{name} must be between 0 and 1")


def _utc(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.endswith(("Z", "+00:00")):
        raise ResearchPlanningContractError(
            f"{name} must be an explicit UTC timestamp"
        )


@dataclass(frozen=True, slots=True)
class ResearchTaskBinding:
    """Bind one existing laboratory visit/work package to Scheduler work.

    The work package and visit are already produced by the laboratory path.
    An attempt reference is absent while planned and is attached in a new
    immutable binding after the Scheduler creates that exact attempt.
    """

    binding_ref: str
    work_package_ref: str
    ticket_revision_id: str
    origin_frame_id: str
    laboratory_ref: str
    visit_ref: str
    specialist_ref: str
    hypothesis_ref: str
    experiment_ref: str
    task_ref: str
    solver_ref: str
    resource_profile_ref: str
    input_digest: str
    context_digest: str
    created_at: str
    attempt_ref: str | None = None

    def __post_init__(self) -> None:
        for name, value, prefixes in (
            ("binding_ref", self.binding_ref, ("research-task-binding:",)),
            ("work_package_ref", self.work_package_ref, ("research-work-package:",)),
            ("laboratory_ref", self.laboratory_ref, ("laboratory:",)),
            ("visit_ref", self.visit_ref, ("laboratory-visit:",)),
            ("specialist_ref", self.specialist_ref, ("specialist:", "llm:")),
            ("hypothesis_ref", self.hypothesis_ref, ("research-hypothesis:",)),
            ("experiment_ref", self.experiment_ref, ("research-experiment:",)),
            ("task_ref", self.task_ref, ("scheduler-task:",)),
            ("solver_ref", self.solver_ref, ("solver:",)),
            ("resource_profile_ref", self.resource_profile_ref, ("resource-profile:",)),
        ):
            _typed_ref(name, value, prefixes)
        _text("ticket_revision_id", self.ticket_revision_id)
        _text("origin_frame_id", self.origin_frame_id)
        if self.attempt_ref is not None:
            _typed_ref("attempt_ref", self.attempt_ref, ("scheduler-attempt:",))
        _digest("input_digest", self.input_digest)
        _digest("context_digest", self.context_digest)
        _utc("created_at", self.created_at)

    @property
    def scheduler_context_refs(self) -> tuple[str, ...]:
        """References to place in SchedulerTask.context_refs at task creation."""

        return (
            self.work_package_ref,
            self.laboratory_ref,
            self.visit_ref,
            self.specialist_ref,
            self.hypothesis_ref,
            self.experiment_ref,
            self.solver_ref,
            self.resource_profile_ref,
        )

    @property
    def scheduler_evidence_refs(self) -> tuple[str, ...]:
        """Binding evidence to persist with the Scheduler task."""

        return (self.binding_ref,)

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.task_binding.v1",
            "binding_ref": self.binding_ref,
            "work_package_ref": self.work_package_ref,
            "ticket_revision_id": self.ticket_revision_id,
            "origin_frame_id": self.origin_frame_id,
            "laboratory_ref": self.laboratory_ref,
            "visit_ref": self.visit_ref,
            "specialist_ref": self.specialist_ref,
            "hypothesis_ref": self.hypothesis_ref,
            "experiment_ref": self.experiment_ref,
            "task_ref": self.task_ref,
            "attempt_ref": self.attempt_ref,
            "solver_ref": self.solver_ref,
            "resource_profile_ref": self.resource_profile_ref,
            "input_digest": self.input_digest,
            "context_digest": self.context_digest,
            "created_at": self.created_at,
        }


@dataclass(frozen=True, slots=True)
class ResearchProbabilityAssessment:
    """Evidence-backed probability signals supplied to Scheduler policy.

    This is an observation, not an execution priority or admission decision.
    Calibration, method and evidence provenance are retained so unlike
    estimates are not compared as if they shared the same probability scale.
    """

    assessment_ref: str
    work_package_ref: str
    ticket_revision_id: str
    visit_ref: str
    laboratory_ref: str
    specialist_ref: str
    hypothesis_ref: str
    task_ref: str
    experiment_ref: str
    prior_probability: float
    posterior_probability: float
    credible_interval_lower: float
    credible_interval_upper: float
    interval_coverage: float
    uncertainty: float
    novelty: float
    diversity_contribution: float
    expected_utility: float
    utility_contract_ref: str
    estimated_resource_cost: float
    resource_cost_unit: str
    evidence_count: int
    inference_method: str
    calibration_ref: str
    source_result_refs: tuple[str, ...]
    assessed_at: str
    attempt_ref: str | None = None

    def __post_init__(self) -> None:
        for name, value, prefixes in (
            ("assessment_ref", self.assessment_ref, ("research-probability:",)),
            ("work_package_ref", self.work_package_ref, ("research-work-package:",)),
            ("visit_ref", self.visit_ref, ("laboratory-visit:",)),
            ("laboratory_ref", self.laboratory_ref, ("laboratory:",)),
            ("specialist_ref", self.specialist_ref, ("specialist:", "llm:")),
            ("hypothesis_ref", self.hypothesis_ref, ("research-hypothesis:",)),
            ("task_ref", self.task_ref, ("scheduler-task:",)),
            ("experiment_ref", self.experiment_ref, ("research-experiment:",)),
            ("calibration_ref", self.calibration_ref, ("research-calibration:",)),
            ("utility_contract_ref", self.utility_contract_ref, ("contract:",)),
        ):
            _typed_ref(name, value, prefixes)
        _text("ticket_revision_id", self.ticket_revision_id)
        if self.attempt_ref is not None:
            _typed_ref("attempt_ref", self.attempt_ref, ("scheduler-attempt:",))
        for name in (
            "prior_probability",
            "posterior_probability",
            "credible_interval_lower",
            "credible_interval_upper",
            "interval_coverage",
            "uncertainty",
            "novelty",
            "diversity_contribution",
        ):
            _probability(name, getattr(self, name))
        if not 0.0 < self.interval_coverage < 1.0:
            raise ResearchPlanningContractError(
                "interval_coverage must be strictly between 0 and 1"
            )
        if self.credible_interval_lower > self.credible_interval_upper:
            raise ResearchPlanningContractError(
                "credible interval lower bound exceeds upper bound"
            )
        if not (
            self.credible_interval_lower
            <= self.posterior_probability
            <= self.credible_interval_upper
        ):
            raise ResearchPlanningContractError(
                "posterior probability must lie inside its credible interval"
            )
        _finite("expected_utility", self.expected_utility)
        _text("resource_cost_unit", self.resource_cost_unit)
        _finite("estimated_resource_cost", self.estimated_resource_cost)
        if self.estimated_resource_cost < 0:
            raise ResearchPlanningContractError(
                "estimated_resource_cost must be non-negative"
            )
        if (
            isinstance(self.evidence_count, bool)
            or not isinstance(self.evidence_count, int)
            or self.evidence_count < 0
        ):
            raise ResearchPlanningContractError(
                "evidence_count must be a non-negative integer"
            )
        _text("inference_method", self.inference_method)
        refs = tuple(self.source_result_refs)
        for ref in refs:
            _typed_ref("source_result_refs item", ref, ("scheduler-task-result:",))
        if len(set(refs)) != len(refs):
            raise ResearchPlanningContractError("source_result_refs must be unique")
        if self.evidence_count and not refs:
            raise ResearchPlanningContractError(
                "source_result_refs are required when evidence_count is positive"
            )
        object.__setattr__(self, "source_result_refs", refs)
        _utc("assessed_at", self.assessed_at)

    @property
    def scheduler_evidence_refs(self) -> tuple[str, ...]:
        """Assessment and source results suitable for task evidence_refs."""

        return (self.assessment_ref, *self.source_result_refs)

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.probability_assessment.v1",
            "assessment_ref": self.assessment_ref,
            "work_package_ref": self.work_package_ref,
            "ticket_revision_id": self.ticket_revision_id,
            "visit_ref": self.visit_ref,
            "laboratory_ref": self.laboratory_ref,
            "specialist_ref": self.specialist_ref,
            "hypothesis_ref": self.hypothesis_ref,
            "task_ref": self.task_ref,
            "attempt_ref": self.attempt_ref,
            "experiment_ref": self.experiment_ref,
            "prior_probability": self.prior_probability,
            "posterior_probability": self.posterior_probability,
            "credible_interval": [
                self.credible_interval_lower,
                self.credible_interval_upper,
            ],
            "interval_coverage": self.interval_coverage,
            "uncertainty": self.uncertainty,
            "novelty": self.novelty,
            "diversity_contribution": self.diversity_contribution,
            "expected_utility": self.expected_utility,
            "utility_contract_ref": self.utility_contract_ref,
            "estimated_resource_cost": self.estimated_resource_cost,
            "resource_cost_unit": self.resource_cost_unit,
            "evidence_count": self.evidence_count,
            "inference_method": self.inference_method,
            "calibration_ref": self.calibration_ref,
            "source_result_refs": list(self.source_result_refs),
            "assessed_at": self.assessed_at,
            "scheduler_decision": False,
        }
