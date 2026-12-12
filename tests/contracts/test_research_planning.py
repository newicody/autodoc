from __future__ import annotations

import pytest

from contracts.research_planning import (
    ResearchPlanningContractError,
    ResearchProbabilityAssessment,
    ResearchTaskBinding,
)

DIGEST = "a" * 64
UTC = "2026-12-12T12:00:00Z"


def test_research_task_binding_reuses_work_package_and_laboratory_visit() -> None:
    binding = ResearchTaskBinding(
        binding_ref="research-task-binding:one",
        work_package_ref="research-work-package:package-1",
        ticket_revision_id="ticket-revision-42",
        origin_frame_id="frame-42",
        laboratory_ref="laboratory:math",
        visit_ref="laboratory-visit:visit-1",
        specialist_ref="specialist:math-specialist",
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
    assert mapping["work_package_ref"] == "research-work-package:package-1"
    assert mapping["visit_ref"] == "laboratory-visit:visit-1"
    assert "research-work-package:package-1" in binding.scheduler_context_refs
    assert binding.scheduler_evidence_refs == ("research-task-binding:one",)


def test_research_task_binding_can_link_exact_scheduler_attempt() -> None:
    binding = ResearchTaskBinding(
        binding_ref="research-task-binding:attempt-1",
        work_package_ref="research-work-package:package-1",
        ticket_revision_id="ticket-revision-42",
        origin_frame_id="frame-42",
        laboratory_ref="laboratory:math",
        visit_ref="laboratory-visit:visit-1",
        specialist_ref="specialist:math-specialist",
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
        "work_package_ref": "research-work-package:package-1",
        "ticket_revision_id": "ticket-revision-42",
        "visit_ref": "laboratory-visit:visit-1",
        "laboratory_ref": "laboratory:math",
        "specialist_ref": "specialist:math-specialist",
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
        "utility_contract_ref": "contract:research.utility.normalized.v1",
        "estimated_resource_cost": 4.0,
        "resource_cost_unit": "cpu-seconds",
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
    assert assessment.scheduler_evidence_refs == (
        "research-probability:assessment-1",
        "scheduler-task-result:result-1",
    )


def test_probability_assessment_rejects_probability_outside_unit_interval() -> None:
    with pytest.raises(ResearchPlanningContractError, match="between 0 and 1"):
        _assessment(posterior_probability=1.2)


def test_probability_assessment_requires_posterior_inside_interval() -> None:
    with pytest.raises(
        ResearchPlanningContractError,
        match="inside its credible interval",
    ):
        _assessment(credible_interval_upper=0.3)


def test_probability_assessment_rejects_negative_resource_cost() -> None:
    with pytest.raises(ResearchPlanningContractError, match="non-negative"):
        _assessment(estimated_resource_cost=-1.0)



def test_probability_assessment_requires_evidence_provenance() -> None:
    with pytest.raises(
        ResearchPlanningContractError,
        match="source_result_refs are required",
    ):
        _assessment(source_result_refs=())
