"""Reference-only, reproducible manifests for assembled research task context."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Literal

from contracts.research_scientist_qualification import (
    ResearchScientistQualificationAssessment,
    ResearchScientistQualificationRequest,
    ScientistQualificationDecision,
)

RESEARCH_TASK_CONTEXT_SCHEMA = "missipy.research.task_context_manifest.v1"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_TYPED_REF = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")
LaboratoryAvailability = Literal[
    "ready", "declared", "disabled", "unavailable", "unknown"
]


class ResearchTaskContextError(ValueError):
    """Raised when a research task context manifest is inconsistent."""


def _ref(name: str, value: str, prefix: str) -> None:
    if (
        not isinstance(value, str)
        or not value.startswith(prefix)
        or not _TYPED_REF.fullmatch(value)
    ):
        raise ResearchTaskContextError(
            f"{name} must be a typed {prefix} reference"
        )


def _refs(name: str, values: tuple[str, ...]) -> tuple[str, ...]:
    result = tuple(values)
    if any(
        not isinstance(value, str) or not _TYPED_REF.fullmatch(value)
        for value in result
    ):
        raise ResearchTaskContextError(f"{name} items must be typed references")
    if len(result) != len(set(result)):
        raise ResearchTaskContextError(f"{name} must be unique")
    return tuple(sorted(result))


def _digest(name: str, value: str) -> None:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ResearchTaskContextError(f"{name} must be a lowercase SHA-256 digest")


def _utc(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.endswith(("Z", "+00:00")):
        raise ResearchTaskContextError(f"{name} must be an explicit UTC timestamp")


@dataclass(frozen=True, slots=True)
class ResearchTaskContextManifest:
    """Immutable source-selection manifest; source contents remain externally owned."""

    task_ref: str
    scientist_ref: str
    scientist_revision_ref: str
    scientist_context_digest: str
    capability_refs: tuple[str, ...]
    aptitude_refs: tuple[str, ...]
    experience_refs: tuple[str, ...]
    knowledge_refs: tuple[str, ...]
    laboratory_ref: str
    laboratory_revision_ref: str
    laboratory_context_digest: str
    laboratory_observed_at: str
    laboratory_availability: LaboratoryAvailability
    project_ref: str
    project_revision_ref: str
    campaign_ref: str
    campaign_revision_ref: str
    experiment_ref: str
    experiment_revision_ref: str
    research_context_revision_ref: str
    research_context_digest: str
    component_capability_ref: str
    required_operations: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    qualification_request_ref: str | None
    qualification_assessment_ref: str | None
    qualification_decision: ScientistQualificationDecision | None
    attempt_ref: str | None = None
    assembled_at: str = ""

    def __post_init__(self) -> None:
        for name, value, prefix in (
            ("task_ref", self.task_ref, "scheduler-task:"),
            ("scientist_ref", self.scientist_ref, "research-scientist:"),
            (
                "scientist_revision_ref",
                self.scientist_revision_ref,
                "context-revision:",
            ),
            ("laboratory_ref", self.laboratory_ref, "laboratory:"),
            (
                "laboratory_revision_ref",
                self.laboratory_revision_ref,
                "context-revision:",
            ),
            ("project_ref", self.project_ref, "research-project:"),
            ("project_revision_ref", self.project_revision_ref, "context-revision:"),
            ("campaign_ref", self.campaign_ref, "research-campaign:"),
            ("campaign_revision_ref", self.campaign_revision_ref, "context-revision:"),
            ("experiment_ref", self.experiment_ref, "research-experiment:"),
            (
                "experiment_revision_ref",
                self.experiment_revision_ref,
                "context-revision:",
            ),
            (
                "research_context_revision_ref",
                self.research_context_revision_ref,
                "context-revision:",
            ),
            (
                "component_capability_ref",
                self.component_capability_ref,
                "component-capability:",
            ),
        ):
            _ref(name, value, prefix)
        if self.attempt_ref is not None:
            _ref("attempt_ref", self.attempt_ref, "scheduler-attempt:")
        for name in (
            "scientist_context_digest",
            "laboratory_context_digest",
            "research_context_digest",
        ):
            _digest(name, getattr(self, name))
        if self.laboratory_availability not in {
            "ready",
            "declared",
            "disabled",
            "unavailable",
            "unknown",
        }:
            raise ResearchTaskContextError("unsupported laboratory_availability")
        _utc("laboratory_observed_at", self.laboratory_observed_at)
        if self.assembled_at:
            _utc("assembled_at", self.assembled_at)
        operations = tuple(self.required_operations)
        if not operations or any(
            not isinstance(item, str) or not item.strip() for item in operations
        ):
            raise ResearchTaskContextError("required_operations must be non-empty")
        if len(operations) != len(set(operations)):
            raise ResearchTaskContextError("required_operations must be unique")
        object.__setattr__(self, "required_operations", operations)
        for name in (
            "capability_refs",
            "aptitude_refs",
            "experience_refs",
            "knowledge_refs",
            "evidence_refs",
        ):
            object.__setattr__(self, name, _refs(name, getattr(self, name)))
        if (self.qualification_request_ref is None) != (
            self.qualification_assessment_ref is None
        ):
            raise ResearchTaskContextError(
                "qualification request and assessment refs must be supplied together"
            )
        if self.qualification_request_ref is None:
            if self.qualification_decision is not None:
                raise ResearchTaskContextError(
                    "qualification_decision requires a qualification assessment"
                )
        else:
            _ref(
                "qualification_request_ref",
                self.qualification_request_ref,
                "scientist-qualification:",
            )
            _ref(
                "qualification_assessment_ref",
                self.qualification_assessment_ref or "",
                "scientist-qualification-assessment:",
            )
            if not isinstance(
                self.qualification_decision, ScientistQualificationDecision
            ):
                raise ResearchTaskContextError(
                    "qualification_decision must be explicit"
                )

    def content_mapping(self) -> dict[str, object]:
        """Canonical source selection, excluding build time and its own digest."""
        return {
            "schema": RESEARCH_TASK_CONTEXT_SCHEMA,
            "task_ref": self.task_ref,
            "attempt_ref": self.attempt_ref,
            "scientist": {
                "ref": self.scientist_ref,
                "revision_ref": self.scientist_revision_ref,
                "context_digest": self.scientist_context_digest,
                "capability_refs": list(self.capability_refs),
                "aptitude_refs": list(self.aptitude_refs),
                "experience_refs": list(self.experience_refs),
                "knowledge_refs": list(self.knowledge_refs),
            },
            "laboratory": {
                "ref": self.laboratory_ref,
                "revision_ref": self.laboratory_revision_ref,
                "context_digest": self.laboratory_context_digest,
                "observed_at": self.laboratory_observed_at,
                "availability": self.laboratory_availability,
            },
            "research": {
                "project_ref": self.project_ref,
                "project_revision_ref": self.project_revision_ref,
                "campaign_ref": self.campaign_ref,
                "campaign_revision_ref": self.campaign_revision_ref,
                "experiment_ref": self.experiment_ref,
                "experiment_revision_ref": self.experiment_revision_ref,
                "context_revision_ref": self.research_context_revision_ref,
                "context_digest": self.research_context_digest,
            },
            "component_capability_ref": self.component_capability_ref,
            "required_operations": list(self.required_operations),
            "evidence_refs": list(self.evidence_refs),
            "qualification": {
                "request_ref": self.qualification_request_ref,
                "assessment_ref": self.qualification_assessment_ref,
                "decision": (
                    self.qualification_decision.value
                    if self.qualification_decision
                    else None
                ),
                "runtime_authorization_granted": False,
            },
            "execution_authorization_granted": False,
        }

    @property
    def context_digest_sha256(self) -> str:
        canonical = json.dumps(
            self.content_mapping(),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def to_mapping(self) -> dict[str, object]:
        return {
            **self.content_mapping(),
            "assembled_at": self.assembled_at or None,
            "context_digest_sha256": self.context_digest_sha256,
        }


def assemble_research_task_context(
    *,
    task_ref: str,
    scientist_ref: str,
    scientist_revision_ref: str,
    scientist_context_digest: str,
    capability_refs: tuple[str, ...],
    aptitude_refs: tuple[str, ...],
    experience_refs: tuple[str, ...],
    knowledge_refs: tuple[str, ...],
    laboratory_ref: str,
    laboratory_revision_ref: str,
    laboratory_context_digest: str,
    laboratory_observed_at: str,
    laboratory_availability: LaboratoryAvailability,
    project_ref: str,
    project_revision_ref: str,
    campaign_ref: str,
    campaign_revision_ref: str,
    experiment_ref: str,
    experiment_revision_ref: str,
    research_context_revision_ref: str,
    research_context_digest: str,
    component_capability_ref: str,
    required_operations: tuple[str, ...],
    evidence_refs: tuple[str, ...],
    assembled_at: str,
    attempt_ref: str | None = None,
    qualification_request: ResearchScientistQualificationRequest | None = None,
    qualification_assessment: ResearchScientistQualificationAssessment | None = None,
) -> ResearchTaskContextManifest:
    """Build a manifest from already resolved authoritative source inputs."""
    if (qualification_request is None) != (qualification_assessment is None):
        raise ResearchTaskContextError(
            "qualification request and assessment must be supplied together"
        )
    if qualification_request is not None and qualification_assessment is not None:
        checks = (
            (qualification_request.scientist_ref, scientist_ref, "scientist"),
            (qualification_request.laboratory_ref, laboratory_ref, "laboratory"),
            (qualification_request.task_ref, task_ref, "task"),
            (
                qualification_request.component_capability_ref,
                component_capability_ref,
                "capability",
            ),
            (
                qualification_request.context_revision_ref,
                research_context_revision_ref,
                "research revision",
            ),
            (
                qualification_request.context_digest_sha256,
                research_context_digest,
                "research digest",
            ),
            (
                qualification_request.laboratory_context_digest_sha256,
                laboratory_context_digest,
                "laboratory digest",
            ),
        )
        for actual, expected, label in checks:
            if actual != expected:
                raise ResearchTaskContextError(
                    f"qualification {label} does not match context"
                )
        if (
            qualification_assessment.qualification_ref
            != qualification_request.qualification_ref
        ):
            raise ResearchTaskContextError(
                "qualification assessment belongs to another request"
            )
        if qualification_request.required_operations != required_operations:
            raise ResearchTaskContextError(
                "qualification operations do not match context"
            )
        if not set(qualification_request.evidence_refs).issubset(evidence_refs):
            raise ResearchTaskContextError(
                "qualification evidence is missing from context"
            )
        if not set(qualification_assessment.evaluated_evidence_refs).issubset(
            evidence_refs
        ):
            raise ResearchTaskContextError(
                "evaluated qualification evidence is missing from context"
            )
        if qualification_request.requested_at > assembled_at:
            raise ResearchTaskContextError(
                "qualification request is later than context assembly"
            )
        if qualification_assessment.assessed_at > assembled_at:
            raise ResearchTaskContextError(
                "qualification assessment is later than context assembly"
            )
        if qualification_assessment.decision is ScientistQualificationDecision.APPROVED:
            if (
                qualification_assessment.valid_until is not None
                and qualification_assessment.valid_until <= assembled_at
            ):
                raise ResearchTaskContextError(
                    "qualification assessment has expired"
                )
    return ResearchTaskContextManifest(
        task_ref=task_ref,
        scientist_ref=scientist_ref,
        scientist_revision_ref=scientist_revision_ref,
        scientist_context_digest=scientist_context_digest,
        capability_refs=capability_refs,
        aptitude_refs=aptitude_refs,
        experience_refs=experience_refs,
        knowledge_refs=knowledge_refs,
        laboratory_ref=laboratory_ref,
        laboratory_revision_ref=laboratory_revision_ref,
        laboratory_context_digest=laboratory_context_digest,
        laboratory_observed_at=laboratory_observed_at,
        laboratory_availability=laboratory_availability,
        project_ref=project_ref,
        project_revision_ref=project_revision_ref,
        campaign_ref=campaign_ref,
        campaign_revision_ref=campaign_revision_ref,
        experiment_ref=experiment_ref,
        experiment_revision_ref=experiment_revision_ref,
        research_context_revision_ref=research_context_revision_ref,
        research_context_digest=research_context_digest,
        component_capability_ref=component_capability_ref,
        required_operations=required_operations,
        evidence_refs=evidence_refs,
        qualification_request_ref=(
            qualification_request.qualification_ref if qualification_request else None
        ),
        qualification_assessment_ref=(
            qualification_assessment.assessment_ref if qualification_assessment else None
        ),
        qualification_decision=(
            qualification_assessment.decision if qualification_assessment else None
        ),
        attempt_ref=attempt_ref,
        assembled_at=assembled_at,
    )


__all__ = (
    "RESEARCH_TASK_CONTEXT_SCHEMA",
    "ResearchTaskContextError",
    "ResearchTaskContextManifest",
    "assemble_research_task_context",
)
