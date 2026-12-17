"""Strict JSON rehydration for existing specialist/laboratory request contracts.

The codec reconstructs immutable domain contracts at a cellular boundary.
It does not resolve references, authorize a visit, access SQL, schedule work,
or create a transport. Large study text is expected to arrive in a separate
DataHandle/memfd block and be inserted by the receiving component before
calling :func:`love_study_request_from_mapping`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, cast

from context.laboratory_framework_contract_0273 import (
    LABORATORY_RESOURCE_BUDGET_SCHEMA,
    LABORATORY_VISIT_RESULT_SCHEMA,
    LaboratoryResourceBudget,
    LaboratoryVisitRequest,
    LaboratoryVisitResult,
    LaboratoryVisitStatus,
)
from context.love_study_contracts_0287 import (
    LoveStudyRequest,
)
from context.specialist_laboratory_message_v2_0287 import (
    SpecialistArtifactReference,
)
from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_EXECUTION_BINDING_SCHEMA,
    SpecialistTaskExecutionBinding,
    SpecialistTaskRequest,
)


class SpecialistLaboratoryRequestCodecError(ValueError):
    """Raised when a cellular mapping cannot be rehydrated safely."""


def _mapping(value: object, field: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or any(
        not isinstance(key, str) for key in value
    ):
        raise SpecialistLaboratoryRequestCodecError(
            f"{field} must be an object with string keys"
        )
    return value


def _sequence(value: object, field: str) -> Sequence[Any]:
    if not isinstance(value, (list, tuple)):
        raise SpecialistLaboratoryRequestCodecError(
            f"{field} must be an array"
        )
    return value


def _strings(value: object, field: str) -> tuple[str, ...]:
    values = _sequence(value, field)
    if any(not isinstance(item, str) for item in values):
        raise SpecialistLaboratoryRequestCodecError(
            f"{field} must contain only strings"
        )
    return tuple(values)


def _required_string(raw: Mapping[str, Any], field: str) -> str:
    value = raw.get(field)
    if not isinstance(value, str):
        raise SpecialistLaboratoryRequestCodecError(
            f"{field} must be a string"
        )
    return value


def _metadata_pairs(value: object, field: str) -> tuple[tuple[str, str], ...]:
    raw = _mapping(value, field)
    if any(not isinstance(item, str) for item in raw.values()):
        raise SpecialistLaboratoryRequestCodecError(
            f"{field} values must be strings"
        )
    return tuple(sorted(raw.items()))


def laboratory_visit_request_from_mapping(
    value: object,
) -> LaboratoryVisitRequest:
    """Rebuild and revalidate a serialized laboratory visit request."""
    raw = _mapping(value, "laboratory visit request")
    budget_raw = _mapping(raw.get("resource_budget"), "resource_budget")
    if budget_raw.get("schema") != LABORATORY_RESOURCE_BUDGET_SCHEMA:
        raise SpecialistLaboratoryRequestCodecError(
            "unsupported laboratory resource budget schema"
        )
    try:
        budget = LaboratoryResourceBudget(
            schema=budget_raw["schema"],
            max_duration_ms=budget_raw["max_duration_ms"],
            max_output_chars=budget_raw["max_output_chars"],
            max_context_refs=budget_raw["max_context_refs"],
            max_evidence_refs=budget_raw["max_evidence_refs"],
            max_followup_requests=budget_raw["max_followup_requests"],
            max_specialist_messages=budget_raw["max_specialist_messages"],
            max_external_calls=budget_raw["max_external_calls"],
            allow_network=budget_raw["allow_network"],
        )
        return LaboratoryVisitRequest(
            schema=_required_string(raw, "schema"),
            visit_ref=_required_string(raw, "visit_ref"),
            laboratory_ref=_required_string(raw, "laboratory_ref"),
            specialist_ref=_required_string(raw, "specialist_ref"),
            objective_ref=_required_string(raw, "objective_ref"),
            source_candidate_ref=_required_string(raw, "source_candidate_ref"),
            context_generation=raw["context_generation"],
            input_contract_ref=_required_string(raw, "input_contract_ref"),
            expected_output_contract_ref=_required_string(
                raw, "expected_output_contract_ref"
            ),
            resource_budget=budget,
            return_route_ref=_required_string(raw, "return_route_ref"),
            context_refs=_strings(raw.get("context_refs", []), "context_refs"),
            evidence_refs=_strings(raw.get("evidence_refs", []), "evidence_refs"),
            origin_laboratory_ref=raw.get("origin_laboratory_ref"),
            target_laboratory_ref=raw.get("target_laboratory_ref"),
            conversation_ref=raw.get("conversation_ref"),
            parent_visit_ref=raw.get("parent_visit_ref"),
            metadata=_metadata_pairs(raw.get("metadata", {}), "metadata"),
        )
    except (KeyError, TypeError) as exc:
        raise SpecialistLaboratoryRequestCodecError(
            f"invalid laboratory visit request: {exc}"
        ) from exc


def laboratory_visit_result_from_mapping(
    value: object,
) -> LaboratoryVisitResult:
    """Rebuild and revalidate a serialized laboratory visit result."""
    raw = _mapping(value, "laboratory visit result")
    machine_result = _mapping(raw.get("machine_result"), "machine_result")
    status = raw.get("status")
    allowed_statuses = {
        "completed",
        "needs_context",
        "needs_specialist",
        "rejected",
        "failed",
        "cancelled",
    }
    if not isinstance(status, str) or status not in allowed_statuses:
        raise SpecialistLaboratoryRequestCodecError(
            "status must be a supported laboratory visit status"
        )
    confidence = raw.get("confidence")
    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
    ):
        raise SpecialistLaboratoryRequestCodecError(
            "confidence must be a number"
        )
    for optional_ref in ("conversation_ref", "parent_visit_ref"):
        candidate = raw.get(optional_ref)
        if candidate is not None and not isinstance(candidate, str):
            raise SpecialistLaboratoryRequestCodecError(
                f"{optional_ref} must be a string or null"
            )
    try:
        return LaboratoryVisitResult(
            schema=_required_string(raw, "schema"),
            visit_ref=_required_string(raw, "visit_ref"),
            laboratory_ref=_required_string(raw, "laboratory_ref"),
            specialist_ref=_required_string(raw, "specialist_ref"),
            status=cast(LaboratoryVisitStatus, status),
            output_contract_ref=_required_string(raw, "output_contract_ref"),
            machine_result=machine_result,
            human_representation=_required_string(raw, "human_representation"),
            confidence=float(confidence),
            evidence_refs=_strings(raw.get("evidence_refs", []), "evidence_refs"),
            assumptions=_strings(raw.get("assumptions", []), "assumptions"),
            requested_context_refs=_strings(
                raw.get("requested_context_refs", []), "requested_context_refs"
            ),
            requested_specialist_refs=_strings(
                raw.get("requested_specialist_refs", []),
                "requested_specialist_refs",
            ),
            requested_laboratory_refs=_strings(
                raw.get("requested_laboratory_refs", []),
                "requested_laboratory_refs",
            ),
            followup_request_refs=_strings(
                raw.get("followup_request_refs", []), "followup_request_refs"
            ),
            provenance_refs=_strings(raw.get("provenance_refs", []), "provenance_refs"),
            conversation_ref=raw.get("conversation_ref"),
            parent_visit_ref=raw.get("parent_visit_ref"),
        )
    except (KeyError, TypeError) as exc:
        raise SpecialistLaboratoryRequestCodecError(
            f"invalid laboratory visit result: {exc}"
        ) from exc


def love_study_request_from_mapping(
    value: object,
    *,
    subject_text: str,
) -> LoveStudyRequest:
    """Rebuild study metadata with text supplied separately from its JSON envelope."""
    raw = _mapping(value, "love study request")
    if "subject_text" in raw:
        raise SpecialistLaboratoryRequestCodecError(
            "subject_text must be transported separately from the JSON mapping"
        )
    if not isinstance(subject_text, str):
        raise SpecialistLaboratoryRequestCodecError(
            "subject_text must be supplied as a separate string"
        )
    try:
        return LoveStudyRequest(
            schema=_required_string(raw, "schema"),
            study_ref=_required_string(raw, "study_ref"),
            source_issue_ref=_required_string(raw, "source_issue_ref"),
            objective=_required_string(raw, "objective"),
            subject_text=subject_text,
            constraints=_strings(raw.get("constraints"), "constraints"),
            success_criteria=_strings(
                raw.get("success_criteria"), "success_criteria"
            ),
            context_refs=_strings(raw.get("context_refs", []), "context_refs"),
            evidence_refs=_strings(raw.get("evidence_refs", []), "evidence_refs"),
            requested_specialist_refs=_strings(
                raw.get("requested_specialist_refs"),
                "requested_specialist_refs",
            ),
            language=_required_string(raw, "language"),
            synthesis_policy=_required_string(raw, "synthesis_policy"),
            metadata=_mapping(raw.get("metadata", {}), "metadata"),
        )
    except (KeyError, TypeError) as exc:
        raise SpecialistLaboratoryRequestCodecError(
            f"invalid love study request: {exc}"
        ) from exc


def specialist_task_request_from_mapping(
    value: object,
) -> SpecialistTaskRequest:
    """Rebuild a task contract including its nested artifact/backend references."""
    raw = _mapping(value, "specialist task request")
    artifact_values = _sequence(
        raw.get("input_artifact_refs", []),
        "input_artifact_refs",
    )
    artifacts: list[SpecialistArtifactReference] = []
    for index, item in enumerate(artifact_values):
        artifact = _mapping(item, f"input_artifact_refs[{index}]")
        try:
            artifacts.append(
                SpecialistArtifactReference(
                    schema=_required_string(artifact, "schema"),
                    artifact_ref=_required_string(artifact, "artifact_ref"),
                    artifact_schema=_required_string(artifact, "artifact_schema"),
                    producer_ref=_required_string(artifact, "producer_ref"),
                    storage_ref=_required_string(artifact, "storage_ref"),
                    content_sha256=_required_string(artifact, "content_sha256"),
                    media_type=_required_string(artifact, "media_type"),
                    byte_count=artifact["byte_count"],
                    producer_visit_ref=artifact.get("producer_visit_ref"),
                    evidence_refs=_strings(
                        artifact.get("evidence_refs", []),
                        f"input_artifact_refs[{index}].evidence_refs",
                    ),
                    provenance_refs=_strings(
                        artifact.get("provenance_refs", []),
                        f"input_artifact_refs[{index}].provenance_refs",
                    ),
                )
            )
        except (KeyError, TypeError) as exc:
            raise SpecialistLaboratoryRequestCodecError(
                f"invalid input artifact reference: {exc}"
            ) from exc

    binding_value = raw.get("execution_binding")
    binding = None
    if binding_value is not None:
        binding_raw = _mapping(binding_value, "execution_binding")
        if binding_raw.get("schema") != SPECIALIST_TASK_EXECUTION_BINDING_SCHEMA:
            raise SpecialistLaboratoryRequestCodecError(
                "unsupported specialist execution binding schema"
            )
        try:
            binding = SpecialistTaskExecutionBinding(
                schema=binding_raw["schema"],
                backend_ref=binding_raw["backend_ref"],
                operation=binding_raw["operation"],
                runtime_contract_ref=binding_raw["runtime_contract_ref"],
                model_ref=binding_raw.get("model_ref"),
                tokenizer_ref=binding_raw.get("tokenizer_ref"),
                model_sha256=binding_raw.get("model_sha256"),
                device_refs=_strings(
                    binding_raw.get("device_refs", []), "device_refs"
                ),
                parameters=_mapping(
                    binding_raw.get("parameters", {}), "parameters"
                ),
            )
        except (KeyError, TypeError) as exc:
            raise SpecialistLaboratoryRequestCodecError(
                f"invalid specialist execution binding: {exc}"
            ) from exc

    try:
        return SpecialistTaskRequest(
            schema=_required_string(raw, "schema"),
            task_ref=_required_string(raw, "task_ref"),
            plan_ref=_required_string(raw, "plan_ref"),
            mission_ref=_required_string(raw, "mission_ref"),
            specialist_ref=_required_string(raw, "specialist_ref"),
            task_type_ref=_required_string(raw, "task_type_ref"),
            capability=_required_string(raw, "capability"),
            objective=_required_string(raw, "objective"),
            input_contract_ref=_required_string(raw, "input_contract_ref"),
            expected_output_contract_ref=_required_string(
                raw, "expected_output_contract_ref"
            ),
            conversation_ref=_required_string(raw, "conversation_ref"),
            return_route_ref=_required_string(raw, "return_route_ref"),
            constraints=_strings(raw.get("constraints"), "constraints"),
            success_criteria=_strings(
                raw.get("success_criteria"), "success_criteria"
            ),
            context_refs=_strings(raw.get("context_refs", []), "context_refs"),
            evidence_refs=_strings(raw.get("evidence_refs", []), "evidence_refs"),
            input_artifact_refs=tuple(artifacts),
            priority=raw.get("priority", 100),
            idempotency_key=_required_string(raw, "idempotency_key"),
            execution_binding=binding,
            metadata=_mapping(raw.get("metadata", {}), "metadata"),
        )
    except (KeyError, TypeError) as exc:
        raise SpecialistLaboratoryRequestCodecError(
            f"invalid specialist task request: {exc}"
        ) from exc


__all__ = [
    "SpecialistLaboratoryRequestCodecError",
    "laboratory_visit_request_from_mapping",
    "laboratory_visit_result_from_mapping",
    "love_study_request_from_mapping",
    "specialist_task_request_from_mapping",
]
