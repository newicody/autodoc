"""Bounded initial research-plan exploration for the SDF specialist.

The specialist owns only its scientific exploration algorithm. The owning SDF
component performs external operations through its existing ComponentCellAccess
and passes those operation functions into the algorithm. Scheduler admission
and execution are deliberately out of scope.
"""
from __future__ import annotations

from collections import deque
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, replace

from contracts.research_scientist import ResearchScientist
from contracts.sdf_specialist import (
    SDF_SEARCH_REPORT_SCHEMA,
    SDFCandidateAssessment,
    SDFConsultation,
    SDFPlanCandidate,
    SDFSearchBudget,
    SDFSearchReport,
)
from contracts.sdf_specialist_codec import (
    sdf_candidate_assessment_to_mapping,
    sdf_consultation_to_mapping,
    sdf_plan_candidate_to_mapping,
)
from contracts.sdf_specialist_recovery import (
    SDF_CELL_OPERATION_RECEIPT_SCHEMA,
    SDF_SEARCH_ALGORITHM_VERSION,
    SDFCellOperationReceipt,
    SDFIntakeRunIdentity,
    SDFRunIdentity,
    SDFSearchCheckpoint,
    build_sdf_cell_operation_idempotency_key,
    build_sdf_search_checkpoint,
    sdf_search_budget_digest,
)
from contracts.sdf_specialist_recovery_codec import sdf_canonical_mapping_digest

SDF_SCIENTIST_REF = "research-scientist:sdf"
SDF_SPECIALIST_REF = "specialist:sdf"


class SDFResearchSpecialistError(ValueError):
    """Raised when an SDF cell response violates its bounded contract."""


@dataclass(frozen=True, slots=True)
class SDFVariantBatch:
    """Candidate variants produced by one bounded model/tool exploration call."""

    candidates: tuple[SDFPlanCandidate, ...]
    model_calls_used: int = 0
    tool_calls_used: int = 0

    def __post_init__(self) -> None:
        candidates = tuple(self.candidates)
        if not all(isinstance(item, SDFPlanCandidate) for item in candidates):
            raise SDFResearchSpecialistError(
                "variant batch must contain SDFPlanCandidate values"
            )
        refs = tuple(item.candidate_ref for item in candidates)
        if len(refs) != len(set(refs)):
            raise SDFResearchSpecialistError("variant candidate refs must be unique")
        object.__setattr__(self, "candidates", candidates)
        for name in ("model_calls_used", "tool_calls_used"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise SDFResearchSpecialistError(
                    f"{name} must be a non-negative integer"
                )


@dataclass(frozen=True, slots=True)
class SDFCellOperationResult:
    """Provider result paired with its durable, idempotency-keyed receipt."""

    recipient_ref: str
    idempotency_key: str
    request_digest: str
    cell_receipt_ref: str
    response_digest: str
    value: object
    model_calls_used: int = 0
    tool_calls_used: int = 0

    def __post_init__(self) -> None:
        if (
            not isinstance(self.recipient_ref, str)
            or ":" not in self.recipient_ref
            or not self.recipient_ref.split(":", 1)[0]
        ):
            raise SDFResearchSpecialistError(
                "recipient_ref must be a typed reference"
            )
        if (
            not isinstance(self.idempotency_key, str)
            or not self.idempotency_key.startswith("sdf-idempotency:")
        ):
            raise SDFResearchSpecialistError(
                "idempotency_key must use the SDF operation key namespace"
            )
        if (
            not isinstance(self.request_digest, str)
            or len(self.request_digest) != 64
            or any(
                character not in "0123456789abcdef"
                for character in self.request_digest
            )
        ):
            raise SDFResearchSpecialistError(
                "request_digest must be a lowercase SHA-256 digest"
            )
        if (
            not isinstance(self.cell_receipt_ref, str)
            or ":" not in self.cell_receipt_ref
            or not self.cell_receipt_ref.split(":", 1)[0]
        ):
            raise SDFResearchSpecialistError(
                "cell_receipt_ref must be a typed reference"
            )
        if (
            not isinstance(self.response_digest, str)
            or len(self.response_digest) != 64
            or any(
                character not in "0123456789abcdef"
                for character in self.response_digest
            )
        ):
            raise SDFResearchSpecialistError(
                "response_digest must be a lowercase SHA-256 digest"
            )
        for name in ("model_calls_used", "tool_calls_used"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise SDFResearchSpecialistError(
                    f"{name} must be a non-negative integer"
                )


def sdf_cell_operation_result_digest(
    operation: str,
    value: object,
    *,
    model_calls_used: int = 0,
    tool_calls_used: int = 0,
) -> str:
    """Digest the exact typed provider result and its declared usage counters."""
    if operation == "consult":
        if not isinstance(value, tuple) or not all(
            isinstance(item, SDFConsultation) for item in value
        ):
            raise TypeError("consult result must be a tuple of SDFConsultation")
        result_mapping: object = {
            "consultations": [
                sdf_consultation_to_mapping(item) for item in value
            ]
        }
    elif operation == "assess":
        if not isinstance(value, SDFCandidateAssessment):
            raise TypeError("assess result must be SDFCandidateAssessment")
        result_mapping = sdf_candidate_assessment_to_mapping(value)
    elif operation == "propose_variants":
        if not isinstance(value, SDFVariantBatch):
            raise TypeError("variant result must be SDFVariantBatch")
        result_mapping = {
            "schema": "missipy.research.sdf_variant_batch.v1",
            "candidates": [
                sdf_plan_candidate_to_mapping(item) for item in value.candidates
            ],
            "model_calls_used": value.model_calls_used,
            "tool_calls_used": value.tool_calls_used,
        }
    else:
        raise ValueError(f"unsupported SDF cell operation: {operation}")
    return sdf_canonical_mapping_digest(
        {
            "operation": operation,
            "result": result_mapping,
            "model_calls_used": model_calls_used,
            "tool_calls_used": tool_calls_used,
        }
    )


SDFRecipientResolver = Callable[
    [str, SDFPlanCandidate],
    str | None,
]
SDFOperationReceiptLookup = Callable[
    ...,
    Awaitable[SDFCellOperationResult | None],
]
SDFConsultOperation = Callable[..., Awaitable[SDFCellOperationResult]]
SDFAssessOperation = Callable[..., Awaitable[SDFCellOperationResult]]
SDFProposeVariantsOperation = Callable[..., Awaitable[SDFCellOperationResult]]


SDFCheckpointWriter = Callable[
    [SDFSearchCheckpoint],
    Awaitable[Mapping[str, object]],
]


@dataclass(frozen=True, slots=True)
class SDFResearchResult:
    """In-memory result handed back to the existing research intake path."""

    scientist: ResearchScientist
    report: SDFSearchReport
    pareto_candidates: tuple[SDFPlanCandidate, ...]
    candidates: tuple[SDFPlanCandidate, ...]
    assessments: tuple[SDFCandidateAssessment, ...]
    consultations: tuple[SDFConsultation, ...]


def _dominates(
    left: SDFCandidateAssessment,
    right: SDFCandidateAssessment,
) -> bool:
    left_scores = {item.dimension_ref: item for item in left.scores}
    right_scores = {item.dimension_ref: item for item in right.scores}
    if left_scores.keys() != right_scores.keys():
        return False

    strictly_better = False
    for dimension_ref, left_score in left_scores.items():
        right_score = right_scores[dimension_ref]
        if left_score.direction != right_score.direction:
            return False
        if left_score.direction == "maximize":
            if left_score.value < right_score.value:
                return False
            strictly_better = strictly_better or left_score.value > right_score.value
        else:
            if left_score.value > right_score.value:
                return False
            strictly_better = strictly_better or left_score.value < right_score.value
    return strictly_better


def _pareto_frontier(
    assessments: Sequence[SDFCandidateAssessment],
) -> tuple[str, ...]:
    frontier = tuple(
        assessment.candidate_ref
        for assessment in assessments
        if not any(
            other.candidate_ref != assessment.candidate_ref
            and _dominates(other, assessment)
            for other in assessments
        )
    )
    return tuple(sorted(frontier))


class SDFResearchSpecialist:
    """First specialist: analyze, consult and refine a plan before admission."""

    def __init__(
        self,
        *,
        scientist: ResearchScientist,
    ) -> None:
        if not isinstance(scientist, ResearchScientist):
            raise TypeError("scientist must be a durable ResearchScientist identity")
        if scientist.scientist_ref != SDF_SCIENTIST_REF:
            raise SDFResearchSpecialistError(
                f"scientist identity must be {SDF_SCIENTIST_REF}"
            )
        self._scientist = scientist

    @property
    def scientist(self) -> ResearchScientist:
        return self._scientist

    async def analyze(
        self,
        initial_candidate: SDFPlanCandidate,
        *,
        budget: SDFSearchBudget,
        run_identity: SDFRunIdentity | SDFIntakeRunIdentity,
        checkpoint_writer: SDFCheckpointWriter,
        recipient_ref: SDFRecipientResolver,
        find_operation_receipt: SDFOperationReceiptLookup,
        consult_operation: SDFConsultOperation,
        assess_operation: SDFAssessOperation,
        propose_variants_operation: SDFProposeVariantsOperation,
        resume_checkpoint: SDFSearchCheckpoint | None = None,
    ) -> SDFResearchResult:
        """Run or resume an ordered, receipt-reconciled, durable SDF exploration."""
        if not isinstance(initial_candidate, SDFPlanCandidate):
            raise TypeError("initial_candidate must be SDFPlanCandidate")
        if not isinstance(budget, SDFSearchBudget):
            raise TypeError("budget must be SDFSearchBudget")
        if not isinstance(run_identity, (SDFRunIdentity, SDFIntakeRunIdentity)):
            raise TypeError("run_identity must be a command- or intake-anchored SDF identity")
        if not callable(checkpoint_writer):
            raise TypeError("checkpoint_writer must be an async checkpoint writer")
        if (
            initial_candidate.depth != 0
            or initial_candidate.parent_candidate_ref is not None
        ):
            raise SDFResearchSpecialistError(
                "initial candidate must be the root candidate"
            )
        if (
            initial_candidate.source_proposal_ref != run_identity.source_proposal_ref
            or initial_candidate.work_package_ref != run_identity.work_package_ref
            or run_identity.scientist_ref != self._scientist.scientist_ref
        ):
            raise SDFResearchSpecialistError(
                "run identity does not match the candidate or SDF scientist"
            )
        operations = {
            "recipient_ref": recipient_ref,
            "find_operation_receipt": find_operation_receipt,
            "consult_operation": consult_operation,
            "assess_operation": assess_operation,
            "propose_variants_operation": propose_variants_operation,
        }
        for name, operation in operations.items():
            if not callable(operation):
                raise TypeError(f"{name} must be callable")

        def revision_ref(sequence: int) -> str:
            digest = run_identity.run_ref.removeprefix("sdf-run:")
            return f"context-revision:sdf-run-{digest}:{sequence}"

        if resume_checkpoint is None:
            # Root creation is part of the verified input and remains stable
            # if an uncommitted first checkpoint must be written again.
            started_at = initial_candidate.created_at
            candidate_by_ref: dict[str, SDFPlanCandidate] = {
                initial_candidate.candidate_ref: initial_candidate
            }
            frontier = deque((initial_candidate.candidate_ref,))
            completed_refs: list[str] = []
            consultation_by_ref: dict[str, SDFConsultation] = {}
            assessment_by_candidate: dict[str, SDFCandidateAssessment] = {}
            receipt_by_key: dict[str, SDFCellOperationReceipt] = {}
            model_calls_used = 0
            tool_calls_used = 0
            consultations_used = 0
            sequence = 1
            previous_revision_ref: str | None = None
            active_candidate_ref: str | None = None
            stage = "ready"
        else:
            checkpoint = resume_checkpoint
            if checkpoint.run_identity != run_identity:
                raise SDFResearchSpecialistError(
                    "resume checkpoint belongs to another SDF run"
                )
            if checkpoint.budget != budget:
                raise SDFResearchSpecialistError(
                    "resume budget differs from the immutable checkpoint budget"
                )
            if checkpoint.algorithm_version != SDF_SEARCH_ALGORITHM_VERSION:
                raise SDFResearchSpecialistError(
                    "resume checkpoint uses an unsupported SDF search algorithm version"
                )
            root = next(item for item in checkpoint.candidates if item.depth == 0)
            if root != initial_candidate:
                raise SDFResearchSpecialistError(
                    "resume root candidate differs from the durable checkpoint"
                )
            candidate_by_ref = {
                item.candidate_ref: item for item in checkpoint.candidates
            }
            frontier = deque(checkpoint.frontier_candidate_refs)
            completed_refs = list(checkpoint.completed_candidate_refs)
            consultation_by_ref = {
                item.consultation_ref: item for item in checkpoint.consultations
            }
            assessment_by_candidate = {
                item.candidate_ref: item for item in checkpoint.assessments
            }
            receipt_by_key = {
                item.idempotency_key: item for item in checkpoint.operation_receipts
            }
            self._validate_checkpoint_receipts(
                receipts=receipt_by_key,
                candidates=candidate_by_ref,
                assessments=assessment_by_candidate,
                consultations=consultation_by_ref,
            )
            model_calls_used = checkpoint.model_calls_used
            tool_calls_used = checkpoint.tool_calls_used
            consultations_used = checkpoint.consultations_used
            started_at = checkpoint.started_at
            if not isinstance(started_at, str):
                raise SDFResearchSpecialistError(
                    "resume checkpoint lacks its original start timestamp"
                )
            active_candidate_ref = checkpoint.active_candidate_ref
            stage = checkpoint.stage
            sequence = checkpoint.sequence + 1
            previous_revision_ref = revision_ref(checkpoint.sequence)
            if stage == "finished":
                return self._result_from_state(
                    run_identity=run_identity,
                    scientist=self._scientist,
                    started_at=started_at,
                    finished_at=checkpoint.finished_at,
                    candidates=candidate_by_ref,
                    assessments=assessment_by_candidate,
                    consultations=consultation_by_ref,
                    model_calls_used=model_calls_used,
                    consultations_used=consultations_used,
                    tool_calls_used=tool_calls_used,
                    stop_reason=checkpoint.stop_reason,
                    expected_report_ref=checkpoint.final_report_ref,
                    budget=budget,
                )

        async def persist_current(
            *,
            final_report_ref: str | None = None,
            stop_reason: str | None = None,
            finished_at: str | None = None,
        ) -> None:
            nonlocal sequence, previous_revision_ref
            await self._persist_checkpoint(
                checkpoint_writer,
                run_identity=run_identity,
                budget=budget,
                sequence=sequence,
                previous_revision_ref=previous_revision_ref,
                stage=stage,
                frontier=frontier,
                candidates=candidate_by_ref,
                completed_refs=completed_refs,
                consultations=consultation_by_ref,
                assessments=assessment_by_candidate,
                receipts=receipt_by_key,
                model_calls_used=model_calls_used,
                consultations_used=consultations_used,
                tool_calls_used=tool_calls_used,
                active_candidate_ref=active_candidate_ref,
                started_at=started_at,
                final_report_ref=final_report_ref,
                stop_reason=stop_reason,
                finished_at=finished_at,
            )
            previous_revision_ref = revision_ref(sequence)
            sequence += 1

        async def perform_cell_operation(
            *,
            operation: str,
            candidate: SDFPlanCandidate,
            request_mapping: Mapping[str, object],
            invoke: Callable[..., Awaitable[SDFCellOperationResult]],
            apply_result: Callable[
                [object], tuple[tuple[str, ...], int, int, int]
            ],
            stage_after_result: str | None = None,
            recipient_override: str | None = None,
        ) -> bool:
            nonlocal stage, model_calls_used, consultations_used, tool_calls_used
            recipient = (
                recipient_override
                if recipient_override is not None
                else recipient_ref(operation, candidate)
            )
            if (
                not isinstance(recipient, str)
                or ":" not in recipient
                or not recipient.split(":", 1)[0]
            ):
                raise SDFResearchSpecialistError(
                    "cell returned an invalid cellular recipient reference"
                )
            key = build_sdf_cell_operation_idempotency_key(
                run_ref=run_identity.run_ref,
                operation=operation,
                candidate_ref=candidate.candidate_ref,
                recipient_ref=recipient,
            )
            request_digest = sdf_canonical_mapping_digest(request_mapping)
            related = [
                receipt
                for receipt in receipt_by_key.values()
                if receipt.operation == operation
                and receipt.candidate_ref == candidate.candidate_ref
            ]
            if len(related) > 1:
                raise SDFResearchSpecialistError(
                    "multiple cell receipts exist for one SDF operation"
                )
            receipt = related[0] if related else None
            if receipt is not None:
                if (
                    receipt.idempotency_key != key
                    or receipt.recipient_ref != recipient
                ):
                    raise SDFResearchSpecialistError(
                        "cell recipient or operation identity changed during SDF recovery"
                    )
                if receipt.state == "acknowledged":
                    # Its immutable checkpoint already proves which request was
                    # committed. Remaining-budget values have since changed, so
                    # recomputing the original request digest would be incorrect.
                    return False
                if receipt.request_digest != request_digest:
                    raise SDFResearchSpecialistError(
                        "cell request changed during unresolved SDF recovery"
                    )
            else:
                receipt = SDFCellOperationReceipt(
                    schema=SDF_CELL_OPERATION_RECEIPT_SCHEMA,
                    idempotency_key=key,
                    run_ref=run_identity.run_ref,
                    operation=operation,
                    candidate_ref=candidate.candidate_ref,
                    recipient_ref=recipient,
                    request_digest=request_digest,
                    state="prepared",
                )
                receipt_by_key[key] = receipt
                await persist_current()

            reconciling = receipt.state == "ambiguous"
            if receipt.state == "prepared":
                receipt = replace(receipt, state="ambiguous")
                receipt_by_key[key] = receipt
                await persist_current()

            stored = await find_operation_receipt(
                recipient_ref=recipient,
                idempotency_key=key,
                request_digest=request_digest,
            )
            if reconciling and stored is None:
                raise SDFResearchSpecialistError(
                    "ambiguous SDF cell operation has no durable receipt; "
                    "refusing to repeat the operation"
                )
            response = (
                stored
                if stored is not None
                else await invoke(
                    recipient_ref=recipient,
                    idempotency_key=key,
                    request_digest=request_digest,
                )
            )
            if not isinstance(response, SDFCellOperationResult):
                raise SDFResearchSpecialistError(
                    "cell response lacks a durable operation receipt"
                )
            if (
                response.recipient_ref != recipient
                or response.idempotency_key != key
                or response.request_digest != request_digest
            ):
                raise SDFResearchSpecialistError(
                    "cell receipt does not match the requested "
                    "destination and idempotency key"
                )
            expected_digest = sdf_cell_operation_result_digest(
                operation,
                response.value,
                model_calls_used=response.model_calls_used,
                tool_calls_used=response.tool_calls_used,
            )
            if response.response_digest != expected_digest:
                raise SDFResearchSpecialistError(
                    "cell response digest does not match its typed result"
                )
            result_refs, models, consultations_delta, tools = apply_result(
                response.value
            )
            if (
                response.model_calls_used != models
                or response.tool_calls_used != tools
                or consultations_delta
                != (len(result_refs) if operation == "consult" else 0)
            ):
                raise SDFResearchSpecialistError(
                    "cell usage counters do not match the typed result"
                )
            receipt_by_key[key] = SDFCellOperationReceipt(
                schema=SDF_CELL_OPERATION_RECEIPT_SCHEMA,
                idempotency_key=key,
                run_ref=run_identity.run_ref,
                operation=operation,
                candidate_ref=candidate.candidate_ref,
                recipient_ref=recipient,
                request_digest=request_digest,
                state="acknowledged",
                cell_receipt_ref=response.cell_receipt_ref,
                response_digest=response.response_digest,
                result_refs=result_refs,
                model_calls_used=models,
                consultations_used=consultations_delta,
                tool_calls_used=tools,
            )
            model_calls_used += models
            consultations_used += consultations_delta
            tool_calls_used += tools
            if stage_after_result is not None:
                stage = stage_after_result
            await persist_current()
            return True

        stop_reason: str | None = None
        hit_depth_limit = False

        while active_candidate_ref is not None or frontier:
            if active_candidate_ref is None:
                if len(candidate_by_ref) > budget.max_candidates:
                    raise SDFResearchSpecialistError(
                        "restored SDF frontier exceeds the candidate budget"
                    )
                if frontier and model_calls_used >= budget.max_model_calls:
                    stop_reason = "model_budget"
                    break
                if frontier and tool_calls_used >= budget.max_tool_calls:
                    stop_reason = "tool_budget"
                    break
                active_candidate_ref = frontier.popleft()
                stage = "consult"
                await persist_current()

            candidate = candidate_by_ref[active_candidate_ref]
            active_consultations = tuple(
                item for item in consultation_by_ref.values()
                if item.candidate_ref == candidate.candidate_ref
            )

            if stage == "consult":
                remaining_consultations = budget.max_consultations - consultations_used
                consultation_recipient = recipient_ref("consult", candidate)
                if remaining_consultations > 0 and consultation_recipient is not None:
                    request_mapping = {
                        "operation": "consult",
                        "candidate": sdf_plan_candidate_to_mapping(candidate),
                        "max_consultations": remaining_consultations,
                    }

                    def apply_consult(
                        value: object,
                        *,
                        candidate: SDFPlanCandidate = candidate,
                        remaining_consultations: int = remaining_consultations,
                    ) -> tuple[tuple[str, ...], int, int, int]:
                        if not isinstance(value, tuple) or not all(
                            isinstance(item, SDFConsultation) for item in value
                        ):
                            raise SDFResearchSpecialistError(
                                "cell consult result must contain "
                                "typed consultations"
                            )
                        if len(value) > remaining_consultations:
                            raise SDFResearchSpecialistError(
                                "cell exceeded the consultation budget"
                            )
                        for item in value:
                            if item.candidate_ref != candidate.candidate_ref:
                                raise SDFResearchSpecialistError(
                                    "consultation does not belong to "
                                    "the active candidate"
                                )
                            if item.consultation_ref in consultation_by_ref:
                                raise SDFResearchSpecialistError(
                                    "duplicate consultation reference"
                                )
                            consultation_by_ref[item.consultation_ref] = item
                        return (
                            tuple(item.consultation_ref for item in value),
                            0,
                            len(value),
                            0,
                        )

                    async def invoke_consult(
                        *,
                        candidate: SDFPlanCandidate = candidate,
                        max_consultations: int = remaining_consultations,
                        **kwargs: str,
                    ) -> SDFCellOperationResult:
                        return await consult_operation(
                            candidate,
                            max_consultations=max_consultations,
                            **kwargs,
                        )

                    await perform_cell_operation(
                        operation="consult",
                        candidate=candidate,
                        request_mapping=request_mapping,
                        invoke=invoke_consult,
                        apply_result=apply_consult,
                        recipient_override=consultation_recipient,
                    )
                stage = "assess"
                await persist_current()

            if stage == "assess":
                active_consultations = tuple(
                    item
                    for item in consultation_by_ref.values()
                    if item.candidate_ref == candidate.candidate_ref
                )
                remaining_models = budget.max_model_calls - model_calls_used
                remaining_tools = budget.max_tool_calls - tool_calls_used
                request_mapping = {
                    "operation": "assess",
                    "candidate": sdf_plan_candidate_to_mapping(candidate),
                    "consultations": [
                        sdf_consultation_to_mapping(item)
                        for item in active_consultations
                    ],
                    "max_model_calls": remaining_models,
                    "max_tool_calls": remaining_tools,
                }

                def apply_assessment(
                    value: object,
                    *,
                    candidate: SDFPlanCandidate = candidate,
                    remaining_models: int = remaining_models,
                    remaining_tools: int = remaining_tools,
                ) -> tuple[tuple[str, ...], int, int, int]:
                    if (
                        not isinstance(value, SDFCandidateAssessment)
                        or value.candidate_ref != candidate.candidate_ref
                    ):
                        raise SDFResearchSpecialistError(
                            "assessment does not belong to the active candidate"
                        )
                    if candidate.candidate_ref in assessment_by_candidate:
                        raise SDFResearchSpecialistError(
                            "active candidate already has an assessment"
                        )
                    if value.model_call_count > remaining_models:
                        raise SDFResearchSpecialistError(
                            "cell exceeded the model-call budget"
                        )
                    if value.tool_call_count > remaining_tools:
                        raise SDFResearchSpecialistError(
                            "cell exceeded the tool-call budget"
                        )
                    assessment_by_candidate[candidate.candidate_ref] = value
                    return (
                        (value.assessment_ref,),
                        value.model_call_count,
                        0,
                        value.tool_call_count,
                    )

                async def invoke_assess(
                    *,
                    candidate: SDFPlanCandidate = candidate,
                    active_consultations: tuple[SDFConsultation, ...] = active_consultations,
                    max_model_calls: int = remaining_models,
                    max_tool_calls: int = remaining_tools,
                    **kwargs: str,
                ) -> SDFCellOperationResult:
                    return await assess_operation(
                        candidate,
                        active_consultations,
                        max_model_calls=max_model_calls,
                        max_tool_calls=max_tool_calls,
                        **kwargs,
                    )

                assessment_recipient = recipient_ref("assess", candidate)
                if assessment_recipient is None:
                    raise SDFResearchSpecialistError(
                        "no cellular component is configured for SDF assessment"
                    )
                await perform_cell_operation(
                    operation="assess",
                    candidate=candidate,
                    request_mapping=request_mapping,
                    invoke=invoke_assess,
                    apply_result=apply_assessment,
                    stage_after_result="propose_variants",
                    recipient_override=assessment_recipient,
                )

            assessment = assessment_by_candidate.get(candidate.candidate_ref)
            if assessment is None:
                raise SDFResearchSpecialistError(
                    "active candidate has no acknowledged assessment"
                )
            if stage == "propose_variants":
                if candidate.depth >= budget.max_depth:
                    hit_depth_limit = True
                elif model_calls_used >= budget.max_model_calls:
                    stop_reason = "model_budget"
                elif tool_calls_used >= budget.max_tool_calls:
                    stop_reason = "tool_budget"
                elif len(candidate_by_ref) >= budget.max_candidates:
                    stop_reason = "candidate_budget"
                else:
                    max_new_candidates = (
                        budget.max_candidates - len(candidate_by_ref)
                    )
                    remaining_models = budget.max_model_calls - model_calls_used
                    remaining_tools = budget.max_tool_calls - tool_calls_used
                    active_consultations = tuple(
                        item for item in consultation_by_ref.values()
                        if item.candidate_ref == candidate.candidate_ref
                    )
                    variant_recipient = recipient_ref("propose_variants", candidate)
                    if variant_recipient is None:
                        raise SDFResearchSpecialistError(
                            "no cellular component is configured for SDF variant generation"
                        )
                    request_mapping = {
                        "operation": "propose_variants",
                        "candidate": sdf_plan_candidate_to_mapping(candidate),
                        "assessment": sdf_candidate_assessment_to_mapping(assessment),
                        "consultations": [
                            sdf_consultation_to_mapping(item)
                            for item in active_consultations
                        ],
                        "next_depth": candidate.depth + 1,
                        "max_candidates": max_new_candidates,
                        "max_model_calls": remaining_models,
                        "max_tool_calls": remaining_tools,
                    }

                    def apply_variants(
                        value: object,
                        *,
                        candidate: SDFPlanCandidate = candidate,
                        remaining_models: int = remaining_models,
                        remaining_tools: int = remaining_tools,
                        max_new_candidates: int = max_new_candidates,
                    ) -> tuple[tuple[str, ...], int, int, int]:
                        if not isinstance(value, SDFVariantBatch):
                            raise SDFResearchSpecialistError(
                                "cell returned an invalid variant batch"
                            )
                        if value.model_calls_used > remaining_models:
                            raise SDFResearchSpecialistError(
                                "variant generation exceeded the model-call budget"
                            )
                        if value.tool_calls_used > remaining_tools:
                            raise SDFResearchSpecialistError(
                                "variant generation exceeded the tool-call budget"
                            )
                        if len(value.candidates) > max_new_candidates:
                            raise SDFResearchSpecialistError(
                                "variant generation exceeded the candidate budget"
                            )
                        for variant in value.candidates:
                            if (
                                variant.parent_candidate_ref != candidate.candidate_ref
                                or variant.depth != candidate.depth + 1
                                or (
                                    variant.source_proposal_ref
                                    != initial_candidate.source_proposal_ref
                                )
                                or (
                                    variant.work_package_ref
                                    != initial_candidate.work_package_ref
                                )
                            ):
                                raise SDFResearchSpecialistError(
                                    "variant lineage, depth or work-package "
                                    "identity is invalid"
                                )
                            if variant.candidate_ref in candidate_by_ref:
                                raise SDFResearchSpecialistError(
                                    "cell returned a duplicate candidate"
                                )
                            candidate_by_ref[variant.candidate_ref] = variant
                            frontier.append(variant.candidate_ref)
                        return (
                            tuple(item.candidate_ref for item in value.candidates),
                            value.model_calls_used,
                            0,
                            value.tool_calls_used,
                        )

                    async def invoke_variants(
                        *,
                        candidate: SDFPlanCandidate = candidate,
                        assessment: SDFCandidateAssessment = assessment,
                        active_consultations: tuple[SDFConsultation, ...] = active_consultations,
                        max_candidates: int = max_new_candidates,
                        max_model_calls: int = remaining_models,
                        max_tool_calls: int = remaining_tools,
                        **kwargs: str,
                    ) -> SDFCellOperationResult:
                        return await propose_variants_operation(
                            candidate,
                            assessment,
                            active_consultations,
                            next_depth=candidate.depth + 1,
                            max_candidates=max_candidates,
                            max_model_calls=max_model_calls,
                            max_tool_calls=max_tool_calls,
                            **kwargs,
                        )

                    await perform_cell_operation(
                        operation="propose_variants",
                        candidate=candidate,
                        request_mapping=request_mapping,
                        invoke=invoke_variants,
                        apply_result=apply_variants,
                        recipient_override=variant_recipient,
                    )

            if candidate.candidate_ref not in completed_refs:
                completed_refs.append(candidate.candidate_ref)
            active_candidate_ref = None
            stage = "ready"
            if frontier:
                await persist_current()
            if frontier and model_calls_used >= budget.max_model_calls:
                stop_reason = "model_budget"
                break
            if frontier and tool_calls_used >= budget.max_tool_calls:
                stop_reason = "tool_budget"
                break

        if stop_reason is None:
            if frontier:
                stop_reason = "candidate_budget"
            elif hit_depth_limit:
                stop_reason = "depth_budget"
            else:
                stop_reason = "frontier_exhausted"
        if (
            consultations_used >= budget.max_consultations
            and frontier
            and stop_reason == "frontier_exhausted"
        ):
            stop_reason = "consultation_budget"

        pareto_refs = _pareto_frontier(tuple(assessment_by_candidate.values()))
        if not assessment_by_candidate or not pareto_refs:
            raise SDFResearchSpecialistError(
                "SDF search produced no candidate assessment"
            )
        # A process-clock timestamp would change if the immutable final object
        # were written but its revision commit failed. Derive the report marker
        # only from already durable, immutable domain timestamps instead.
        finished_at = max(
            [
                *(item.created_at for item in candidate_by_ref.values()),
                *(item.received_at for item in consultation_by_ref.values()),
                *(item.assessed_at for item in assessment_by_candidate.values()),
            ]
        )
        report_ref = self._report_ref(
            run_identity=run_identity,
            candidates=tuple(candidate_by_ref.values()),
            assessments=tuple(assessment_by_candidate.values()),
            consultations=tuple(consultation_by_ref.values()),
            pareto_candidate_refs=pareto_refs,
            model_calls_used=model_calls_used,
            consultations_used=consultations_used,
            tool_calls_used=tool_calls_used,
            stop_reason=stop_reason,
            budget=budget,
        )
        stage = "finished"
        active_candidate_ref = None
        await persist_current(
            final_report_ref=report_ref,
            stop_reason=stop_reason,
            finished_at=finished_at,
        )
        return self._result_from_state(
            run_identity=run_identity,
            scientist=self._scientist,
            started_at=started_at,
            finished_at=finished_at,
            candidates=candidate_by_ref,
            assessments=assessment_by_candidate,
            consultations=consultation_by_ref,
            model_calls_used=model_calls_used,
            consultations_used=consultations_used,
            tool_calls_used=tool_calls_used,
            stop_reason=stop_reason,
            expected_report_ref=report_ref,
            budget=budget,
        )

    @staticmethod
    def _validate_checkpoint_receipts(
        *,
        receipts: Mapping[str, SDFCellOperationReceipt],
        candidates: Mapping[str, SDFPlanCandidate],
        assessments: Mapping[str, SDFCandidateAssessment],
        consultations: Mapping[str, SDFConsultation],
    ) -> None:
        """Recompute every acknowledged provider digest from the saved typed values."""
        assessments_by_ref = {
            item.assessment_ref: item for item in assessments.values()
        }
        for receipt in receipts.values():
            if receipt.state != "acknowledged":
                continue
            if receipt.operation == "consult":
                try:
                    value: object = tuple(
                        consultations[ref] for ref in receipt.result_refs
                    )
                except KeyError as exc:
                    raise SDFResearchSpecialistError(
                        "checkpoint consultation receipt references a missing result"
                    ) from exc
            elif receipt.operation == "assess":
                try:
                    value = assessments_by_ref[receipt.result_refs[0]]
                except KeyError as exc:
                    raise SDFResearchSpecialistError(
                        "checkpoint assessment receipt references a missing result"
                    ) from exc
            else:
                try:
                    value = SDFVariantBatch(
                        candidates=tuple(
                            candidates[ref] for ref in receipt.result_refs
                        ),
                        model_calls_used=receipt.model_calls_used,
                        tool_calls_used=receipt.tool_calls_used,
                    )
                except KeyError as exc:
                    raise SDFResearchSpecialistError(
                        "checkpoint variant receipt references a missing candidate"
                    ) from exc
            expected_digest = sdf_cell_operation_result_digest(
                receipt.operation,
                value,
                model_calls_used=receipt.model_calls_used,
                tool_calls_used=receipt.tool_calls_used,
            )
            if expected_digest != receipt.response_digest:
                raise SDFResearchSpecialistError(
                    "checkpoint cell receipt digest does not match its saved results"
                )

    async def _persist_checkpoint(
        self,
        writer: SDFCheckpointWriter,
        *,
        run_identity: SDFRunIdentity | SDFIntakeRunIdentity,
        budget: SDFSearchBudget,
        sequence: int,
        previous_revision_ref: str | None,
        stage: str,
        frontier: deque[str],
        candidates: Mapping[str, SDFPlanCandidate],
        completed_refs: Sequence[str],
        consultations: Mapping[str, SDFConsultation],
        assessments: Mapping[str, SDFCandidateAssessment],
        receipts: Mapping[str, SDFCellOperationReceipt],
        model_calls_used: int,
        consultations_used: int,
        tool_calls_used: int,
        active_candidate_ref: str | None,
        started_at: str,
        final_report_ref: str | None = None,
        stop_reason: str | None = None,
        finished_at: str | None = None,
    ) -> None:
        checkpoint = build_sdf_search_checkpoint(
            run_identity=run_identity,
            sequence=sequence,
            previous_revision_ref=previous_revision_ref,
            budget=budget,
            stage=stage,
            frontier_candidate_refs=tuple(frontier),
            candidates=tuple(candidates.values()),
            completed_candidate_refs=tuple(completed_refs),
            consultations=tuple(consultations.values()),
            assessments=tuple(assessments.values()),
            operation_receipts=tuple(receipts.values()),
            model_calls_used=model_calls_used,
            consultations_used=consultations_used,
            tool_calls_used=tool_calls_used,
            active_candidate_ref=active_candidate_ref,
            final_report_ref=final_report_ref,
            stop_reason=stop_reason,
            started_at=started_at,
            finished_at=finished_at,
        )
        receipt = await writer(checkpoint)
        expected_revision_ref = (
            f"context-revision:sdf-run-"
            f"{run_identity.run_ref.removeprefix('sdf-run:')}:{sequence}"
        )
        if (
            not isinstance(receipt, Mapping)
            or receipt.get("revision_ref") != expected_revision_ref
            or receipt.get("checkpoint_ref") != checkpoint.checkpoint_ref
            or receipt.get("idempotent_readback") is not True
        ):
            raise SDFResearchSpecialistError(
                "SQL checkpoint writer did not confirm the exact durable readback"
            )

    @staticmethod
    def _report_ref(
        *,
        run_identity: SDFRunIdentity | SDFIntakeRunIdentity,
        candidates: Sequence[SDFPlanCandidate],
        assessments: Sequence[SDFCandidateAssessment],
        consultations: Sequence[SDFConsultation],
        pareto_candidate_refs: Sequence[str],
        model_calls_used: int,
        consultations_used: int,
        tool_calls_used: int,
        stop_reason: str,
        budget: SDFSearchBudget,
    ) -> str:
        digest = sdf_canonical_mapping_digest(
            {
                "run_ref": run_identity.run_ref,
                "algorithm_version": SDF_SEARCH_ALGORITHM_VERSION,
                "budget_digest": sdf_search_budget_digest(budget),
                "candidate_refs": [item.candidate_ref for item in candidates],
                "candidates": [
                    sdf_plan_candidate_to_mapping(item) for item in candidates
                ],
                "assessment_refs": [item.assessment_ref for item in assessments],
                "consultation_refs": [item.consultation_ref for item in consultations],
                "assessments": [
                    sdf_candidate_assessment_to_mapping(item)
                    for item in assessments
                ],
                "consultations": [
                    sdf_consultation_to_mapping(item)
                    for item in consultations
                ],
                "pareto_candidate_refs": list(pareto_candidate_refs),
                "model_calls_used": model_calls_used,
                "consultations_used": consultations_used,
                "tool_calls_used": tool_calls_used,
                "stop_reason": stop_reason,
            }
        )
        return f"sdf-search-report:{digest}"

    @staticmethod
    def _result_from_state(
        *,
        run_identity: SDFRunIdentity | SDFIntakeRunIdentity,
        scientist: ResearchScientist,
        started_at: str,
        finished_at: str | None,
        candidates: Mapping[str, SDFPlanCandidate],
        assessments: Mapping[str, SDFCandidateAssessment],
        consultations: Mapping[str, SDFConsultation],
        model_calls_used: int,
        consultations_used: int,
        tool_calls_used: int,
        stop_reason: str | None,
        expected_report_ref: str | None,
        budget: SDFSearchBudget,
    ) -> SDFResearchResult:
        if finished_at is None or stop_reason is None:
            raise SDFResearchSpecialistError(
                "finished SDF checkpoint lacks its final timestamps or stop reason"
            )
        assessment_values = tuple(assessments.values())
        pareto_refs = _pareto_frontier(assessment_values)
        report_ref = SDFResearchSpecialist._report_ref(
            run_identity=run_identity,
            candidates=tuple(candidates.values()),
            assessments=assessment_values,
            consultations=tuple(consultations.values()),
            pareto_candidate_refs=pareto_refs,
            model_calls_used=model_calls_used,
            consultations_used=consultations_used,
            tool_calls_used=tool_calls_used,
            stop_reason=stop_reason,
            budget=budget,
        )
        if expected_report_ref != report_ref:
            raise SDFResearchSpecialistError(
                "final SDF report reference does not match its durable contents"
            )
        report = SDFSearchReport(
            schema=SDF_SEARCH_REPORT_SCHEMA,
            report_ref=report_ref,
            source_proposal_ref=run_identity.source_proposal_ref,
            scientist_ref=scientist.scientist_ref,
            started_at=started_at,
            finished_at=finished_at,
            candidate_refs=tuple(candidates),
            assessment_refs=tuple(item.assessment_ref for item in assessment_values),
            consultation_refs=tuple(
                item.consultation_ref for item in consultations.values()
            ),
            pareto_candidate_refs=pareto_refs,
            model_calls_used=model_calls_used,
            consultations_used=consultations_used,
            tool_calls_used=tool_calls_used,
            stop_reason=stop_reason,
        )
        return SDFResearchResult(
            scientist=scientist,
            report=report,
            pareto_candidates=tuple(candidates[ref] for ref in pareto_refs),
            candidates=tuple(candidates.values()),
            assessments=assessment_values,
            consultations=tuple(consultations.values()),
        )


def sdf_research_result_from_finished_checkpoint(
    checkpoint: SDFSearchCheckpoint,
) -> SDFResearchResult:
    """Rebuild the complete scientific result from one verified terminal snapshot.

    This is a pure projection of the SQL-rehydrated checkpoint. It does not call
    a model, consult a provider, access PostgreSQL, or make an admission decision.
    """
    if not isinstance(checkpoint, SDFSearchCheckpoint):
        raise TypeError("checkpoint must be SDFSearchCheckpoint")
    if (
        checkpoint.stage != "finished"
        or checkpoint.finished_at is None
        or checkpoint.stop_reason is None
        or checkpoint.final_report_ref is None
    ):
        raise SDFResearchSpecialistError(
            "only a finished SDF checkpoint can reconstruct a report"
        )
    if checkpoint.algorithm_version != SDF_SEARCH_ALGORITHM_VERSION:
        raise SDFResearchSpecialistError(
            "finished SDF checkpoint uses an unsupported algorithm version"
        )
    candidates = {item.candidate_ref: item for item in checkpoint.candidates}
    assessments = {item.candidate_ref: item for item in checkpoint.assessments}
    consultations = {
        item.consultation_ref: item for item in checkpoint.consultations
    }
    if (
        len(candidates) != len(checkpoint.candidates)
        or len(assessments) != len(checkpoint.assessments)
        or len(consultations) != len(checkpoint.consultations)
    ):
        raise SDFResearchSpecialistError(
            "finished SDF checkpoint contains duplicate scientific references"
        )
    root_candidates = tuple(
        item for item in checkpoint.candidates if item.depth == 0
    )
    if len(root_candidates) != 1 or root_candidates[0].created_at != checkpoint.started_at:
        raise SDFResearchSpecialistError(
            "finished SDF checkpoint root does not match its start timestamp"
        )
    receipts = {
        item.idempotency_key: item
        for item in checkpoint.operation_receipts
    }
    if len(receipts) != len(checkpoint.operation_receipts):
        raise SDFResearchSpecialistError(
            "finished SDF checkpoint contains duplicate operation receipt keys"
        )
    SDFResearchSpecialist._validate_checkpoint_receipts(
        receipts=receipts,
        candidates=candidates,
        assessments=assessments,
        consultations=consultations,
    )
    scientist = ResearchScientist(
        scientist_ref=checkpoint.run_identity.scientist_ref,
        display_name="SDF",
        created_at=checkpoint.started_at,
    )
    return SDFResearchSpecialist._result_from_state(
        run_identity=checkpoint.run_identity,
        scientist=scientist,
        started_at=checkpoint.started_at,
        finished_at=checkpoint.finished_at,
        candidates=candidates,
        assessments=assessments,
        consultations=consultations,
        model_calls_used=checkpoint.model_calls_used,
        consultations_used=checkpoint.consultations_used,
        tool_calls_used=checkpoint.tool_calls_used,
        stop_reason=checkpoint.stop_reason,
        expected_report_ref=checkpoint.final_report_ref,
        budget=checkpoint.budget,
    )


__all__ = (
    "SDF_SCIENTIST_REF",
    "SDF_SPECIALIST_REF",
    "SDFAssessOperation",
    "SDFCellOperationResult",
    "SDFCheckpointWriter",
    "SDFConsultOperation",
    "SDFOperationReceiptLookup",
    "SDFProposeVariantsOperation",
    "SDFRecipientResolver",
    "SDFResearchResult",
    "SDFResearchSpecialist",
    "SDFResearchSpecialistError",
    "SDFVariantBatch",
    "sdf_cell_operation_result_digest",
    "sdf_research_result_from_finished_checkpoint",
)
