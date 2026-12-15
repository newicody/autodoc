"""Immutable identity contracts for the project/campaign/experiment hierarchy.

These contracts describe scientific scope and parentage only. Revision lineage,
durable persistence, task admission and orchestration remain in their existing
Context Authority and canonical Scheduler boundaries.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Literal

_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")
_SHA256_RE = re.compile(r"^(?:sha256:)?[0-9a-f]{64}$")


class ResearchHierarchyContractError(ValueError):
    """Raised when a project/campaign/experiment identity is invalid."""


class ResearchCampaignStatus(str, Enum):
    """Lifecycle state of a scientific campaign, not a Scheduler task state."""

    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    ARCHIVED = "archived"


class ResearchExperimentStatus(str, Enum):
    """Lifecycle state of an experiment definition."""

    DRAFT = "draft"
    READY = "ready"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    ARCHIVED = "archived"


def _typed_ref(name: str, value: str, prefix: str) -> None:
    if (
        not isinstance(value, str)
        or not value.startswith(prefix)
        or not _TYPED_REF_RE.fullmatch(value)
    ):
        raise ResearchHierarchyContractError(
            f"{name} must be a typed {prefix} reference"
        )


def _optional_typed_ref(name: str, value: str | None, prefix: str) -> None:
    if value is not None:
        _typed_ref(name, value, prefix)


def _text(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ResearchHierarchyContractError(f"{name} must not be empty")


def _utc(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.endswith(("Z", "+00:00")):
        raise ResearchHierarchyContractError(
            f"{name} must be an explicit UTC timestamp"
        )


def _digest(name: str, value: str) -> None:
    if not isinstance(value, str):
        raise ResearchHierarchyContractError(f"{name} must be a SHA-256 digest")
    normalized = value.removeprefix("sha256:")
    if not _SHA256_RE.fullmatch(normalized):
        raise ResearchHierarchyContractError(f"{name} must be a SHA-256 digest")


def _refs(name: str, values: tuple[str, ...]) -> tuple[str, ...]:
    refs = tuple(values)
    for value in refs:
        if not isinstance(value, str) or not _TYPED_REF_RE.fullmatch(value):
            raise ResearchHierarchyContractError(
                f"{name} items must be typed references"
            )
    if len(refs) != len(set(refs)):
        raise ResearchHierarchyContractError(f"{name} must be unique")
    return refs


@dataclass(frozen=True, slots=True)
class ResearchCampaign:
    """A comparable set of experiments owned by one durable research project."""

    campaign_ref: str
    project_ref: str
    title: str
    objective: str
    protocol_ref: str
    created_at: str
    status: ResearchCampaignStatus = ResearchCampaignStatus.DRAFT
    budget_ref: str | None = None
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _typed_ref("campaign_ref", self.campaign_ref, "research-campaign:")
        _typed_ref("project_ref", self.project_ref, "research-project:")
        _typed_ref("protocol_ref", self.protocol_ref, "research-protocol:")
        _optional_typed_ref("budget_ref", self.budget_ref, "research-budget:")
        _text("title", self.title)
        _text("objective", self.objective)
        if not isinstance(self.status, ResearchCampaignStatus):
            raise ResearchHierarchyContractError(
                "status must be a ResearchCampaignStatus"
            )
        _utc("created_at", self.created_at)
        object.__setattr__(
            self, "evidence_refs", _refs("evidence_refs", self.evidence_refs)
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.campaign.v1",
            "campaign_ref": self.campaign_ref,
            "project_ref": self.project_ref,
            "title": self.title,
            "objective": self.objective,
            "protocol_ref": self.protocol_ref,
            "budget_ref": self.budget_ref,
            "status": self.status.value,
            "created_at": self.created_at,
            "evidence_refs": list(self.evidence_refs),
        }


@dataclass(frozen=True, slots=True)
class ResearchExperiment:
    """One reproducible scientific question within exactly one campaign."""

    experiment_ref: str
    campaign_ref: str
    title: str
    research_question: str
    protocol_ref: str
    context_digest: str
    created_at: str
    status: ResearchExperimentStatus = ResearchExperimentStatus.DRAFT
    hypothesis_refs: tuple[str, ...] = ()
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _typed_ref("experiment_ref", self.experiment_ref, "research-experiment:")
        _typed_ref("campaign_ref", self.campaign_ref, "research-campaign:")
        _typed_ref("protocol_ref", self.protocol_ref, "research-protocol:")
        _text("title", self.title)
        _text("research_question", self.research_question)
        _digest("context_digest", self.context_digest)
        if not isinstance(self.status, ResearchExperimentStatus):
            raise ResearchHierarchyContractError(
                "status must be a ResearchExperimentStatus"
            )
        _utc("created_at", self.created_at)
        object.__setattr__(
            self, "hypothesis_refs", _refs("hypothesis_refs", self.hypothesis_refs)
        )
        object.__setattr__(
            self, "evidence_refs", _refs("evidence_refs", self.evidence_refs)
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.experiment.v1",
            "experiment_ref": self.experiment_ref,
            "campaign_ref": self.campaign_ref,
            "title": self.title,
            "research_question": self.research_question,
            "protocol_ref": self.protocol_ref,
            "context_digest": self.context_digest,
            "status": self.status.value,
            "created_at": self.created_at,
            "hypothesis_refs": list(self.hypothesis_refs),
            "evidence_refs": list(self.evidence_refs),
        }


@dataclass(frozen=True, slots=True)
class ResearchHierarchyRelation:
    """An explicit, revision-addressable edge in the research hierarchy."""

    relation_ref: str
    source_ref: str
    target_ref: str
    relation_kind: Literal[\n        "project_contains_campaign",\n        "campaign_contains_experiment",\n    ]\n    context_revision_ref: str | None = None\n    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _typed_ref("relation_ref", self.relation_ref, "context-relation:")
        if self.relation_kind == "project_contains_campaign":
            _typed_ref("source_ref", self.source_ref, "research-project:")
            _typed_ref("target_ref", self.target_ref, "research-campaign:")
        elif self.relation_kind == "campaign_contains_experiment":
            _typed_ref("source_ref", self.source_ref, "research-campaign:")
            _typed_ref("target_ref", self.target_ref, "research-experiment:")
        else:
            raise ResearchHierarchyContractError(
                "unsupported research hierarchy relation_kind"
            )
        _optional_typed_ref(\n            "context_revision_ref", self.context_revision_ref, "context-revision:"\n        )\n        if self.source_ref == self.target_ref:
            raise ResearchHierarchyContractError(
                "a hierarchy relation cannot target its source"
            )
        object.__setattr__(
            self, "evidence_refs", _refs("evidence_refs", self.evidence_refs)
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.context.relation.v1",
            "relation_ref": self.relation_ref,
            "source_ref": self.source_ref,
            "target_ref": self.target_ref,
            "relation_kind": self.relation_kind,
            "context_revision_ref": self.context_revision_ref,
            "evidence_refs": list(self.evidence_refs),
        }


__all__ = (
    "ResearchCampaign",
    "ResearchCampaignStatus",
    "ResearchExperiment",
    "ResearchExperimentStatus",
    "ResearchHierarchyContractError",
    "ResearchHierarchyRelation",
)
