from __future__ import annotations

import pytest

from contracts.research_experiment import (
    MetricDirection,
    ResearchExperimentContractError,
    ResearchMetric,
    ResearchOutcome,
    ResearchSampleBatch,
    ResearchSolverRun,
)

DIGEST = "a" * 64
UTC = "2026-12-12T12:00:00Z"


def test_solver_run_retains_nonoptimal_outcome_and_scheduler_identity() -> None:
    run = ResearchSolverRun(
        solver_run_ref="solver-run:run-1",
        experiment_ref="research-experiment:exp-1",
        task_ref="scheduler-task:task-1",
        attempt_ref="scheduler-attempt:attempt-1",
        solver_ref="solver:highs",
        solver_version="1.9.0",
        input_digest=DIGEST,
        parameter_digest=DIGEST,
        context_digest=DIGEST,
        outcome=ResearchOutcome.FEASIBLE_NONOPTIMAL,
        started_at=UTC,
        objective_value=12.5,
        feasible=True,
        seed=42,
    )

    mapping = run.to_mapping()
    assert mapping["outcome"] == "feasible_nonoptimal"
    assert mapping["all_outcomes_retained"] is True
    assert mapping["task_ref"] == "scheduler-task:task-1"


def test_sample_batch_validates_counts_and_keeps_binary_data_external() -> None:
    batch = ResearchSampleBatch(
        batch_ref="sample-batch:batch-1",
        experiment_ref="research-experiment:exp-1",
        task_ref="scheduler-task:task-1",
        attempt_ref="scheduler-attempt:attempt-1",
        solver_run_ref="solver-run:run-1",
        context_digest=DIGEST,
        first_sample_index=0,
        requested_count=100,
        generated_count=90,
        evaluated_count=80,
        valid_count=70,
        rejected_count=10,
        interesting_count=12,
        artifact_ref="data-handle:block-1",
        content_digest=DIGEST,
        byte_size=4096,
        dtype="float64",
        shape=(90, 4),
        created_at=UTC,
    )

    mapping = batch.to_mapping()
    assert mapping["shape"] == [90, 4]
    assert mapping["raw_data_embedded"] is False


def test_sample_batch_rejects_inconsistent_counts() -> None:
    with pytest.raises(ResearchExperimentContractError, match="exceeds generated_count"):
        ResearchSampleBatch(
            batch_ref="sample-batch:batch-1",
            experiment_ref="research-experiment:exp-1",
            task_ref="scheduler-task:task-1",
            attempt_ref="scheduler-attempt:attempt-1",
            solver_run_ref="solver-run:run-1",
            context_digest=DIGEST,
            first_sample_index=0,
            requested_count=10,
            generated_count=5,
            evaluated_count=6,
            valid_count=4,
            rejected_count=1,
            interesting_count=1,
            artifact_ref="data-handle:block-1",
            content_digest=DIGEST,
            byte_size=100,
            dtype="float64",
            shape=(5,),
            created_at=UTC,
        )


def test_metric_preserves_population_unit_direction_and_batch_provenance() -> None:
    metric = ResearchMetric(
        metric_ref="research-metric:mean-error",
        experiment_ref="research-experiment:exp-1",
        solver_run_ref="solver-run:run-1",
        name="mean_error",
        value=0.125,
        unit="m",
        direction=MetricDirection.MINIMIZE,
        aggregation="mean",
        population_count=70,
        sample_batch_refs=("sample-batch:batch-1",),
        measured_at=UTC,
    )

    assert metric.to_mapping()["population_count"] == 70
    assert metric.to_mapping()["direction"] == "minimize"


def test_metric_rejects_non_finite_values() -> None:
    with pytest.raises(ResearchExperimentContractError, match="finite number"):
        ResearchMetric(
            metric_ref="research-metric:bad",
            experiment_ref="research-experiment:exp-1",
            solver_run_ref="solver-run:run-1",
            name="loss",
            value=float("nan"),
            unit="1",
            direction=MetricDirection.MINIMIZE,
            aggregation="mean",
            population_count=1,
            sample_batch_refs=(),
            measured_at=UTC,
        )



def test_invalid_digest_type_is_rejected_as_contract_error() -> None:
    with pytest.raises(ResearchExperimentContractError, match="SHA-256"):
        ResearchSolverRun(
            solver_run_ref="solver-run:run-1",
            experiment_ref="research-experiment:exp-1",
            task_ref="scheduler-task:task-1",
            attempt_ref="scheduler-attempt:attempt-1",
            solver_ref="solver:highs",
            solver_version="1.9.0",
            input_digest=None,  # type: ignore[arg-type]
            parameter_digest=DIGEST,
            context_digest=DIGEST,
            outcome=ResearchOutcome.UNKNOWN,
            started_at=UTC,
        )
