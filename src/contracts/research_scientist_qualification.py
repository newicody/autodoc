"""Task-scoped qualification contracts for portable research scientists."""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

_REF = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class ResearchScientistQualificationContractError(ValueError):
    """Invalid qualification request or assessment."""


def _ref(name: str, value: str, prefix: str) -> None:
    if (
        not isinstance(value, str)
        or not value.startswith(prefix)
        or not _REF.fullmatch(value)
    ):
        raise ResearchScientistQualificationContractError(
            f"{name} must be a typed {prefix} reference"
        )


def _refs(name: str, values: tuple[str, ...]) -> tuple[str, ...]:
    result = tuple(values)
    if any(not isinstance(value, str) or not _REF.fullmatch(value) for value in result):
        raise ResearchScientistQualificationContractError(
            f"{name} items must be typed references"
        )
    if len(result) != len(set(result)):
        raise ResearchScientistQualificationContractError(f"{name} must be unique")
    return result


def _utc(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.endswith(("Z", "+00:00")):
        raise ResearchScientistQualificationContractError(
            f"{name} must be an explicit UTC timestamp"
        )


class ScientistQualificationDecision(str, Enum):
    APPROVED = "approved"
    REJECTED = "rejected"
    CONDITIONAL = "conditional"
    INCONCLUSIVE = "inconclusive"


@dataclass(frozen=True, slots=True)
class ResearchScientistQualificationRequest:
    """Request an assessment for one scientist, lab, task and capability."""

    qualification_ref: str
    scientist_ref: str
    laboratory_ref: str
    task_ref: str
    component_capability_ref: str
    context_revision_ref: str
    context_digest_sha256: str
    laboratory_context_digest_sha256: str
    required_operations: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    policy_ref: str
    requested_at: str

    def __post_init__(self) -> None:
        for name, value, prefix in (
            ("qualification_ref", self.qualification_ref, "scientist-qualification:"),
            ("scientist_ref", self.scientist_ref, "research-scientist:"),
            ("laboratory_ref", self.laboratory_ref, "laboratory:"),
            ("task_ref", self.task_ref, "scheduler-task:"),
            (
                "component_capability_ref",
                self.component_capability_ref,
                "component-capability:",
            ),
            ("context_revision_ref", self.context_revision_ref, "context-revision:"),
            ("policy_ref", self.policy_ref, "qualification-policy:"),
        ):
            _ref(name, value, prefix)
        for name, value in (
            ("context_digest_sha256", self.context_digest_sha256),
            ("laboratory_context_digest_sha256", self.laboratory_context_digest_sha256),
        ):
            if not isinstance(value, str) or not _SHA256.fullmatch(value):
                raise ResearchScientistQualificationContractError(
                    f"{name} must be a lowercase SHA-256 digest"
                )
        operations = tuple(self.required_operations)
        if not operations or any(
            not isinstance(item, str) or not item.strip() for item in operations
        ):
            raise ResearchScientistQualificationContractError(
                "required_operations must be non-empty"
            )
        if len(operations) != len(set(operations)):
            raise ResearchScientistQualificationContractError(
                "required_operations must be unique"
            )
        object.__setattr__(self, "required_operations", operations)
        object.__setattr__(
            self, "evidence_refs", _refs("evidence_refs", self.evidence_refs)
        )
        if not self.evidence_refs:
            raise ResearchScientistQualificationContractError(
                "evidence_refs must not be empty"
            )
        _utc("requested_at", self.requested_at)

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.scientist_qualification_request.v1",
            "qualification_ref": self.qualification_ref,
            "scientist_ref": self.scientist_ref,
            "laboratory_ref": self.laboratory_ref,
            "task_ref": self.task_ref,
            "component_capability_ref": self.component_capability_ref,
            "context_revision_ref": self.context_revision_ref,
            "context_digest_sha256": self.context_digest_sha256,
            "laboratory_context_digest_sha256": self.laboratory_context_digest_sha256,
            "required_operations": list(self.required_operations),
            "evidence_refs": list(self.evidence_refs),
            "policy_ref": self.policy_ref,
            "requested_at": self.requested_at,
            "task_scoped": True,
            "permanent_scientist_attribute": False,
            "runtime_authorization_granted": False,
        }


@dataclass(frozen=True, slots=True)
class ResearchScientistQualificationAssessment:
    """Append-only decision and evidence for one qualification request."""

    assessment_ref: str
    qualification_ref: str
    decision: ScientistQualificationDecision
    assessor_ref: str
    evaluated_evidence_refs: tuple[str, ...]
    rationale: str
    assessed_at: str
    valid_until: str | None = None
    supersedes_assessment_ref: str | None = None

    def __post_init__(self) -> None:
        _ref(
            "assessment_ref",
            self.assessment_ref,
            "scientist-qualification-assessment:",
        )
        _ref("qualification_ref", self.qualification_ref, "scientist-qualification:")
        _ref("assessor_ref", self.assessor_ref, "research-assessor:")
        if not isinstance(self.decision, ScientistQualificationDecision):
            raise ResearchScientistQualificationContractError(
                "decision must be a ScientistQualificationDecision"
            )
        evidence = _refs("evaluated_evidence_refs", self.evaluated_evidence_refs)
        if not evidence:
            raise ResearchScientistQualificationContractError(
                "evaluated_evidence_refs must not be empty"
            )
        object.__setattr__(self, "evaluated_evidence_refs", evidence)
        if not isinstance(self.rationale, str) or not self.rationale.strip():
            raise ResearchScientistQualificationContractError(
                "rationale must not be empty"
            )
        _utc("assessed_at", self.assessed_at)
        if self.valid_until is not None:
            _utc("valid_until", self.valid_until)
            if self.valid_until <= self.assessed_at:
                raise ResearchScientistQualificationContractError(
                    "valid_until must be later than assessed_at"
                )
        if self.supersedes_assessment_ref is not None:
            _ref(
                "supersedes_assessment_ref",
                self.supersedes_assessment_ref,
                "scientist-qualification-assessment:",
            )
            if self.supersedes_assessment_ref == self.assessment_ref:
                raise ResearchScientistQualificationContractError(
                    "an assessment cannot supersede itself"
                )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.scientist_qualification_assessment.v1",
            "assessment_ref": self.assessment_ref,
            "qualification_ref": self.qualification_ref,
            "decision": self.decision.value,
            "assessor_ref": self.assessor_ref,
            "evaluated_evidence_refs": list(self.evaluated_evidence_refs),
            "rationale": self.rationale,
            "assessed_at": self.assessed_at,
            "valid_until": self.valid_until,
            "supersedes_assessment_ref": self.supersedes_assessment_ref,
            "task_scoped": True,
            "runtime_authorization_granted": False,
        }


__all__ = (
    "ResearchScientistQualificationAssessment",
    "ResearchScientistQualificationContractError",
    "ResearchScientistQualificationRequest",
    "ScientistQualificationDecision",
)
