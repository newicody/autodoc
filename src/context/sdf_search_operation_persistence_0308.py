"""Durable SDF cell-operation results on the existing PostgreSQL authority.

The research engine writes its ambiguous operation checkpoint before it invokes
a cell. This module commits the resulting typed value as an immutable context
object and revision, so a resumed engine can reconcile the exact result without
repeating a possibly completed operation.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any, Literal, cast

from context.context_revision_sql_authority_0287 import (
    CONTEXT_AUTHORITY_OBJECT_SCHEMA,
    CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    ContextAuthorityObject,
    ContextRevision,
    ContextRevisionMembership,
)
from context.postgresql_cell_client_0287 import (
    PostgreSqlCellClient,
    PostgreSqlCellClientError,
)
from contracts.sdf_specialist import (
    SDFCandidateAssessment,
    SDFConsultation,
)
from contracts.sdf_specialist_codec import (
    sdf_candidate_assessment_from_mapping,
    sdf_candidate_assessment_to_mapping,
    sdf_consultation_from_mapping,
    sdf_consultation_to_mapping,
)
from contracts.sdf_specialist_recovery import (
    SDF_CELL_OPERATIONS,
    build_sdf_cell_operation_idempotency_key,
)
from contracts.sdf_specialist_recovery_codec import (
    sdf_canonical_json_bytes,
    sdf_canonical_mapping_digest,
)
from experts.sdf_research_specialist import (
    SDFCellOperationResult,
    SDFVariantBatch,
    sdf_cell_operation_result_digest,
)
from experts.sdf_research_specialist_codec import (
    sdf_variant_batch_from_mapping,
    sdf_variant_batch_to_mapping,
)

SDF_CELL_OPERATION_RESULT_SCHEMA = (
    "missipy.research.sdf_cell_operation_result.v1"
)
SDF_CELL_OPERATION_RESULT_OBJECT_KIND = "sdf_cell_operation_result"
SDFCellOperationName = Literal["consult", "assess", "propose_variants"]


def _operation_name(value: object) -> SDFCellOperationName:
    if not isinstance(value, str) or value not in SDF_CELL_OPERATIONS:
        raise SDFCellOperationPersistenceError(
            "unsupported SDF cell-operation name"
        )
    return cast(SDFCellOperationName, value)


class SDFCellOperationPersistenceError(PostgreSqlCellClientError):
    """A durable SDF cell-operation result is absent, divergent or malformed."""


def _typed_ref(name: str, value: object, prefix: str | None = None) -> str:
    if (
        not isinstance(value, str)
        or ":" not in value
        or not value.split(":", 1)[0]
        or any(character.isspace() for character in value)
        or (prefix is not None and not value.startswith(prefix))
    ):
        raise SDFCellOperationPersistenceError(
            f"{name} must be a typed reference"
        )
    return value


def _digest(name: str, value: object) -> str:
    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(character not in "0123456789abcdef" for character in value)
    ):
        raise SDFCellOperationPersistenceError(
            f"{name} must be a lowercase SHA-256 digest"
        )
    return value


def _non_negative_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise SDFCellOperationPersistenceError(
            f"{name} must be a non-negative integer"
        )
    return value


def _key_digest(idempotency_key: str) -> str:
    return hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()


def _result_refs(idempotency_key: str) -> tuple[str, str, str]:
    digest = _key_digest(idempotency_key)
    return (
        f"sdf-cell-operation-result-object:{digest}",
        f"context-revision:sdf-cell-operation-result:{digest}",
        f"context:sdf-cell-operation-results:{digest}",
    )


def _value_to_mapping(
    operation: SDFCellOperationName,
    value: object,
    *,
    model_calls_used: int,
    tool_calls_used: int,
) -> dict[str, object]:
    if operation == "consult":
        if not isinstance(value, tuple):
            raise TypeError("consult result must be a tuple")
        if not all(isinstance(item, SDFConsultation) for item in value):
            raise TypeError("consult result must contain SDFConsultation values")
        if model_calls_used or tool_calls_used:
            raise ValueError("consult operations do not charge model or tool calls")
        return {
            "kind": "consultations",
            "items": [sdf_consultation_to_mapping(item) for item in value],
        }
    if operation == "assess":
        if not isinstance(value, SDFCandidateAssessment):
            raise TypeError("assess result must be SDFCandidateAssessment")
        if (
            value.model_call_count != model_calls_used
            or value.tool_call_count != tool_calls_used
        ):
            raise ValueError("assessment usage differs from its durable receipt")
        return {
            "kind": "assessment",
            "item": sdf_candidate_assessment_to_mapping(value),
        }
    if operation == "propose_variants":
        if not isinstance(value, SDFVariantBatch):
            raise TypeError("variant result must be SDFVariantBatch")
        if (
            value.model_calls_used != model_calls_used
            or value.tool_calls_used != tool_calls_used
        ):
            raise ValueError("variant usage differs from its durable receipt")
        return {
            "kind": "variants",
            "batch": sdf_variant_batch_to_mapping(value),
        }
    raise ValueError(f"unsupported SDF cell operation: {operation}")


def _value_from_mapping(
    operation: SDFCellOperationName,
    value: Mapping[str, Any],
    *,
    model_calls_used: int,
    tool_calls_used: int,
) -> object:
    kind = value.get("kind")
    if operation == "consult" and kind == "consultations":
        if model_calls_used or tool_calls_used:
            raise SDFCellOperationPersistenceError(
                "consult operations cannot charge model or tool calls"
            )
        raw_items = value.get("items")
        if (
            not isinstance(raw_items, Sequence)
            or isinstance(raw_items, (str, bytes, bytearray))
            or not all(isinstance(item, Mapping) for item in raw_items)
        ):
            raise SDFCellOperationPersistenceError(
                "consultation results must be a sequence of objects"
            )
        consultations = tuple(
            sdf_consultation_from_mapping(item) for item in raw_items
        )
        if any(
            sdf_consultation_to_mapping(restored) != dict(raw)
            for raw, restored in zip(raw_items, consultations, strict=True)
        ):
            raise SDFCellOperationPersistenceError(
                "consultation result mapping is not canonical"
            )
        return consultations
    if operation == "assess" and kind == "assessment":
        raw_item = value.get("item")
        if not isinstance(raw_item, Mapping):
            raise SDFCellOperationPersistenceError(
                "assessment result must be an object"
            )
        assessment = sdf_candidate_assessment_from_mapping(raw_item)
        if sdf_candidate_assessment_to_mapping(assessment) != dict(raw_item):
            raise SDFCellOperationPersistenceError(
                "assessment result mapping is not canonical"
            )
        if (
            assessment.model_call_count != model_calls_used
            or assessment.tool_call_count != tool_calls_used
        ):
            raise SDFCellOperationPersistenceError(
                "assessment usage differs from its durable receipt"
            )
        return assessment
    if operation == "propose_variants" and kind == "variants":
        raw_batch = value.get("batch")
        if not isinstance(raw_batch, Mapping):
            raise SDFCellOperationPersistenceError(
                "variant batch must be an object"
            )
        batch = sdf_variant_batch_from_mapping(raw_batch)
        if sdf_variant_batch_to_mapping(batch) != dict(raw_batch):
            raise SDFCellOperationPersistenceError(
                "variant batch mapping is not canonical"
            )
        if (
            batch.model_calls_used != model_calls_used
            or batch.tool_calls_used != tool_calls_used
        ):
            raise SDFCellOperationPersistenceError(
                "variant usage differs from its durable receipt"
            )
        return batch
    raise SDFCellOperationPersistenceError(
        "operation result kind does not match its operation"
    )


def _record_mapping(
    *,
    run_ref: str,
    operation: str,
    candidate_ref: str,
    recipient_ref: str,
    idempotency_key: str,
    request_digest: str,
    response_digest: str,
    result_value: Mapping[str, object],
    model_calls_used: int,
    tool_calls_used: int,
    evidence_refs: tuple[str, ...],
    created_at: str,
) -> dict[str, object]:
    return {
        "schema": SDF_CELL_OPERATION_RESULT_SCHEMA,
        "run_ref": run_ref,
        "operation": operation,
        "candidate_ref": candidate_ref,
        "recipient_ref": recipient_ref,
        "idempotency_key": idempotency_key,
        "request_digest": request_digest,
        "response_digest": response_digest,
        "result": dict(result_value),
        "model_calls_used": model_calls_used,
        "tool_calls_used": tool_calls_used,
        "evidence_refs": list(evidence_refs),
        "created_at": created_at,
        "proposal_only": True,
        "execution_authorized": False,
        "scheduler_authorization_granted": False,
    }


def _validate_record(
    value: Mapping[str, Any],
) -> dict[str, object]:
    if value.get("schema") != SDF_CELL_OPERATION_RESULT_SCHEMA:
        raise SDFCellOperationPersistenceError(
            "unsupported SDF cell-operation result schema"
        )
    run_ref = _typed_ref("run_ref", value.get("run_ref"), "sdf-run:")
    operation = _operation_name(value.get("operation"))
    candidate_ref = _typed_ref(
        "candidate_ref", value.get("candidate_ref"), "sdf-candidate:"
    )
    recipient_ref = _typed_ref("recipient_ref", value.get("recipient_ref"))
    idempotency_key = value.get("idempotency_key")
    if (
        not isinstance(idempotency_key, str)
        or not idempotency_key.startswith("sdf-idempotency:")
    ):
        raise SDFCellOperationPersistenceError(
            "idempotency_key must use the SDF namespace"
        )
    request_digest = _digest("request_digest", value.get("request_digest"))
    response_digest = _digest("response_digest", value.get("response_digest"))
    result = value.get("result")
    if not isinstance(result, Mapping):
        raise SDFCellOperationPersistenceError("result must be an object")
    model_calls_used = _non_negative_int(
        "model_calls_used", value.get("model_calls_used")
    )
    tool_calls_used = _non_negative_int(
        "tool_calls_used", value.get("tool_calls_used")
    )
    raw_evidence_refs = value.get("evidence_refs")
    if not isinstance(raw_evidence_refs, Sequence) or isinstance(
        raw_evidence_refs, (str, bytes, bytearray)
    ):
        raise SDFCellOperationPersistenceError(
            "evidence_refs must be a sequence"
        )
    evidence_refs = tuple(
        _typed_ref("evidence_ref", item) for item in raw_evidence_refs
    )
    expected_key = build_sdf_cell_operation_idempotency_key(
        run_ref=run_ref,
        operation=operation,
        candidate_ref=candidate_ref,
        recipient_ref=recipient_ref,
    )
    if idempotency_key != expected_key:
        raise SDFCellOperationPersistenceError(
            "idempotency_key does not match the SDF operation lineage"
        )
    if len(evidence_refs) != len(set(evidence_refs)):
        raise SDFCellOperationPersistenceError(
            "evidence_refs must be unique"
        )
    created_at = value.get("created_at")
    if not isinstance(created_at, str) or not created_at.endswith("Z"):
        raise SDFCellOperationPersistenceError(
            "created_at must be an explicit UTC timestamp"
        )
    if (
        value.get("proposal_only") is not True
        or value.get("execution_authorized") is not False
        or value.get("scheduler_authorization_granted") is not False
    ):
        raise SDFCellOperationPersistenceError(
            "operation results must remain proposal-only"
        )
    return _record_mapping(
        run_ref=run_ref,
        operation=operation,
        candidate_ref=candidate_ref,
        recipient_ref=recipient_ref,
        idempotency_key=idempotency_key,
        request_digest=request_digest,
        response_digest=response_digest,
        result_value=dict(result),
        model_calls_used=model_calls_used,
        tool_calls_used=tool_calls_used,
        evidence_refs=evidence_refs,
        created_at=created_at,
    )


def _build_result(
    record: Mapping[str, Any],
    *,
    cell_receipt_ref: str,
) -> SDFCellOperationResult:
    validated = _validate_record(record)
    result_mapping = validated["result"]
    if not isinstance(result_mapping, Mapping):
        raise SDFCellOperationPersistenceError("stored result is malformed")
    operation = _operation_name(validated["operation"])
    model_calls_used = int(validated["model_calls_used"])
    tool_calls_used = int(validated["tool_calls_used"])
    value = _value_from_mapping(
        operation,
        result_mapping,
        model_calls_used=model_calls_used,
        tool_calls_used=tool_calls_used,
    )
    expected_digest = sdf_cell_operation_result_digest(
        operation,
        value,
        model_calls_used=model_calls_used,
        tool_calls_used=tool_calls_used,
    )
    if expected_digest != validated["response_digest"]:
        raise SDFCellOperationPersistenceError(
            "stored SDF cell-operation response digest is invalid"
        )
    return SDFCellOperationResult(
        recipient_ref=str(validated["recipient_ref"]),
        idempotency_key=str(validated["idempotency_key"]),
        request_digest=str(validated["request_digest"]),
        cell_receipt_ref=cell_receipt_ref,
        response_digest=expected_digest,
        value=value,
        model_calls_used=model_calls_used,
        tool_calls_used=tool_calls_used,
    )


async def load_sdf_cell_operation_result_cellular(
    client: PostgreSqlCellClient,
    *,
    run_ref: str,
    operation: str,
    candidate_ref: str,
    recipient_ref: str,
    idempotency_key: str,
    request_digest: str,
) -> SDFCellOperationResult | None:
    """Load one result by its exact idempotency key and verify its SQL revision."""
    if not callable(getattr(client, "execute", None)):
        raise TypeError("client must expose PostgreSQL cellular execute()")
    _typed_ref("run_ref", run_ref, "sdf-run:")
    operation = _operation_name(operation)
    _typed_ref("candidate_ref", candidate_ref, "sdf-candidate:")
    _typed_ref("recipient_ref", recipient_ref)
    _digest("request_digest", request_digest)
    if (
        not isinstance(idempotency_key, str)
        or not idempotency_key.startswith("sdf-idempotency:")
    ):
        raise ValueError("idempotency_key must use the SDF namespace")
    expected_key = build_sdf_cell_operation_idempotency_key(
        run_ref=run_ref,
        operation=operation,
        candidate_ref=candidate_ref,
        recipient_ref=recipient_ref,
    )
    if idempotency_key != expected_key:
        raise ValueError("idempotency_key does not match the SDF operation lineage")

    object_ref, revision_ref, context_ref = _result_refs(idempotency_key)
    revision_result = await client.execute(
        "context.revision.get", {"revision_ref": revision_ref}
    )
    raw_revision = revision_result.get("revision")
    if raw_revision is None:
        return None
    if not isinstance(raw_revision, Mapping):
        raise SDFCellOperationPersistenceError(
            "stored SDF operation revision is malformed"
        )
    bundle = await client.execute(
        "context.revision.bundle.read", {"revision_ref": revision_ref}
    )
    bundled_revision = bundle.get("revision")
    raw_objects = bundle.get("objects")
    raw_artifacts = bundle.get("artifacts")
    raw_relations = bundle.get("relations")
    raw_projections = bundle.get("projections")
    if (
        not isinstance(bundled_revision, Mapping)
        or dict(bundled_revision) != dict(raw_revision)
        or not isinstance(raw_objects, list)
        or len(raw_objects) != 1
        or not isinstance(raw_artifacts, list)
        or raw_artifacts
        or not isinstance(raw_relations, list)
        or raw_relations
        or not isinstance(raw_projections, list)
        or raw_projections
    ):
        raise SDFCellOperationPersistenceError(
            "SDF operation result revision bundle is incomplete"
        )
    matches = [
        item
        for item in raw_objects
        if isinstance(item, Mapping) and item.get("object_ref") == object_ref
    ]
    if len(matches) != 1:
        raise SDFCellOperationPersistenceError(
            "SDF operation result object is absent or ambiguous"
        )
    raw_object = matches[0]
    body = raw_object.get("body")
    content_digest = raw_object.get("content_digest")
    if not isinstance(body, str) or not isinstance(content_digest, str):
        raise SDFCellOperationPersistenceError(
            "SDF operation result object body or digest is missing"
        )
    try:
        record_value = json.loads(body)
    except json.JSONDecodeError as exc:
        raise SDFCellOperationPersistenceError(
            "SDF operation result body is not valid JSON"
        ) from exc
    if not isinstance(record_value, Mapping):
        raise SDFCellOperationPersistenceError(
            "SDF operation result body must be an object"
        )
    record = _validate_record(record_value)
    payload_bytes = sdf_canonical_json_bytes(record)
    expected_digest = "sha256:" + sdf_canonical_mapping_digest(record)
    if (
        set(raw_object)
        != {
            "schema",
            "object_ref",
            "object_kind",
            "content_schema_ref",
            "content_digest",
            "title",
            "body",
            "storage_ref",
            "media_type",
            "byte_count",
            "metadata",
        }
        or body.encode("utf-8") != payload_bytes
        or hashlib.sha256(payload_bytes).hexdigest()
        != expected_digest.removeprefix("sha256:")
        or content_digest != expected_digest
        or raw_object.get("schema") != CONTEXT_AUTHORITY_OBJECT_SCHEMA
        or raw_object.get("object_ref") != object_ref
        or raw_object.get("title")
        != f"SDF {operation} result {_key_digest(idempotency_key)[:12]}"
        or raw_object.get("content_schema_ref")
        != SDF_CELL_OPERATION_RESULT_SCHEMA
        or raw_object.get("object_kind") != SDF_CELL_OPERATION_RESULT_OBJECT_KIND
        or raw_object.get("byte_count") != len(payload_bytes)
        or raw_object.get("storage_ref") is not None
        or raw_object.get("media_type") != "application/json"
    ):
        raise SDFCellOperationPersistenceError(
            "SDF operation result object failed canonical verification"
        )
    object_expected_metadata = {
        "run_ref": record["run_ref"],
        "operation": record["operation"],
        "candidate_ref": record["candidate_ref"],
        "recipient_ref": record["recipient_ref"],
        "idempotency_key": record["idempotency_key"],
        "request_digest": record["request_digest"],
        "response_digest": record["response_digest"],
        "payload_digest": expected_digest,
    }
    if raw_object.get("metadata") != object_expected_metadata:
        raise SDFCellOperationPersistenceError(
            "SDF operation result object metadata diverges"
        )
    expected_membership = {
        "schema": CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
        "object_ref": object_ref,
        "state": "active",
        "replacement_ref": None,
    }
    expected_revision_metadata = {
        "run_ref": record["run_ref"],
        "operation": record["operation"],
        "candidate_ref": record["candidate_ref"],
        "recipient_ref": record["recipient_ref"],
        "idempotency_key": record["idempotency_key"],
        "request_digest": record["request_digest"],
        "response_digest": record["response_digest"],
        "payload_digest": expected_digest,
    }
    if (
        set(raw_revision)
        != {
            "schema",
            "revision_ref",
            "context_ref",
            "parent_revision_refs",
            "memberships",
            "validation_status",
            "significance",
            "evidence_refs",
            "producer_task_ref",
            "producer_specialist_ref",
            "producer_laboratory_ref",
            "created_at",
            "metadata",
        }
        or raw_revision.get("schema") != CONTEXT_REVISION_SCHEMA
        or raw_revision.get("revision_ref") != revision_ref
        or raw_revision.get("context_ref") != context_ref
        or raw_revision.get("parent_revision_refs") != []
        or raw_revision.get("memberships") != [expected_membership]
        or raw_revision.get("validation_status") != "proposed"
        or raw_revision.get("significance") != "material"
        or raw_revision.get("evidence_refs") != record["evidence_refs"]
        or raw_revision.get("producer_specialist_ref") != "specialist:sdf"
        or raw_revision.get("producer_task_ref") is not None
        or raw_revision.get("producer_laboratory_ref") is not None
        or raw_revision.get("metadata") != expected_revision_metadata
        or raw_revision.get("created_at") != record["created_at"]
    ):
        raise SDFCellOperationPersistenceError(
            "SDF operation result revision metadata diverges"
        )
    if (
        record["run_ref"] != run_ref
        or record["operation"] != operation
        or record["candidate_ref"] != candidate_ref
        or record["recipient_ref"] != recipient_ref
        or record["idempotency_key"] != idempotency_key
        or record["request_digest"] != request_digest
    ):
        raise SDFCellOperationPersistenceError(
            "stored SDF operation result does not match the requested operation"
        )
    return _build_result(record, cell_receipt_ref=revision_ref)


async def persist_sdf_cell_operation_result_cellular(
    client: PostgreSqlCellClient,
    *,
    run_ref: str,
    operation: str,
    candidate_ref: str,
    recipient_ref: str,
    idempotency_key: str,
    request_digest: str,
    value: object,
    model_calls_used: int,
    tool_calls_used: int,
    evidence_refs: tuple[str, ...],
    created_at: str,
) -> SDFCellOperationResult:
    """Write an immutable result and return it only after exact SQL readback."""
    _typed_ref("run_ref", run_ref, "sdf-run:")
    operation = _operation_name(operation)
    _typed_ref("candidate_ref", candidate_ref, "sdf-candidate:")
    _typed_ref("recipient_ref", recipient_ref)
    _digest("request_digest", request_digest)
    if (
        not isinstance(idempotency_key, str)
        or not idempotency_key.startswith("sdf-idempotency:")
    ):
        raise ValueError("idempotency_key must use the SDF namespace")
    expected_key = build_sdf_cell_operation_idempotency_key(
        run_ref=run_ref,
        operation=operation,
        candidate_ref=candidate_ref,
        recipient_ref=recipient_ref,
    )
    if idempotency_key != expected_key:
        raise ValueError("idempotency_key does not match the SDF operation lineage")
    model_calls = _non_negative_int("model_calls_used", model_calls_used)
    tool_calls = _non_negative_int("tool_calls_used", tool_calls_used)
    if not isinstance(created_at, str) or not created_at.endswith("Z"):
        raise ValueError("created_at must be an explicit UTC timestamp")
    refs = tuple(_typed_ref("evidence_ref", item) for item in evidence_refs)
    if len(refs) != len(set(refs)):
        raise ValueError("evidence_refs must be unique")

    result_value = _value_to_mapping(
        operation,
        value,
        model_calls_used=model_calls,
        tool_calls_used=tool_calls,
    )
    response_digest = sdf_cell_operation_result_digest(
        operation,
        value,
        model_calls_used=model_calls,
        tool_calls_used=tool_calls,
    )
    record = _record_mapping(
        run_ref=run_ref,
        operation=operation,
        candidate_ref=candidate_ref,
        recipient_ref=recipient_ref,
        idempotency_key=idempotency_key,
        request_digest=request_digest,
        response_digest=response_digest,
        result_value=result_value,
        model_calls_used=model_calls,
        tool_calls_used=tool_calls,
        evidence_refs=refs,
        created_at=created_at,
    )
    payload_bytes = sdf_canonical_json_bytes(record)
    payload_digest = "sha256:" + sdf_canonical_mapping_digest(record)
    if "sha256:" + hashlib.sha256(payload_bytes).hexdigest() != payload_digest:
        raise SDFCellOperationPersistenceError(
            "SDF operation result canonical digest is inconsistent"
        )

    object_ref, revision_ref, context_ref = _result_refs(idempotency_key)
    metadata = {
        "run_ref": run_ref,
        "operation": operation,
        "candidate_ref": candidate_ref,
        "recipient_ref": recipient_ref,
        "idempotency_key": idempotency_key,
        "request_digest": request_digest,
        "response_digest": response_digest,
        "payload_digest": payload_digest,
    }
    object_value = ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=object_ref,
        object_kind=SDF_CELL_OPERATION_RESULT_OBJECT_KIND,
        content_schema_ref=SDF_CELL_OPERATION_RESULT_SCHEMA,
        content_digest=payload_digest,
        title=f"SDF {operation} result {_key_digest(idempotency_key)[:12]}",
        body=payload_bytes.decode("utf-8"),
        media_type="application/json",
        byte_count=len(payload_bytes),
        metadata=metadata,
    )
    object_result = await client.execute(
        "context.object.put", object_value.to_mapping()
    )
    if object_result.get("entity_ref") != object_ref:
        raise SDFCellOperationPersistenceError(
            "PostgreSQL did not confirm the SDF operation result object"
        )

    revision = ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=revision_ref,
        context_ref=context_ref,
        parent_revision_refs=(),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=object_ref,
                state="active",
            ),
        ),
        validation_status="proposed",
        significance="material",
        evidence_refs=refs,
        producer_specialist_ref="specialist:sdf",
        created_at=created_at,
        metadata=metadata,
    )
    revision_result = await client.execute(
        "context.revision.put", revision.to_mapping()
    )
    if revision_result.get("entity_ref") != revision_ref:
        raise SDFCellOperationPersistenceError(
            "PostgreSQL did not confirm the SDF operation result revision"
        )

    restored = await load_sdf_cell_operation_result_cellular(
        client,
        run_ref=run_ref,
        operation=operation,
        candidate_ref=candidate_ref,
        recipient_ref=recipient_ref,
        idempotency_key=idempotency_key,
        request_digest=request_digest,
    )
    if restored is None or (
        restored.response_digest != response_digest
        or restored.value != value
        or restored.model_calls_used != model_calls
        or restored.tool_calls_used != tool_calls
    ):
        raise SDFCellOperationPersistenceError(
            "SDF operation result failed its exact durable readback"
        )
    return restored


__all__ = (
    "SDF_CELL_OPERATION_RESULT_OBJECT_KIND",
    "SDF_CELL_OPERATION_RESULT_SCHEMA",
    "SDFCellOperationPersistenceError",
    "load_sdf_cell_operation_result_cellular",
    "persist_sdf_cell_operation_result_cellular",
)
