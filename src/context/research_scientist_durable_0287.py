"""Cellular persistence for portable scientist identity and research history.

Scientist records reuse the existing SQL authority objects, revisions and
relations. Identity is independent of laboratories; experience provenance is
stored as data, never as ownership. All I/O uses the supplied PostgreSQL cell
client.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol, TypeAlias

from context.context_revision_sql_authority_0287 import (
    CONTEXT_AUTHORITY_OBJECT_SCHEMA,
    CONTEXT_RELATION_SCHEMA,
    CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    ContextAuthorityObject,
    ContextRelation,
    ContextRevision,
    ContextRevisionMembership,
)
from contracts.research_scientist import (
    ResearchScientist,
    ResearchScientistCapability,
    ResearchScientistComponentAptitude,
    ResearchScientistExperience,
    ResearchScientistKnowledge,
    ResearchScientistStatus,
    ScientistAptitudeLevel,
    ScientistExperienceOutcome,
    ScientistKnowledgeStatus,
)

SCIENTIST_CONTENT_SCHEMA = "missipy.research.scientist_content.v1"
SCIENTIST_CAPABILITY_CONTENT_SCHEMA = "missipy.research.scientist_capability_content.v1"
SCIENTIST_APTITUDE_CONTENT_SCHEMA = "missipy.research.scientist_aptitude_content.v1"
SCIENTIST_EXPERIENCE_CONTENT_SCHEMA = "missipy.research.scientist_experience_content.v1"
SCIENTIST_KNOWLEDGE_CONTENT_SCHEMA = "missipy.research.scientist_knowledge_content.v1"

ScientistRecord: TypeAlias = (
    ResearchScientist
    | ResearchScientistCapability
    | ResearchScientistComponentAptitude
    | ResearchScientistExperience
    | ResearchScientistKnowledge
)


class ResearchScientistDurabilityError(ValueError):
    """Raised when a portable scientist record cannot be stored or verified."""


class ResearchScientistPostgreSqlCellClient(Protocol):
    async def execute(
        self, operation: str, arguments: Mapping[str, object]
    ) -> dict[str, object]: ...


@dataclass(frozen=True, slots=True)
class ResearchScientistPersistenceReceipt:
    entity_ref: str
    revision_ref: str
    relation_ref: str | None
    object_inserted: bool
    revision_inserted: bool
    relation_inserted: bool
    idempotent_replay: bool


def _canonical_json(value: Mapping[str, object]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _digest(value: str) -> str:
    return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()


def _revision_ref(
    entity_ref: str, parent_revision_ref: str | None, body_digest: str, created_at: str
) -> str:
    seed = chr(0).join(
        (entity_ref, parent_revision_ref or "", body_digest, created_at)
    )
    return "context-revision:" + hashlib.sha256(seed.encode("utf-8")).hexdigest()


def _relation_ref(relation_kind: str, entity_ref: str) -> str:
    digest = hashlib.sha256(entity_ref.encode("utf-8")).hexdigest()
    return f"context-relation:scientist-{relation_kind}:{digest}"


def _object(
    entity_ref: str,
    object_kind: str,
    content_schema: str,
    mapping: Mapping[str, object],
    title: str,
) -> ContextAuthorityObject:
    body = _canonical_json(mapping)
    return ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=entity_ref,
        object_kind=object_kind,
        content_schema_ref=content_schema,
        content_digest=_digest(body),
        title=title,
        body=body,
        media_type="application/json",
        byte_count=len(body.encode("utf-8")),
        metadata={"entity_schema": mapping["schema"], "portable_scientist_record": True},
    )


def _revision(
    *,
    entity_ref: str,
    item: ContextAuthorityObject,
    parent_revision_ref: str | None,
    created_at: str,
    evidence_refs: tuple[str, ...] = (),
    validation_status: str = "proposed",
    producer_task_ref: str | None = None,
    producer_laboratory_ref: str | None = None,
    producer_specialist_ref: str | None = None,
    context_ref: str | None = None,
) -> ContextRevision:
    parents = () if parent_revision_ref is None else (parent_revision_ref,)
    return ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=_revision_ref(
            entity_ref, parent_revision_ref, item.content_digest, created_at
        ),
        context_ref=entity_ref if context_ref is None else context_ref,
        parent_revision_refs=parents,
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=item.object_ref,
                state="active",
            ),
        ),
        validation_status=validation_status,  # type: ignore[arg-type]
        significance="material",
        evidence_refs=evidence_refs,
        producer_task_ref=producer_task_ref,
        producer_specialist_ref=producer_specialist_ref,
        producer_laboratory_ref=producer_laboratory_ref,
        created_at=created_at,
        metadata={"entity_ref": entity_ref, "content_digest": item.content_digest},
    )


def _relation(
    *, scientist_ref: str, entity_ref: str, revision_ref: str,
    relation_kind: str, evidence_refs: tuple[str, ...],
) -> ContextRelation:
    return ContextRelation(
        schema=CONTEXT_RELATION_SCHEMA,
        relation_ref=_relation_ref(relation_kind, entity_ref),
        source_ref=scientist_ref,
        target_ref=entity_ref,
        relation_kind=relation_kind,
        context_revision_ref=revision_ref,
        evidence_refs=evidence_refs,
    )


async def _get(
    client: ResearchScientistPostgreSqlCellClient,
    operation: str,
    key: str,
    value: str,
    result_key: str,
) -> Mapping[str, object] | None:
    result = await client.execute(operation, {key: value})
    item = result.get(result_key)
    if item is not None and not isinstance(item, Mapping):
        raise ResearchScientistDurabilityError(f"PostgreSQL returned invalid {result_key}")
    return item


def _write_flags(result: Mapping[str, object], expected_ref: str) -> tuple[bool, bool]:
    if (
        result.get("entity_ref") != expected_ref
        or not isinstance(result.get("inserted"), bool)
        or not isinstance(result.get("idempotent_replay"), bool)
    ):
        raise ResearchScientistDurabilityError("invalid PostgreSQL immutable-write receipt")
    return bool(result["inserted"]), bool(result["idempotent_replay"])


async def _persist(
    *,
    client: ResearchScientistPostgreSqlCellClient,
    item: ContextAuthorityObject,
    revision: ContextRevision,
    relation: ContextRelation | None,
) -> ResearchScientistPersistenceReceipt:
    expected_object = item.to_mapping()
    expected_revision = revision.to_mapping()
    expected_relation = None if relation is None else relation.to_mapping()
    existing_object = await _get(
        client, "context.object.get", "object_ref", item.object_ref, "object"
    )
    existing_revision = await _get(
        client, "context.revision.get", "revision_ref",
        revision.revision_ref, "revision"
    )
    existing_relation = None
    if relation is not None:
        existing_relation = await _get(
            client, "context.relation.get", "relation_ref",
            relation.relation_ref, "relation"
        )
    for existing, expected, label in (
        (existing_object, expected_object, "object"),
        (existing_revision, expected_revision, "revision"),
        (existing_relation, expected_relation, "relation"),
    ):
        if existing is not None and expected is not None and dict(existing) != expected:
            raise ResearchScientistDurabilityError(
                f"immutable scientist {label} collision"
            )

    if existing_object is None:
        object_inserted, object_replay = _write_flags(
            await client.execute("context.object.put", expected_object), item.object_ref
        )
    else:
        object_inserted, object_replay = False, True

    if existing_revision is None:
        revision_inserted, revision_replay = _write_flags(
            await client.execute("context.revision.put", expected_revision),
            revision.revision_ref,
        )
    else:
        revision_inserted, revision_replay = False, True

    relation_inserted = False
    relation_replay = True
    if relation is not None and expected_relation is not None:
        if existing_relation is None:
            relation_inserted, relation_replay = _write_flags(
                await client.execute("context.relation.put", expected_relation),
                relation.relation_ref,
            )

    verified_object = await _get(
        client, "context.object.get", "object_ref", item.object_ref, "object"
    )
    verified_revision = await _get(
        client, "context.revision.get", "revision_ref",
        revision.revision_ref, "revision"
    )
    verified_relation = None
    if relation is not None:
        verified_relation = await _get(
            client, "context.relation.get", "relation_ref",
            relation.relation_ref, "relation"
        )
    if (
        verified_object is None or dict(verified_object) != expected_object
        or verified_revision is None or dict(verified_revision) != expected_revision
        or (
            expected_relation is not None
            and (verified_relation is None or dict(verified_relation) != expected_relation)
        )
    ):
        raise ResearchScientistDurabilityError("scientist cellular readback mismatch")
    replay_flags = (object_replay, revision_replay)
    if relation is not None:
        replay_flags += (relation_replay,)
    return ResearchScientistPersistenceReceipt(
        entity_ref=item.object_ref,
        revision_ref=revision.revision_ref,
        relation_ref=None if relation is None else relation.relation_ref,
        object_inserted=object_inserted,
        revision_inserted=revision_inserted,
        relation_inserted=relation_inserted,
        idempotent_replay=all(replay_flags),
    )


async def persist_research_scientist_cellular(
    scientist: ResearchScientist, *,
    postgresql_client: ResearchScientistPostgreSqlCellClient,
) -> ResearchScientistPersistenceReceipt:
    """Create the portable scientist identity and its root context revision."""
    item = _object(
        scientist.scientist_ref, "research_scientist", SCIENTIST_CONTENT_SCHEMA,
        scientist.to_mapping(), scientist.display_name,
    )
    revision = _revision(
        entity_ref=scientist.scientist_ref, item=item, parent_revision_ref=None,
        created_at=scientist.created_at,
        validation_status="accepted" if scientist.status is ResearchScientistStatus.ACTIVE else "proposed",
    )
    return await _persist(
        client=postgresql_client, item=item, revision=revision, relation=None
    )


async def _persist_child(
    *,
    scientist_ref: str,
    entity_ref: str,
    mapping: Mapping[str, object],
    object_kind: str,
    content_schema: str,
    title: str,
    created_at: str,
    parent_revision_ref: str,
    relation_kind: str,
    evidence_refs: tuple[str, ...],
    client: ResearchScientistPostgreSqlCellClient,
    validation_status: str = "proposed",
    producer_task_ref: str | None = None,
    producer_laboratory_ref: str | None = None,
) -> ResearchScientistPersistenceReceipt:
    _, canonical_parent_ref = await load_research_scientist_cellular(
        scientist_ref, postgresql_client=client
    )
    if parent_revision_ref != canonical_parent_ref:
        raise ResearchScientistDurabilityError(
            "scientist history parent must be the scientist root revision"
        )
    parent = await _get(
        client, "context.revision.get", "revision_ref", parent_revision_ref, "revision"
    )
    if (
        parent is None
        or parent.get("revision_ref") != parent_revision_ref
        or parent.get("context_ref") != scientist_ref
        or parent.get("parent_revision_refs") != []
    ):
        raise ResearchScientistDurabilityError(
            "scientist history parent must be the scientist root revision"
        )
    item = _object(entity_ref, object_kind, content_schema, mapping, title)
    revision = _revision(
        entity_ref=entity_ref, item=item, parent_revision_ref=parent_revision_ref,
        created_at=created_at, evidence_refs=evidence_refs,
        validation_status=validation_status,
        producer_task_ref=producer_task_ref,
        producer_laboratory_ref=producer_laboratory_ref,
        producer_specialist_ref=scientist_ref,
        context_ref=scientist_ref,
    )
    relation = _relation(
        scientist_ref=scientist_ref, entity_ref=entity_ref,
        revision_ref=revision.revision_ref, relation_kind=relation_kind,
        evidence_refs=evidence_refs,
    )
    return await _persist(
        client=client, item=item, revision=revision, relation=relation
    )


async def persist_research_scientist_capability_cellular(
    capability: ResearchScientistCapability, *, parent_revision_ref: str,
    postgresql_client: ResearchScientistPostgreSqlCellClient,
) -> ResearchScientistPersistenceReceipt:
    return await _persist_child(
        scientist_ref=capability.scientist_ref, entity_ref=capability.capability_ref,
        mapping=capability.to_mapping(), object_kind="research_scientist_capability",
        content_schema=SCIENTIST_CAPABILITY_CONTENT_SCHEMA, title=capability.capability,
        created_at=capability.recorded_at, parent_revision_ref=parent_revision_ref,
        relation_kind="scientist_has_capability", evidence_refs=capability.evidence_refs,
        client=postgresql_client,
    )


async def persist_research_scientist_aptitude_cellular(
    aptitude: ResearchScientistComponentAptitude, *, parent_revision_ref: str,
    postgresql_client: ResearchScientistPostgreSqlCellClient,
) -> ResearchScientistPersistenceReceipt:
    return await _persist_child(
        scientist_ref=aptitude.scientist_ref, entity_ref=aptitude.aptitude_ref,
        mapping=aptitude.to_mapping(), object_kind="research_scientist_aptitude",
        content_schema=SCIENTIST_APTITUDE_CONTENT_SCHEMA,
        title=aptitude.component_capability_ref, created_at=aptitude.recorded_at,
        parent_revision_ref=parent_revision_ref, relation_kind="scientist_has_aptitude",
        evidence_refs=aptitude.evidence_refs, client=postgresql_client,
    )


async def persist_research_scientist_experience_cellular(
    experience: ResearchScientistExperience, *, parent_revision_ref: str,
    postgresql_client: ResearchScientistPostgreSqlCellClient,
) -> ResearchScientistPersistenceReceipt:
    return await _persist_child(
        scientist_ref=experience.scientist_ref, entity_ref=experience.experience_ref,
        mapping=experience.to_mapping(), object_kind="research_scientist_experience",
        content_schema=SCIENTIST_EXPERIENCE_CONTENT_SCHEMA, title=experience.summary,
        created_at=experience.recorded_at, parent_revision_ref=parent_revision_ref,
        relation_kind="scientist_has_experience", evidence_refs=experience.evidence_refs,
        client=postgresql_client, producer_task_ref=experience.task_ref,
        producer_laboratory_ref=experience.originating_laboratory_ref,
    )


async def persist_research_scientist_knowledge_cellular(
    knowledge: ResearchScientistKnowledge, *, parent_revision_ref: str,
    postgresql_client: ResearchScientistPostgreSqlCellClient,
) -> ResearchScientistPersistenceReceipt:
    status = {
        ScientistKnowledgeStatus.PROVISIONAL: "proposed",
        ScientistKnowledgeStatus.VALIDATED: "accepted",
        ScientistKnowledgeStatus.REFUTED: "rejected",
        ScientistKnowledgeStatus.SUPERSEDED: "superseded",
    }[knowledge.status]
    return await _persist_child(
        scientist_ref=knowledge.scientist_ref, entity_ref=knowledge.knowledge_ref,
        mapping=knowledge.to_mapping(), object_kind="research_scientist_knowledge",
        content_schema=SCIENTIST_KNOWLEDGE_CONTENT_SCHEMA, title=knowledge.statement,
        created_at=knowledge.recorded_at, parent_revision_ref=parent_revision_ref,
        relation_kind="scientist_has_knowledge",
        evidence_refs=(
            knowledge.source_refs
            + ((knowledge.validation_ref,) if knowledge.validation_ref is not None else ())
        ),
        client=postgresql_client, validation_status=status,
    )


def _decode_entity(entity_type: str, payload: Mapping[str, object]) -> ScientistRecord:
    try:
        if entity_type == "scientist":
            return ResearchScientist(
                scientist_ref=str(payload["scientist_ref"]),
                display_name=str(payload["display_name"]),
                created_at=str(payload["created_at"]),
                status=ResearchScientistStatus(str(payload["status"])),
                predecessor_ref=payload.get("predecessor_ref") if isinstance(payload.get("predecessor_ref"), str) else None,
            )
        if entity_type == "capability":
            return ResearchScientistCapability(
                capability_ref=str(payload["capability_ref"]),
                scientist_ref=str(payload["scientist_ref"]),
                domain=str(payload["domain"]), capability=str(payload["capability"]),
                methods_refs=tuple(payload["methods_refs"]),
                evidence_refs=tuple(payload["evidence_refs"]),
                recorded_at=str(payload["recorded_at"]),
                assessment_ref=payload.get("assessment_ref") if isinstance(payload.get("assessment_ref"), str) else None,
            )
        if entity_type == "aptitude":
            return ResearchScientistComponentAptitude(
                aptitude_ref=str(payload["aptitude_ref"]),
                scientist_ref=str(payload["scientist_ref"]),
                component_capability_ref=str(payload["component_capability_ref"]),
                operations=tuple(payload["operations"]),
                level=ScientistAptitudeLevel(str(payload["level"])),
                evidence_refs=tuple(payload["evidence_refs"]),
                recorded_at=str(payload["recorded_at"]),
                assessment_ref=payload.get("assessment_ref") if isinstance(payload.get("assessment_ref"), str) else None,
                compatible_versions=tuple(payload.get("compatible_versions", ())),
            )
        if entity_type == "experience":
            return ResearchScientistExperience(
                experience_ref=str(payload["experience_ref"]),
                scientist_ref=str(payload["scientist_ref"]),
                summary=str(payload["summary"]),
                outcome=ScientistExperienceOutcome(str(payload["outcome"])),
                recorded_at=str(payload["recorded_at"]),
                originating_laboratory_ref=payload.get("originating_laboratory_ref") if isinstance(payload.get("originating_laboratory_ref"), str) else None,
                project_ref=payload.get("project_ref") if isinstance(payload.get("project_ref"), str) else None,
                experiment_ref=payload.get("experiment_ref") if isinstance(payload.get("experiment_ref"), str) else None,
                task_ref=payload.get("task_ref") if isinstance(payload.get("task_ref"), str) else None,
                method_refs=tuple(payload.get("method_refs", ())),
                evidence_refs=tuple(payload.get("evidence_refs", ())),
            )
        if entity_type == "knowledge":
            return ResearchScientistKnowledge(
                knowledge_ref=str(payload["knowledge_ref"]),
                scientist_ref=str(payload["scientist_ref"]),
                statement=str(payload["statement"]),
                status=ScientistKnowledgeStatus(str(payload["status"])),
                scope_ref=str(payload["scope_ref"]),
                source_refs=tuple(payload["source_refs"]),
                recorded_at=str(payload["recorded_at"]),
                validation_ref=payload.get("validation_ref") if isinstance(payload.get("validation_ref"), str) else None,
            )
    except (KeyError, TypeError, ValueError) as exc:
        raise ResearchScientistDurabilityError(
            "stored scientist payload violates its contract"
        ) from exc
    raise ResearchScientistDurabilityError("unknown scientist record type")


async def load_research_scientist_cellular(
    scientist_ref: str, *, postgresql_client: ResearchScientistPostgreSqlCellClient,
) -> tuple[ResearchScientist, str]:
    raw = await _get(
        postgresql_client, "context.object.get", "object_ref", scientist_ref, "object"
    )
    if raw is None:
        raise ResearchScientistDurabilityError("scientist identity does not exist")
    stored = ContextAuthorityObject(**dict(raw))
    if (
        stored.object_ref != scientist_ref
        or stored.object_kind != "research_scientist"
        or stored.content_schema_ref != SCIENTIST_CONTENT_SCHEMA
        or stored.metadata.get("portable_scientist_record") is not True
    ):
        raise ResearchScientistDurabilityError("scientist identity schema mismatch")
    if _digest(stored.body) != stored.content_digest:
        raise ResearchScientistDurabilityError("scientist identity digest mismatch")
    payload = json.loads(stored.body)
    if not isinstance(payload, Mapping):
        raise ResearchScientistDurabilityError("scientist identity body must be an object")
    scientist = _decode_entity("scientist", payload)
    if (
        not isinstance(scientist, ResearchScientist)
        or scientist.scientist_ref != scientist_ref
        or scientist.to_mapping() != dict(payload)
    ):
        raise ResearchScientistDurabilityError("scientist identity payload mismatch")
    expected = _revision(
        entity_ref=scientist_ref, item=stored, parent_revision_ref=None,
        created_at=scientist.created_at,
        validation_status="accepted" if scientist.status is ResearchScientistStatus.ACTIVE else "proposed",
    )
    raw_revision = await _get(
        postgresql_client, "context.revision.get", "revision_ref",
        expected.revision_ref, "revision"
    )
    if raw_revision is None or dict(raw_revision) != expected.to_mapping():
        raise ResearchScientistDurabilityError("scientist root revision mismatch")
    return scientist, expected.revision_ref


async def _load_child(
    *,
    scientist_ref: str,
    entity_ref: str,
    entity_type: str,
    object_kind: str,
    content_schema: str,
    relation_kind: str,
    postgresql_client: ResearchScientistPostgreSqlCellClient,
) -> tuple[object, str]:
    scientist, parent_revision_ref = await load_research_scientist_cellular(
        scientist_ref, postgresql_client=postgresql_client
    )
    del scientist
    relation_ref = _relation_ref(relation_kind, entity_ref)
    raw_object = await _get(
        postgresql_client, "context.object.get", "object_ref", entity_ref, "object"
    )
    raw_relation = await _get(
        postgresql_client, "context.relation.get", "relation_ref", relation_ref, "relation"
    )
    if raw_object is None or raw_relation is None:
        raise ResearchScientistDurabilityError("scientist history record or relation does not exist")
    stored = ContextAuthorityObject(**dict(raw_object))
    if (
        stored.object_ref != entity_ref
        or stored.object_kind != object_kind
        or stored.content_schema_ref != content_schema
        or stored.metadata.get("portable_scientist_record") is not True
    ):
        raise ResearchScientistDurabilityError("scientist history schema mismatch")
    if _digest(stored.body) != stored.content_digest:
        raise ResearchScientistDurabilityError("scientist history digest mismatch")
    payload = json.loads(stored.body)
    if not isinstance(payload, Mapping):
        raise ResearchScientistDurabilityError("scientist history body must be an object")
    entity = _decode_entity(entity_type, payload)
    if getattr(entity, "scientist_ref", None) != scientist_ref or getattr(entity, {
        "capability": "capability_ref", "aptitude": "aptitude_ref",
        "experience": "experience_ref", "knowledge": "knowledge_ref",
    }[entity_type], None) != entity_ref:
        raise ResearchScientistDurabilityError("scientist history identity mismatch")
    if entity.to_mapping() != dict(payload):
        raise ResearchScientistDurabilityError("scientist history payload mismatch")
    if isinstance(entity, ResearchScientistCapability):
        expected_evidence_refs = entity.evidence_refs
        expected_task_ref = None
        expected_laboratory_ref = None
    elif isinstance(entity, ResearchScientistComponentAptitude):
        expected_evidence_refs = entity.evidence_refs
        expected_task_ref = None
        expected_laboratory_ref = None
    elif isinstance(entity, ResearchScientistExperience):
        expected_evidence_refs = entity.evidence_refs
        expected_task_ref = entity.task_ref
        expected_laboratory_ref = entity.originating_laboratory_ref
    elif isinstance(entity, ResearchScientistKnowledge):
        expected_evidence_refs = entity.source_refs
        if entity.validation_ref is not None:
            expected_evidence_refs += (entity.validation_ref,)
        expected_task_ref = None
        expected_laboratory_ref = None
    else:
        raise ResearchScientistDurabilityError(
            "scientist identity cannot be loaded as a history record"
        )
    if (
        raw_relation.get("relation_ref") != relation_ref
        or raw_relation.get("source_ref") != scientist_ref
        or raw_relation.get("target_ref") != entity_ref
        or raw_relation.get("relation_kind") != relation_kind
        or raw_relation.get("metadata") != {}
    ):
        raise ResearchScientistDurabilityError(
            "scientist history relation, lineage or provenance mismatch"
        )
    revision_ref = raw_relation.get("context_revision_ref")
    if not isinstance(revision_ref, str):
        raise ResearchScientistDurabilityError("scientist history relation has no revision")
    raw_revision = await _get(
        postgresql_client, "context.revision.get", "revision_ref", revision_ref, "revision"
    )
    if raw_revision is None:
        raise ResearchScientistDurabilityError("scientist history revision does not exist")
    if isinstance(entity, ResearchScientistKnowledge):
        expected_revision_status = {
            ScientistKnowledgeStatus.PROVISIONAL: "proposed",
            ScientistKnowledgeStatus.VALIDATED: "accepted",
            ScientistKnowledgeStatus.REFUTED: "rejected",
            ScientistKnowledgeStatus.SUPERSEDED: "superseded",
        }[entity.status]
    else:
        expected_revision_status = "proposed"
    expected_revision = _revision(
        entity_ref=entity_ref,
        item=stored,
        parent_revision_ref=parent_revision_ref,
        context_ref=scientist_ref,
        created_at=entity.recorded_at,
        evidence_refs=expected_evidence_refs,
        validation_status=expected_revision_status,
        producer_task_ref=expected_task_ref,
        producer_laboratory_ref=expected_laboratory_ref,
        producer_specialist_ref=scientist_ref,
    )
    expected_relation = _relation(
        scientist_ref=scientist_ref,
        entity_ref=entity_ref,
        revision_ref=expected_revision.revision_ref,
        relation_kind=relation_kind,
        evidence_refs=expected_evidence_refs,
    )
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
        relation = ContextRelation(**dict(raw_relation))
    except (KeyError, TypeError, ValueError) as exc:
        raise ResearchScientistDurabilityError(
            "invalid scientist history revision or relation"
        ) from exc
    if (
        revision.to_mapping() != expected_revision.to_mapping()
        or relation.to_mapping() != expected_relation.to_mapping()
    ):
        raise ResearchScientistDurabilityError(
            "scientist history relation, lineage or provenance mismatch"
        )
    return entity, revision_ref


@dataclass(frozen=True, slots=True)
class ResearchScientistHistory:
    """Rehydrated portable identity and its immutable append-only records."""

    scientist: ResearchScientist
    records: tuple[ScientistRecord, ...]
    revision_refs: tuple[str, ...]


async def load_research_scientist_history_cellular(
    scientist_ref: str, *,
    postgresql_client: ResearchScientistPostgreSqlCellClient,
) -> ResearchScientistHistory:
    """Load every portable record discoverable from one scientist context."""
    scientist, root_revision_ref = await load_research_scientist_cellular(
        scientist_ref, postgresql_client=postgresql_client
    )
    result = await postgresql_client.execute(
        "context.revision.list", {"context_ref": scientist_ref}
    )
    raw_revisions = result.get("revisions")
    if not isinstance(raw_revisions, (list, tuple)):
        raise ResearchScientistDurabilityError(
            "PostgreSQL returned an invalid scientist revision list"
        )
    discovered: list[tuple[str, str, ScientistRecord]] = []
    for raw_revision in raw_revisions:
        if not isinstance(raw_revision, Mapping):
            raise ResearchScientistDurabilityError(
                "scientist revision list contains a non-object"
            )
        revision_ref = raw_revision.get("revision_ref")
        if not isinstance(revision_ref, str):
            raise ResearchScientistDurabilityError(
                "scientist revision list contains an invalid revision reference"
            )
        if revision_ref == root_revision_ref:
            continue
        if (
            raw_revision.get("context_ref") != scientist_ref
            or raw_revision.get("parent_revision_refs") != [root_revision_ref]
        ):
            raise ResearchScientistDurabilityError(
                "scientist history revision has invalid context lineage"
            )
        memberships = raw_revision.get("memberships")
        if not isinstance(memberships, (list, tuple)) or len(memberships) != 1:
            raise ResearchScientistDurabilityError(
                "scientist history revision must contain one record"
            )
        membership = memberships[0]
        if not isinstance(membership, Mapping):
            raise ResearchScientistDurabilityError(
                "scientist history membership is invalid"
            )
        entity_ref = membership.get("object_ref")
        if not isinstance(entity_ref, str):
            raise ResearchScientistDurabilityError(
                "scientist history membership has no object reference"
            )
        bundle = await postgresql_client.execute(
            "context.revision.bundle.read", {"revision_ref": revision_ref}
        )
        bundle_revision = bundle.get("revision")
        objects = bundle.get("objects")
        relations = bundle.get("relations")
        if (
            not isinstance(bundle_revision, Mapping)
            or bundle_revision.get("revision_ref") != revision_ref
            or not isinstance(objects, (list, tuple))
            or not isinstance(relations, (list, tuple))
        ):
            raise ResearchScientistDurabilityError(
                "scientist history revision bundle is invalid"
            )
        matching_objects = [
            item for item in objects
            if isinstance(item, Mapping) and item.get("object_ref") == entity_ref
        ]
        matching_relations = [
            item for item in relations
            if isinstance(item, Mapping)
            and item.get("context_revision_ref") == revision_ref
            and item.get("source_ref") == scientist_ref
            and item.get("target_ref") == entity_ref
        ]
        if len(matching_objects) != 1 or len(matching_relations) != 1:
            raise ResearchScientistDurabilityError(
                "scientist history bundle is missing its record or relation"
            )
        object_kind = matching_objects[0].get("object_kind")
        loaders = {
            "research_scientist_capability": (
                "scientist_has_capability",
                load_research_scientist_capability_cellular,
            ),
            "research_scientist_aptitude": (
                "scientist_has_aptitude",
                load_research_scientist_aptitude_cellular,
            ),
            "research_scientist_experience": (
                "scientist_has_experience",
                load_research_scientist_experience_cellular,
            ),
            "research_scientist_knowledge": (
                "scientist_has_knowledge",
                load_research_scientist_knowledge_cellular,
            ),
        }
        loader_spec = loaders.get(str(object_kind))
        if loader_spec is None:
            raise ResearchScientistDurabilityError(
                "scientist history contains an unsupported object kind"
            )
        relation_kind, loader = loader_spec
        if matching_relations[0].get("relation_kind") != relation_kind:
            raise ResearchScientistDurabilityError(
                "scientist history relation kind does not match its object"
            )
        record, loaded_revision_ref = await loader(
            entity_ref,
            scientist_ref=scientist_ref,
            postgresql_client=postgresql_client,
        )
        if loaded_revision_ref != revision_ref:
            raise ResearchScientistDurabilityError(
                "scientist history bundle revision does not match its record"
            )
        created_at = raw_revision.get("created_at")
        if not isinstance(created_at, str) or not isinstance(record, (
            ResearchScientistCapability,
            ResearchScientistComponentAptitude,
            ResearchScientistExperience,
            ResearchScientistKnowledge,
        )):
            raise ResearchScientistDurabilityError(
                "scientist history record has invalid timestamp or type"
            )
        discovered.append((created_at, revision_ref, record))
    discovered.sort(key=lambda item: (item[0], item[1]))
    return ResearchScientistHistory(
        scientist=scientist,
        records=tuple(item[2] for item in discovered),
        revision_refs=(root_revision_ref,) + tuple(item[1] for item in discovered),
    )


async def load_research_scientist_capability_cellular(
    capability_ref: str, *, scientist_ref: str,
    postgresql_client: ResearchScientistPostgreSqlCellClient,
) -> tuple[ResearchScientistCapability, str]:
    entity, revision_ref = await _load_child(
        scientist_ref=scientist_ref, entity_ref=capability_ref, entity_type="capability",
        object_kind="research_scientist_capability",
        content_schema=SCIENTIST_CAPABILITY_CONTENT_SCHEMA,
        relation_kind="scientist_has_capability", postgresql_client=postgresql_client,
    )
    return entity, revision_ref  # type: ignore[return-value]


async def load_research_scientist_aptitude_cellular(
    aptitude_ref: str, *, scientist_ref: str,
    postgresql_client: ResearchScientistPostgreSqlCellClient,
) -> tuple[ResearchScientistComponentAptitude, str]:
    entity, revision_ref = await _load_child(
        scientist_ref=scientist_ref, entity_ref=aptitude_ref, entity_type="aptitude",
        object_kind="research_scientist_aptitude",
        content_schema=SCIENTIST_APTITUDE_CONTENT_SCHEMA,
        relation_kind="scientist_has_aptitude", postgresql_client=postgresql_client,
    )
    return entity, revision_ref  # type: ignore[return-value]


async def load_research_scientist_experience_cellular(
    experience_ref: str, *, scientist_ref: str,
    postgresql_client: ResearchScientistPostgreSqlCellClient,
) -> tuple[ResearchScientistExperience, str]:
    entity, revision_ref = await _load_child(
        scientist_ref=scientist_ref, entity_ref=experience_ref, entity_type="experience",
        object_kind="research_scientist_experience",
        content_schema=SCIENTIST_EXPERIENCE_CONTENT_SCHEMA,
        relation_kind="scientist_has_experience", postgresql_client=postgresql_client,
    )
    return entity, revision_ref  # type: ignore[return-value]


async def load_research_scientist_knowledge_cellular(
    knowledge_ref: str, *, scientist_ref: str,
    postgresql_client: ResearchScientistPostgreSqlCellClient,
) -> tuple[ResearchScientistKnowledge, str]:
    entity, revision_ref = await _load_child(
        scientist_ref=scientist_ref, entity_ref=knowledge_ref, entity_type="knowledge",
        object_kind="research_scientist_knowledge",
        content_schema=SCIENTIST_KNOWLEDGE_CONTENT_SCHEMA,
        relation_kind="scientist_has_knowledge", postgresql_client=postgresql_client,
    )
    return entity, revision_ref  # type: ignore[return-value]


__all__ = (
    "ResearchScientistDurabilityError",
    "ResearchScientistHistory",
    "ResearchScientistPersistenceReceipt",
    "load_research_scientist_cellular",
    "load_research_scientist_history_cellular",
    "load_research_scientist_capability_cellular",
    "load_research_scientist_aptitude_cellular",
    "load_research_scientist_experience_cellular",
    "load_research_scientist_knowledge_cellular",
    "persist_research_scientist_cellular",
    "persist_research_scientist_capability_cellular",
    "persist_research_scientist_aptitude_cellular",
    "persist_research_scientist_experience_cellular",
    "persist_research_scientist_knowledge_cellular",
)
