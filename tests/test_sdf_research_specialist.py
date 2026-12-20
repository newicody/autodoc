from __future__ import annotations

from dataclasses import replace
import asyncio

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
    SDFGatewayOperationResult,
    SDFResearchSpecialist,
    SDFResearchSpecialistError,
    SDFVariantBatch,
    sdf_gateway_operation_result_digest,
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
    def __init__(self, *, lose_first_consult_reply: bool = False) -> None:
        self.receipts: dict[str, SDFGatewayOperationResult] = {}
        self.request_digests: dict[str, str] = {}
        self.calls: dict[str, int] = {}
        self.lose_first_consult_reply = lose_first_consult_reply

    def recipient_ref(self, operation, candidate) -> str:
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
    ) -> SDFGatewayOperationResult:
        previous_digest = self.request_digests.get(idempotency_key)
        if previous_digest is not None and previous_digest != request_digest:
            raise AssertionError("idempotency key reused with another request")
        existing = self.receipts.get(idempotency_key)
        if existing is not None:
            return existing
        response = SDFGatewayOperationResult(
            recipient_ref=recipient_ref,
            idempotency_key=idempotency_key,
            request_digest=request_digest,
            gateway_receipt_ref=(
                f"gateway-receipt:{operation}-"
                f"{idempotency_key.removeprefix('sdf-idempotency:')[:16]}"
            ),
            response_digest=sdf_gateway_operation_result_digest(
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
            raise RuntimeError("simulated lost gateway response after commit")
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
        assert consultations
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
        assert consultations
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


def _specialist(gateway: _Gateway) -> SDFResearchSpecialist:
    scientist = ResearchScientist(
        scientist_ref="research-scientist:sdf",
        display_name="SDF",
        created_at=_TIMESTAMP,
    )
    return SDFResearchSpecialist(
        gateway=gateway,
        scientist=scientist,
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
    gateway = _Gateway()
    specialist = _specialist(gateway)
    checkpoints = []

    result = asyncio.run(
        specialist.analyze(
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
    gateway = _Gateway()
    specialist = _specialist(gateway)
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
            specialist.analyze(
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

    assert gateway.calls == {}
    first_checkpoint = stored_objects[1]
    result = asyncio.run(
        specialist.analyze(
            initial,
            budget=_budget(),
            run_identity=identity,
            checkpoint_writer=writer,
        )
    )

    assert stored_objects[1] == first_checkpoint
    assert first_checkpoint.started_at == initial.created_at
    assert result.report.stop_reason == "frontier_exhausted"


def test_sdf_checkpoint_writer_must_confirm_readback_before_gateway_calls() -> None:
    gateway = _Gateway()
    specialist = _specialist(gateway)

    async def invalid_writer(checkpoint):
        return {
            "revision_ref": "context-revision:wrong",
            "checkpoint_ref": checkpoint.checkpoint_ref,
            "idempotent_readback": False,
        }

    try:
        asyncio.run(
            specialist.analyze(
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

    assert gateway.calls == {}


def test_sdf_resume_reconciles_committed_gateway_receipt_after_lost_reply() -> None:
    gateway = _Gateway(lose_first_consult_reply=True)
    specialist = _specialist(gateway)
    checkpoints = []
    writer = _checkpoint_writer(checkpoints)

    try:
        asyncio.run(
            specialist.analyze(
                _candidate("sdf-candidate:initial"),
                budget=_budget(),
                run_identity=_run_identity(),
                checkpoint_writer=writer,
            )
        )
    except RuntimeError as exc:
        assert "lost gateway response" in str(exc)
    else:
        raise AssertionError("simulated lost response did not interrupt the run")

    interrupted = checkpoints[-1]
    assert interrupted.stage == "consult"
    assert interrupted.requires_gateway_receipt_reconciliation is True
    assert interrupted.operation_receipts[-1].state == "ambiguous"

    result = asyncio.run(
        specialist.analyze(
            _candidate("sdf-candidate:initial"),
            budget=_budget(),
            run_identity=_run_identity(),
            checkpoint_writer=writer,
            resume_checkpoint=interrupted,
        )
    )

    assert result.report.stop_reason == "frontier_exhausted"
    assert gateway.calls["consult"] == 2
    assert result.report.consultations_used == 2
    assert checkpoints[-1].stage == "finished"


def test_sdf_final_checkpoint_is_identical_after_uncommitted_object() -> None:
    gateway = _Gateway()
    specialist = _specialist(gateway)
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
            specialist.analyze(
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
        specialist.analyze(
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
    gateway = _Gateway()
    specialist = _specialist(gateway)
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
            specialist.analyze(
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

    calls_before_resume = dict(gateway.calls)
    restored = asyncio.run(
        specialist.analyze(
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
    assert gateway.calls == calls_before_resume
    assert objects[uncommitted_final.sequence] == uncommitted_final
    assert committed[uncommitted_final.sequence] == uncommitted_final


def test_sdf_resume_rejects_receipt_digest_that_does_not_match_saved_result() -> None:
    gateway = _Gateway()
    specialist = _specialist(gateway)
    checkpoints = []
    initial = _candidate("sdf-candidate:initial")
    identity = _run_identity()

    asyncio.run(
        specialist.analyze(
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
    calls_before = dict(gateway.calls)

    try:
        asyncio.run(
            specialist.analyze(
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

    assert gateway.calls == calls_before


def test_sdf_finished_resume_returns_same_report_without_gateway_calls() -> None:
    gateway = _Gateway()
    specialist = _specialist(gateway)
    checkpoints = []
    writer = _checkpoint_writer(checkpoints)
    initial = _candidate("sdf-candidate:initial")
    run_identity = _run_identity()

    first = asyncio.run(
        specialist.analyze(
            initial,
            budget=_budget(),
            run_identity=run_identity,
            checkpoint_writer=writer,
        )
    )
    call_counts = dict(gateway.calls)
    checkpoint_count = len(checkpoints)
    restored = asyncio.run(
        specialist.analyze(
            initial,
            budget=_budget(),
            run_identity=run_identity,
            checkpoint_writer=writer,
            resume_checkpoint=checkpoints[-1],
        )
    )

    assert restored == first
    assert gateway.calls == call_counts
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
        SDFResearchSpecialist(
            gateway=_Gateway(),
            scientist=scientist,
        )
    except ValueError as exc:
        assert "research-scientist:sdf" in str(exc)
    else:
        raise AssertionError("non-SDF identity was accepted")
