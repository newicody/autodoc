"""Cellular persistence for task-scoped scientist qualification history.

Qualification requests are durable roots; assessments are immutable children.
All reads and writes use the existing PostgreSQL cellular client and context
objects, revisions and relations. A decision is not runtime authorization.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from context.context_revision_sql_authority_0287 import (
    CONTEXT_AUTHORITY_OBJECT_SCHEMA,
    CONTEXT_RELATION_SCHEMA,
    ContextAuthorityObject,
    ContextRelation,
    ContextRevision,
)
from context.research_scientist_durable_0287 import (
    ResearchScientistPersistenceReceipt,
    _canonical_json,
    _digest,
    _get,
    _persist,
    _revision,
)
from contracts.research_scientist_qualification import (
    ResearchScientistQualificationAssessment,
    ResearchScientistQualificationRequest,
    ScientistQualificationDecision,
)

QUALIFICATION_REQUEST_CONTENT_SCHEMA = (
    "missipy.research.scientist_qualification_request.v1"
)
QUALIFICATION_ASSESSMENT_CONTENT_SCHEMA = (
    "missipy.research.scientist_qualification_assessment.v1"
)


class ResearchScientistQualificationDurabilityError(ValueError):
    """Raised when qualification history cannot be stored or verified."""


class ResearchScientistQualificationPostgreSqlCellClient(Protocol):
    async def execute(
        self, operation: str, arguments: Mapping[str, object]
    ) -> dict[str, object]: ...


@dataclass(frozen=True, slots=True)
class ResearchScientistQualificationHistory:
    request: ResearchScientistQualificationRequest
    assessments: tuple[ResearchScientistQualificationAssessment, ...]
    revision_refs: tuple[str, ...]


def _decode_request(
    payload: Mapping[str, object],
) -> ResearchScientistQualificationRequest:
    try:
        return ResearchScientistQualificationRequest(
            qualification_ref=str(payload["qualification_ref"]),
            scientist_ref=str(payload["scientist_ref"]),
            laboratory_ref=str(payload["laboratory_ref"]),
            task_ref=str(payload["task_ref"]),
            component_capability_ref=str(payload["component_capability_ref"]),
            context_revision_ref=str(payload["context_revision_ref"]),
            context_digest_sha256=str(payload["context_digest_sha256"]),
            laboratory_context_digest_sha256=str(
                payload["laboratory_context_digest_sha256"]
            ),
            required_operations=tuple(payload["required_operations"]),
            evidence_refs=tuple(payload["evidence_refs"]),
            policy_ref=str(payload["policy_ref"]),
            requested_at=str(payload["requested_at"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ResearchScientistQualificationDurabilityError(
            "invalid qualification request payload"
        ) from exc


def _decode_assessment(
    payload: Mapping[str, object],
) -> ResearchScientistQualificationAssessment:
    try:
        return ResearchScientistQualificationAssessment(
            assessment_ref=str(payload["assessment_ref"]),
            qualification_ref=str(payload["qualification_ref"]),
            decision=ScientistQualificationDecision(str(payload["decision"])),
            assessor_ref=str(payload["assessor_ref"]),
            evaluated_evidence_refs=tuple(payload["evaluated_evidence_refs"]),
            rationale=str(payload["rationale"]),
            assessed_at=str(payload["assessed_at"]),
            valid_until=(
                payload.get("valid_until")
                if isinstance(payload.get("valid_until"), str)
                else None
            ),
            supersedes_assessment_ref=(
                payload.get("supersedes_assessment_ref")
                if isinstance(payload.get("supersedes_assessment_ref"), str)
                else None
            ),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ResearchScientistQualificationDurabilityError(
            "invalid qualification assessment payload"
        ) from exc


def _stored_payload(
    raw: Mapping[str, object], *, entity_ref: str, object_kind: str,
    content_schema: str,
) -> Mapping[str, object]:
    try:
        stored = ContextAuthorityObject(**dict(raw))
        if (
            stored.object_ref != entity_ref
            or stored.object_kind != object_kind
            or stored.content_schema_ref != content_schema
            or stored.metadata.get("task_scoped_qualification") is not True
            or _digest(stored.body) != stored.content_digest
        ):
            raise ResearchScientistQualificationDurabilityError(
                "qualification object schema, identity or digest mismatch"
            )
        payload = json.loads(stored.body)
        if not isinstance(payload, Mapping):
            raise ResearchScientistQualificationDurabilityError(
                "qualification object body must be a mapping"
            )
        return payload
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, ResearchScientistQualificationDurabilityError):
            raise
        raise ResearchScientistQualificationDurabilityError(
            "invalid qualification authority object"
        ) from exc


def _qualification_object(
    entity_ref: str, kind: str, schema: str, mapping: Mapping[str, object], title: str
) -> ContextAuthorityObject:
    body = _canonical_json(mapping)
    return ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=entity_ref,
        object_kind=kind,
        content_schema_ref=schema,
        content_digest=_digest(body),
        title=title,
        body=body,
        media_type="application/json",
        byte_count=len(body.encode("utf-8")),
        metadata={"task_scoped_qualification": True},
    )


def _qualification_relation(
    *, qualification_ref: str, assessment_ref: str,
    revision_ref: str, evidence_refs: tuple[str, ...],
) -> ContextRelation:
    relation_digest = hashlib.sha256(
        assessment_ref.encode("utf-8")
    ).hexdigest()
    return ContextRelation(
        schema=CONTEXT_RELATION_SCHEMA,
        relation_ref=f"context-relation:qualification-assessment:{relation_digest}",
        source_ref=qualification_ref,
        target_ref=assessment_ref,
        relation_kind="qualification_has_assessment",
        context_revision_ref=revision_ref,
        evidence_refs=evidence_refs,
    )


def _qualification_revision(
    *, entity_ref: str, item: ContextAuthorityObject,
    parent_revision_ref: str | None, created_at: str,
    evidence_refs: tuple[str, ...], validation_status: str,
    producer_task_ref: str, producer_specialist_ref: str,
    producer_laboratory_ref: str,
    context_ref: str,
) -> ContextRevision:
    return _revision(
        entity_ref=entity_ref,
        item=item,
        parent_revision_ref=parent_revision_ref,
        created_at=created_at,
        evidence_refs=evidence_refs,
        validation_status=validation_status,
        producer_task_ref=producer_task_ref,
        producer_laboratory_ref=producer_laboratory_ref,
        producer_specialist_ref=producer_specialist_ref,
        context_ref=context_ref,
    )


async def persist_research_scientist_qualification_request_cellular(
    request: ResearchScientistQualificationRequest, *,
    postgresql_client: ResearchScientistQualificationPostgreSqlCellClient,
) -> ResearchScientistPersistenceReceipt:
    """Persist one immutable task/lab/context-scoped qualification request."""
    item = _qualification_object(
        request.qualification_ref, "research_scientist_qualification_request",
        QUALIFICATION_REQUEST_CONTENT_SCHEMA, request.to_mapping(),
        request.qualification_ref,
    )
    revision = _qualification_revision(
        entity_ref=request.qualification_ref,
        item=item,
        parent_revision_ref=None,
        created_at=request.requested_at,
        evidence_refs=request.evidence_refs,
        validation_status="proposed",
        producer_task_ref=request.task_ref,
        producer_specialist_ref=request.scientist_ref,
        producer_laboratory_ref=request.laboratory_ref,
        context_ref=request.qualification_ref,
    )
    return await _persist(
        client=postgresql_client, item=item, revision=revision, relation=None
    )


async def load_research_scientist_qualification_request_cellular(
    qualification_ref: str, *,
    postgresql_client: ResearchScientistQualificationPostgreSqlCellClient,
) -> tuple[ResearchScientistQualificationRequest, str]:
    raw = await _get(
        postgresql_client, "context.object.get", "object_ref",
        qualification_ref, "object",
    )
    if raw is None:
        raise ResearchScientistQualificationDurabilityError(
            "qualification request does not exist"
        )
    payload = _stored_payload(
        raw, entity_ref=qualification_ref,
        object_kind="research_scientist_qualification_request",
        content_schema=QUALIFICATION_REQUEST_CONTENT_SCHEMA,
    )
    request = _decode_request(payload)
    if request.to_mapping() != dict(payload):
        raise ResearchScientistQualificationDurabilityError(
            "qualification request payload mismatch"
        )
    item = ContextAuthorityObject(**dict(raw))
    expected = _qualification_revision(
        entity_ref=qualification_ref, item=item, parent_revision_ref=None,
        created_at=request.requested_at, evidence_refs=request.evidence_refs,
        validation_status="proposed", producer_task_ref=request.task_ref,
        producer_specialist_ref=request.scientist_ref,
        producer_laboratory_ref=request.laboratory_ref,
        context_ref=request.qualification_ref,
    )
    stored_revision = await _get(
        postgresql_client, "context.revision.get", "revision_ref",
        expected.revision_ref, "revision",
    )
    if stored_revision is None or dict(stored_revision) != expected.to_mapping():
        raise ResearchScientistQualificationDurabilityError(
            "qualification request root revision mismatch"
        )
    return request, expected.revision_ref


async def persist_research_scientist_qualification_assessment_cellular(
    assessment: ResearchScientistQualificationAssessment, *,
    postgresql_client: ResearchScientistQualificationPostgreSqlCellClient,
) -> ResearchScientistPersistenceReceipt:
    """Append an immutable assessment under its qualification request."""
    request, parent_ref = await load_research_scientist_qualification_request_cellular(
        assessment.qualification_ref, postgresql_client=postgresql_client
    )
    if assessment.supersedes_assessment_ref is not None:
        previous, _ = await load_research_scientist_qualification_assessment_cellular(
            assessment.supersedes_assessment_ref,
            qualification_ref=assessment.qualification_ref,
            postgresql_client=postgresql_client,
        )
        if previous.qualification_ref != request.qualification_ref:
            raise ResearchScientistQualificationDurabilityError(
                "superseded assessment belongs to another qualification"
            )
    item = _qualification_object(
        assessment.assessment_ref, "research_scientist_qualification_assessment",
        QUALIFICATION_ASSESSMENT_CONTENT_SCHEMA, assessment.to_mapping(),
        assessment.assessment_ref,
    )
    status = {
        ScientistQualificationDecision.APPROVED: "accepted",
        ScientistQualificationDecision.REJECTED: "rejected",
        ScientistQualificationDecision.CONDITIONAL: "proposed",
        ScientistQualificationDecision.INCONCLUSIVE: "proposed",
    }[assessment.decision]
    revision = _qualification_revision(
        entity_ref=assessment.assessment_ref,
        item=item,
        parent_revision_ref=parent_ref,
        created_at=assessment.assessed_at,
        evidence_refs=assessment.evaluated_evidence_refs,
        validation_status=status,
        producer_task_ref=request.task_ref,
        producer_specialist_ref=request.scientist_ref,
        producer_laboratory_ref=request.laboratory_ref,
        context_ref=request.qualification_ref,
    )
    relation = _qualification_relation(
        qualification_ref=request.qualification_ref,
        assessment_ref=assessment.assessment_ref,
        revision_ref=revision.revision_ref,
        evidence_refs=assessment.evaluated_evidence_refs,
    )
    return await _persist(
        client=postgresql_client, item=item, revision=revision, relation=relation
    )


async def load_research_scientist_qualification_assessment_cellular(
    assessment_ref: str, *, qualification_ref: str,
    postgresql_client: ResearchScientistQualificationPostgreSqlCellClient,
) -> tuple[ResearchScientistQualificationAssessment, str]:
    request, parent_ref = await load_research_scientist_qualification_request_cellular(
        qualification_ref, postgresql_client=postgresql_client
    )
    raw = await _get(
        postgresql_client, "context.object.get", "object_ref", assessment_ref, "object"
    )
    if raw is None:
        raise ResearchScientistQualificationDurabilityError(
            "qualification assessment does not exist"
        )
    payload = _stored_payload(
        raw, entity_ref=assessment_ref,
        object_kind="research_scientist_qualification_assessment",
        content_schema=QUALIFICATION_ASSESSMENT_CONTENT_SCHEMA,
    )
    assessment = _decode_assessment(payload)
    if (
        assessment.to_mapping() != dict(payload)
        or assessment.assessment_ref != assessment_ref
        or assessment.qualification_ref != qualification_ref
    ):
        raise ResearchScientistQualificationDurabilityError(
            "qualification assessment identity or payload mismatch"
        )
    relation_ref = (
        "context-relation:qualification-assessment:"
        + hashlib.sha256(assessment_ref.encode("utf-8")).hexdigest()
    )
    raw_relation = await _get(
        postgresql_client, "context.relation.get", "relation_ref",
        relation_ref, "relation",
    )
    item = ContextAuthorityObject(**dict(raw))
    status = {
        ScientistQualificationDecision.APPROVED: "accepted",
        ScientistQualificationDecision.REJECTED: "rejected",
        ScientistQualificationDecision.CONDITIONAL: "proposed",
        ScientistQualificationDecision.INCONCLUSIVE: "proposed",
    }[assessment.decision]
    expected_revision = _qualification_revision(
        entity_ref=assessment_ref, item=item, parent_revision_ref=parent_ref,
        created_at=assessment.assessed_at,
        evidence_refs=assessment.evaluated_evidence_refs,
        validation_status=status, producer_task_ref=request.task_ref,
        producer_specialist_ref=request.scientist_ref,
        producer_laboratory_ref=request.laboratory_ref,
        context_ref=qualification_ref,
    )
    expected_relation = ContextRelation(
        schema=CONTEXT_RELATION_SCHEMA,
        relation_ref=relation_ref,
        source_ref=qualification_ref,
        target_ref=assessment_ref,
        relation_kind="qualification_has_assessment",
        context_revision_ref=expected_revision.revision_ref,
        evidence_refs=assessment.evaluated_evidence_refs,
    )
    stored_revision = await _get(
        postgresql_client, "context.revision.get", "revision_ref",
        expected_revision.revision_ref, "revision",
    )
    if (
        raw_relation is None or dict(raw_relation) != expected_relation.to_mapping()
        or stored_revision is None
        or dict(stored_revision) != expected_revision.to_mapping()
    ):
        raise ResearchScientistQualificationDurabilityError(
            "qualification assessment relation or revision mismatch"
        )
    return assessment, expected_revision.revision_ref


async def load_research_scientist_qualification_history_cellular(
    qualification_ref: str, *,
    postgresql_client: ResearchScientistQualificationPostgreSqlCellClient,
) -> ResearchScientistQualificationHistory:
    request, root_ref = await load_research_scientist_qualification_request_cellular(
        qualification_ref, postgresql_client=postgresql_client
    )
    result = await postgresql_client.execute(
        "context.revision.list", {"context_ref": qualification_ref}
    )
    raw_revisions = result.get("revisions")
    if not isinstance(raw_revisions, (list, tuple)):
        raise ResearchScientistQualificationDurabilityError(
            "invalid qualification revision list"
        )
    discovered: list[tuple[str, str, ResearchScientistQualificationAssessment]] = []
    for raw_revision in raw_revisions:
        if not isinstance(raw_revision, Mapping):
            raise ResearchScientistQualificationDurabilityError(
                "qualification revision list contains a non-object"
            )
        revision_ref = raw_revision.get("revision_ref")
        if revision_ref == root_ref:
            continue
        if (
            not isinstance(revision_ref, str)
            or raw_revision.get("parent_revision_refs") != [root_ref]
            or raw_revision.get("context_ref") != qualification_ref
        ):
            raise ResearchScientistQualificationDurabilityError(
                "qualification assessment has invalid revision lineage"
            )
        bundle = await postgresql_client.execute(
            "context.revision.bundle.read", {"revision_ref": revision_ref}
        )
        bundle_revision = bundle.get("revision")
        objects = bundle.get("objects")
        if (
            not isinstance(bundle_revision, Mapping)
            or bundle_revision.get("revision_ref") != revision_ref
            or not isinstance(objects, (list, tuple))
            or len(objects) != 1
        ):
            raise ResearchScientistQualificationDurabilityError(
                "qualification assessment bundle is invalid"
            )
        obj = objects[0]
        if not isinstance(obj, Mapping):
            raise ResearchScientistQualificationDurabilityError(
                "qualification assessment bundle object is invalid"
            )
        assessment, loaded_ref = (
                await load_research_scientist_qualification_assessment_cellular(
                    str(obj.get("object_ref")),
                    qualification_ref=qualification_ref,
                    postgresql_client=postgresql_client,
                )
        )
        if loaded_ref != revision_ref:
            raise ResearchScientistQualificationDurabilityError(
                "qualification assessment revision mismatch"
            )
        created_at = raw_revision.get("created_at")
        if not isinstance(created_at, str):
            raise ResearchScientistQualificationDurabilityError(
                "qualification assessment timestamp is invalid"
            )
        discovered.append((created_at, revision_ref, assessment))
    discovered.sort(key=lambda item: (item[0], item[1]))
    return ResearchScientistQualificationHistory(
        request=request,
        assessments=tuple(item[2] for item in discovered),
        revision_refs=(root_ref,) + tuple(item[1] for item in discovered),
    )


__all__ = (
    "ResearchScientistQualificationDurabilityError",
    "ResearchScientistQualificationHistory",
    "load_research_scientist_qualification_assessment_cellular",
    "load_research_scientist_qualification_history_cellular",
    "load_research_scientist_qualification_request_cellular",
    "persist_research_scientist_qualification_assessment_cellular",
    "persist_research_scientist_qualification_request_cellular",
)
