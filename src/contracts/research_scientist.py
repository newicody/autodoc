"""Portable scientist identity and durable research-experience contracts.

These immutable records are independent of laboratory ownership. Laboratory
participation is provenance on an experience, never an ownership relation.
They perform no persistence, qualification decision or runtime orchestration.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")


class ResearchScientistContractError(ValueError):
    """Raised when a portable scientist record is invalid."""


def _ref(name: str, value: str, prefix: str) -> None:
    if (
        not isinstance(value, str)
        or not value.startswith(prefix)
        or not _TYPED_REF_RE.fullmatch(value)
    ):
        raise ResearchScientistContractError(f"{name} must be a typed {prefix} reference")


def _text(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ResearchScientistContractError(f"{name} must not be empty")


def _utc(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.endswith(("Z", "+00:00")):
        raise ResearchScientistContractError(f"{name} must be an explicit UTC timestamp")


def _refs(name: str, values: tuple[str, ...], prefix: str | None = None) -> tuple[str, ...]:
    refs = tuple(values)
    for value in refs:
        if not isinstance(value, str) or not _TYPED_REF_RE.fullmatch(value):
            raise ResearchScientistContractError(f"{name} items must be typed references")
        if prefix is not None and not value.startswith(prefix):
            raise ResearchScientistContractError(f"{name} items must use {prefix}")
    if len(refs) != len(set(refs)):
        raise ResearchScientistContractError(f"{name} must be unique")
    return refs


class ResearchScientistStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    RETIRED = "retired"


class ScientistExperienceOutcome(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    CONTRADICTED = "contradicted"
    INCONCLUSIVE = "inconclusive"


class ScientistKnowledgeStatus(str, Enum):
    PROVISIONAL = "provisional"
    VALIDATED = "validated"
    REFUTED = "refuted"
    SUPERSEDED = "superseded"


@dataclass(frozen=True, slots=True)
class ResearchScientist:
    """Portable specialist identity; deliberately has no owning laboratory."""

    scientist_ref: str
    display_name: str
    created_at: str
    status: ResearchScientistStatus = ResearchScientistStatus.ACTIVE
    predecessor_ref: str | None = None

    def __post_init__(self) -> None:
        _ref("scientist_ref", self.scientist_ref, "research-scientist:")
        _text("display_name", self.display_name)
        _utc("created_at", self.created_at)
        if not isinstance(self.status, ResearchScientistStatus):
            raise ResearchScientistContractError("status must be a ResearchScientistStatus")
        if self.predecessor_ref is not None:
            _ref("predecessor_ref", self.predecessor_ref, "research-scientist:")
            if self.predecessor_ref == self.scientist_ref:
                raise ResearchScientistContractError("a scientist cannot succeed itself")

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.scientist.v1",
            "scientist_ref": self.scientist_ref,
            "display_name": self.display_name,
            "created_at": self.created_at,
            "status": self.status.value,
            "predecessor_ref": self.predecessor_ref,
            "laboratory_owner_ref": None,
        }


@dataclass(frozen=True, slots=True)
class ResearchScientistCapability:
    """A portable skill/method record, not a laboratory qualification."""

    capability_ref: str
    scientist_ref: str
    domain: str
    capability: str
    methods_refs: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    recorded_at: str
    assessment_ref: str | None = None

    def __post_init__(self) -> None:
        _ref("capability_ref", self.capability_ref, "scientist-capability:")
        _ref("scientist_ref", self.scientist_ref, "research-scientist:")
        _text("domain", self.domain)
        _text("capability", self.capability)
        object.__setattr__(self, "methods_refs", _refs("methods_refs", self.methods_refs, "research-method:"))
        object.__setattr__(self, "evidence_refs", _refs("evidence_refs", self.evidence_refs))
        _utc("recorded_at", self.recorded_at)
        if self.assessment_ref is not None:
            _ref("assessment_ref", self.assessment_ref, "scientist-assessment:")

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.scientist_capability.v1",
            "capability_ref": self.capability_ref,
            "scientist_ref": self.scientist_ref,
            "domain": self.domain,
            "capability": self.capability,
            "methods_refs": list(self.methods_refs),
            "evidence_refs": list(self.evidence_refs),
            "recorded_at": self.recorded_at,
            "assessment_ref": self.assessment_ref,
            "laboratory_qualification": False,
        }


class ScientistAptitudeLevel(str, Enum):
    """Observed proficiency for operating a technical component capability."""

    BASIC = "basic"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


@dataclass(frozen=True, slots=True)
class ResearchScientistComponentAptitude:
    """Portable aptitude to operate a stable component capability.

    The reference identifies a capability contract, not an installed runtime
    instance. Availability and authorization remain laboratory/runtime facts.
    """

    aptitude_ref: str
    scientist_ref: str
    component_capability_ref: str
    operations: tuple[str, ...]
    level: ScientistAptitudeLevel
    evidence_refs: tuple[str, ...]
    recorded_at: str
    assessment_ref: str | None = None
    compatible_versions: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _ref("aptitude_ref", self.aptitude_ref, "scientist-tool-aptitude:")
        _ref("scientist_ref", self.scientist_ref, "research-scientist:")
        _ref("component_capability_ref", self.component_capability_ref, "component-capability:")
        if not isinstance(self.level, ScientistAptitudeLevel):
            raise ResearchScientistContractError("level must be a ScientistAptitudeLevel")
        operations = tuple(self.operations)
        for operation in operations:
            _text("operations item", operation)
        if not operations:
            raise ResearchScientistContractError("operations must not be empty")
        if len(operations) != len(set(operations)):
            raise ResearchScientistContractError("operations must be unique")
        object.__setattr__(self, "operations", operations)
        object.__setattr__(self, "evidence_refs", _refs("evidence_refs", self.evidence_refs))
        versions = tuple(self.compatible_versions)
        for version in versions:
            _text("compatible_versions item", version)
        if len(versions) != len(set(versions)):
            raise ResearchScientistContractError("compatible_versions must be unique")
        object.__setattr__(self, "compatible_versions", versions)
        _utc("recorded_at", self.recorded_at)
        if self.assessment_ref is not None:
            _ref("assessment_ref", self.assessment_ref, "scientist-assessment:")

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.scientist_component_aptitude.v1",
            "aptitude_ref": self.aptitude_ref,
            "scientist_ref": self.scientist_ref,
            "component_capability_ref": self.component_capability_ref,
            "operations": list(self.operations),
            "level": self.level.value,
            "evidence_refs": list(self.evidence_refs),
            "recorded_at": self.recorded_at,
            "assessment_ref": self.assessment_ref,
            "compatible_versions": list(self.compatible_versions),
            "laboratory_qualification": False,
        }


@dataclass(frozen=True, slots=True)
class ResearchScientistExperience:
    """Append-only account of work, retaining its originating laboratory."""

    experience_ref: str
    scientist_ref: str
    summary: str
    outcome: ScientistExperienceOutcome
    recorded_at: str
    originating_laboratory_ref: str | None = None
    project_ref: str | None = None
    experiment_ref: str | None = None
    task_ref: str | None = None
    method_refs: tuple[str, ...] = ()
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _ref("experience_ref", self.experience_ref, "scientist-experience:")
        _ref("scientist_ref", self.scientist_ref, "research-scientist:")
        _text("summary", self.summary)
        if not isinstance(self.outcome, ScientistExperienceOutcome):
            raise ResearchScientistContractError("outcome must be a ScientistExperienceOutcome")
        _utc("recorded_at", self.recorded_at)
        for name, value, prefix in (
            ("originating_laboratory_ref", self.originating_laboratory_ref, "laboratory:"),
            ("project_ref", self.project_ref, "research-project:"),
            ("experiment_ref", self.experiment_ref, "research-experiment:"),
            ("task_ref", self.task_ref, "scheduler-task:"),
        ):
            if value is not None:
                _ref(name, value, prefix)
        object.__setattr__(self, "method_refs", _refs("method_refs", self.method_refs, "research-method:"))
        object.__setattr__(self, "evidence_refs", _refs("evidence_refs", self.evidence_refs))

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.scientist_experience.v1",
            "experience_ref": self.experience_ref,
            "scientist_ref": self.scientist_ref,
            "summary": self.summary,
            "outcome": self.outcome.value,
            "recorded_at": self.recorded_at,
            "originating_laboratory_ref": self.originating_laboratory_ref,
            "project_ref": self.project_ref,
            "experiment_ref": self.experiment_ref,
            "task_ref": self.task_ref,
            "method_refs": list(self.method_refs),
            "evidence_refs": list(self.evidence_refs),
        }


@dataclass(frozen=True, slots=True)
class ResearchScientistKnowledge:
    """A knowledge claim with explicit epistemic state and provenance."""

    knowledge_ref: str
    scientist_ref: str
    statement: str
    status: ScientistKnowledgeStatus
    scope_ref: str
    source_refs: tuple[str, ...]
    recorded_at: str
    validation_ref: str | None = None

    def __post_init__(self) -> None:
        _ref("knowledge_ref", self.knowledge_ref, "scientist-knowledge:")
        _ref("scientist_ref", self.scientist_ref, "research-scientist:")
        _text("statement", self.statement)
        _ref("scope_ref", self.scope_ref, "knowledge-scope:")
        if not isinstance(self.status, ScientistKnowledgeStatus):
            raise ResearchScientistContractError("status must be a ScientistKnowledgeStatus")
        object.__setattr__(self, "source_refs", _refs("source_refs", self.source_refs))
        if not self.source_refs:
            raise ResearchScientistContractError("source_refs must not be empty")
        _utc("recorded_at", self.recorded_at)
        if self.status is ScientistKnowledgeStatus.VALIDATED and self.validation_ref is None:
            raise ResearchScientistContractError("validated knowledge requires validation_ref")
        if self.validation_ref is not None:
            _ref("validation_ref", self.validation_ref, "knowledge-validation:")

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.scientist_knowledge.v1",
            "knowledge_ref": self.knowledge_ref,
            "scientist_ref": self.scientist_ref,
            "statement": self.statement,
            "status": self.status.value,
            "scope_ref": self.scope_ref,
            "source_refs": list(self.source_refs),
            "recorded_at": self.recorded_at,
            "validation_ref": self.validation_ref,
            "validation_is_not_implied_by_experience": True,
        }


__all__ = (
    "ResearchScientist",
    "ResearchScientistCapability",
    "ResearchScientistComponentAptitude",
    "ResearchScientistContractError",
    "ResearchScientistExperience",
    "ResearchScientistKnowledge",
    "ResearchScientistStatus",
    "ScientistAptitudeLevel",
    "ScientistExperienceOutcome",
    "ScientistKnowledgeStatus",
)
