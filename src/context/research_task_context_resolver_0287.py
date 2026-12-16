"""Resolve durable research sources into an on-demand task context manifest.

The laboratory descriptor and Scheduler task identity are explicit caller inputs:
this module does not invent durable authorities that do not yet exist.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from context.research_hierarchy_durable_0287 import (
    load_research_campaign_cellular,
    load_research_experiment_cellular,
)
from context.research_project_durable_snapshot_0287 import (
    build_research_project_snapshot,
    load_research_project_snapshot_cellular,
)
from context.research_scientist_durable_0287 import (
    ResearchScientistHistory,
    load_research_scientist_history_cellular,
)
from context.research_scientist_qualification_durable_0287 import (
    load_research_scientist_qualification_assessment_cellular,
    load_research_scientist_qualification_request_cellular,
)
from contracts.research_scientist import (
    ResearchScientistCapability,
    ResearchScientistComponentAptitude,
    ResearchScientistExperience,
    ResearchScientistKnowledge,
)
from contracts.research_scientist_qualification import (
    ResearchScientistQualificationAssessment,
    ResearchScientistQualificationRequest,
)
from contracts.research_task_context import (
    LaboratoryAvailability,
    ResearchTaskContextError,
    ResearchTaskContextManifest,
    assemble_research_task_context,
)


class ResearchTaskContextResolutionError(ValueError):
    """Raised when durable source references cannot form one consistent context."""


class ResearchTaskContextPostgreSqlCellClient(Protocol):
    async def execute(
        self, operation: str, arguments: Mapping[str, object]
    ) -> dict[str, object]: ...


@dataclass(frozen=True, slots=True)
class LaboratoryContextReference:
    """Caller-supplied laboratory observation; no durable lab store is implied."""

    laboratory_ref: str
    context_digest: str
    observed_at: str
    availability: LaboratoryAvailability


def _canonical_digest(value: object) -> str:
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def canonical_research_context_digest(context: Mapping[str, object]) -> str:
    """Return the canonical digest for one observed component context."""
    return _canonical_digest(context)


def _required_mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ResearchTaskContextResolutionError(
            f"PostgreSQL returned an invalid {label}"
        )
    return value


async def _load_revision(
    client: ResearchTaskContextPostgreSqlCellClient, revision_ref: str
) -> Mapping[str, object]:
    result = await client.execute(
        "context.revision.get", {"revision_ref": revision_ref}
    )
    return _required_mapping(result.get("revision"), "context revision")


def _scientist_digest(history: ResearchScientistHistory) -> str:
    return _canonical_digest(
        {
            "scientist": history.scientist.to_mapping(),
            "records": [
                record.to_mapping()
                for record in history.records
            ],
            "revision_refs": list(history.revision_refs),
        }
    )


def _record_refs(
    history: ResearchScientistHistory,
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    capabilities: list[str] = []
    aptitudes: list[str] = []
    experiences: list[str] = []
    knowledge: list[str] = []
    for record in history.records:
        if isinstance(record, ResearchScientistCapability):
            capabilities.append(record.capability_ref)
        elif isinstance(record, ResearchScientistComponentAptitude):
            aptitudes.append(record.aptitude_ref)
        elif isinstance(record, ResearchScientistExperience):
            experiences.append(record.experience_ref)
        elif isinstance(record, ResearchScientistKnowledge):
            knowledge.append(record.knowledge_ref)
        else:
            raise ResearchTaskContextResolutionError(
                "scientist history contains an unsupported record type"
            )
    return (
        tuple(sorted(capabilities)),
        tuple(sorted(aptitudes)),
        tuple(sorted(experiences)),
        tuple(sorted(knowledge)),
    )


def _record_evidence_refs(history: ResearchScientistHistory) -> tuple[str, ...]:
    evidence: set[str] = set()
    for record in history.records:
        if isinstance(
            record,
            (
                ResearchScientistCapability,
                ResearchScientistComponentAptitude,
                ResearchScientistExperience,
            ),
        ):
            evidence.update(record.evidence_refs)
        elif isinstance(record, ResearchScientistKnowledge):
            evidence.update(record.source_refs)
            if record.validation_ref is not None:
                evidence.add(record.validation_ref)
    return tuple(sorted(evidence))


async def resolve_research_task_context_cellular(
    *,
    task_ref: str,
    scientist_ref: str,
    project_snapshot_ref: str,
    campaign_ref: str,
    campaign_relation_ref: str,
    experiment_ref: str,
    experiment_relation_ref: str,
    laboratory: LaboratoryContextReference,
    component_capability_ref: str,
    required_operations: tuple[str, ...],
    evidence_refs: tuple[str, ...],
    assembled_at: str,
    postgresql_client: ResearchTaskContextPostgreSqlCellClient,
    attempt_ref: str | None = None,
    qualification_request_ref: str | None = None,
    qualification_assessment_ref: str | None = None,
) -> ResearchTaskContextManifest:
    """Load, cross-check and reference existing durable sources on demand.

    The project snapshot revision is deterministically rebuilt from its validated
    payload and checked against PostgreSQL. Campaign and experiment loaders
    verify their objects, relations and revisions. Scientist history and any
    qualification are rehydrated by their existing cellular loaders.
    """
    try:
        history = await load_research_scientist_history_cellular(
            scientist_ref, postgresql_client=postgresql_client
        )
        project_snapshot = await load_research_project_snapshot_cellular(
            project_snapshot_ref, postgresql_client=postgresql_client
        )
        project_object, project_revision = build_research_project_snapshot(
            project_snapshot
        )
        stored_project_revision = await _load_revision(
            postgresql_client, project_revision.revision_ref
        )
        if dict(stored_project_revision) != project_revision.to_mapping():
            raise ResearchTaskContextResolutionError(
                "project snapshot revision does not match its durable revision"
            )
        project_ref = project_object.metadata.get("project_ref")
        if not isinstance(project_ref, str):
            raise ResearchTaskContextResolutionError(
                "project snapshot has no canonical project reference"
            )
        campaign, campaign_revision_ref = await load_research_campaign_cellular(
            campaign_ref,
            relation_ref=campaign_relation_ref,
            postgresql_client=postgresql_client,
        )
        experiment, experiment_revision_ref = await load_research_experiment_cellular(
            experiment_ref,
            relation_ref=experiment_relation_ref,
            postgresql_client=postgresql_client,
        )
        if campaign.project_ref != project_ref:
            raise ResearchTaskContextResolutionError(
                "campaign does not belong to the selected project"
            )
        if experiment.campaign_ref != campaign.campaign_ref:
            raise ResearchTaskContextResolutionError(
                "experiment does not belong to the selected campaign"
            )
        if experiment.experiment_ref != experiment_ref:
            raise ResearchTaskContextResolutionError(
                "loaded experiment reference does not match the request"
            )

        qualification_request: ResearchScientistQualificationRequest | None = None
        qualification_assessment: ResearchScientistQualificationAssessment | None = None
        if (qualification_request_ref is None) != (
            qualification_assessment_ref is None
        ):
            raise ResearchTaskContextResolutionError(
                "qualification request and assessment references must be supplied together"
            )
        if qualification_request_ref is not None:
            qualification_request, _ = (
                await load_research_scientist_qualification_request_cellular(
                    qualification_request_ref,
                    postgresql_client=postgresql_client,
                )
            )
            qualification_assessment, _ = (
                await load_research_scientist_qualification_assessment_cellular(
                    qualification_assessment_ref or "",
                    qualification_ref=qualification_request_ref,
                    postgresql_client=postgresql_client,
                )
            )

        capability_refs, aptitude_refs, experience_refs, knowledge_refs = (
            _record_refs(history)
        )
        selected_evidence_set = (
            set(evidence_refs)
            | set(campaign.evidence_refs)
            | set(experiment.evidence_refs)
            | set(_record_evidence_refs(history))
        )
        if qualification_request is not None:
            selected_evidence_set.update(qualification_request.evidence_refs)
        if qualification_assessment is not None:
            selected_evidence_set.update(
                qualification_assessment.evaluated_evidence_refs
            )
        selected_evidence = tuple(sorted(selected_evidence_set))
        return assemble_research_task_context(
            task_ref=task_ref,
            attempt_ref=attempt_ref,
            scientist_ref=history.scientist.scientist_ref,
            scientist_revision_ref=history.revision_refs[0],
            scientist_context_digest=_scientist_digest(history),
            capability_refs=capability_refs,
            aptitude_refs=aptitude_refs,
            experience_refs=experience_refs,
            knowledge_refs=knowledge_refs,
            laboratory_ref=laboratory.laboratory_ref,
            laboratory_context_digest=laboratory.context_digest,
            laboratory_observed_at=laboratory.observed_at,
            laboratory_availability=laboratory.availability,
            project_ref=project_ref,
            project_revision_ref=project_revision.revision_ref,
            campaign_ref=campaign.campaign_ref,
            campaign_revision_ref=campaign_revision_ref,
            experiment_ref=experiment.experiment_ref,
            experiment_revision_ref=experiment_revision_ref,
            research_context_revision_ref=experiment_revision_ref,
            research_context_digest=experiment.context_digest,
            component_capability_ref=component_capability_ref,
            required_operations=required_operations,
            evidence_refs=selected_evidence,
            assembled_at=assembled_at,
            qualification_request=qualification_request,
            qualification_assessment=qualification_assessment,
        )
    except ResearchTaskContextResolutionError:
        raise
    except (
        ResearchTaskContextError,
        ValueError,
        KeyError,
        TypeError,
    ) as exc:
        raise ResearchTaskContextResolutionError(
            "durable research sources are missing or inconsistent"
        ) from exc


__all__ = (
    "LaboratoryContextReference",
    "ResearchTaskContextPostgreSqlCellClient",
    "ResearchTaskContextResolutionError",
    "canonical_research_context_digest",
    "resolve_research_task_context_cellular",
)
