from __future__ import annotations

from dataclasses import replace
from typing import Literal

import pytest

from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_PLAN_SCHEMA,
    SPECIALIST_TASK_REQUEST_SCHEMA,
    SpecialistTaskPlan,
    SpecialistTaskRequest,
)
from contracts.research_scientist import ResearchScientist
from contracts.sdf_specialist import (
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
from contracts.sdf_specialist_codec import (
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
from contracts.sdf_specialist_recovery import (
    SDF_GATEWAY_OPERATION_RECEIPT_SCHEMA,
    SDF_SEARCH_CHECKPOINT_SCHEMA_V1,
    SDFGatewayOperationReceipt,
    SDFIntakeRunIdentity,
    SDFRecoveryContractError,
    SDFRunIdentity,
    build_sdf_gateway_idempotency_key,
    build_sdf_intake_run_identity,
    build_sdf_run_identity,
    build_sdf_search_checkpoint,
    sdf_search_budget_digest,
)
from contracts.sdf_specialist_recovery_codec import (
    sdf_canonical_mapping_digest,
    sdf_gateway_operation_receipt_from_mapping,
    sdf_gateway_operation_receipt_to_mapping,
    sdf_run_identity_from_mapping,
    sdf_run_identity_to_mapping,
    sdf_search_checkpoint_from_mapping,
    sdf_search_checkpoint_to_mapping,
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
        (
            _assessment(),
            sdf_candidate_assessment_to_mapping,
            sdf_candidate_assessment_from_mapping,
        ),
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


def _run_identity() -> SDFRunIdentity:
    return build_sdf_run_identity(
        scheduler_command_ref="scheduler-command:sdf-test",
        work_package_ref="research-work-package:root",
        source_proposal_ref="copilot-proposal:root",
        provenance_root_digest="a" * 64,
        scientist_ref="research-scientist:sdf",
    )


def test_sdf_intake_run_identity_is_anchored_in_human_request_and_intake() -> None:
    identity = build_sdf_intake_run_identity(
        intake_ref="github-research-intake:root",
        intake_revision_ref="context-revision:github-research-intake-root",
        authoritative_request_ref="github-request:issue-42",
        authoritative_request_digest="e" * 64,
        work_package_ref="research-work-package:root",
        source_proposal_ref="copilot-proposal:orientation",
        provenance_root_digest="a" * 64,
        scientist_ref="research-scientist:sdf",
    )
    changed_request = build_sdf_intake_run_identity(
        intake_ref="github-research-intake:root",
        intake_revision_ref="context-revision:github-research-intake-root",
        authoritative_request_ref="github-request:issue-42",
        authoritative_request_digest="f" * 64,
        work_package_ref="research-work-package:root",
        source_proposal_ref="copilot-proposal:orientation",
        provenance_root_digest="a" * 64,
        scientist_ref="research-scientist:sdf",
    )
    changed_revision = build_sdf_intake_run_identity(
        intake_ref="github-research-intake:root",
        intake_revision_ref="context-revision:github-research-intake-root-v2",
        authoritative_request_ref="github-request:issue-42",
        authoritative_request_digest="e" * 64,
        work_package_ref="research-work-package:root",
        source_proposal_ref="copilot-proposal:orientation",
        provenance_root_digest="a" * 64,
        scientist_ref="research-scientist:sdf",
    )
    assert isinstance(identity, SDFIntakeRunIdentity)
    assert identity == build_sdf_intake_run_identity(
        intake_ref="github-research-intake:root",
        intake_revision_ref="context-revision:github-research-intake-root",
        authoritative_request_ref="github-request:issue-42",
        authoritative_request_digest="e" * 64,
        work_package_ref="research-work-package:root",
        source_proposal_ref="copilot-proposal:orientation",
        provenance_root_digest="a" * 64,
        scientist_ref="research-scientist:sdf",
    )
    assert identity.run_ref != changed_request.run_ref
    assert identity.run_ref != changed_revision.run_ref
    assert identity.evidence_refs == (
        "github-research-intake:root",
        "context-revision:github-research-intake-root",
        "github-request:issue-42",
        "research-work-package:root",
        "copilot-proposal:orientation",
    )
    mapping = sdf_run_identity_to_mapping(identity)
    assert sdf_run_identity_from_mapping(mapping) == identity
    with pytest.raises(ValueError, match="non-canonical"):
        sdf_run_identity_from_mapping(
            {**mapping, "scheduler_command_ref": "scheduler-command:fake"}
        )


def _variant(candidate_ref: str) -> SDFPlanCandidate:
    return SDFPlanCandidate(
        schema=SDF_CANDIDATE_SCHEMA,
        candidate_ref=candidate_ref,
        source_proposal_ref="copilot-proposal:root",
        work_package_ref="research-work-package:root",
        created_at=STAMP,
        depth=1,
        plans=(_plan(),),
        rationale="Variante issue du candidat racine.",
        parent_candidate_ref="sdf-candidate:root",
        context_refs=("context-revision:root",),
        evidence_refs=("artifact:evidence",),
    )


def _gateway_receipt(
    run_identity: SDFRunIdentity,
    *,
    operation: Literal["consult", "assess", "propose_variants"],
    recipient_ref: str,
    state: Literal["prepared", "ambiguous", "acknowledged"],
    result_refs: tuple[str, ...] = (),
    model_calls_used: int = 0,
    consultations_used: int = 0,
    tool_calls_used: int = 0,
) -> SDFGatewayOperationReceipt:
    return SDFGatewayOperationReceipt(
        schema=SDF_GATEWAY_OPERATION_RECEIPT_SCHEMA,
        idempotency_key=build_sdf_gateway_idempotency_key(
            run_ref=run_identity.run_ref,
            operation=operation,
            candidate_ref="sdf-candidate:root",
            recipient_ref=recipient_ref,
        ),
        run_ref=run_identity.run_ref,
        operation=operation,
        candidate_ref="sdf-candidate:root",
        recipient_ref=recipient_ref,
        request_digest="b" * 64,
        state=state,
        gateway_receipt_ref=(
            f"gateway-receipt:{operation}" if state == "acknowledged" else None
        ),
        response_digest="c" * 64 if state == "acknowledged" else None,
        result_refs=result_refs,
        model_calls_used=model_calls_used,
        consultations_used=consultations_used,
        tool_calls_used=tool_calls_used,
    )


def test_sdf_run_identity_is_stable_and_bound_to_reloaded_provenance() -> None:
    identity = _run_identity()
    assert _run_identity() == identity
    changed_root = build_sdf_run_identity(
        scheduler_command_ref="scheduler-command:sdf-test",
        work_package_ref="research-work-package:root",
        source_proposal_ref="copilot-proposal:root",
        provenance_root_digest="d" * 64,
        scientist_ref="research-scientist:sdf",
    )
    changed_command = build_sdf_run_identity(
        scheduler_command_ref="scheduler-command:other",
        work_package_ref="research-work-package:root",
        source_proposal_ref="copilot-proposal:root",
        provenance_root_digest="a" * 64,
        scientist_ref="research-scientist:sdf",
    )
    changed_source = build_sdf_run_identity(
        scheduler_command_ref="scheduler-command:sdf-test",
        work_package_ref="research-work-package:root",
        source_proposal_ref="copilot-proposal:other",
        provenance_root_digest="a" * 64,
        scientist_ref="research-scientist:sdf",
    )
    changed_work_package = build_sdf_run_identity(
        scheduler_command_ref="scheduler-command:sdf-test",
        work_package_ref="research-work-package:other",
        source_proposal_ref="copilot-proposal:root",
        provenance_root_digest="a" * 64,
        scientist_ref="research-scientist:sdf",
    )
    assert changed_root.run_ref != identity.run_ref
    assert changed_command.run_ref != identity.run_ref
    assert changed_source.run_ref != identity.run_ref
    assert changed_work_package.run_ref != identity.run_ref

    mapping = sdf_run_identity_to_mapping(identity)
    assert sdf_run_identity_from_mapping(mapping) == identity
    with pytest.raises(ValueError, match="non-canonical"):
        sdf_run_identity_from_mapping({**mapping, "untrusted_hint": "ignored"})
    with pytest.raises(ValueError, match="run_ref"):
        sdf_run_identity_from_mapping({**mapping, "run_ref": "sdf-run:invalid"})


def test_sdf_gateway_idempotency_key_is_recipient_scoped_and_reversible() -> None:
    identity = _run_identity()
    key = build_sdf_gateway_idempotency_key(
        run_ref=identity.run_ref,
        operation="consult",
        candidate_ref="sdf-candidate:root",
        recipient_ref="laboratory:physics",
    )
    other_recipient_key = build_sdf_gateway_idempotency_key(
        run_ref=identity.run_ref,
        operation="consult",
        candidate_ref="sdf-candidate:root",
        recipient_ref="laboratory:mathematics",
    )
    assert key != other_recipient_key
    assert key != build_sdf_gateway_idempotency_key(
        run_ref=identity.run_ref,
        operation="assess",
        candidate_ref="sdf-candidate:root",
        recipient_ref="laboratory:physics",
    )
    assert key != build_sdf_gateway_idempotency_key(
        run_ref=identity.run_ref,
        operation="consult",
        candidate_ref="sdf-candidate:other",
        recipient_ref="laboratory:physics",
    )

    receipt = _gateway_receipt(
        identity,
        operation="consult",
        recipient_ref="laboratory:physics",
        state="acknowledged",
        result_refs=("sdf-consultation:root",),
        consultations_used=1,
    )
    mapping = sdf_gateway_operation_receipt_to_mapping(receipt)
    assert sdf_gateway_operation_receipt_from_mapping(mapping) == receipt
    assert sdf_gateway_operation_receipt_to_mapping(
        sdf_gateway_operation_receipt_from_mapping(mapping)
    ) == mapping


def test_sdf_checkpoint_round_trip_preserves_frontier_order_and_usage() -> None:
    identity = _run_identity()
    root = _candidate()
    first = _variant("sdf-candidate:variant-a")
    second = _variant("sdf-candidate:variant-b")
    consultation = _consultation()
    assessment = _assessment()
    budget = SDFSearchBudget(
        schema=SDF_SEARCH_BUDGET_SCHEMA,
        max_candidates=7,
        max_depth=3,
        max_model_calls=12,
        max_consultations=9,
        max_tool_calls=5,
    )
    receipts = (
        _gateway_receipt(
            identity,
            operation="consult",
            recipient_ref="laboratory:physics",
            state="acknowledged",
            result_refs=(consultation.consultation_ref,),
            consultations_used=1,
        ),
        _gateway_receipt(
            identity,
            operation="assess",
            recipient_ref="specialist:sdf",
            state="acknowledged",
            result_refs=(assessment.assessment_ref,),
            model_calls_used=assessment.model_call_count,
            tool_calls_used=assessment.tool_call_count,
        ),
        _gateway_receipt(
            identity,
            operation="propose_variants",
            recipient_ref="specialist:sdf",
            state="acknowledged",
            result_refs=(first.candidate_ref, second.candidate_ref),
            model_calls_used=2,
            tool_calls_used=1,
        ),
    )
    checkpoint = build_sdf_search_checkpoint(
        run_identity=identity,
        sequence=1,
        previous_revision_ref=None,
        budget=budget,
        stage="ready",
        frontier_candidate_refs=(second.candidate_ref, first.candidate_ref),
        candidates=(root, first, second),
        completed_candidate_refs=(root.candidate_ref,),
        consultations=(consultation,),
        assessments=(assessment,),
        operation_receipts=receipts,
        model_calls_used=3,
        consultations_used=1,
        tool_calls_used=3,
    )
    mapping = sdf_search_checkpoint_to_mapping(checkpoint)
    restored = sdf_search_checkpoint_from_mapping(mapping)
    assert restored == checkpoint
    assert restored.frontier_candidate_refs == (
        "sdf-candidate:variant-b",
        "sdf-candidate:variant-a",
    )
    assert sdf_search_checkpoint_to_mapping(restored) == mapping
    assert sdf_canonical_mapping_digest(mapping) == sdf_canonical_mapping_digest(
        sdf_search_checkpoint_to_mapping(restored)
    )
    with pytest.raises(SDFRecoveryContractError, match="started_at"):
        replace(checkpoint, started_at=None)
    legacy_mapping = dict(mapping)
    legacy_mapping["schema"] = SDF_SEARCH_CHECKPOINT_SCHEMA_V1
    legacy_mapping["algorithm_version"] = (
        "missipy.research.sdf_search_algorithm.v1"
    )
    legacy_mapping.pop("started_at")
    legacy_mapping.pop("finished_at")
    legacy_checkpoint = sdf_search_checkpoint_from_mapping(legacy_mapping)
    assert legacy_checkpoint.schema == SDF_SEARCH_CHECKPOINT_SCHEMA_V1
    assert legacy_checkpoint.started_at == root.created_at
    with pytest.raises(SDFRecoveryContractError, match="cannot claim"):
        replace(checkpoint, stop_reason="model_budget")
    candidate_stop_budget = SDFSearchBudget(
        schema=SDF_SEARCH_BUDGET_SCHEMA,
        max_candidates=3,
        max_depth=3,
        max_model_calls=12,
        max_consultations=9,
        max_tool_calls=5,
    )
    budget_stopped = build_sdf_search_checkpoint(
        run_identity=identity,
        sequence=1,
        previous_revision_ref=None,
        budget=candidate_stop_budget,
        stage="finished",
        frontier_candidate_refs=(second.candidate_ref, first.candidate_ref),
        candidates=(root, first, second),
        completed_candidate_refs=(root.candidate_ref,),
        consultations=(consultation,),
        assessments=(assessment,),
        operation_receipts=receipts,
        model_calls_used=3,
        consultations_used=1,
        tool_calls_used=3,
        final_report_ref="sdf-search-report:budget-stopped",
        stop_reason="candidate_budget",
        finished_at=STAMP,
    )
    assert sdf_search_checkpoint_from_mapping(
        sdf_search_checkpoint_to_mapping(budget_stopped)
    ) == budget_stopped
    with pytest.raises(SDFRecoveryContractError, match="finished_at"):
        replace(budget_stopped, finished_at=None)
    legacy_finished_mapping = sdf_search_checkpoint_to_mapping(budget_stopped)
    legacy_finished_mapping["schema"] = SDF_SEARCH_CHECKPOINT_SCHEMA_V1
    legacy_finished_mapping["algorithm_version"] = (
        "missipy.research.sdf_search_algorithm.v1"
    )
    legacy_finished_mapping.pop("started_at")
    legacy_finished_mapping.pop("finished_at")
    legacy_finished = sdf_search_checkpoint_from_mapping(
        legacy_finished_mapping
    )
    assert legacy_finished.stage == "finished"
    assert legacy_finished.finished_at is None
    assert legacy_finished.started_at == root.created_at
    with pytest.raises(SDFRecoveryContractError, match="cannot retain a frontier"):
        replace(budget_stopped, stop_reason="frontier_exhausted")
    with pytest.raises(
        SDFRecoveryContractError, match="model-call ceiling"
    ):
        replace(budget_stopped, stop_reason="model_budget")
    with pytest.raises(
        SDFRecoveryContractError, match="completed candidates must have an assessment"
    ):
        replace(checkpoint, assessments=())
    smaller_budget = SDFSearchBudget(
        schema=SDF_SEARCH_BUDGET_SCHEMA,
        max_candidates=7,
        max_depth=3,
        max_model_calls=2,
        max_consultations=9,
        max_tool_calls=5,
    )
    with pytest.raises(SDFRecoveryContractError, match="usage budget"):
        replace(
            checkpoint,
            budget=smaller_budget,
            budget_digest=sdf_search_budget_digest(smaller_budget),
        )


def test_sdf_ambiguous_gateway_operation_blocks_automatic_resume() -> None:
    identity = _run_identity()
    budget = SDFSearchBudget(
        schema=SDF_SEARCH_BUDGET_SCHEMA,
        max_candidates=7,
        max_depth=3,
        max_model_calls=12,
        max_consultations=9,
        max_tool_calls=5,
    )
    ambiguous = _gateway_receipt(
        identity,
        operation="consult",
        recipient_ref="laboratory:physics",
        state="ambiguous",
    )
    checkpoint = build_sdf_search_checkpoint(
        run_identity=identity,
        sequence=1,
        previous_revision_ref=None,
        budget=budget,
        stage="consult",
        frontier_candidate_refs=(),
        candidates=(_candidate(),),
        completed_candidate_refs=(),
        consultations=(),
        assessments=(),
        operation_receipts=(ambiguous,),
        model_calls_used=0,
        consultations_used=0,
        tool_calls_used=0,
        active_candidate_ref="sdf-candidate:root",
    )
    assert checkpoint.requires_gateway_receipt_reconciliation
    mapping = sdf_search_checkpoint_to_mapping(checkpoint)
    assert sdf_search_checkpoint_from_mapping(mapping) == checkpoint
    with pytest.raises(SDFRecoveryContractError, match="counters"):
        replace(checkpoint, model_calls_used=1)
    with pytest.raises(SDFRecoveryContractError, match="unacknowledged"):
        replace(ambiguous, consultations_used=1)
    with pytest.raises(
        SDFRecoveryContractError, match="match the checkpoint stage"
    ):
        replace(checkpoint, stage="assess")


def test_sdf_canonical_json_digest_rejects_non_finite_numbers() -> None:
    with pytest.raises(ValueError):
        sdf_canonical_mapping_digest({"score": float("nan")})
    with pytest.raises(ValueError):
        sdf_canonical_mapping_digest({"score": float("inf")})


def test_sdf_checkpoint_rejects_mismatched_budget_and_noncanonical_fields() -> None:
    identity = _run_identity()
    budget = SDFSearchBudget(
        schema=SDF_SEARCH_BUDGET_SCHEMA,
        max_candidates=7,
        max_depth=3,
        max_model_calls=12,
        max_consultations=9,
        max_tool_calls=5,
    )
    checkpoint = build_sdf_search_checkpoint(
        run_identity=identity,
        sequence=1,
        previous_revision_ref=None,
        budget=budget,
        stage="ready",
        frontier_candidate_refs=("sdf-candidate:root",),
        candidates=(_candidate(),),
        completed_candidate_refs=(),
        consultations=(),
        assessments=(),
        operation_receipts=(),
        model_calls_used=0,
        consultations_used=0,
        tool_calls_used=0,
    )
    with pytest.raises(SDFRecoveryContractError, match="budget_digest"):
        replace(checkpoint, budget_digest="d" * 64)
    with pytest.raises(ValueError, match="non-canonical"):
        sdf_search_checkpoint_from_mapping(
            {**sdf_search_checkpoint_to_mapping(checkpoint), "debug": True}
        )
