from __future__ import annotations

from dataclasses import replace

import pytest

from contracts.research_planning import ResearchProbabilityAssessment
from kernel.research_portfolio_policy import (
    ResearchPortfolioPolicy,
    ResearchPortfolioPolicyError,
    apply_research_recommendation,
)
from kernel.scheduler_task_admission import (
    SchedulerAdmissionStatus,
    SchedulerBudgetCharge,
    SchedulerCommandExecutionBudget,
    SchedulerFairnessPolicy,
    SchedulerResourceProfile,
    SchedulerRetryPolicy,
    SchedulerTaskAdmissionCandidate,
    SchedulerTaskAdmissionPlanner,
    SchedulerTaskExecutionBudget,
)
from kernel.scheduler_task_model import SchedulerTask

UTC = "2026-12-12T12:00:00Z"


def _assessment(
    *,
    suffix: str,
    task_suffix: str,
    posterior: float,
    uncertainty: float,
    novelty: float,
    diversity: float,
    utility: float,
    cost: float,
) -> ResearchProbabilityAssessment:
    return ResearchProbabilityAssessment(
        assessment_ref=f"research-probability:{suffix}",
        work_package_ref="research-work-package:package-1",
        ticket_revision_id="ticket-revision-42",
        visit_ref=f"laboratory-visit:visit-{suffix}",
        laboratory_ref="laboratory:math",
        specialist_ref="specialist:math-specialist",
        hypothesis_ref=f"research-hypothesis:{suffix}",
        task_ref=f"scheduler-task:{task_suffix}",
        experiment_ref=f"research-experiment:{suffix}",
        prior_probability=0.2,
        posterior_probability=posterior,
        credible_interval_lower=max(0.0, posterior - 0.1),
        credible_interval_upper=min(1.0, posterior + 0.1),
        interval_coverage=0.95,
        uncertainty=uncertainty,
        novelty=novelty,
        diversity_contribution=diversity,
        expected_utility=utility,
        utility_contract_ref="contract:research.utility.normalized.v1",
        estimated_resource_cost=cost,
        resource_cost_unit="cpu-seconds",
        evidence_count=20,
        inference_method="beta-binomial-v1",
        calibration_ref="research-calibration:beta-binomial-v1",
        source_result_refs=(f"scheduler-task-result:{suffix}-result",),
        assessed_at=UTC,
    )


def _candidate(task_ref: str) -> SchedulerTaskAdmissionCandidate:
    task = SchedulerTask.plan(
        task_ref=task_ref,
        command_ref="scheduler-command:research-1",
        task_kind_ref="task-kind:research",
        capability_ref="capability:research",
        contract_version=1,
        priority=50,
        max_attempts=3,
        created_at="2026-12-12T11:00:00Z",
    ).mark_ready(
        dependency_states={},
        occurred_at="2026-12-12T11:00:00Z",
        actor_ref="scheduler:canonical",
        cause_ref="scheduler-cause:ready",
    ).task
    return SchedulerTaskAdmissionCandidate(
        task=task,
        command_budget=SchedulerCommandExecutionBudget(
            budget_ref="scheduler-command-budget:research-1",
            command_ref=task.command_ref,
            max_scheduler_steps=20,
            consumed_scheduler_steps=0,
            max_specialist_visits=10,
            consumed_specialist_visits=0,
            started_at="2026-12-12T10:00:00Z",
            deadline_at="2026-12-12T13:00:00Z",
        ),
        task_budget=SchedulerTaskExecutionBudget(
            budget_ref=f"scheduler-task-budget:{task_ref.rsplit(':', 1)[1]}",
            task_ref=task_ref,
            max_attempts=3,
            timeout_seconds=600,
        ),
        budget_charge=SchedulerBudgetCharge(scheduler_steps=1, specialist_visits=1),
        resource_profile=SchedulerResourceProfile(
            profile_ref="resource-profile:research",
            requirements=(),
        ),
        fairness_policy=SchedulerFairnessPolicy(
            policy_ref="fairness-policy:research",
            aging_interval_seconds=900,
            aging_priority_points=2,
        ),
        retry_policy=SchedulerRetryPolicy(
            policy_ref="retry-policy:research",
            base_delay_seconds=5,
            multiplier=2,
            max_delay_seconds=60,
        ),
    )


def test_idle_capacity_balances_exploitation_and_exploration() -> None:
    exploitation = _assessment(
        suffix="exploit",
        task_suffix="exploit",
        posterior=0.9,
        uncertainty=0.1,
        novelty=0.1,
        diversity=0.1,
        utility=100.0,
        cost=1.0,
    )
    exploration = _assessment(
        suffix="explore",
        task_suffix="explore",
        posterior=0.05,
        uncertainty=0.9,
        novelty=0.95,
        diversity=0.9,
        utility=2.0,
        cost=4.0,
    )
    policy = ResearchPortfolioPolicy(policy_ref="research-policy:balanced")

    busy = policy.evaluate(
        assessments=(exploitation, exploration),
        evaluated_at=UTC,
        available_resource_fraction=0.0,
    )
    idle = policy.evaluate(
        assessments=(exploitation, exploration),
        evaluated_at=UTC,
        available_resource_fraction=1.0,
    )

    assert busy.recommendation_for(exploitation.task_ref).priority_adjustment > (
        busy.recommendation_for(exploration.task_ref).priority_adjustment
    )
    assert idle.recommendation_for(exploration.task_ref).mode == "balanced"
    assert idle.recommendation_for(exploitation.task_ref).mode == "balanced"
    assert idle.interval_coverage == 0.95
    assert idle.recommendation_for(exploration.task_ref).combined_score > (
        busy.recommendation_for(exploration.task_ref).combined_score
    )


def test_recommendation_is_applied_to_existing_scheduler_admission_candidate() -> None:
    assessment = _assessment(
        suffix="hypothesis",
        task_suffix="bound",
        posterior=0.2,
        uncertainty=0.8,
        novelty=0.8,
        diversity=0.7,
        utility=5.0,
        cost=2.0,
    )
    plan = ResearchPortfolioPolicy(
        policy_ref="research-policy:binding"
    ).evaluate(
        assessments=(assessment,),
        evaluated_at=UTC,
        available_resource_fraction=1.0,
    )
    candidate = _candidate(assessment.task_ref)
    updated = apply_research_recommendation(
        candidate,
        plan,
        plan.recommendation_for(assessment.task_ref),
    )

    assert updated.task == candidate.task
    assert updated.research_assessment_ref == assessment.assessment_ref
    assert updated.research_portfolio_plan_ref == plan.plan_ref
    assert updated.effective_priority(now=UTC) == candidate.effective_priority(now=UTC)


def test_portfolio_rejects_mixed_work_package_revisions() -> None:
    first = _assessment(
        suffix="one",
        task_suffix="one",
        posterior=0.2,
        uncertainty=0.5,
        novelty=0.5,
        diversity=0.5,
        utility=1.0,
        cost=1.0,
    )
    second = _assessment(
        suffix="two",
        task_suffix="two",
        posterior=0.3,
        uncertainty=0.5,
        novelty=0.5,
        diversity=0.5,
        utility=1.0,
        cost=1.0,
    )
    second = replace(second, ticket_revision_id="ticket-revision-43")

    with pytest.raises(ResearchPortfolioPolicyError, match="one work package revision"):
        ResearchPortfolioPolicy(policy_ref="research-policy:revision").evaluate(
            assessments=(first, second),
            evaluated_at=UTC,
            available_resource_fraction=0.5,
        )



def test_scheduler_admission_consumes_research_priority_adjustment() -> None:
    base = _candidate("scheduler-task:base")
    research = replace(
        _candidate("scheduler-task:research"),
        research_priority_adjustment=10,
        research_assessment_ref="research-probability:assessment-1",
        research_portfolio_plan_ref="research-portfolio-plan:plan-1",
    )

    plan = SchedulerTaskAdmissionPlanner().plan(
        candidates=(base, research),
        inventory=(),
        now=UTC,
        max_admissions=1,
    )

    assert plan.decisions[0].task_ref == research.task.task_ref
    assert plan.decisions[0].effective_priority == 68
    assert plan.decisions[0].status is SchedulerAdmissionStatus.ADMITTED
    assert plan.decisions[0].research_assessment_ref == (
        "research-probability:assessment-1"
    )
    assert plan.decisions[0].research_portfolio_plan_ref == (
        "research-portfolio-plan:plan-1"
    )
    assert plan.decisions[1].status is SchedulerAdmissionStatus.DEFERRED



def test_portfolio_rejects_incomparable_calibration_or_cost_scales() -> None:
    first = _assessment(
        suffix="first",
        task_suffix="first",
        posterior=0.2,
        uncertainty=0.5,
        novelty=0.5,
        diversity=0.5,
        utility=1.0,
        cost=1.0,
    )
    second = _assessment(
        suffix="second",
        task_suffix="second",
        posterior=0.3,
        uncertainty=0.5,
        novelty=0.5,
        diversity=0.5,
        utility=1.0,
        cost=1.0,
    )
    second = replace(second, resource_cost_unit="memory-gib-hours")

    with pytest.raises(
        ResearchPortfolioPolicyError,
        match="share calibration, utility contract",
    ):
        ResearchPortfolioPolicy(policy_ref="research-policy:units").evaluate(
            assessments=(first, second),
            evaluated_at=UTC,
            available_resource_fraction=0.5,
        )



def test_portfolio_rejects_mixed_interval_coverage() -> None:
    first = _assessment(
        suffix="coverage-first",
        task_suffix="coverage-first",
        posterior=0.2,
        uncertainty=0.5,
        novelty=0.5,
        diversity=0.5,
        utility=1.0,
        cost=1.0,
    )
    second = _assessment(
        suffix="coverage-second",
        task_suffix="coverage-second",
        posterior=0.3,
        uncertainty=0.5,
        novelty=0.5,
        diversity=0.5,
        utility=1.0,
        cost=1.0,
    )
    second = replace(second, interval_coverage=0.90)

    with pytest.raises(
        ResearchPortfolioPolicyError,
        match="interval coverage",
    ):
        ResearchPortfolioPolicy(policy_ref="research-policy:coverage").evaluate(
            assessments=(first, second),
            evaluated_at=UTC,
            available_resource_fraction=0.5,
        )
