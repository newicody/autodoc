from __future__ import annotations

import pytest

from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_PLAN_SCHEMA,
    SPECIALIST_TASK_REQUEST_SCHEMA,
    SpecialistTaskPlan,
    SpecialistTaskRequest,
)
from contracts.research_scientist import ResearchScientist\nfrom contracts.sdf_specialist import (
    SDF_ASSESSMENT_SCHEMA,
    SDF_CANDIDATE_SCHEMA,
    SDF_CONSULTATION_SCHEMA,
    SDF_SCORE_SCHEMA,
    SDF_SEARCH_BUDGET_SCHEMA,
    SDF_SEARCH_REPORT_SCHEMA,
    SDFCandidateAssessment,
    SDFConsultation,
    SDFMetricScore,
    SDFPlanCandidate,
    SDFSearchBudget,
    SDFSearchReport,
)
from experts.sdf_research_specialist import SDFResearchResult, SDFVariantBatch\nfrom experts.sdf_research_specialist_codec import (\n    sdf_research_result_from_mapping,\n    sdf_research_result_to_mapping,\n    sdf_variant_batch_from_mapping,\n    sdf_variant_batch_to_mapping,\n)\nfrom contracts.sdf_specialist_codec import (
    sdf_candidate_assessment_from_mapping,
    sdf_candidate_assessment_to_mapping,
    sdf_consultation_from_mapping,
    sdf_consultation_to_mapping,
    sdf_metric_score_from_mapping,
    sdf_metric_score_to_mapping,
    sdf_plan_candidate_from_mapping,
    sdf_plan_candidate_to_mapping,
    sdf_search_budget_from_mapping,
    sdf_search_budget_to_mapping,
    sdf_search_report_from_mapping,
    sdf_search_report_to_mapping,
)

from experts.sdf_research_specialist import SDFResearchResult, SDFVariantBatch
from experts.sdf_research_specialist_codec import (
    sdf_research_result_from_mapping,
    sdf_research_result_to_mapping,
    sdf_variant_batch_from_mapping,
    sdf_variant_batch_to_mapping,
)

STAMP = "2026-12-20T10:00:00Z"


def _plan() -> SpecialistTaskPlan:
    plan_ref = "specialist-task-plan:sdf-test"
    mission_ref = "mission:sdf-test"
    task = SpecialistTaskRequest(
        schema=SPECIALIST_TASK_REQUEST_SCHEMA,
        task_ref="specialist-task:sdf-test",
        plan_ref=plan_ref,
        mission_ref=mission_ref,
        specialist_ref="specialist:sdf",
        task_type_ref="specialist-task-type:analysis",
        capability="analysis",
        objective="Évaluer le plan.",
        input_contract_ref="contract:sdf-input.v1",
        expected_output_contract_ref="contract:sdf-output.v1",
        conversation_ref="laboratory-conversation:sdf",
        return_route_ref="route:sdf-return",
        constraints=("Rester pré-admission.",),
        success_criteria=("Fournir une justification.",),
        idempotency_key="sdf-test-task-v1",
    )
    return SpecialistTaskPlan(
        schema=SPECIALIST_TASK_PLAN_SCHEMA,
        plan_ref=plan_ref,
        mission_ref=mission_ref,
        specialist_ref="specialist:sdf",
        tasks=(task,),
    )


def _score() -> SDFMetricScore:
    return SDFMetricScore(
        schema=SDF_SCORE_SCHEMA,
        dimension_ref="sdf-dimension:feasibility",
        value=0.75,
        direction="maximize",
        confidence=0.8,
        assessor_ref="specialist:sdf",
        method_ref="method:review",
        assessed_at=STAMP,
        evidence_refs=("artifact:evidence",),
        rationale="Score justifié.",
    )


def _candidate() -> SDFPlanCandidate:
    return SDFPlanCandidate(
        schema=SDF_CANDIDATE_SCHEMA,
        candidate_ref="sdf-candidate:root",
        source_proposal_ref="copilot-proposal:root",
        work_package_ref="research-work-package:root",
        created_at=STAMP,
        depth=0,
        plans=(_plan(),),
        rationale="Candidat initial.",
        context_refs=("context-revision:root",),
        evidence_refs=("artifact:evidence",),
    )


def _assessment() -> SDFCandidateAssessment:
    return SDFCandidateAssessment(
        schema=SDF_ASSESSMENT_SCHEMA,
        assessment_ref="sdf-assessment:root",
        candidate_ref="sdf-candidate:root",
        assessed_at=STAMP,
        scores=(_score(),),
        evidence_refs=("artifact:evidence",),
        summary="Évaluation documentée.",
        model_call_count=1,
        tool_call_count=2,
    )


def _consultation() -> SDFConsultation:
    return SDFConsultation(
        schema=SDF_CONSULTATION_SCHEMA,
        consultation_ref="sdf-consultation:root",
        candidate_ref="sdf-candidate:root",
        source_ref="laboratory:physics",
        source_kind="laboratory",
        received_at=STAMP,
        method_ref="method:lab-review",
        recommendation="Poursuivre sous contraintes.",
        constraints=("Vérifier le maillage.",),
        evidence_refs=("artifact:evidence",),
        scores=(_score(),),
    )


def test_sdf_contract_codecs_round_trip_canonically() -> None:
    values_and_codecs = (
        (_score(), sdf_metric_score_to_mapping, sdf_metric_score_from_mapping),
        (_candidate(), sdf_plan_candidate_to_mapping, sdf_plan_candidate_from_mapping),
        (_assessment(), sdf_candidate_assessment_to_mapping, sdf_candidate_assessment_from_mapping),
        (_consultation(), sdf_consultation_to_mapping, sdf_consultation_from_mapping),
        (
            SDFSearchBudget(
                schema=SDF_SEARCH_BUDGET_SCHEMA,
                max_candidates=7,
                max_depth=3,
                max_model_calls=12,
                max_consultations=9,
                max_tool_calls=5,
            ),
            sdf_search_budget_to_mapping,
            sdf_search_budget_from_mapping,
        ),
        (
            SDFSearchReport(
                schema=SDF_SEARCH_REPORT_SCHEMA,
                report_ref="sdf-search-report:root",
                source_proposal_ref="copilot-proposal:root",
                scientist_ref="research-scientist:sdf",
                started_at=STAMP,
                finished_at=STAMP,
                candidate_refs=("sdf-candidate:root",),
                assessment_refs=("sdf-assessment:root",),
                consultation_refs=("sdf-consultation:root",),
                pareto_candidate_refs=("sdf-candidate:root",),
                model_calls_used=1,
                consultations_used=1,
                tool_calls_used=2,
                stop_reason="frontier_exhausted",
            ),
            sdf_search_report_to_mapping,
            sdf_search_report_from_mapping,
        ),
    )
    for original, encode, decode in values_and_codecs:
        mapping = encode(original)
        restored = decode(mapping)
        assert restored == original
        assert encode(restored) == mapping


def test_sdf_candidate_codec_reuses_specialist_task_plan_codec() -> None:
    candidate = _candidate()
    mapping = sdf_plan_candidate_to_mapping(candidate)
    assert mapping["plans"] == [candidate.plans[0].to_mapping()]
    assert sdf_plan_candidate_from_mapping(mapping) == candidate


def test_sdf_codecs_reject_wrong_schema_and_boolean_numeric_values() -> None:
    budget = sdf_search_budget_to_mapping(
        SDFSearchBudget(
            schema=SDF_SEARCH_BUDGET_SCHEMA,
            max_candidates=1,
            max_depth=1,
            max_model_calls=1,
            max_consultations=1,
            max_tool_calls=1,
        )
    )
    with pytest.raises(ValueError, match="schema"):
        sdf_search_budget_from_mapping({**budget, "schema": "missipy.invalid"})
    with pytest.raises(ValueError, match="max_candidates"):
        sdf_search_budget_from_mapping({**budget, "max_candidates": True})

    score = sdf_metric_score_to_mapping(_score())
    with pytest.raises(ValueError, match="value"):
        sdf_metric_score_from_mapping({**score, "value": True})



def test_sdf_variant_batch_and_research_result_round_trip() -> None:
    candidate = _candidate()
    batch = SDFVariantBatch(
        candidates=(candidate,),
        model_calls_used=2,
        tool_calls_used=1,
    )
    batch_mapping = sdf_variant_batch_to_mapping(batch)
    assert sdf_variant_batch_from_mapping(batch_mapping) == batch
    assert sdf_variant_batch_to_mapping(
        sdf_variant_batch_from_mapping(batch_mapping)
    ) == batch_mapping

    scientist = ResearchScientist(
        scientist_ref="research-scientist:sdf",
        display_name="SDF",
        created_at=STAMP,
    )
    report = SDFSearchReport(
        schema=SDF_SEARCH_REPORT_SCHEMA,
        report_ref="sdf-search-report:root",
        source_proposal_ref="copilot-proposal:root",
        scientist_ref=scientist.scientist_ref,
        started_at=STAMP,
        finished_at=STAMP,
        candidate_refs=(candidate.candidate_ref,),
        assessment_refs=(_assessment().assessment_ref,),
        consultation_refs=(_consultation().consultation_ref,),
        pareto_candidate_refs=(candidate.candidate_ref,),
        model_calls_used=1,
        consultations_used=1,
        tool_calls_used=2,
        stop_reason="frontier_exhausted",
    )
    result = SDFResearchResult(
        scientist=scientist,
        report=report,
        pareto_candidates=(candidate,),
        candidates=(candidate,),
        assessments=(_assessment(),),
        consultations=(_consultation(),),
    )
    mapping = sdf_research_result_to_mapping(result)
    restored = sdf_research_result_from_mapping(mapping)
    assert restored == result
    assert sdf_research_result_to_mapping(restored) == mapping


def test_sdf_result_codecs_reject_unknown_schema_and_noncanonical_scientist() -> None:
    batch = sdf_variant_batch_to_mapping(SDFVariantBatch(candidates=()))
    with pytest.raises(ValueError, match="schema"):
        sdf_variant_batch_from_mapping({**batch, "schema": "missipy.invalid"})

    candidate = _candidate()
    scientist = ResearchScientist(
        scientist_ref="research-scientist:sdf",
        display_name="SDF",
        created_at=STAMP,
    )
    report = SDFSearchReport(
        schema=SDF_SEARCH_REPORT_SCHEMA,
        report_ref="sdf-search-report:root",
        source_proposal_ref="copilot-proposal:root",
        scientist_ref=scientist.scientist_ref,
        started_at=STAMP,
        finished_at=STAMP,
        candidate_refs=(candidate.candidate_ref,),
        assessment_refs=(_assessment().assessment_ref,),
        consultation_refs=(),
        pareto_candidate_refs=(candidate.candidate_ref,),
        model_calls_used=1,
        consultations_used=0,
        tool_calls_used=0,
        stop_reason="frontier_exhausted",
    )
    result_mapping = sdf_research_result_to_mapping(
        SDFResearchResult(
            scientist=scientist,
            report=report,
            pareto_candidates=(candidate,),
            candidates=(candidate,),
            assessments=(_assessment(),),
            consultations=(),
        )
    )
    invalid_scientist = {
        **result_mapping["scientist"],
        "laboratory_owner_ref": "laboratory:physics",
    }
    with pytest.raises(ValueError, match="laboratory owner"):
        sdf_research_result_from_mapping(
            {**result_mapping, "scientist": invalid_scientist}
        )
