"""Canonical, reversible mappings for SDF run identity and recovery contracts."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

from contracts.sdf_specialist_codec import (
    sdf_candidate_assessment_from_mapping,
    sdf_candidate_assessment_to_mapping,
    sdf_consultation_from_mapping,
    sdf_consultation_to_mapping,
    sdf_plan_candidate_from_mapping,
    sdf_plan_candidate_to_mapping,
    sdf_search_budget_from_mapping,
    sdf_search_budget_to_mapping,
)
from contracts.sdf_specialist_recovery import (
    SDF_SEARCH_CHECKPOINT_SCHEMA_V1,
    SDFGatewayOperationReceipt,
    SDFIntakeRunIdentity,
    SDFRunIdentity,
    SDFSearchCheckpoint,
)


def _mapping(
    value: object,
    *,
    name: str,
    keys: frozenset[str],
    optional_keys: frozenset[str] = frozenset(),
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise TypeError(f"{name} must be a mapping")
    actual = frozenset(value)
    missing = keys - actual - optional_keys
    unexpected = actual - keys - optional_keys
    if missing or unexpected:
        details = []
        if missing:
            details.append(f"missing={sorted(missing)}")
        if unexpected:
            details.append(f"unexpected={sorted(str(item) for item in unexpected)}")
        raise ValueError(f"{name} has non-canonical fields: {', '.join(details)}")
    if not all(isinstance(key, str) for key in value):
        raise TypeError(f"{name} keys must be strings")
    return value


def _sequence(value: object, *, name: str) -> tuple[Any, ...]:
    if not isinstance(value, Sequence) or isinstance(
        value, (str, bytes, bytearray)
    ):
        raise TypeError(f"{name} must be a sequence")
    return tuple(value)


def sdf_canonical_json_bytes(value: Mapping[str, object]) -> bytes:
    """Encode a mapping as deterministic UTF-8 JSON with finite numbers only."""
    if not isinstance(value, Mapping):
        raise TypeError("value must be a mapping")
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def sdf_canonical_mapping_digest(value: Mapping[str, object]) -> str:
    """Return SHA-256 over the canonical UTF-8 JSON representation."""
    return hashlib.sha256(sdf_canonical_json_bytes(value)).hexdigest()


def sdf_run_identity_to_mapping(
    value: SDFRunIdentity | SDFIntakeRunIdentity,
) -> dict[str, object]:
    if isinstance(value, SDFIntakeRunIdentity):
        return {
            "schema": value.schema,
            "run_ref": value.run_ref,
            "intake_ref": value.intake_ref,
            "intake_revision_ref": value.intake_revision_ref,
            "authoritative_request_ref": value.authoritative_request_ref,
            "authoritative_request_digest": value.authoritative_request_digest,
            "work_package_ref": value.work_package_ref,
            "source_proposal_ref": value.source_proposal_ref,
            "provenance_root_digest": value.provenance_root_digest,
            "scientist_ref": value.scientist_ref,
        }
    if not isinstance(value, SDFRunIdentity):
        raise TypeError("value must be an SDF run identity")
    return {
        "schema": value.schema,
        "run_ref": value.run_ref,
        "scheduler_command_ref": value.scheduler_command_ref,
        "work_package_ref": value.work_package_ref,
        "source_proposal_ref": value.source_proposal_ref,
        "provenance_root_digest": value.provenance_root_digest,
        "scientist_ref": value.scientist_ref,
    }


def sdf_run_identity_from_mapping(
    value: Mapping[str, Any],
) -> SDFRunIdentity | SDFIntakeRunIdentity:
    if not isinstance(value, Mapping):
        raise TypeError("SDF run identity must be a mapping")
    if value.get("schema") == "missipy.research.sdf_intake_run_identity.v1":
        keys = frozenset({
            "schema", "run_ref", "intake_ref", "intake_revision_ref",
            "authoritative_request_ref", "authoritative_request_digest",
            "work_package_ref", "source_proposal_ref", "provenance_root_digest",
            "scientist_ref",
        })
        item = _mapping(value, name="SDF intake run identity", keys=keys)
        restored: SDFRunIdentity | SDFIntakeRunIdentity = SDFIntakeRunIdentity(
            schema=item["schema"],
            run_ref=item["run_ref"],
            intake_ref=item["intake_ref"],
            intake_revision_ref=item["intake_revision_ref"],
            authoritative_request_ref=item["authoritative_request_ref"],
            authoritative_request_digest=item["authoritative_request_digest"],
            work_package_ref=item["work_package_ref"],
            source_proposal_ref=item["source_proposal_ref"],
            provenance_root_digest=item["provenance_root_digest"],
            scientist_ref=item["scientist_ref"],
        )
    else:
        keys = frozenset({
            "schema", "run_ref", "scheduler_command_ref", "work_package_ref",
            "source_proposal_ref", "provenance_root_digest", "scientist_ref",
        })
        item = _mapping(value, name="SDF run identity", keys=keys)
        restored = SDFRunIdentity(
            schema=item["schema"],
            run_ref=item["run_ref"],
            scheduler_command_ref=item["scheduler_command_ref"],
            work_package_ref=item["work_package_ref"],
            source_proposal_ref=item["source_proposal_ref"],
            provenance_root_digest=item["provenance_root_digest"],
            scientist_ref=item["scientist_ref"],
        )
    if sdf_run_identity_to_mapping(restored) != dict(item):
        raise ValueError("SDF run identity mapping is not canonical")
    return restored


def sdf_gateway_operation_receipt_to_mapping(
    value: SDFGatewayOperationReceipt,
) -> dict[str, object]:
    if not isinstance(value, SDFGatewayOperationReceipt):
        raise TypeError("value must be SDFGatewayOperationReceipt")
    return {
        "schema": value.schema,
        "idempotency_key": value.idempotency_key,
        "run_ref": value.run_ref,
        "operation": value.operation,
        "candidate_ref": value.candidate_ref,
        "recipient_ref": value.recipient_ref,
        "request_digest": value.request_digest,
        "state": value.state,
        "gateway_receipt_ref": value.gateway_receipt_ref,
        "response_digest": value.response_digest,
        "result_refs": list(value.result_refs),
        "model_calls_used": value.model_calls_used,
        "consultations_used": value.consultations_used,
        "tool_calls_used": value.tool_calls_used,
    }


def sdf_gateway_operation_receipt_from_mapping(
    value: Mapping[str, Any],
) -> SDFGatewayOperationReceipt:
    keys = frozenset(
        {
            "schema",
            "idempotency_key",
            "run_ref",
            "operation",
            "candidate_ref",
            "recipient_ref",
            "request_digest",
            "state",
            "gateway_receipt_ref",
            "response_digest",
            "result_refs",
            "model_calls_used",
            "consultations_used",
            "tool_calls_used",
        }
    )
    item = _mapping(value, name="SDF gateway operation receipt", keys=keys)
    restored = SDFGatewayOperationReceipt(
        schema=item["schema"],
        idempotency_key=item["idempotency_key"],
        run_ref=item["run_ref"],
        operation=item["operation"],
        candidate_ref=item["candidate_ref"],
        recipient_ref=item["recipient_ref"],
        request_digest=item["request_digest"],
        state=item["state"],
        gateway_receipt_ref=item["gateway_receipt_ref"],
        response_digest=item["response_digest"],
        result_refs=_sequence(item["result_refs"], name="result_refs"),
        model_calls_used=item["model_calls_used"],
        consultations_used=item["consultations_used"],
        tool_calls_used=item["tool_calls_used"],
    )
    if sdf_gateway_operation_receipt_to_mapping(restored) != dict(item):
        raise ValueError("SDF gateway operation receipt mapping is not canonical")
    return restored


def sdf_search_checkpoint_to_mapping(
    value: SDFSearchCheckpoint,
) -> dict[str, object]:
    if not isinstance(value, SDFSearchCheckpoint):
        raise TypeError("value must be SDFSearchCheckpoint")
    return {
        "schema": value.schema,
        "checkpoint_ref": value.checkpoint_ref,
        "run_identity": sdf_run_identity_to_mapping(value.run_identity),
        "sequence": value.sequence,
        "previous_checkpoint_ref": value.previous_checkpoint_ref,
        "previous_revision_ref": value.previous_revision_ref,
        "algorithm_version": value.algorithm_version,
        "budget": sdf_search_budget_to_mapping(value.budget),
        "budget_digest": value.budget_digest,
        "stage": value.stage,
        "frontier_candidate_refs": list(value.frontier_candidate_refs),
        "candidates": [
            sdf_plan_candidate_to_mapping(item) for item in value.candidates
        ],
        "completed_candidate_refs": list(value.completed_candidate_refs),
        "consultations": [
            sdf_consultation_to_mapping(item) for item in value.consultations
        ],
        "assessments": [
            sdf_candidate_assessment_to_mapping(item)
            for item in value.assessments
        ],
        "operation_receipts": [
            sdf_gateway_operation_receipt_to_mapping(item)
            for item in value.operation_receipts
        ],
        "model_calls_used": value.model_calls_used,
        "consultations_used": value.consultations_used,
        "tool_calls_used": value.tool_calls_used,
        "active_candidate_ref": value.active_candidate_ref,
        "final_report_ref": value.final_report_ref,
        "stop_reason": value.stop_reason,
        "started_at": value.started_at,
        "finished_at": value.finished_at,
    }


def sdf_search_checkpoint_from_mapping(
    value: Mapping[str, Any],
) -> SDFSearchCheckpoint:
    keys = frozenset(
        {
            "schema",
            "checkpoint_ref",
            "run_identity",
            "sequence",
            "previous_checkpoint_ref",
            "previous_revision_ref",
            "algorithm_version",
            "budget",
            "budget_digest",
            "stage",
            "frontier_candidate_refs",
            "candidates",
            "completed_candidate_refs",
            "consultations",
            "assessments",
            "operation_receipts",
            "model_calls_used",
            "consultations_used",
            "tool_calls_used",
            "active_candidate_ref",
            "final_report_ref",
            "stop_reason",
        }
    )
    item = _mapping(
        value,
        name="SDF search checkpoint",
        keys=keys,
        optional_keys=frozenset({"started_at", "finished_at"}),
    )
    restored = SDFSearchCheckpoint(
        schema=item["schema"],
        checkpoint_ref=item["checkpoint_ref"],
        run_identity=sdf_run_identity_from_mapping(item["run_identity"]),
        sequence=item["sequence"],
        previous_checkpoint_ref=item["previous_checkpoint_ref"],
        previous_revision_ref=item["previous_revision_ref"],
        algorithm_version=item["algorithm_version"],
        budget=sdf_search_budget_from_mapping(item["budget"]),
        budget_digest=item["budget_digest"],
        stage=item["stage"],
        frontier_candidate_refs=_sequence(
            item["frontier_candidate_refs"], name="frontier_candidate_refs"
        ),
        candidates=tuple(
            sdf_plan_candidate_from_mapping(candidate)
            for candidate in _sequence(item["candidates"], name="candidates")
        ),
        completed_candidate_refs=_sequence(
            item["completed_candidate_refs"], name="completed_candidate_refs"
        ),
        consultations=tuple(
            sdf_consultation_from_mapping(consultation)
            for consultation in _sequence(item["consultations"], name="consultations")
        ),
        assessments=tuple(
            sdf_candidate_assessment_from_mapping(assessment)
            for assessment in _sequence(item["assessments"], name="assessments")
        ),
        operation_receipts=tuple(
            sdf_gateway_operation_receipt_from_mapping(receipt)
            for receipt in _sequence(
                item["operation_receipts"], name="operation_receipts"
            )
        ),
        model_calls_used=item["model_calls_used"],
        consultations_used=item["consultations_used"],
        tool_calls_used=item["tool_calls_used"],
        active_candidate_ref=item["active_candidate_ref"],
        final_report_ref=item["final_report_ref"],
        stop_reason=item["stop_reason"],
        started_at=item.get("started_at"),
        finished_at=item.get("finished_at"),
    )
    if (
        item.get("schema") != SDF_SEARCH_CHECKPOINT_SCHEMA_V1
        and sdf_search_checkpoint_to_mapping(restored) != dict(item)
    ):
        raise ValueError("SDF search checkpoint mapping is not canonical")
    return restored


__all__ = (
    "sdf_canonical_json_bytes",
    "sdf_canonical_mapping_digest",
    "sdf_gateway_operation_receipt_from_mapping",
    "sdf_gateway_operation_receipt_to_mapping",
    "sdf_run_identity_from_mapping",
    "sdf_run_identity_to_mapping",
    "sdf_search_checkpoint_from_mapping",
    "sdf_search_checkpoint_to_mapping",
)
