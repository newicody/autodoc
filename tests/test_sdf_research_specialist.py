from __future__ import annotations

import asyncio

from contracts.research_scientist import ResearchScientist
from contracts.sdf_specialist import (
    SDF_ASSESSMENT_SCHEMA,
    SDF_CANDIDATE_SCHEMA,
    SDF_CONSULTATION_SCHEMA,
    SDF_SCORE_SCHEMA,
    SDF_SEARCH_BUDGET_SCHEMA,
    SDFCandidateAssessment,
    SDFConsultation,
    SDFMetricScore,
    SDFPlanCandidate,
    SDFSearchBudget,
)
from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_PLAN_SCHEMA,
    SPECIALIST_TASK_REQUEST_SCHEMA,
    SpecialistTaskPlan,
    SpecialistTaskRequest,
)
from experts.sdf_research_specialist import (
    SDFResearchSpecialist,
    SDFVariantBatch,
)


_TIMESTAMP = "2026-12-16T06:00:00Z"
_PROPOSAL_REF = "copilot-proposal:initial"
_WORK_PACKAGE_REF = "research-work-package:demo"


def _plan() -> SpecialistTaskPlan:
    plan_ref = "specialist-task-plan:physics"
    mission_ref = "mission:physics"
    return SpecialistTaskPlan(
        schema=SPECIALIST_TASK_PLAN_SCHEMA,
        plan_ref=plan_ref,
        mission_ref=mission_ref,
        specialist_ref="specialist:physics",
        tasks=(
            SpecialistTaskRequest(
                schema=SPECIALIST_TASK_REQUEST_SCHEMA,
                task_ref="specialist-task:physics-analysis",
                plan_ref=plan_ref,
                mission_ref=mission_ref,
                specialist_ref="specialist:physics",
                task_type_ref="specialist-task-type:analysis",
                capability="analysis",
                objective="Évaluer la faisabilité physique.",
                input_contract_ref="contract:research-input.v1",
                expected_output_contract_ref="contract:research-output.v1",
                conversation_ref="laboratory-conversation:physics",
                return_route_ref="route:research-return",
                constraints=("Respecter le budget de calcul.",),
                success_criteria=("Justifier les hypothèses.",),
                idempotency_key="physics-analysis-v1",
            ),
        ),
    )


def _candidate(
    candidate_ref: str,
    *,
    parent_candidate_ref: str | None = None,
    depth: int = 0,
) -> SDFPlanCandidate:
    return SDFPlanCandidate(
        schema=SDF_CANDIDATE_SCHEMA,
        candidate_ref=candidate_ref,
        source_proposal_ref=_PROPOSAL_REF,
        work_package_ref=_WORK_PACKAGE_REF,
        created_at=_TIMESTAMP,
        depth=depth,
        plans=(_plan(),),
        rationale="Plan scientifique candidat.",
        parent_candidate_ref=parent_candidate_ref,
        context_refs=("context-revision:initial",),
        evidence_refs=("artifact:copilot-plan",),
    )


def _assessment(candidate_ref: str, score: float) -> SDFCandidateAssessment:
    return SDFCandidateAssessment(
        schema=SDF_ASSESSMENT_SCHEMA,
        assessment_ref=f"sdf-assessment:{candidate_ref.split(':', 1)[1]}",
        candidate_ref=candidate_ref,
        assessed_at=_TIMESTAMP,
        scores=(
            SDFMetricScore(
                schema=SDF_SCORE_SCHEMA,
                dimension_ref="sdf-dimension:scientific-feasibility",
                value=score,
                direction="maximize",
                confidence=0.8,
                assessor_ref="specialist:sdf",
                method_ref="method:cross-validation",
                assessed_at=_TIMESTAMP,
                evidence_refs=("artifact:lab-evaluation",),
                rationale="Évaluation documentée.",
            ),
        ),
        evidence_refs=("artifact:lab-evaluation",),
        summary="Évaluation multidimensionnelle.",
        model_call_count=1,
    )


class _Gateway:
    async def consult(self, candidate, *, max_consultations):
        assert max_consultations > 0
        return (
            SDFConsultation(
                schema=SDF_CONSULTATION_SCHEMA,
                consultation_ref=f"sdf-consultation:{candidate.candidate_ref.split(':', 1)[1]}",
                candidate_ref=candidate.candidate_ref,
                source_ref="laboratory:physics",
                source_kind="laboratory",
                received_at=_TIMESTAMP,
                method_ref="method:lab-feasibility",
                recommendation="Le plan est réalisable sous contraintes.",
                constraints=("Limiter le maillage initial.",),
                evidence_refs=("artifact:lab-evaluation",),
            ),
        )

    async def assess(
        self,
        candidate,
        consultations,
        *,
        max_model_calls,
        max_tool_calls,
    ):
        assert consultations
        assert max_model_calls >= 1
        assert max_tool_calls >= 0
        score = 0.6 if candidate.depth == 0 else 0.9
        return _assessment(candidate.candidate_ref, score)

    async def propose_variants(
        self,
        candidate,
        assessment,
        consultations,
        *,
        next_depth,
        max_candidates,
        max_model_calls,
        max_tool_calls,
    ):
        assert assessment.candidate_ref == candidate.candidate_ref
        assert consultations
        if candidate.depth == 0:
            return SDFVariantBatch(
                candidates=(
                    _candidate(
                        "sdf-candidate:refined",
                        parent_candidate_ref=candidate.candidate_ref,
                        depth=next_depth,
                    ),
                ),
                model_calls_used=1,
            )
        return SDFVariantBatch(candidates=(), model_calls_used=1)


def test_sdf_search_consults_and_returns_pareto_frontier() -> None:
    scientist = ResearchScientist(
        scientist_ref="research-scientist:sdf",
        display_name="SDF",
        created_at=_TIMESTAMP,
    )
    specialist = SDFResearchSpecialist(
        gateway=_Gateway(),
        clock=lambda: _TIMESTAMP,
        scientist=scientist,
    )
    budget = SDFSearchBudget(
        schema=SDF_SEARCH_BUDGET_SCHEMA,
        max_candidates=4,
        max_depth=2,
        max_model_calls=10,
        max_consultations=10,
        max_tool_calls=10,
    )

    result = asyncio.run(specialist.analyze(_candidate("sdf-candidate:initial"), budget=budget))

    assert result.scientist == scientist
    assert result.report.candidate_refs == (
        "sdf-candidate:initial",
        "sdf-candidate:refined",
    )
    assert result.report.consultations_used == 2
    assert result.report.model_calls_used == 4
    assert tuple(item.candidate_ref for item in result.pareto_candidates) == (
        "sdf-candidate:refined",
    )
    assert result.report.stop_reason == "frontier_exhausted"


def test_sdf_candidate_requires_parent_for_non_root_depth() -> None:
    try:
        _candidate("sdf-candidate:invalid", depth=1)
    except ValueError as exc:
        assert "parent" in str(exc)
    else:
        raise AssertionError("non-root candidate without parent was accepted")


def test_sdf_specialist_rejects_noncanonical_scientist_identity() -> None:
    scientist = ResearchScientist(
        scientist_ref="research-scientist:other",
        display_name="Other",
        created_at=_TIMESTAMP,
    )
    try:
        SDFResearchSpecialist(
            gateway=_Gateway(),
            clock=lambda: _TIMESTAMP,
            scientist=scientist,
        )
    except ValueError as exc:
        assert "research-scientist:sdf" in str(exc)
    else:
        raise AssertionError("non-SDF identity was accepted")
