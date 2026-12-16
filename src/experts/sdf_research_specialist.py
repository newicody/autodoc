"""Bounded initial research-plan exploration for the SDF specialist.

The specialist owns only its scientific analysis loop. Laboratory/model access is
provided by an injected gateway that must use MissiPy's existing cellular
interfaces. Scheduler admission and execution are deliberately out of scope.
"""
from __future__ import annotations

import hashlib
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from contracts.research_scientist import ResearchScientist
from contracts.sdf_specialist import (
    SDF_SEARCH_REPORT_SCHEMA,
    SDFCandidateAssessment,
    SDFConsultation,
    SDFPlanCandidate,
    SDFSearchBudget,
    SDFSearchReport,
)


SDF_SCIENTIST_REF = "research-scientist:sdf"
SDF_SPECIALIST_REF = "specialist:sdf"


class SDFResearchSpecialistError(ValueError):
    """Raised when an SDF gateway response violates its bounded contract."""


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


class SDFResearchGateway(Protocol):
    """Adapter to existing cellular laboratory, specialist and model capabilities.

    Implementations must not create a Scheduler, queue, registry, store or
    direct component-to-component call path.
    """

    async def consult(
        self,
        candidate: SDFPlanCandidate,
        *,
        max_consultations: int,
    ) -> tuple[SDFConsultation, ...]: ...

    async def assess(
        self,
        candidate: SDFPlanCandidate,
        consultations: Sequence[SDFConsultation],
        *,
        max_model_calls: int,
        max_tool_calls: int,
    ) -> SDFCandidateAssessment: ...

    async def propose_variants(
        self,
        candidate: SDFPlanCandidate,
        assessment: SDFCandidateAssessment,
        consultations: Sequence[SDFConsultation],
        *,
        next_depth: int,
        max_candidates: int,
        max_model_calls: int,
        max_tool_calls: int,
    ) -> SDFVariantBatch: ...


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
        gateway: SDFResearchGateway,
        clock: Callable[[], str],
        scientist: ResearchScientist,
    ) -> None:
        if not isinstance(scientist, ResearchScientist):
            raise TypeError("scientist must be a durable ResearchScientist identity")
        if scientist.scientist_ref != SDF_SCIENTIST_REF:
            raise SDFResearchSpecialistError(
                f"scientist identity must be {SDF_SCIENTIST_REF}"
            )
        self._gateway = gateway
        self._clock = clock
        self._scientist = scientist

    @property
    def scientist(self) -> ResearchScientist:
        return self._scientist

    async def analyze(
        self,
        initial_candidate: SDFPlanCandidate,
        *,
        budget: SDFSearchBudget,
    ) -> SDFResearchResult:
        """Explore candidate plans under hard candidate/depth/model/tool/consult limits."""
        if not isinstance(initial_candidate, SDFPlanCandidate):
            raise TypeError("initial_candidate must be SDFPlanCandidate")
        if not isinstance(budget, SDFSearchBudget):
            raise TypeError("budget must be SDFSearchBudget")
        if initial_candidate.depth != 0 or initial_candidate.parent_candidate_ref is not None:
            raise SDFResearchSpecialistError("initial candidate must be the root candidate")

        started_at = self._clock()
        queue = deque((initial_candidate,))
        candidates: dict[str, SDFPlanCandidate] = {}
        assessments: dict[str, SDFCandidateAssessment] = {}
        consultations: dict[str, SDFConsultation] = {}
        model_calls_used = 0
        tool_calls_used = 0
        consultations_used = 0
        hit_depth_limit = False
        stop_reason = "frontier_exhausted"

        while queue:
            if len(candidates) >= budget.max_candidates:
                stop_reason = "candidate_budget"
                break

            candidate = queue.popleft()
            if candidate.candidate_ref in candidates:
                raise SDFResearchSpecialistError("gateway returned a duplicate candidate")
            if candidate.source_proposal_ref != initial_candidate.source_proposal_ref:
                raise SDFResearchSpecialistError("candidate changed the source Copilot proposal")
            candidates[candidate.candidate_ref] = candidate

            remaining_consultations = budget.max_consultations - consultations_used
            if remaining_consultations:
                returned_consultations = tuple(
                    await self._gateway.consult(
                        candidate,
                        max_consultations=remaining_consultations,
                    )
                )
                if len(returned_consultations) > remaining_consultations:
                    raise SDFResearchSpecialistError(
                        "gateway exceeded the consultation budget"
                    )
                for consultation in returned_consultations:
                    if (
                        not isinstance(consultation, SDFConsultation)
                        or consultation.candidate_ref != candidate.candidate_ref
                    ):
                        raise SDFResearchSpecialistError(
                            "consultation does not belong to the active candidate"
                        )
                    if consultation.consultation_ref in consultations:
                        raise SDFResearchSpecialistError("duplicate consultation reference")
                    consultations[consultation.consultation_ref] = consultation
                consultations_used += len(returned_consultations)

            remaining_models = budget.max_model_calls - model_calls_used
            remaining_tools = budget.max_tool_calls - tool_calls_used
            assessment = await self._gateway.assess(
                candidate,
                tuple(
                    item
                    for item in consultations.values()
                    if item.candidate_ref == candidate.candidate_ref
                ),
                max_model_calls=remaining_models,
                max_tool_calls=remaining_tools,
            )
            if (
                not isinstance(assessment, SDFCandidateAssessment)
                or assessment.candidate_ref != candidate.candidate_ref
            ):
                raise SDFResearchSpecialistError(
                    "assessment does not belong to the active candidate"
                )
            if assessment.assessment_ref in {
                item.assessment_ref for item in assessments.values()
            }:
                raise SDFResearchSpecialistError("duplicate assessment reference")
            if assessment.model_call_count > remaining_models:
                raise SDFResearchSpecialistError("gateway exceeded the model-call budget")
            if assessment.tool_call_count > remaining_tools:
                raise SDFResearchSpecialistError("gateway exceeded the tool-call budget")
            assessments[candidate.candidate_ref] = assessment
            model_calls_used += assessment.model_call_count
            tool_calls_used += assessment.tool_call_count

            if candidate.depth >= budget.max_depth:
                hit_depth_limit = True
                continue
            if model_calls_used >= budget.max_model_calls:
                stop_reason = "model_budget"
                break
            if tool_calls_used >= budget.max_tool_calls:
                stop_reason = "model_budget"
                break
            if len(candidates) + len(queue) >= budget.max_candidates:
                stop_reason = "candidate_budget"
                break

            variant_batch = await self._gateway.propose_variants(
                candidate,
                assessment,
                tuple(
                    item
                    for item in consultations.values()
                    if item.candidate_ref == candidate.candidate_ref
                ),
                next_depth=candidate.depth + 1,
                max_candidates=budget.max_candidates - len(candidates) - len(queue),
                max_model_calls=budget.max_model_calls - model_calls_used,
                max_tool_calls=budget.max_tool_calls - tool_calls_used,
            )
            if not isinstance(variant_batch, SDFVariantBatch):
                raise SDFResearchSpecialistError("gateway returned an invalid variant batch")
            if variant_batch.model_calls_used > budget.max_model_calls - model_calls_used:
                raise SDFResearchSpecialistError("variant generation exceeded the model-call budget")
            if variant_batch.tool_calls_used > budget.max_tool_calls - tool_calls_used:
                raise SDFResearchSpecialistError("variant generation exceeded the tool-call budget")
            if len(variant_batch.candidates) > budget.max_candidates - len(candidates) - len(queue):
                raise SDFResearchSpecialistError("variant generation exceeded the candidate budget")
            model_calls_used += variant_batch.model_calls_used
            tool_calls_used += variant_batch.tool_calls_used
            for variant in variant_batch.candidates:
                if (
                    variant.parent_candidate_ref != candidate.candidate_ref
                    or variant.depth != candidate.depth + 1
                    or variant.source_proposal_ref != initial_candidate.source_proposal_ref
                    or variant.work_package_ref != initial_candidate.work_package_ref
                ):
                    raise SDFResearchSpecialistError(
                        "variant lineage, depth or work-package identity is invalid"
                    )
                if variant.candidate_ref in candidates or any(
                    queued.candidate_ref == variant.candidate_ref for queued in queue
                ):
                    raise SDFResearchSpecialistError("gateway returned a duplicate candidate")
                queue.append(variant)

            if model_calls_used >= budget.max_model_calls and queue:
                stop_reason = "model_budget"
                break
            if tool_calls_used >= budget.max_tool_calls and queue:
                stop_reason = "tool_budget"
                break

        if queue and stop_reason == "frontier_exhausted":
            stop_reason = "candidate_budget"
        elif not queue and hit_depth_limit and stop_reason == "frontier_exhausted":
            stop_reason = "depth_budget"
        if consultations_used >= budget.max_consultations and queue and stop_reason == "frontier_exhausted":
            stop_reason = "consultation_budget"

        if not assessments:
            raise SDFResearchSpecialistError("SDF search produced no candidate assessment")
        pareto_refs = _pareto_frontier(tuple(assessments.values()))
        finished_at = self._clock()
        digest = hashlib.sha256(
            (
                initial_candidate.source_proposal_ref
                + "\\0"
                + started_at
                + "\\0"
                + finished_at
            ).encode("utf-8")
        ).hexdigest()
        report = SDFSearchReport(
            schema=SDF_SEARCH_REPORT_SCHEMA,
            report_ref=f"sdf-search-report:{digest}",
            source_proposal_ref=initial_candidate.source_proposal_ref,
            scientist_ref=self._scientist.scientist_ref,
            started_at=started_at,
            finished_at=finished_at,
            candidate_refs=tuple(candidates),
            assessment_refs=tuple(
                item.assessment_ref for item in assessments.values()
            ),
            consultation_refs=tuple(consultations),
            pareto_candidate_refs=pareto_refs,
            model_calls_used=model_calls_used,
            consultations_used=consultations_used,
            tool_calls_used=tool_calls_used,
            stop_reason=stop_reason,
        )
        return SDFResearchResult(
            scientist=self._scientist,
            report=report,
            pareto_candidates=tuple(candidates[ref] for ref in pareto_refs),
            candidates=tuple(candidates.values()),
            assessments=tuple(assessments.values()),
            consultations=tuple(consultations.values()),
        )


__all__ = (
    "SDFResearchGateway",
    "SDFResearchResult",
    "SDFResearchSpecialist",
    "SDFResearchSpecialistError",
    "SDFVariantBatch",
    "SDF_SCIENTIST_REF",
    "SDF_SPECIALIST_REF",
)
