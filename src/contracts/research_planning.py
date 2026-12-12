"""Research-project bindings and probabilistic evidence for Scheduler tasks.

The contracts connect laboratory-owned projects and hypotheses to the existing
Scheduler task/attempt identities. They do not schedule, persist or score work.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")
_SHA256_RE = re.compile(r"^(?:sha256:)?[0-9a-f]{64}$")


class ResearchPlanningContractError(ValueError):
    """Raised when a research planning contract is inconsistent."""


def _typed_ref(name: str, value: str, prefix: str) -> None:
    if (
        not isinstance(value, str)
        or not value.startswith(prefix)
        or not _TYPED_REF_RE.fullmatch(value)
    ):
        raise ResearchPlanningContractError(
            f"{name} must be a typed {prefix} reference"
        )


def _digest(name: str, value: str) -> None:
    if not isinstance(value, str) or not _SHA256_RE.fullmatch(
        value.removeprefix("sha256:")
    ):
        raise ResearchPlanningContractError(f"{name} must be a SHA-256 digest")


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
    """Bind one laboratory project work item to an existing Scheduler task.

    An attempt reference is optional while the task is planned. Once the
    Scheduler creates an attempt, a new immutable binding records that exact
    attempt. A solver portfolio uses separate task bindings per backend/run.
    """

    binding_ref: str
    project_ref: str
    project_revision_ref: str
    laboratory_ref: str
    laboratory_component_ref: str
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
        for name, value, prefix in (
            ("binding_ref", self.binding_ref, "research-task-binding:"),
            ("project_ref", self.project_ref, "research-project:"),
            (
                "project_revision_ref",
                self.project_revision_ref,
                "research-project-revision:",
            ),
            ("laboratory_ref", self.laboratory_ref, "laboratory:"),
            ("laboratory_component_ref", self.laboratory_component_ref, "component:"),
            ("hypothesis_ref", self.hypothesis_ref, "research-hypothesis:"),
            ("experiment_ref", self.experiment_ref, "research-experiment:"),
            ("task_ref", self.task_ref, "scheduler-task:"),
            ("solver_ref", self.solver_ref, "solver:"),
            ("resource_profile_ref", self.resource_profile_ref, "resource-profile:"),
        ):
            _typed_ref(name, value, prefix)
        if self.attempt_ref is not None:
            _typed_ref("attempt_ref", self.attempt_ref, "scheduler-attempt:")
        _digest("input_digest", self.input_digest)
        _digest("context_digest", self.context_digest)
        _utc("created_at", self.created_at)

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.task_binding.v1",
            "binding_ref": self.binding_ref,
            "project_ref": self.project_ref,
            "project_revision_ref": self.project_revision_ref,
            "laboratory_ref": self.laboratory_ref,
            "laboratory_component_ref": self.laboratory_component_ref,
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
    """Evidence-backed probability and exploration signals for one hypothesis.

    This is an observation supplied to Scheduler policy, not an execution
    priority or an admission decision. Probability calibration and method
    provenance must be retained so unlike estimates are not compared blindly.
    """

    assessment_ref: str
    project_ref: str
    project_revision_ref: str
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
    estimated_resource_cost: float
    evidence_count: int
    inference_method: str
    calibration_ref: str
    source_result_refs: tuple[str, ...]
    assessed_at: str
    attempt_ref: str | None = None

    def __post_init__(self) -> None:
        for name, value, prefix in (
            ("assessment_ref", self.assessment_ref, "research-probability:"),
            ("project_ref", self.project_ref, "research-project:"),
            ("project_revision_ref", self.project_revision_ref, "research-project-revision:"),
            ("hypothesis_ref", self.hypothesis_ref, "research-hypothesis:"),
            ("task_ref", self.task_ref, "scheduler-task:"),
            ("experiment_ref", self.experiment_ref, "research-experiment:"),
            ("calibration_ref", self.calibration_ref, "research-calibration:"),
        ):
            _typed_ref(name, value, prefix)
        if self.attempt_ref is not None:
            _typed_ref("attempt_ref", self.attempt_ref, "scheduler-attempt:")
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
        if (
            not isinstance(self.inference_method, str)
            or not self.inference_method.strip()
        ):
            raise ResearchPlanningContractError("inference_method must not be empty")
        refs = tuple(self.source_result_refs)
        for ref in refs:
            _typed_ref("source_result_refs item", ref, "scheduler-task-result:")
        if len(set(refs)) != len(refs):
            raise ResearchPlanningContractError("source_result_refs must be unique")
        object.__setattr__(self, "source_result_refs", refs)
        _utc("assessed_at", self.assessed_at)

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.probability_assessment.v1",
            "assessment_ref": self.assessment_ref,
            "project_ref": self.project_ref,
            "project_revision_ref": self.project_revision_ref,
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
            "estimated_resource_cost": self.estimated_resource_cost,
            "evidence_count": self.evidence_count,
            "inference_method": self.inference_method,
            "calibration_ref": self.calibration_ref,
            "source_result_refs": list(self.source_result_refs),
            "assessed_at": self.assessed_at,
            "scheduler_decision": False,
        }
