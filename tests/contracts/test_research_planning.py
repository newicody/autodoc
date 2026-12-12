from __future__ import annotations

import pytest

from contracts.research_planning import (
    ResearchPlanningContractError,
    ResearchProbabilityAssessment,
    ResearchTaskBinding,
)

DIGEST = "a" * 64
UTC = "2026-12-12T12:00:00Z"


def test_research_task_binding_links_laboratory_project_to_scheduler_task() -> None:
    binding = ResearchTaskBinding(
        binding_ref="research-task-binding:one",
        project_ref="research-project:project-1",
        project_revision_ref="research-project-revision:revision-1",
        laboratory_ref="laboratory:math",
        laboratory_component_ref="component:math-project",
        hypothesis_ref="research-hypothesis:hypothesis-1",
        experiment_ref="research-experiment:experiment-1",
        task_ref="scheduler-task:task-1",
        solver_ref="solver:highs",
        resource_profile_ref="resource-profile:cpu-medium",
        input_digest=DIGEST,
        context_digest=DIGEST,
        created_at=UTC,
    )

    mapping = binding.to_mapping()
    assert mapping["task_ref"] == "scheduler-task:task-1"
    assert mapping["attempt_ref"] is None
    assert mapping["laboratory_component_ref"] == "component:math-project"


def test_research_task_binding_can_be_immutable_attempt_specific() -> None:
    binding = ResearchTaskBinding(
        binding_ref="research-task-binding:attempt-1",
        project_ref="research-project:project-1",
        project_revision_ref="research-project-revision:revision-1",
        laboratory_ref="laboratory:math",
        laboratory_component_ref="component:math-project",
        hypothesis_ref="research-hypothesis:hypothesis-1",
        experiment_ref="research-experiment:experiment-1",
        task_ref="scheduler-task:task-1",
        attempt_ref="scheduler-attempt:attempt-1",
        solver_ref="solver:highs",
        resource_profile_ref="resource-profile:cpu-medium",
        input_digest=DIGEST,
        context_digest=DIGEST,
        created_at=UTC,
    )

    assert binding.to_mapping()["attempt_ref"] == "scheduler-attempt:attempt-1"


def _assessment(**overrides: object) -> ResearchProbabilityAssessment:
    values: dict[str, object] = {
        "assessment_ref": "research-probability:assessment-1",
        "project_ref": "research-project:project-1",
        "project_revision_ref": "research-project-revision:revision-1",
        "hypothesis_ref": "research-hypothesis:hypothesis-1",
        "task_ref": "scheduler-task:task-1",
        "experiment_ref": "research-experiment:experiment-1",
        "prior_probability": 0.2,
        "posterior_probability": 0.35,
        "credible_interval_lower": 0.2,
        "credible_interval_upper": 0.5,
        "interval_coverage": 0.95,
        "uncertainty": 0.6,
        "novelty": 0.8,
        "diversity_contribution": 0.7,
        "expected_utility": 12.5,
        "estimated_resource_cost": 4.0,
        "evidence_count": 24,
        "inference_method": "beta-binomial-v1",
        "calibration_ref": "research-calibration:beta-binomial-v1",
        "source_result_refs": ("scheduler-task-result:result-1",),
        "assessed_at": UTC,
    }
    values.update(overrides)
    return ResearchProbabilityAssessment(**values)  # type: ignore[arg-type]


def test_probability_assessment_preserves_uncertainty_novelty_and_provenance() -> None:
    assessment = _assessment()
    mapping = assessment.to_mapping()

    assert mapping["posterior_probability"] == 0.35
    assert mapping["credible_interval"] == [0.2, 0.5]
    assert mapping["uncertainty"] == 0.6
    assert mapping["novelty"] == 0.8
    assert mapping["scheduler_decision"] is False
    assert mapping["source_result_refs"] == ["scheduler-task-result:result-1"]


def test_probability_assessment_rejects_probability_outside_unit_interval() -> None:
    with pytest.raises(ResearchPlanningContractError, match="between 0 and 1"):
        _assessment(posterior_probability=1.2)


def test_probability_assessment_requires_posterior_inside_interval() -> None:
    with pytest.raises(ResearchPlanningContractError, match="inside its credible interval"):
        _assessment(credible_interval_upper=0.3)


def test_probability_assessment_rejects_negative_resource_cost() -> None:
    with pytest.raises(ResearchPlanningContractError, match="non-negative"):
        _assessment(estimated_resource_cost=-1.0)
