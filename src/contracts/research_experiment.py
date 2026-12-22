"""Immutable scientific experiment, solver-run, sample-batch and metric contracts.

These contracts bind observations to existing Scheduler task/attempt identities.
They perform no persistence, scheduling, EventBus publication or solver execution.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from enum import Enum
from typing import TypeAlias

_SHA256_RE = re.compile(r"^(?:sha256:)?[0-9a-f]{64}$")
_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\\s].*$")


class ResearchExperimentContractError(ValueError):
    """Raised when a research observation violates its immutable contract."""


class ResearchOutcome(str, Enum):
    """Normalized outcome; non-optimal and failed results remain first-class."""

    OPTIMAL = "optimal"
    FEASIBLE_NONOPTIMAL = "feasible_nonoptimal"
    NONOPTIMAL = "nonoptimal"
    DOMINATED = "dominated"
    INFEASIBLE = "infeasible"
    FAILED = "failed"
    INTERRUPTED = "interrupted"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"
    UNKNOWN = "unknown"


class MetricDirection(str, Enum):
    """Meaning of an objective/measurement direction."""

    MINIMIZE = "minimize"
    MAXIMIZE = "maximize"
    NEUTRAL = "neutral"


NumericValue: TypeAlias = int | float


def _typed_ref(name: str, value: str, prefix: str) -> None:
    if (
        not isinstance(value, str)
        or not value.startswith(prefix)
        or not _TYPED_REF_RE.fullmatch(value)
    ):
        raise ResearchExperimentContractError(
            f"{name} must be a typed {prefix} reference"
        )


def _digest(name: str, value: str) -> None:
    if not isinstance(value, str):
        raise ResearchExperimentContractError(f"{name} must be a SHA-256 digest")
    normalized = value.removeprefix("sha256:")
    if not _SHA256_RE.fullmatch(normalized):
        raise ResearchExperimentContractError(f"{name} must be a SHA-256 digest")


def _utc(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.endswith(("Z", "+00:00")):
        raise ResearchExperimentContractError(f"{name} must be an explicit UTC timestamp")


def _nonnegative(name: str, value: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ResearchExperimentContractError(f"{name} must be a non-negative integer")


def _finite(name: str, value: NumericValue | None) -> None:
    if value is not None and (
        isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
    ):
        raise ResearchExperimentContractError(f"{name} must be a finite number or None")


@dataclass(frozen=True, slots=True)
class ResearchMetric:
    """One typed metric with its population and source-batch provenance."""

    metric_ref: str
    experiment_ref: str
    solver_run_ref: str
    name: str
    value: NumericValue
    unit: str
    direction: MetricDirection
    aggregation: str
    population_count: int
    sample_batch_refs: tuple[str, ...]
    measured_at: str

    def __post_init__(self) -> None:
        _typed_ref("metric_ref", self.metric_ref, "research-metric:")
        _typed_ref("experiment_ref", self.experiment_ref, "research-experiment:")
        _typed_ref("solver_run_ref", self.solver_run_ref, "solver-run:")
        for name in ("name", "unit", "aggregation"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ResearchExperimentContractError(f"{name} must not be empty")
        _finite("value", self.value)
        _nonnegative("population_count", self.population_count)
        refs = tuple(self.sample_batch_refs)
        for ref in refs:
            _typed_ref("sample_batch_refs item", ref, "sample-batch:")
        if len(set(refs)) != len(refs):
            raise ResearchExperimentContractError("sample_batch_refs must be unique")
        object.__setattr__(self, "sample_batch_refs", refs)
        _utc("measured_at", self.measured_at)

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.metric.v1",
            "metric_ref": self.metric_ref,
            "experiment_ref": self.experiment_ref,
            "solver_run_ref": self.solver_run_ref,
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "direction": self.direction.value,
            "aggregation": self.aggregation,
            "population_count": self.population_count,
            "sample_batch_refs": list(self.sample_batch_refs),
            "measured_at": self.measured_at,
        }


@dataclass(frozen=True, slots=True)
class ResearchSampleBatch:
    """A bounded sample partition stored as a referenced binary artifact."""

    batch_ref: str
    experiment_ref: str
    task_ref: str
    attempt_ref: str
    solver_run_ref: str
    context_digest: str
    first_sample_index: int
    requested_count: int
    generated_count: int
    evaluated_count: int
    valid_count: int
    rejected_count: int
    interesting_count: int
    artifact_ref: str
    content_digest: str
    byte_size: int
    dtype: str
    shape: tuple[int, ...]
    created_at: str
    complete: bool = True

    def __post_init__(self) -> None:
        _typed_ref("batch_ref", self.batch_ref, "sample-batch:")
        _typed_ref("experiment_ref", self.experiment_ref, "research-experiment:")
        _typed_ref("task_ref", self.task_ref, "scheduler-task:")
        _typed_ref("attempt_ref", self.attempt_ref, "scheduler-attempt:")
        _typed_ref("solver_run_ref", self.solver_run_ref, "solver-run:")
        _typed_ref("artifact_ref", self.artifact_ref, "data-handle:")
        _digest("context_digest", self.context_digest)
        _digest("content_digest", self.content_digest)
        for name in (
            "first_sample_index", "requested_count", "generated_count",
            "evaluated_count", "valid_count", "rejected_count",
            "interesting_count", "byte_size",
        ):
            _nonnegative(name, getattr(self, name))
        if self.generated_count > self.requested_count:
            raise ResearchExperimentContractError("generated_count exceeds requested_count")
        if self.evaluated_count > self.generated_count:
            raise ResearchExperimentContractError("evaluated_count exceeds generated_count")
        if self.valid_count + self.rejected_count > self.evaluated_count:
            raise ResearchExperimentContractError(
                "valid_count + rejected_count exceeds evaluated_count"
            )
        if self.interesting_count > self.valid_count:
            raise ResearchExperimentContractError("interesting_count exceeds valid_count")
        if not isinstance(self.dtype, str) or not self.dtype.strip():
            raise ResearchExperimentContractError("dtype must not be empty")
        shape = tuple(self.shape)
        if any(isinstance(size, bool) or not isinstance(size, int) or size <= 0 for size in shape):
            raise ResearchExperimentContractError("shape dimensions must be positive integers")
        object.__setattr__(self, "shape", shape)
        if not isinstance(self.complete, bool):
            raise ResearchExperimentContractError("complete must be boolean")
        _utc("created_at", self.created_at)

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.sample_batch.v1",
            "batch_ref": self.batch_ref,
            "experiment_ref": self.experiment_ref,
            "task_ref": self.task_ref,
            "attempt_ref": self.attempt_ref,
            "solver_run_ref": self.solver_run_ref,
            "context_digest": self.context_digest,
            "first_sample_index": self.first_sample_index,
            "requested_count": self.requested_count,
            "generated_count": self.generated_count,
            "evaluated_count": self.evaluated_count,
            "valid_count": self.valid_count,
            "rejected_count": self.rejected_count,
            "interesting_count": self.interesting_count,
            "artifact_ref": self.artifact_ref,
            "content_digest": self.content_digest,
            "byte_size": self.byte_size,
            "dtype": self.dtype,
            "shape": list(self.shape),
            "created_at": self.created_at,
            "complete": self.complete,
            "raw_data_embedded": False,
        }


@dataclass(frozen=True, slots=True)
class ResearchSolverRun:
    """One backend execution bound to a Scheduler task and attempt."""

    solver_run_ref: str
    experiment_ref: str
    task_ref: str
    attempt_ref: str
    solver_ref: str
    solver_version: str
    input_digest: str
    parameter_digest: str
    context_digest: str
    outcome: ResearchOutcome
    started_at: str
    finished_at: str | None = None
    seed: int | None = None
    objective_value: NumericValue | None = None
    feasible: bool | None = None
    sample_batch_refs: tuple[str, ...] = ()
    metric_refs: tuple[str, ...] = ()
    result_artifact_refs: tuple[str, ...] = ()
    checkpoint_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _typed_ref("solver_run_ref", self.solver_run_ref, "solver-run:")
        _typed_ref("experiment_ref", self.experiment_ref, "research-experiment:")
        _typed_ref("task_ref", self.task_ref, "scheduler-task:")
        _typed_ref("attempt_ref", self.attempt_ref, "scheduler-attempt:")
        _typed_ref("solver_ref", self.solver_ref, "solver:")
        for name in ("solver_version",):
            if not isinstance(getattr(self, name), str) or not getattr(self, name).strip():
                raise ResearchExperimentContractError(f"{name} must not be empty")
        for name in ("input_digest", "parameter_digest", "context_digest"):
            _digest(name, getattr(self, name))
        if not isinstance(self.outcome, ResearchOutcome):
            raise ResearchExperimentContractError("outcome must be a ResearchOutcome")
        _utc("started_at", self.started_at)
        if self.finished_at is not None:
            _utc("finished_at", self.finished_at)
        if self.seed is not None:
            _nonnegative("seed", self.seed)
        _finite("objective_value", self.objective_value)
        if self.feasible is not None and not isinstance(self.feasible, bool):
            raise ResearchExperimentContractError("feasible must be boolean or None")
        for field_name, prefix in (
            ("sample_batch_refs", "sample-batch:"),
            ("metric_refs", "research-metric:"),
            ("result_artifact_refs", "data-handle:"),
            ("checkpoint_refs", "research-checkpoint:"),
        ):
            refs = tuple(getattr(self, field_name))
            for ref in refs:
                _typed_ref(f"{field_name} item", ref, prefix)
            if len(set(refs)) != len(refs):
                raise ResearchExperimentContractError(f"{field_name} must be unique")
            object.__setattr__(self, field_name, refs)

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.solver_run.v1",
            "solver_run_ref": self.solver_run_ref,
            "experiment_ref": self.experiment_ref,
            "task_ref": self.task_ref,
            "attempt_ref": self.attempt_ref,
            "solver_ref": self.solver_ref,
            "solver_version": self.solver_version,
            "input_digest": self.input_digest,
            "parameter_digest": self.parameter_digest,
            "context_digest": self.context_digest,
            "outcome": self.outcome.value,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "seed": self.seed,
            "objective_value": self.objective_value,
            "feasible": self.feasible,
            "sample_batch_refs": list(self.sample_batch_refs),
            "metric_refs": list(self.metric_refs),
            "result_artifact_refs": list(self.result_artifact_refs),
            "checkpoint_refs": list(self.checkpoint_refs),
            "all_outcomes_retained": True,
        }
