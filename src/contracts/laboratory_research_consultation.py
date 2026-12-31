"""Typed pre-admission SDF-to-laboratory consultation messages.

The request is a cellular consultation, not a laboratory visit, execution grant,
provider implementation or Scheduler admission. A configured laboratory with
no research provider returns an explicit partial or unavailable result.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

LABORATORY_RESEARCH_CONSULTATION_KIND = "laboratory.research.consult"
LABORATORY_RESEARCH_CONSULTATION_REQUEST_SCHEMA = (
    "missipy.laboratory.research_consultation_request.v1"
)
LABORATORY_RESEARCH_CONSULTATION_RESULT_SCHEMA = (
    "missipy.laboratory.research_consultation_result.v1"
)

_REFERENCE_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\\s]+$")


class LaboratoryResearchConsultationContractError(ValueError):
    """Raised when a pre-admission laboratory consultation is malformed."""


def _text(name: str, value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise LaboratoryResearchConsultationContractError(
            f"{name} must be non-empty text"
        )
    return value


def _ref(name: str, value: object, prefix: str | None = None) -> str:
    text = _text(name, value)
    if not _REFERENCE_RE.fullmatch(text) or (
        prefix is not None and not text.startswith(prefix)
    ):
        raise LaboratoryResearchConsultationContractError(
            f"{name} must be a typed reference"
        )
    return text


def _texts(name: str, values: object, *, non_empty: bool) -> tuple[str, ...]:
    if not isinstance(values, (tuple, list)):
        raise LaboratoryResearchConsultationContractError(
            f"{name} must be a sequence"
        )
    result = tuple(_text(f"{name} item", item) for item in values)
    if non_empty and not result:
        raise LaboratoryResearchConsultationContractError(
            f"{name} must not be empty"
        )
    if len(result) != len(set(result)):
        raise LaboratoryResearchConsultationContractError(
            f"{name} must not contain duplicates"
        )
    return result


@dataclass(frozen=True, slots=True)
class LaboratoryResearchConsultationTask:
    task_ref: str
    capability: str
    objective: str
    constraints: tuple[str, ...]
    success_criteria: tuple[str, ...]

    def __post_init__(self) -> None:
        _ref("task_ref", self.task_ref, "specialist-task:")
        _text("capability", self.capability)
        _text("objective", self.objective)
        object.__setattr__(
            self,
            "constraints",
            _texts("constraints", self.constraints, non_empty=False),
        )
        object.__setattr__(
            self,
            "success_criteria",
            _texts("success_criteria", self.success_criteria, non_empty=True),
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "task_ref": self.task_ref,
            "capability": self.capability,
            "objective": self.objective,
            "constraints": list(self.constraints),
            "success_criteria": list(self.success_criteria),
        }

    @classmethod
    def from_mapping(
        cls, raw: Mapping[str, object]
    ) -> LaboratoryResearchConsultationTask:
        expected = {
            "task_ref",
            "capability",
            "objective",
            "constraints",
            "success_criteria",
        }
        if set(raw) != expected:
            raise LaboratoryResearchConsultationContractError(
                "consultation task has unknown or missing fields"
            )
        return cls(
            task_ref=_ref("task_ref", raw.get("task_ref"), "specialist-task:"),
            capability=_text("capability", raw.get("capability")),
            objective=_text("objective", raw.get("objective")),
            constraints=_texts("constraints", raw.get("constraints"), non_empty=False),
            success_criteria=_texts(
                "success_criteria", raw.get("success_criteria"), non_empty=True
            ),
        )


@dataclass(frozen=True, slots=True)
class LaboratoryResearchConsultationRequest:
    request_ref: str
    run_ref: str
    candidate_ref: str
    source_proposal_ref: str
    work_package_ref: str
    laboratory_ref: str
    tasks: tuple[LaboratoryResearchConsultationTask, ...]
    proposal_only: bool = True
    execution_authorized: bool = False
    scheduler_authorization_granted: bool = False
    schema: str = LABORATORY_RESEARCH_CONSULTATION_REQUEST_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != LABORATORY_RESEARCH_CONSULTATION_REQUEST_SCHEMA:
            raise LaboratoryResearchConsultationContractError(
                "unsupported laboratory consultation request schema"
            )
        _ref(
            "request_ref",
            self.request_ref,
            "laboratory-consultation-request:",
        )
        _ref("run_ref", self.run_ref, "sdf-run:")
        _ref("candidate_ref", self.candidate_ref, "sdf-candidate:")
        _ref("source_proposal_ref", self.source_proposal_ref)
        _ref(
            "work_package_ref",
            self.work_package_ref,
            "research-work-package:",
        )
        _ref("laboratory_ref", self.laboratory_ref, "laboratory:")
        tasks = tuple(self.tasks)
        if not tasks or not all(
            isinstance(item, LaboratoryResearchConsultationTask) for item in tasks
        ):
            raise LaboratoryResearchConsultationContractError(
                "tasks must contain typed, non-empty consultation tasks"
            )
        task_refs = tuple(item.task_ref for item in tasks)
        if len(task_refs) != len(set(task_refs)):
            raise LaboratoryResearchConsultationContractError(
                "consultation task references must be unique"
            )
        object.__setattr__(self, "tasks", tasks)
        if self.proposal_only is not True:
            raise LaboratoryResearchConsultationContractError(
                "laboratory consultation must remain proposal-only"
            )
        if self.execution_authorized is not False:
            raise LaboratoryResearchConsultationContractError(
                "pre-admission consultation cannot authorize execution"
            )
        if self.scheduler_authorization_granted is not False:
            raise LaboratoryResearchConsultationContractError(
                "pre-admission consultation cannot grant Scheduler authorization"
            )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "request_ref": self.request_ref,
            "run_ref": self.run_ref,
            "candidate_ref": self.candidate_ref,
            "source_proposal_ref": self.source_proposal_ref,
            "work_package_ref": self.work_package_ref,
            "laboratory_ref": self.laboratory_ref,
            "tasks": [item.to_mapping() for item in self.tasks],
            "proposal_only": self.proposal_only,
            "execution_authorized": self.execution_authorized,
            "scheduler_authorization_granted": self.scheduler_authorization_granted,
        }

    @classmethod
    def from_mapping(
        cls, raw: Mapping[str, object]
    ) -> LaboratoryResearchConsultationRequest:
        expected = {
            "schema",
            "request_ref",
            "run_ref",
            "candidate_ref",
            "source_proposal_ref",
            "work_package_ref",
            "laboratory_ref",
            "tasks",
            "proposal_only",
            "execution_authorized",
            "scheduler_authorization_granted",
        }
        if set(raw) != expected:
            raise LaboratoryResearchConsultationContractError(
                "consultation request has unknown or missing fields"
            )
        raw_tasks = raw.get("tasks")
        if not isinstance(raw_tasks, (tuple, list)) or not all(
            isinstance(item, Mapping) for item in raw_tasks
        ):
            raise LaboratoryResearchConsultationContractError(
                "consultation request tasks are malformed"
            )
        return cls(
            schema=_text("schema", raw.get("schema")),
            request_ref=_ref(
                "request_ref",
                raw.get("request_ref"),
                "laboratory-consultation-request:",
            ),
            run_ref=_ref("run_ref", raw.get("run_ref"), "sdf-run:"),
            candidate_ref=_ref(
                "candidate_ref", raw.get("candidate_ref"), "sdf-candidate:"
            ),
            source_proposal_ref=_ref(
                "source_proposal_ref", raw.get("source_proposal_ref")
            ),
            work_package_ref=_ref(
                "work_package_ref",
                raw.get("work_package_ref"),
                "research-work-package:",
            ),
            laboratory_ref=_ref(
                "laboratory_ref", raw.get("laboratory_ref"), "laboratory:"
            ),
            tasks=tuple(
                LaboratoryResearchConsultationTask.from_mapping(item)
                for item in raw_tasks
            ),
            proposal_only=raw.get("proposal_only"),  # type: ignore[arg-type]
            execution_authorized=raw.get("execution_authorized"),  # type: ignore[arg-type]
            scheduler_authorization_granted=raw.get(
                "scheduler_authorization_granted"
            ),  # type: ignore[arg-type]
        )


@dataclass(frozen=True, slots=True)
class LaboratoryResearchConsultationResult:
    request_ref: str
    run_ref: str
    candidate_ref: str
    laboratory_ref: str
    status: Literal["complete", "partial", "empty", "unavailable"]
    method_ref: str
    recommendation: str
    constraints: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    scientific_analysis_performed: bool
    provider_ref: str | None = None
    execution_eligibility: str = "not_proven"
    schema: str = LABORATORY_RESEARCH_CONSULTATION_RESULT_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != LABORATORY_RESEARCH_CONSULTATION_RESULT_SCHEMA:
            raise LaboratoryResearchConsultationContractError(
                "unsupported laboratory consultation result schema"
            )
        _ref(
            "request_ref",
            self.request_ref,
            "laboratory-consultation-request:",
        )
        _ref("run_ref", self.run_ref, "sdf-run:")
        _ref("candidate_ref", self.candidate_ref, "sdf-candidate:")
        _ref("laboratory_ref", self.laboratory_ref, "laboratory:")
        _ref("method_ref", self.method_ref)
        _text("recommendation", self.recommendation)
        if self.provider_ref is not None:
            _ref("provider_ref", self.provider_ref)
        if self.status not in {"complete", "partial", "empty", "unavailable"}:
            raise LaboratoryResearchConsultationContractError(
                "unsupported laboratory consultation status"
            )
        if not isinstance(self.scientific_analysis_performed, bool):
            raise LaboratoryResearchConsultationContractError(
                "scientific_analysis_performed must be boolean"
            )
        constraints = _texts("constraints", self.constraints, non_empty=False)
        evidence_refs = tuple(_ref("evidence_ref", item) for item in self.evidence_refs)
        if len(evidence_refs) != len(set(evidence_refs)):
            raise LaboratoryResearchConsultationContractError(
                "evidence_refs must not contain duplicates"
            )
        object.__setattr__(self, "constraints", constraints)
        object.__setattr__(self, "evidence_refs", evidence_refs)
        if self.execution_eligibility != "not_proven":
            raise LaboratoryResearchConsultationContractError(
                "a consultation result cannot grant execution eligibility"
            )
        if self.status == "complete" and (
            not self.scientific_analysis_performed or not evidence_refs
        ):
            raise LaboratoryResearchConsultationContractError(
                "complete consultation requires scientific work and evidence refs"
            )
        if self.status == "empty" and not self.scientific_analysis_performed:
            raise LaboratoryResearchConsultationContractError(
                "empty consultation requires an actual scientific consultation"
            )
        if self.status == "unavailable" and (
            self.scientific_analysis_performed or evidence_refs
        ):
            raise LaboratoryResearchConsultationContractError(
                "unavailable consultation cannot claim scientific work or evidence"
            )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "request_ref": self.request_ref,
            "run_ref": self.run_ref,
            "candidate_ref": self.candidate_ref,
            "laboratory_ref": self.laboratory_ref,
            "status": self.status,
            "method_ref": self.method_ref,
            "recommendation": self.recommendation,
            "constraints": list(self.constraints),
            "evidence_refs": list(self.evidence_refs),
            "scientific_analysis_performed": self.scientific_analysis_performed,
            "provider_ref": self.provider_ref,
            "execution_eligibility": self.execution_eligibility,
        }

    @classmethod
    def from_mapping(
        cls, raw: Mapping[str, object]
    ) -> LaboratoryResearchConsultationResult:
        expected = {
            "schema",
            "request_ref",
            "run_ref",
            "candidate_ref",
            "laboratory_ref",
            "status",
            "method_ref",
            "recommendation",
            "constraints",
            "evidence_refs",
            "scientific_analysis_performed",
            "provider_ref",
            "execution_eligibility",
        }
        if set(raw) != expected:
            raise LaboratoryResearchConsultationContractError(
                "consultation result has unknown or missing fields"
            )
        return cls(
            schema=_text("schema", raw.get("schema")),
            request_ref=_ref(
                "request_ref",
                raw.get("request_ref"),
                "laboratory-consultation-request:",
            ),
            run_ref=_ref("run_ref", raw.get("run_ref"), "sdf-run:"),
            candidate_ref=_ref(
                "candidate_ref", raw.get("candidate_ref"), "sdf-candidate:"
            ),
            laboratory_ref=_ref(
                "laboratory_ref", raw.get("laboratory_ref"), "laboratory:"
            ),
            status=raw.get("status"),  # type: ignore[arg-type]
            method_ref=_ref("method_ref", raw.get("method_ref")),
            recommendation=_text("recommendation", raw.get("recommendation")),
            constraints=_texts("constraints", raw.get("constraints"), non_empty=False),
            evidence_refs=_texts(
                "evidence_refs", raw.get("evidence_refs"), non_empty=False
            ),
            scientific_analysis_performed=raw.get(
                "scientific_analysis_performed"
            ),  # type: ignore[arg-type]
            provider_ref=(
                _ref("provider_ref", raw.get("provider_ref"))
                if raw.get("provider_ref") is not None
                else None
            ),
            execution_eligibility=_text(
                "execution_eligibility", raw.get("execution_eligibility")
            ),
        )


__all__ = (
    "LABORATORY_RESEARCH_CONSULTATION_KIND",
    "LABORATORY_RESEARCH_CONSULTATION_REQUEST_SCHEMA",
    "LABORATORY_RESEARCH_CONSULTATION_RESULT_SCHEMA",
    "LaboratoryResearchConsultationContractError",
    "LaboratoryResearchConsultationRequest",
    "LaboratoryResearchConsultationResult",
    "LaboratoryResearchConsultationTask",
)
