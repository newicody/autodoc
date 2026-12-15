"""Cellular persistence for the immutable research hierarchy.

Campaigns and experiments reuse the existing Context Authority objects,
relations and revisions. All I/O is performed through the supplied
PostgreSqlCellClient; this module owns no database or Scheduler resources.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from context.context_revision_sql_authority_0287 import (
    CONTEXT_AUTHORITY_OBJECT_SCHEMA,
    CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    ContextAuthorityObject,
    ContextRevision,
    ContextRevisionMembership,
)
from contracts.research_hierarchy import (
    ResearchCampaign,
    ResearchCampaignStatus,
    ResearchExperiment,
    ResearchExperimentStatus,
    ResearchHierarchyContractError,
    ResearchHierarchyRelation,
)

CAMPAIGN_CONTENT_SCHEMA = "missipy.research.campaign_content.v1"
EXPERIMENT_CONTENT_SCHEMA = "missipy.research.experiment_content.v1"


class ResearchHierarchyDurabilityError(ValueError):
    """Raised when a hierarchy snapshot cannot be persisted or verified."""


class ResearchHierarchyPostgreSqlCellClient(Protocol):
    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, object],
    ) -> dict[str, object]: ...


@dataclass(frozen=True, slots=True)
class ResearchHierarchyPersistenceReceipt:
    entity_ref: str
    revision_ref: str
    relation_ref: str
    object_inserted: bool
    revision_inserted: bool
    relation_inserted: bool
    idempotent_replay: bool


def _canonical_json(value: Mapping[str, object]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _object(
    *,
    entity_ref: str,
    object_kind: str,
    content_schema: str,
    mapping: Mapping[str, object],
    title: str,
    parent_ref: str,
) -> ContextAuthorityObject:
    body = _canonical_json(mapping)
    digest = "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()
    return ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=entity_ref,
        object_kind=object_kind,
        content_schema_ref=content_schema,
        content_digest=digest,
        title=title,
        body=body,
        media_type="application/json",
        byte_count=len(body.encode("utf-8")),
        metadata={"parent_ref": parent_ref, "entity_schema": mapping["schema"]},
    )


def _revision(
    *,
    entity_ref: str,
    object_ref: str,
    parent_revision_ref: str,
    created_at: str,
    status: str,
    evidence_refs: tuple[str, ...],
    entity_digest: str,
) -> ContextRevision:
    seed = chr(0).join(
        (entity_ref, object_ref, parent_revision_ref, created_at, entity_digest)
    )
    revision_digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    return ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=f"context-revision:{revision_digest}",
        context_ref=entity_ref,
        parent_revision_refs=(parent_revision_ref,),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=object_ref,
                state="active",
            ),
        ),
        validation_status=status,  # type: ignore[arg-type]
        significance="material",
        evidence_refs=evidence_refs,
        created_at=created_at,
        metadata={"entity_ref": entity_ref, "entity_digest": entity_digest},
    )


def _flags(result: Mapping[str, object], expected_ref: str) -> tuple[bool, bool]:
    if (
        result.get("entity_ref") != expected_ref
        or not isinstance(result.get("inserted"), bool)
        or not isinstance(result.get("idempotent_replay"), bool)
    ):
        raise ResearchHierarchyDurabilityError(
            "PostgreSQL returned an invalid immutable-write receipt"
        )
    return bool(result["inserted"]), bool(result["idempotent_replay"])


async def _get(
    client: ResearchHierarchyPostgreSqlCellClient,
    operation: str,
    key: str,
    value: str,
    result_key: str,
) -> Mapping[str, object] | None:
    result = await client.execute(operation, {key: value})
    item = result.get(result_key)
    if item is not None and not isinstance(item, Mapping):
        raise ResearchHierarchyDurabilityError(
            f"PostgreSQL returned an invalid {result_key}"
        )
    return item


async def _persist(
    *,
    client: ResearchHierarchyPostgreSqlCellClient,
    item: ContextAuthorityObject,
    revision: ContextRevision,
    relation: ResearchHierarchyRelation,
) -> ResearchHierarchyPersistenceReceipt:
    existing_object = await _get(
        client, "context.object.get", "object_ref", item.object_ref, "object"
    )
    existing_revision = await _get(
        client, "context.revision.get", "revision_ref",
        revision.revision_ref, "revision"
    )
    existing_relation = await _get(
        client, "context.relation.get", "relation_ref",
        relation.relation_ref, "relation"
    )
    expected_object = item.to_mapping()
    expected_revision = revision.to_mapping()
    expected_relation = {**relation.to_mapping(), "metadata": {}}
    for existing, expected, label in (
        (existing_object, expected_object, "object"),
        (existing_revision, expected_revision, "revision"),
        (existing_relation, expected_relation, "relation"),
    ):
        if existing is not None and dict(existing) != expected:
            raise ResearchHierarchyDurabilityError(
                f"immutable research hierarchy {label} collision"
            )

    if existing_object is None:
        object_inserted, object_replay = _flags(
            await client.execute("context.object.put", expected_object),
            item.object_ref,
        )
    else:
        object_inserted, object_replay = False, True

    if existing_revision is None:
        revision_inserted, revision_replay = _flags(
            await client.execute("context.revision.put", expected_revision),
            revision.revision_ref,
        )
    else:
        revision_inserted, revision_replay = False, True

    if existing_relation is None:
        relation_inserted, relation_replay = _flags(
            await client.execute("context.relation.put", expected_relation),
            relation.relation_ref,
        )
    else:
        relation_inserted, relation_replay = False, True

    verified_object = await _get(
        client, "context.object.get", "object_ref", item.object_ref, "object"
    )
    verified_revision = await _get(
        client, "context.revision.get", "revision_ref",
        revision.revision_ref, "revision"
    )
    verified_relation = await _get(
        client, "context.relation.get", "relation_ref",
        relation.relation_ref, "relation"
    )
    if (
        verified_object is None or dict(verified_object) != expected_object
        or verified_revision is None or dict(verified_revision) != expected_revision
        or verified_relation is None or dict(verified_relation) != expected_relation
    ):
        raise ResearchHierarchyDurabilityError(
            "research hierarchy cellular readback mismatch"
        )
    return ResearchHierarchyPersistenceReceipt(
        entity_ref=item.object_ref,
        revision_ref=revision.revision_ref,
        relation_ref=relation.relation_ref,
        object_inserted=object_inserted,
        revision_inserted=revision_inserted,
        relation_inserted=relation_inserted,
        idempotent_replay=object_replay and revision_replay and relation_replay,
    )


async def persist_research_campaign_cellular(
    campaign: ResearchCampaign,
    *,
    parent_revision_ref: str,
    relation: ResearchHierarchyRelation,
    postgresql_client: ResearchHierarchyPostgreSqlCellClient,
) -> ResearchHierarchyPersistenceReceipt:
    """Persist a campaign under an existing project revision."""
    if relation.relation_kind != "project_contains_campaign" or (
        relation.source_ref != campaign.project_ref
        or relation.target_ref != campaign.campaign_ref
    ):
        raise ResearchHierarchyDurabilityError(
            "campaign relation must connect its project to the campaign"
        )
    parent = await _get(
        postgresql_client, "context.revision.get", "revision_ref",
        parent_revision_ref, "revision"
    )
    if parent is None or parent.get("context_ref") != campaign.project_ref:
        raise ResearchHierarchyDurabilityError(
            "campaign parent revision must belong to its project"
        )
    mapping = campaign.to_mapping()
    item = _object(
        entity_ref=campaign.campaign_ref,
        object_kind="research_campaign",
        content_schema=CAMPAIGN_CONTENT_SCHEMA,
        mapping=mapping,
        title=campaign.title,
        parent_ref=campaign.project_ref,
    )
    digest = item.content_digest.removeprefix("sha256:")
    revision = _revision(
        entity_ref=campaign.campaign_ref,
        object_ref=item.object_ref,
        parent_revision_ref=parent_revision_ref,
        created_at=campaign.created_at,
        status=(
            "accepted" if campaign.status in {
                ResearchCampaignStatus.ACTIVE,
                ResearchCampaignStatus.COMPLETED,
            } else "proposed"
        ),
        evidence_refs=campaign.evidence_refs,
        entity_digest=digest,
    )
    if relation.context_revision_ref not in (None, revision.revision_ref):
        raise ResearchHierarchyDurabilityError(
            "campaign relation references a different context revision"
        )
    bound_relation = ResearchHierarchyRelation(
        relation_ref=relation.relation_ref,
        source_ref=relation.source_ref,
        target_ref=relation.target_ref,
        relation_kind=relation.relation_kind,
        context_revision_ref=revision.revision_ref,
        evidence_refs=relation.evidence_refs,
    )
    return await _persist(
        client=postgresql_client, item=item, revision=revision,
        relation=bound_relation,
    )


async def persist_research_experiment_cellular(
    experiment: ResearchExperiment,
    *,
    parent_revision_ref: str,
    relation: ResearchHierarchyRelation,
    postgresql_client: ResearchHierarchyPostgreSqlCellClient,
) -> ResearchHierarchyPersistenceReceipt:
    """Persist an experiment under an existing campaign revision."""
    if relation.relation_kind != "campaign_contains_experiment" or (
        relation.source_ref != experiment.campaign_ref
        or relation.target_ref != experiment.experiment_ref
    ):
        raise ResearchHierarchyDurabilityError(
            "experiment relation must connect its campaign to the experiment"
        )
    parent = await _get(
        postgresql_client, "context.revision.get", "revision_ref",
        parent_revision_ref, "revision"
    )
    if parent is None or parent.get("context_ref") != experiment.campaign_ref:
        raise ResearchHierarchyDurabilityError(
            "experiment parent revision must belong to its campaign"
        )
    mapping = experiment.to_mapping()
    item = _object(
        entity_ref=experiment.experiment_ref,
        object_kind="research_experiment",
        content_schema=EXPERIMENT_CONTENT_SCHEMA,
        mapping=mapping,
        title=experiment.title,
        parent_ref=experiment.campaign_ref,
    )
    digest = item.content_digest.removeprefix("sha256:")
    revision = _revision(
        entity_ref=experiment.experiment_ref,
        object_ref=item.object_ref,
        parent_revision_ref=parent_revision_ref,
        created_at=experiment.created_at,
        status=(
            "accepted" if experiment.status in {
                ResearchExperimentStatus.READY,
                ResearchExperimentStatus.RUNNING,
                ResearchExperimentStatus.COMPLETED,
            } else "proposed"
        ),
        evidence_refs=experiment.evidence_refs,
        entity_digest=digest,
    )
    if relation.context_revision_ref not in (None, revision.revision_ref):
        raise ResearchHierarchyDurabilityError(
            "experiment relation references a different context revision"
        )
    bound_relation = ResearchHierarchyRelation(
        relation_ref=relation.relation_ref,
        source_ref=relation.source_ref,
        target_ref=relation.target_ref,
        relation_kind=relation.relation_kind,
        context_revision_ref=revision.revision_ref,
        evidence_refs=relation.evidence_refs,
    )
    return await _persist(
        client=postgresql_client, item=item, revision=revision,
        relation=bound_relation,
    )


async def load_research_campaign_cellular(
    campaign_ref: str,
    *,
    relation_ref: str,
    postgresql_client: ResearchHierarchyPostgreSqlCellClient,
) -> tuple[ResearchCampaign, str]:
    """Load a campaign, its hierarchy edge and its latest stored revision."""
    return await _load(
        entity_ref=campaign_ref, relation_ref=relation_ref,
        object_kind="research_campaign", content_schema=CAMPAIGN_CONTENT_SCHEMA,
        relation_kind="project_contains_campaign", postgresql_client=postgresql_client,
        campaign=True,
    )


async def load_research_experiment_cellular(
    experiment_ref: str,
    *,
    relation_ref: str,
    postgresql_client: ResearchHierarchyPostgreSqlCellClient,
) -> tuple[ResearchExperiment, str]:
    """Load an experiment, its hierarchy edge and its stored revision."""
    return await _load(
        entity_ref=experiment_ref, relation_ref=relation_ref,
        object_kind="research_experiment", content_schema=EXPERIMENT_CONTENT_SCHEMA,
        relation_kind="campaign_contains_experiment",
        postgresql_client=postgresql_client, campaign=False,
    )


async def _load(
    *,
    entity_ref: str,
    relation_ref: str,
    object_kind: str,
    content_schema: str,
    relation_kind: str,
    postgresql_client: ResearchHierarchyPostgreSqlCellClient,
    campaign: bool,
) -> tuple[ResearchCampaign | ResearchExperiment, str]:
    raw_object = await _get(
        postgresql_client, "context.object.get", "object_ref", entity_ref, "object"
    )
    raw_relation = await _get(
        postgresql_client, "context.relation.get", "relation_ref",
        relation_ref, "relation"
    )
    if raw_object is None or raw_relation is None:
        raise ResearchHierarchyDurabilityError(
            "research hierarchy object or relation does not exist"
        )
    stored = ContextAuthorityObject(**dict(raw_object))
    if stored.object_kind != object_kind or stored.content_schema_ref != content_schema:
        raise ResearchHierarchyDurabilityError("research hierarchy object schema mismatch")
    digest = "sha256:" + hashlib.sha256(stored.body.encode("utf-8")).hexdigest()
    if digest != stored.content_digest:
        raise ResearchHierarchyDurabilityError("research hierarchy object digest mismatch")
    try:
        payload = json.loads(stored.body)
    except json.JSONDecodeError as exc:
        raise ResearchHierarchyDurabilityError("research hierarchy body is invalid JSON") from exc
    if not isinstance(payload, Mapping):
        raise ResearchHierarchyDurabilityError("research hierarchy body must be an object")
    try:
        entity: ResearchCampaign | ResearchExperiment
        if campaign:
            entity = ResearchCampaign(
                campaign_ref=str(payload["campaign_ref"]),
                project_ref=str(payload["project_ref"]),
                title=str(payload["title"]),
                objective=str(payload["objective"]),
                protocol_ref=str(payload["protocol_ref"]),
                created_at=str(payload["created_at"]),
                status=ResearchCampaignStatus(str(payload["status"])),
                budget_ref=payload.get("budget_ref") if isinstance(payload.get("budget_ref"), str) else None,
                evidence_refs=tuple(payload.get("evidence_refs", ())),
            )
            expected_source = entity.project_ref
        else:
            entity = ResearchExperiment(
                experiment_ref=str(payload["experiment_ref"]),
                campaign_ref=str(payload["campaign_ref"]),
                title=str(payload["title"]),
                research_question=str(payload["research_question"]),
                protocol_ref=str(payload["protocol_ref"]),
                context_digest=str(payload["context_digest"]),
                created_at=str(payload["created_at"]),
                status=ResearchExperimentStatus(str(payload["status"])),
                hypothesis_refs=tuple(payload.get("hypothesis_refs", ())),
                evidence_refs=tuple(payload.get("evidence_refs", ())),
            )
            expected_source = entity.campaign_ref
    except (KeyError, TypeError, ValueError, ResearchHierarchyContractError) as exc:
        raise ResearchHierarchyDurabilityError(
            "stored research hierarchy payload violates its contract"
        ) from exc
    if entity.to_mapping() != dict(payload) or entity_ref != stored.object_ref:
        raise ResearchHierarchyDurabilityError("stored research hierarchy payload mismatch")
    if (
        raw_relation.get("relation_kind") != relation_kind
        or raw_relation.get("source_ref") != expected_source
        or raw_relation.get("target_ref") != entity_ref
        or raw_relation.get("metadata") != {}
    ):
        raise ResearchHierarchyDurabilityError("research hierarchy relation mismatch")
    revision_ref = raw_relation.get("context_revision_ref")
    if not isinstance(revision_ref, str):
        raise ResearchHierarchyDurabilityError("research hierarchy relation has no revision")
    raw_revision = await _get(
        postgresql_client, "context.revision.get", "revision_ref",
        revision_ref, "revision"
    )
    if (
        raw_revision is None
        or raw_revision.get("revision_ref") != revision_ref
        or raw_revision.get("context_ref") != entity_ref
    ):
        raise ResearchHierarchyDurabilityError("research hierarchy revision mismatch")
    try:
        revision = ContextRevision(
            **{
                **dict(raw_revision),
                "memberships": tuple(
                    ContextRevisionMembership(**dict(item))
                    for item in raw_revision.get("memberships", ())
                    if isinstance(item, Mapping)
                ),
            }
        )
        hierarchy_edge = ResearchHierarchyRelation(
            relation_ref=str(raw_relation["relation_ref"]),
            source_ref=str(raw_relation["source_ref"]),
            target_ref=str(raw_relation["target_ref"]),
            relation_kind=str(raw_relation["relation_kind"]),  # type: ignore[arg-type]
            context_revision_ref=revision_ref,
            evidence_refs=tuple(raw_relation.get("evidence_refs", ())),
        )
    except (KeyError, TypeError, ValueError, ResearchHierarchyContractError) as exc:
        raise ResearchHierarchyDurabilityError(
            "stored hierarchy revision or relation violates its contract"
        ) from exc
    if (
        hierarchy_edge.to_mapping()
        != {
            key: value
            for key, value in raw_relation.items()
            if key != "metadata"
        }
        or len(revision.memberships) != 1
        or revision.memberships[0].object_ref != entity_ref
        or len(revision.parent_revision_refs) != 1
    ):
        raise ResearchHierarchyDurabilityError(
            "stored hierarchy revision lineage or relation mismatch"
        )
    parent_revision = await _get(
        postgresql_client,
        "context.revision.get",
        "revision_ref",
        revision.parent_revision_refs[0],
        "revision",
    )
    if (
        parent_revision is None
        or parent_revision.get("revision_ref") != revision.parent_revision_refs[0]
        or parent_revision.get("context_ref") != expected_source
    ):
        raise ResearchHierarchyDurabilityError(
            "stored hierarchy parent revision does not match relation source"
        )
    return entity, revision_ref


__all__ = (
    "ResearchHierarchyDurabilityError",
    "ResearchHierarchyPersistenceReceipt",
    "load_research_campaign_cellular",
    "load_research_experiment_cellular",
    "persist_research_campaign_cellular",
    "persist_research_experiment_cellular",
)
