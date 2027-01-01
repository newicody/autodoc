from __future__ import annotations

import asyncio
from dataclasses import replace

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
    SDFCandidateAssessment,
    SDFConsultation,
    SDFMetricScore,
    SDFPlanCandidate,
    SDFSearchBudget,
)
from contracts.sdf_specialist_recovery import build_sdf_run_identity
from experts.sdf_research_specialist import (
    SDFCellOperationResult,
    SDFResearchSpecialist,
    SDFResearchSpecialistError,
    SDFVariantBatch,
    sdf_cell_operation_result_digest,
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


class _Cell:
    def __init__(
        self,
        *,
        lose_first_consult_reply: bool = False,
        hide_committed_receipt: bool = False,
        expose_consult: bool = True,
    ) -> None:
        self.receipts: dict[str, SDFCellOperationResult] = {}
        self.request_digests: dict[str, str] = {}
        self.calls: dict[str, int] = {}
        self.lose_first_consult_reply = lose_first_consult_reply
        self.hide_committed_receipt = hide_committed_receipt
        self.expose_consult = expose_consult

    def recipient_ref(self, operation, candidate) -> str | None:
        if operation == "consult" and not self.expose_consult:
            return None
        return f"component:sdf-test-{operation}"

    async def find_receipt(
        self,
        *,
        recipient_ref,
        idempotency_key,
        request_digest,
    ):
        if self.request_digests.get(idempotency_key) not in {
            None,
            request_digest,
        }:
            raise AssertionError("idempotency key reused with another request")
        if self.hide_committed_receipt:
            return None
        return self.receipts.get(idempotency_key)

    def _record(
        self,
        operation: str,
        *,
        recipient_ref: str,
        idempotency_key: str,
        request_digest: str,
        value: object,
        model_calls_used: int = 0,
        tool_calls_used: int = 0,
    ) -> SDFCellOperationResult:
        previous_digest = self.request_digests.get(idempotency_key)
        if previous_digest is not None and previous_digest != request_digest:
            raise AssertionError("idempotency key reused with another request")
        existing = self.receipts.get(idempotency_key)
        if existing is not None:
            return existing
        response = SDFCellOperationResult(
            recipient_ref=recipient_ref,
            idempotency_key=idempotency_key,
            request_digest=request_digest,
            cell_receipt_ref=(
                f"cell-receipt:{operation}-"
                f"{idempotency_key.removeprefix('sdf-idempotency:')[:16]}"
            ),
            response_digest=sdf_cell_operation_result_digest(
                operation,
                value,
                model_calls_used=model_calls_used,
                tool_calls_used=tool_calls_used,
            ),
            value=value,
            model_calls_used=model_calls_used,
            tool_calls_used=tool_calls_used,
        )
        self.request_digests[idempotency_key] = request_digest
        self.receipts[idempotency_key] = response
        self.calls[operation] = self.calls.get(operation, 0) + 1
        if operation == "consult" and self.lose_first_consult_reply:
            self.lose_first_consult_reply = False
            raise RuntimeError("simulated lost cell response after commit")
        return response

    async def consult(
        self,
        candidate,
        *,
        max_consultations,
        recipient_ref,
        idempotency_key,
        request_digest,
    ):
        assert max_consultations > 0
        value = (
            SDFConsultation(
                schema=SDF_CONSULTATION_SCHEMA,
                consultation_ref=(
                    f"sdf-consultation:{candidate.candidate_ref.split(':', 1)[1]}"
                ),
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
        return self._record(
            "consult",
            recipient_ref=recipient_ref,
            idempotency_key=idempotency_key,
            request_digest=request_digest,
            value=value,
        )

    async def assess(
        self,
        candidate,
        consultations,
        *,
        max_model_calls,
        max_tool_calls,
        recipient_ref,
        idempotency_key,
        request_digest,
    ):
        assert isinstance(consultations, tuple)
        assert max_model_calls >= 1
        assert max_tool_calls >= 0
        score = 0.6 if candidate.depth == 0 else 0.9
        value = _assessment(candidate.candidate_ref, score)
        return self._record(
            "assess",
            recipient_ref=recipient_ref,
            idempotency_key=idempotency_key,
            request_digest=request_digest,
            value=value,
            model_calls_used=value.model_call_count,
            tool_calls_used=value.tool_call_count,
        )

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
        recipient_ref,
        idempotency_key,
        request_digest,
    ):
        assert assessment.candidate_ref == candidate.candidate_ref
        assert isinstance(consultations, tuple)
        if candidate.depth == 0:
            value = SDFVariantBatch(
                candidates=(
                    _candidate(
                        "sdf-candidate:refined",
                        parent_candidate_ref=candidate.candidate_ref,
                        depth=next_depth,
                    ),
                ),
                model_calls_used=1,
            )
        else:
            value = SDFVariantBatch(candidates=(), model_calls_used=1)
        return self._record(
            "propose_variants",
            recipient_ref=recipient_ref,
            idempotency_key=idempotency_key,
            request_digest=request_digest,
            value=value,
            model_calls_used=value.model_calls_used,
            tool_calls_used=value.tool_calls_used,
        )


def _run_identity():
    return build_sdf_run_identity(
        scheduler_command_ref="scheduler-command:sdf-specialist-test",
        work_package_ref=_WORK_PACKAGE_REF,
        source_proposal_ref=_PROPOSAL_REF,
        provenance_root_digest="b" * 64,
        scientist_ref="research-scientist:sdf",
    )


def _specialist(_cell: _Cell) -> SDFResearchSpecialist:
    scientist = ResearchScientist(
        scientist_ref="research-scientist:sdf",
        display_name="SDF",
        created_at=_TIMESTAMP,
    )
    return SDFResearchSpecialist(scientist=scientist)


def _analyze(
    specialist: SDFResearchSpecialist,
    cell: _Cell,
    *args,
    **kwargs,
):
    return specialist.analyze(
        *args,
        recipient_ref=cell.recipient_ref,
        find_operation_receipt=cell.find_receipt,
        consult_operation=cell.consult,
        assess_operation=cell.assess,
        propose_variants_operation=cell.propose_variants,
        **kwargs,
    )


def _budget() -> SDFSearchBudget:
    return SDFSearchBudget(
        schema=SDF_SEARCH_BUDGET_SCHEMA,
        max_candidates=4,
        max_depth=2,
        max_model_calls=10,
        max_consultations=10,
        max_tool_calls=10,
    )


def _checkpoint_writer(checkpoints):
    async def write(checkpoint):
        checkpoints.append(checkpoint)
        run_digest = checkpoint.run_identity.run_ref.removeprefix("sdf-run:")
        return {
            "revision_ref": (
                f"context-revision:sdf-run-{run_digest}:{checkpoint.sequence}"
            ),
            "checkpoint_ref": checkpoint.checkpoint_ref,
            "idempotent_readback": True,
        }

    return write


def test_sdf_search_consults_and_returns_pareto_frontier() -> None:
    cell = _Cell()
    specialist = _specialist(cell)
    checkpoints = []

    result = asyncio.run(
        _analyze(specialist, cell,
            _candidate("sdf-candidate:initial"),
            budget=_budget(),
            run_identity=_run_identity(),
            checkpoint_writer=_checkpoint_writer(checkpoints),
        )
    )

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
    assert checkpoints[-1].stage == "finished"
    assert checkpoints[-1].started_at == _TIMESTAMP
    assert checkpoints[-1].finished_at == _TIMESTAMP
    assert checkpoints[-1].final_report_ref == result.report.report_ref


def test_sdf_retries_uncommitted_initial_checkpoint_with_same_payload() -> None:
    cell = _Cell()
    specialist = _specialist(cell)
    initial = _candidate("sdf-candidate:initial")
    identity = _run_identity()
    stored_objects = {}
    fail_first_write = True

    async def writer(checkpoint):
        nonlocal fail_first_write
        previous = stored_objects.get(checkpoint.sequence)
        if previous is not None:
            assert previous == checkpoint
        stored_objects[checkpoint.sequence] = checkpoint
        if checkpoint.sequence == 1 and fail_first_write:
            fail_first_write = False
            raise RuntimeError("simulated failure before revision commit")
        run_digest = checkpoint.run_identity.run_ref.removeprefix("sdf-run:")
        return {
            "revision_ref": (
                f"context-revision:sdf-run-{run_digest}:{checkpoint.sequence}"
            ),
            "checkpoint_ref": checkpoint.checkpoint_ref,
            "idempotent_readback": True,
        }

    try:
        asyncio.run(
            _analyze(specialist, cell,
                initial,
                budget=_budget(),
                run_identity=identity,
                checkpoint_writer=writer,
            )
        )
    except RuntimeError as exc:
        assert "before revision commit" in str(exc)
    else:
        raise AssertionError("simulated pre-revision failure did not interrupt run")

    assert cell.calls == {}
    first_checkpoint = stored_objects[1]
    result = asyncio.run(
        _analyze(specialist, cell,
            initial,
            budget=_budget(),
            run_identity=identity,
            checkpoint_writer=writer,
        )
    )

    assert stored_objects[1] == first_checkpoint
    assert first_checkpoint.started_at == initial.created_at
    assert result.report.stop_reason == "frontier_exhausted"


def test_sdf_checkpoint_writer_must_confirm_readback_before_cell_calls() -> None:
    cell = _Cell()
    specialist = _specialist(cell)

    async def invalid_writer(checkpoint):
        return {
            "revision_ref": "context-revision:wrong",
            "checkpoint_ref": checkpoint.checkpoint_ref,
            "idempotent_readback": False,
        }

    try:
        asyncio.run(
            _analyze(specialist, cell,
                _candidate("sdf-candidate:initial"),
                budget=_budget(),
                run_identity=_run_identity(),
                checkpoint_writer=invalid_writer,
            )
        )
    except SDFResearchSpecialistError as exc:
        assert "exact durable readback" in str(exc)
    else:
        raise AssertionError("an unverified checkpoint was accepted")

    assert cell.calls == {}


def test_sdf_resume_reconciles_committed_cell_receipt_after_lost_reply() -> None:
    cell = _Cell(lose_first_consult_reply=True)
    specialist = _specialist(cell)
    checkpoints = []
    writer = _checkpoint_writer(checkpoints)

    try:
        asyncio.run(
            _analyze(specialist, cell,
                _candidate("sdf-candidate:initial"),
                budget=_budget(),
                run_identity=_run_identity(),
                checkpoint_writer=writer,
            )
        )
    except RuntimeError as exc:
        assert "lost cell response" in str(exc)
    else:
        raise AssertionError("simulated lost response did not interrupt the run")

    interrupted = checkpoints[-1]
    assert interrupted.stage == "consult"
    assert interrupted.requires_cell_receipt_reconciliation is True
    assert interrupted.operation_receipts[-1].state == "ambiguous"

    result = asyncio.run(
        _analyze(specialist, cell,
            _candidate("sdf-candidate:initial"),
            budget=_budget(),
            run_identity=_run_identity(),
            checkpoint_writer=writer,
            resume_checkpoint=interrupted,
        )
    )

    assert result.report.stop_reason == "frontier_exhausted"
    assert cell.calls["consult"] == 2
    assert result.report.consultations_used == 2
    assert checkpoints[-1].stage == "finished"



def test_sdf_search_continues_without_optional_consultation_target() -> None:
    cell = _Cell(expose_consult=False)
    specialist = _specialist(cell)
    checkpoints = []

    result = asyncio.run(
        _analyze(
            specialist,
            cell,
            _candidate("sdf-candidate:initial"),
            budget=_budget(),
            run_identity=_run_identity(),
            checkpoint_writer=_checkpoint_writer(checkpoints),
        )
    )

    assert result.report.consultations_used == 0
    assert result.consultations == ()
    assert cell.calls.get("consult", 0) == 0
    assert result.report.stop_reason == "frontier_exhausted"


def test_sdf_ambiguous_cell_operation_is_not_repeated_without_receipt() -> None:
    cell = _Cell(
        lose_first_consult_reply=True,
        hide_committed_receipt=True,
    )
    specialist = _specialist(cell)
    checkpoints = []
    writer = _checkpoint_writer(checkpoints)

    try:
        asyncio.run(
            _analyze(
                specialist,
                cell,
                _candidate("sdf-candidate:initial"),
                budget=_budget(),
                run_identity=_run_identity(),
                checkpoint_writer=writer,
            )
        )
    except RuntimeError as exc:
        assert "lost cell response" in str(exc)
    else:
        raise AssertionError("simulated lost response did not interrupt the run")

    interrupted = checkpoints[-1]
    try:
        asyncio.run(
            _analyze(
                specialist,
                cell,
                _candidate("sdf-candidate:initial"),
                budget=_budget(),
                run_identity=_run_identity(),
                checkpoint_writer=writer,
                resume_checkpoint=interrupted,
            )
        )
    except SDFResearchSpecialistError as exc:
        assert "refusing to repeat" in str(exc)
    else:
        raise AssertionError("ambiguous operation was repeated without a receipt")

    assert cell.calls["consult"] == 1

def test_sdf_final_checkpoint_is_identical_after_uncommitted_object() -> None:
    cell = _Cell()
    specialist = _specialist(cell)
    initial = _candidate("sdf-candidate:initial")
    identity = _run_identity()
    objects = {}
    committed = {}
    fail_final_write = True

    async def writer(checkpoint):
        nonlocal fail_final_write
        previous = objects.get(checkpoint.sequence)
        if previous is not None:
            assert previous == checkpoint
        objects[checkpoint.sequence] = checkpoint
        if checkpoint.stage == "finished" and fail_final_write:
            fail_final_write = False
            raise RuntimeError("simulated failure before final revision commit")
        committed[checkpoint.sequence] = checkpoint
        run_digest = checkpoint.run_identity.run_ref.removeprefix("sdf-run:")
        return {
            "revision_ref": (
                f"context-revision:sdf-run-{run_digest}:{checkpoint.sequence}"
            ),
            "checkpoint_ref": checkpoint.checkpoint_ref,
            "idempotent_readback": True,
        }

    try:
        asyncio.run(
            _analyze(specialist, cell,
                initial,
                budget=_budget(),
                run_identity=identity,
                checkpoint_writer=writer,
            )
        )
    except RuntimeError as exc:
        assert "before final revision commit" in str(exc)
    else:
        raise AssertionError("simulated final revision failure did not interrupt run")

    uncommitted_final = objects[max(objects)]
    previous_committed = committed[max(committed)]
    assert uncommitted_final.stage == "finished"
    assert previous_committed.stage != "finished"

    restored = asyncio.run(
        _analyze(specialist, cell,
            initial,
            budget=_budget(),
            run_identity=identity,
            checkpoint_writer=writer,
            resume_checkpoint=previous_committed,
        )
    )

    assert objects[uncommitted_final.sequence] == uncommitted_final
    assert committed[uncommitted_final.sequence] == uncommitted_final
    assert restored.report.stop_reason == "frontier_exhausted"


def test_sdf_budget_final_checkpoint_replay_does_not_consume_pending_frontier() -> None:
    cell = _Cell()
    specialist = _specialist(cell)
    initial = _candidate("sdf-candidate:initial")
    identity = _run_identity()
    budget = SDFSearchBudget(
        schema=SDF_SEARCH_BUDGET_SCHEMA,
        max_candidates=4,
        max_depth=2,
        max_model_calls=2,
        max_consultations=10,
        max_tool_calls=10,
    )
    objects = {}
    committed = {}
    fail_final_write = True

    async def writer(checkpoint):
        nonlocal fail_final_write
        previous = objects.get(checkpoint.sequence)
        if previous is not None:
            assert previous == checkpoint
        objects[checkpoint.sequence] = checkpoint
        if checkpoint.stage == "finished" and fail_final_write:
            fail_final_write = False
            raise RuntimeError("simulated budget-final revision interruption")
        committed[checkpoint.sequence] = checkpoint
        run_digest = checkpoint.run_identity.run_ref.removeprefix("sdf-run:")
        return {
            "revision_ref": (
                f"context-revision:sdf-run-{run_digest}:{checkpoint.sequence}"
            ),
            "checkpoint_ref": checkpoint.checkpoint_ref,
            "idempotent_readback": True,
        }

    try:
        asyncio.run(
            _analyze(specialist, cell,
                initial,
                budget=budget,
                run_identity=identity,
                checkpoint_writer=writer,
            )
        )
    except RuntimeError as exc:
        assert "budget-final revision interruption" in str(exc)
    else:
        raise AssertionError("simulated budget-final failure did not interrupt run")

    uncommitted_final = objects[max(objects)]
    previous_committed = committed[max(committed)]
    assert uncommitted_final.stop_reason == "model_budget"
    assert uncommitted_final.frontier_candidate_refs == (
        "sdf-candidate:refined",
    )
    assert previous_committed.stage == "ready"

    calls_before_resume = dict(cell.calls)
    restored = asyncio.run(
        _analyze(specialist, cell,
            initial,
            budget=budget,
            run_identity=identity,
            checkpoint_writer=writer,
            resume_checkpoint=previous_committed,
        )
    )

    assert restored.report.stop_reason == "model_budget"
    assert restored.report.candidate_refs == (
        "sdf-candidate:initial",
        "sdf-candidate:refined",
    )
    assert restored.report.assessment_refs == (
        "sdf-assessment:initial",
    )
    assert restored.report.consultations_used == 1
    assert cell.calls == calls_before_resume
    assert objects[uncommitted_final.sequence] == uncommitted_final
    assert committed[uncommitted_final.sequence] == uncommitted_final


def test_sdf_resume_rejects_receipt_digest_that_does_not_match_saved_result() -> None:
    cell = _Cell()
    specialist = _specialist(cell)
    checkpoints = []
    initial = _candidate("sdf-candidate:initial")
    identity = _run_identity()

    asyncio.run(
        _analyze(specialist, cell,
            initial,
            budget=_budget(),
            run_identity=identity,
            checkpoint_writer=_checkpoint_writer(checkpoints),
        )
    )
    finished = checkpoints[-1]
    receipts = list(finished.operation_receipts)
    receipts[0] = replace(receipts[0], response_digest="0" * 64)
    tampered = replace(finished, operation_receipts=tuple(receipts))
    calls_before = dict(cell.calls)

    try:
        asyncio.run(
            _analyze(specialist, cell,
                initial,
                budget=_budget(),
                run_identity=identity,
                checkpoint_writer=_checkpoint_writer(checkpoints),
                resume_checkpoint=tampered,
            )
        )
    except SDFResearchSpecialistError as exc:
        assert "receipt digest" in str(exc)
    else:
        raise AssertionError("checkpoint with a mismatched receipt digest was accepted")

    assert cell.calls == calls_before


def test_sdf_finished_resume_returns_same_report_without_cell_calls() -> None:
    cell = _Cell()
    specialist = _specialist(cell)
    checkpoints = []
    writer = _checkpoint_writer(checkpoints)
    initial = _candidate("sdf-candidate:initial")
    run_identity = _run_identity()

    first = asyncio.run(
        _analyze(specialist, cell,
            initial,
            budget=_budget(),
            run_identity=run_identity,
            checkpoint_writer=writer,
        )
    )
    call_counts = dict(cell.calls)
    checkpoint_count = len(checkpoints)
    restored = asyncio.run(
        _analyze(specialist, cell,
            initial,
            budget=_budget(),
            run_identity=run_identity,
            checkpoint_writer=writer,
            resume_checkpoint=checkpoints[-1],
        )
    )

    assert restored == first
    assert cell.calls == call_counts
    assert len(checkpoints) == checkpoint_count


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
        SDFResearchSpecialist(scientist=scientist)
    except ValueError as exc:
        assert "research-scientist:sdf" in str(exc)
    else:
        raise AssertionError("non-SDF identity was accepted")



def test_candidate_budget_one_still_evaluates_the_root_candidate() -> None:
    cell = _Cell()
    specialist = _specialist(cell)
    checkpoints = []
    budget = SDFSearchBudget(
        schema=SDF_SEARCH_BUDGET_SCHEMA,
        max_candidates=1,
        max_depth=1,
        max_model_calls=10,
        max_consultations=10,
        max_tool_calls=10,
    )

    result = asyncio.run(
        _analyze(
            specialist,
            cell,
            _candidate("sdf-candidate:initial"),
            budget=budget,
            run_identity=_run_identity(),
            checkpoint_writer=_checkpoint_writer(checkpoints),
        )
    )

    assert result.report.candidate_refs == ("sdf-candidate:initial",)
    assert len(result.assessments) == 1
    assert result.report.stop_reason == "candidate_budget"
    assert cell.calls.get("consult") == 1
    assert cell.calls.get("assess") == 1
    assert cell.calls.get("propose_variants", 0) == 0


def _intake_invocation_and_identity():
    from contracts.sdf_intake_invocation_0301 import (
        build_sdf_intake_invocation_request,
    )
    from contracts.sdf_specialist_recovery import build_sdf_intake_run_identity

    request = build_sdf_intake_invocation_request(
        intake_ref="github-research-intake:root",
        intake_revision_ref="context-revision:github-research-intake-root",
        work_package_ref=_WORK_PACKAGE_REF,
        authoritative_request_ref="github-request:issue-42",
        authoritative_request_digest="c" * 64,
        source_proposal_ref=_PROPOSAL_REF,
        subject_artifact_ref="artifact:human-issue-42",
        scientist_ref="research-scientist:sdf",
        created_at=_TIMESTAMP,
    )
    identity = build_sdf_intake_run_identity(
        intake_ref=request.intake_ref,
        intake_revision_ref=request.intake_revision_ref,
        authoritative_request_ref=request.authoritative_request_ref,
        authoritative_request_digest=request.authoritative_request_digest,
        work_package_ref=request.work_package_ref,
        source_proposal_ref=request.source_proposal_ref,
        provenance_root_digest="d" * 64,
        scientist_ref=request.scientist_ref,
    )
    return request, identity


def _finished_intake_search():
    request, identity = _intake_invocation_and_identity()
    candidate = replace(
        _candidate("sdf-candidate:initial"),
        evidence_refs=("artifact:copilot-plan", request.subject_artifact_ref),
    )
    cell = _Cell(expose_consult=False)
    checkpoints = []
    result = asyncio.run(
        _analyze(
            _specialist(cell),
            cell,
            candidate,
            budget=_budget(),
            run_identity=identity,
            checkpoint_writer=_checkpoint_writer(checkpoints),
        )
    )
    return request, result, checkpoints[-1]


def test_finished_checkpoint_reconstructs_the_exact_report_and_submission():
    from contracts.sdf_scheduler_report_0311 import (
        build_sdf_scheduler_report_submission,
        sdf_scheduler_report_submission_from_mapping,
    )
    from experts.sdf_research_specialist import (
        sdf_research_result_from_finished_checkpoint,
    )

    request, result, checkpoint = _finished_intake_search()
    restored = sdf_research_result_from_finished_checkpoint(checkpoint)
    assert restored == result

    submission = build_sdf_scheduler_report_submission(
        invocation_ref=request.invocation_ref,
        checkpoint=checkpoint,
        report=restored.report,
    )
    assert sdf_scheduler_report_submission_from_mapping(
        submission.to_mapping()
    ) == submission
    assert submission.to_mapping()["scheduler_admission_granted"] is False
    assert submission.to_mapping()["execution_authorized"] is False

    altered = {
        **submission.to_mapping(),
        "scheduler_admission_granted": True,
    }
    try:
        sdf_scheduler_report_submission_from_mapping(altered)
    except ValueError as exc:
        assert "pre-admission" in str(exc)
    else:
        raise AssertionError("an admission-bearing report notification was accepted")


class _ReportAuthorityClient:
    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}

    async def execute(self, operation, arguments, **_kwargs):
        if operation == "context.object.get":
            return {"object": self.objects.get(str(arguments["object_ref"]))}
        if operation == "context.object.put":
            item = dict(arguments)
            object_ref = str(item["object_ref"])
            previous = self.objects.get(object_ref)
            if previous is not None and previous != item:
                raise RuntimeError("immutable object conflict")
            self.objects[object_ref] = item
            return {"entity_ref": object_ref}
        if operation == "context.revision.get":
            return {
                "revision": self.revisions.get(str(arguments["revision_ref"]))
            }
        if operation == "context.revision.put":
            item = dict(arguments)
            revision_ref = str(item["revision_ref"])
            previous = self.revisions.get(revision_ref)
            if previous is not None and previous != item:
                raise RuntimeError("immutable revision conflict")
            self.revisions[revision_ref] = item
            return {"entity_ref": revision_ref}
        if operation == "context.revision.bundle.read":
            revision = self.revisions.get(str(arguments["revision_ref"]))
            if revision is None:
                return {"revision": None, "objects": []}
            refs = {
                item["object_ref"]
                for item in revision["memberships"]
            }
            return {
                "revision": revision,
                "objects": [
                    item for ref, item in self.objects.items() if ref in refs
                ],
            }
        raise AssertionError(f"unexpected PostgreSQL operation: {operation}")


def test_scheduler_report_receipt_is_append_only_read_back_and_replay_safe():
    from context.sdf_scheduler_report_handoff_0311 import (
        persist_sdf_scheduler_report_receipt_cellular,
    )
    from contracts.sdf_scheduler_report_0311 import (
        build_sdf_scheduler_report_submission,
    )

    request, result, checkpoint = _finished_intake_search()
    submission = build_sdf_scheduler_report_submission(
        invocation_ref=request.invocation_ref,
        checkpoint=checkpoint,
        report=result.report,
    )
    client = _ReportAuthorityClient()

    first = asyncio.run(
        persist_sdf_scheduler_report_receipt_cellular(client, submission)
    )
    replay = asyncio.run(
        persist_sdf_scheduler_report_receipt_cellular(client, submission)
    )

    assert first.readback_verified is True
    assert first.status == "recorded"
    assert first.replayed is False
    assert replay.status == "replay"
    assert replay.replayed is True
    assert replay.revision_ref == first.revision_ref
    assert len(client.objects) == 1
    assert len(client.revisions) == 1
    revision = next(iter(client.revisions.values()))
    assert revision["parent_revision_refs"] == [
        submission.checkpoint_revision_ref
    ]
    assert revision["validation_status"] == "proposed"


@pytest.mark.asyncio
async def test_scheduler_receives_sdf_report_through_its_owned_dispatcher(
    monkeypatch,
):
    from types import SimpleNamespace

    import context.postgresql_cell_client_0287 as postgresql_client_module
    import context.sdf_intake_invocation_persistence_0301 as invocation_module
    import context.sdf_scheduler_report_handoff_0311 as receipt_module
    from contracts.component import Component
    from contracts.event import Event, EventType, Request
    from contracts.lifecycle import ComponentState
    from contracts.sdf_scheduler_report_0311 import (
        build_sdf_scheduler_report_submission,
    )
    from kernel.dispatcher import Dispatcher
    from kernel.event_bus import EventBus
    from kernel.queue import PriorityQueue
    from kernel.registry import Registry
    from kernel.scheduler import Scheduler
    from runtime.component import ComponentProxy

    request, result, checkpoint = _finished_intake_search()
    submission = build_sdf_scheduler_report_submission(
        invocation_ref=request.invocation_ref,
        checkpoint=checkpoint,
        report=result.report,
    )

    class _SDFReportSource(Component):
        name = "component:sdf-research-specialist"

        async def tick(self):
            while True:
                await asyncio.sleep(60)
                yield Event(EventType.TICK, source=self.name)

        async def context(self):
            return {"status": "running"}

    class _PostgreSqlClient:
        def __init__(self, _scheduler):
            pass

        async def get_latest_sdf_checkpoint(self, *, run_ref):
            assert run_ref == checkpoint.run_identity.run_ref
            return checkpoint

    async def load_invocation(_client, invocation_ref):
        assert invocation_ref == request.invocation_ref
        return request

    replay_statuses = iter(("recorded", "replay"))

    async def persist_receipt(_client, _submission):
        status = next(replay_statuses)
        return SimpleNamespace(
            status=status,
            readback_verified=True,
            receipt_ref="sdf-scheduler-report-receipt:durable",
            revision_ref="context-revision:sdf-scheduler-report-durable:1",
        )

    monkeypatch.setattr(
        postgresql_client_module,
        "PostgreSqlCellClient",
        _PostgreSqlClient,
    )
    monkeypatch.setattr(
        invocation_module,
        "load_sdf_intake_invocation_cellular",
        load_invocation,
    )
    monkeypatch.setattr(
        receipt_module,
        "persist_sdf_scheduler_report_receipt_cellular",
        persist_receipt,
    )

    bus = EventBus()
    registry = Registry()
    scheduler = Scheduler(
        queue=PriorityQueue(),
        dispatcher=Dispatcher(bus),
        event_bus=bus,
        registry=registry,
        cellular_producers_enabled=False,
    )
    proxy = ComponentProxy(_SDFReportSource(), scheduler)
    registry.register(proxy.name, proxy)
    reply = asyncio.get_running_loop().create_future()
    event = Event(
        type=EventType.SDF_RESEARCH_REPORT,
        source="component:sdf-research-specialist",
        dest="scheduler",
        payload=submission.to_mapping(),
        correlation_id=submission.submission_ref,
        request=Request(reply=reply),
        metadata={
            "schema": submission.schema,
            "submission_ref": submission.submission_ref,
            "payload_digest": submission.payload_digest,
        },
    )
    running = asyncio.create_task(scheduler.run())
    try:
        for _ in range(1000):
            if scheduler.running and proxy.state is ComponentState.RUNNING:
                break
            await asyncio.sleep(0)
        assert proxy.state is ComponentState.RUNNING
        await proxy.emit_event(event)
        first = await asyncio.wait_for(reply, timeout=1)
        assert first["status"] == "recorded"
        assert first["readback_verified"] is True
        assert first["scheduler_admission_performed"] is False
        assert first["candidate_graph_created"] is False
        assert first["specialist_execution_started"] is False
        assert scheduler.received_sdf_research_reports[
            submission.submission_ref
        ] == submission.to_mapping()

        replay_reply = asyncio.get_running_loop().create_future()
        replay_event = Event(
            type=EventType.SDF_RESEARCH_REPORT,
            source="component:sdf-research-specialist",
            dest="scheduler",
            payload=submission.to_mapping(),
            correlation_id=submission.submission_ref,
            request=Request(reply=replay_reply),
            metadata={
                "schema": submission.schema,
                "submission_ref": submission.submission_ref,
                "payload_digest": submission.payload_digest,
            },
        )
        await proxy.emit_event(replay_event)
        replay = await asyncio.wait_for(replay_reply, timeout=1)
        assert replay["status"] == "replay"
        assert replay["scheduler_admission_performed"] is False
    finally:
        if scheduler.running:
            await scheduler.shutdown()
        await asyncio.wait_for(running, timeout=1)
