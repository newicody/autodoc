"""Durable, replay-safe intent and result records for the first SDF LLM call."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol

from context.context_revision_sql_authority_0287 import (
    CONTEXT_AUTHORITY_OBJECT_SCHEMA,
    CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    ContextAuthorityObject,
    ContextRevision,
    ContextRevisionMembership,
)
from context.sdf_intake_invocation_persistence_0301 import (
    load_sdf_intake_invocation_cellular,
)
from contracts.sdf_initial_analysis_0307 import (
    SDFInitialAnalysisContractError,
    sdf_initial_analysis_from_json,
    sdf_initial_analysis_from_mapping,
)
from contracts.sdf_intake_invocation_0301 import SDFIntakeInvocationRequest

SDF_INITIAL_ANALYSIS_INTENT_SCHEMA = (
    "missipy.research.sdf_initial_analysis_intent.v1"
)
SDF_INITIAL_ANALYSIS_RECORD_SCHEMA = (
    "missipy.research.sdf_initial_analysis_record.v1"
)
SDF_INITIAL_ANALYSIS_INTENT_KIND = "sdf_initial_analysis_intent"
SDF_INITIAL_ANALYSIS_RESULT_KIND = "sdf_initial_analysis_result"


class SDFInitialAnalysisPersistenceError(RuntimeError):
    """Raised when an initial-analysis operation cannot be verified durably."""


class SDFInitialAnalysisCellClient(Protocol):
    @property
    def supports_artifact_streams(self) -> bool: ...

    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        *,
        data_handles: tuple[Any, ...] = (),
    ) -> dict[str, Any]: ...


@dataclass(frozen=True, slots=True)
class SDFInitialAnalysisIntent:
    """Immutable authorization-free record of the one permitted LLM call."""

    invocation_ref: str
    request_ref: str
    model_ref: str
    model_component_ref: str
    qualification: str
    prompt_digest: str
    timeout_seconds: float
    created_at: str
    memory_recall_status: Literal[
        "not_configured", "unavailable", "empty", "recalled", "omitted_prompt_limit"
    ] = "not_configured"
    memory_source_refs: tuple[str, ...] = ()
    memory_recall_error_type: str | None = None
    schema: str = SDF_INITIAL_ANALYSIS_INTENT_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != SDF_INITIAL_ANALYSIS_INTENT_SCHEMA:
            raise SDFInitialAnalysisPersistenceError(
                "unsupported SDF initial-analysis intent schema"
            )
        _typed_ref("invocation_ref", self.invocation_ref, "sdf-intake-invocation:")
        _typed_ref("request_ref", self.request_ref, "llm-request:")
        _typed_ref("model_ref", self.model_ref, "model:")
        _typed_ref("model_component_ref", self.model_component_ref, "component:")
        if self.qualification not in {"experimental", "qualified"}:
            raise SDFInitialAnalysisPersistenceError(
                "LLM qualification must be experimental or qualified"
            )
        _digest_value("prompt_digest", self.prompt_digest)
        if (
            isinstance(self.timeout_seconds, bool)
            or not isinstance(self.timeout_seconds, (int, float))
            or not math.isfinite(self.timeout_seconds)
            or self.timeout_seconds <= 0
        ):
            raise SDFInitialAnalysisPersistenceError(
                "timeout_seconds must be finite and positive"
            )
        _utc_timestamp(self.created_at)
        if self.memory_recall_status not in {
            "not_configured",
            "unavailable",
            "empty",
            "recalled",
            "omitted_prompt_limit",
        }:
            raise SDFInitialAnalysisPersistenceError(
                "unknown initial-analysis memory-recall status"
            )
        source_refs = tuple(self.memory_source_refs)
        if len(set(source_refs)) != len(source_refs) or any(
            not isinstance(ref, str)
            or not ref.startswith("sdf-memory-passage:")
            or any(character.isspace() for character in ref)
            for ref in source_refs
        ):
            raise SDFInitialAnalysisPersistenceError(
                "memory_source_refs must be unique SDF passage references"
            )
        object.__setattr__(self, "memory_source_refs", source_refs)
        if self.memory_recall_status == "recalled" and not source_refs:
            raise SDFInitialAnalysisPersistenceError(
                "recalled memory status requires at least one source reference"
            )
        if self.memory_recall_status != "recalled" and source_refs:
            raise SDFInitialAnalysisPersistenceError(
                "memory source refs require recalled status"
            )
        if (
            self.memory_recall_status == "unavailable"
            and (
                not isinstance(self.memory_recall_error_type, str)
                or not self.memory_recall_error_type.strip()
            )
        ) or (
            self.memory_recall_status != "unavailable"
            and self.memory_recall_error_type is not None
        ):
            raise SDFInitialAnalysisPersistenceError(
                "memory recall error type must match an unavailable status"
            )

    @property
    def suffix(self) -> str:
        return self.invocation_ref.removeprefix("sdf-intake-invocation:")

    @property
    def intent_ref(self) -> str:
        return f"sdf-initial-analysis-intent:{self.suffix}"

    @property
    def object_ref(self) -> str:
        return f"sdf-initial-analysis-intent-object:{self.suffix}"

    @property
    def result_object_ref(self) -> str:
        return f"sdf-initial-analysis-result:{self.suffix}"

    @property
    def context_ref(self) -> str:
        return f"context:sdf-initial-analysis-{self.suffix}"

    @property
    def intent_revision_ref(self) -> str:
        return f"context-revision:sdf-initial-analysis-{self.suffix}:1"

    @property
    def result_revision_ref(self) -> str:
        return f"context-revision:sdf-initial-analysis-{self.suffix}:2"

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "invocation_ref": self.invocation_ref,
            "intent_ref": self.intent_ref,
            "request_ref": self.request_ref,
            "model_ref": self.model_ref,
            "model_component_ref": self.model_component_ref,
            "qualification": self.qualification,
            "prompt_digest": self.prompt_digest,
            "timeout_seconds": float(self.timeout_seconds),
            "memory_recall_status": self.memory_recall_status,
            "memory_source_refs": list(self.memory_source_refs),
            "memory_recall_error_type": self.memory_recall_error_type,
            "call_count": 1,
            "created_at": self.created_at,
            "scheduler_authorization_granted": False,
        }


@dataclass(frozen=True, slots=True)
class SDFInitialAnalysisResult:
    """Persisted outcome; indeterminate calls are never silently retried."""

    intent_ref: str
    outcome: Literal["valid", "invalid", "indeterminate"]
    observed_at: str
    raw_output: str | None
    analysis: Mapping[str, Any] | None
    validation_error: str | None
    error_type: str | None
    backend: str | None
    model_revision: str | None
    qualification: str
    schema: str = SDF_INITIAL_ANALYSIS_RECORD_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != SDF_INITIAL_ANALYSIS_RECORD_SCHEMA:
            raise SDFInitialAnalysisPersistenceError(
                "unsupported SDF initial-analysis result schema"
            )
        _typed_ref("intent_ref", self.intent_ref, "sdf-initial-analysis-intent:")
        if self.outcome not in {"valid", "invalid", "indeterminate"}:
            raise SDFInitialAnalysisPersistenceError(
                "unknown SDF initial-analysis outcome"
            )
        _utc_timestamp(self.observed_at)
        if self.qualification not in {"experimental", "qualified"}:
            raise SDFInitialAnalysisPersistenceError(
                "result qualification must be experimental or qualified"
            )
        if self.backend is not None and (
            not isinstance(self.backend, str) or not self.backend.strip()
        ):
            raise SDFInitialAnalysisPersistenceError(
                "backend must be non-empty text or None"
            )
        if self.model_revision is not None and (
            not isinstance(self.model_revision, str) or not self.model_revision.strip()
        ):
            raise SDFInitialAnalysisPersistenceError(
                "model_revision must be non-empty text or None"
            )
        if self.outcome == "valid":
            if (
                not isinstance(self.raw_output, str)
                or self.analysis is None
                or self.validation_error is not None
                or self.error_type is not None
            ):
                raise SDFInitialAnalysisPersistenceError(
                    "valid outcomes require raw output and typed analysis only"
                )
            try:
                typed = sdf_initial_analysis_from_mapping(self.analysis)
                raw_analysis = sdf_initial_analysis_from_json(self.raw_output)
            except (TypeError, ValueError) as exc:
                raise SDFInitialAnalysisPersistenceError(
                    "valid outcome contains an invalid analysis or raw output"
                ) from exc
            if raw_analysis.to_mapping() != typed.to_mapping():
                raise SDFInitialAnalysisPersistenceError(
                    "parsed analysis differs from the persisted raw LLM output"
                )
            object.__setattr__(self, "analysis", typed.to_mapping())
        elif self.outcome == "invalid":
            if (
                not isinstance(self.raw_output, str)
                or self.analysis is not None
                or not isinstance(self.validation_error, str)
                or not self.validation_error.strip()
                or self.error_type is not None
            ):
                raise SDFInitialAnalysisPersistenceError(
                    "invalid outcomes require raw output and a validation error"
                )
            try:
                sdf_initial_analysis_from_json(self.raw_output)
            except SDFInitialAnalysisContractError:
                pass
            else:
                raise SDFInitialAnalysisPersistenceError(
                    "invalid outcome contains a valid structured analysis"
                )
        elif (
            self.raw_output is not None
            or self.analysis is not None
            or self.validation_error is not None
            or not isinstance(self.error_type, str)
            or not self.error_type.strip()
        ):
            raise SDFInitialAnalysisPersistenceError(
                "indeterminate outcomes require an error type and no output"
            )
        if self.raw_output is not None and len(self.raw_output) > 65536:
            raise SDFInitialAnalysisPersistenceError(
                "raw LLM output exceeds 65536 characters"
            )

    @property
    def output_digest(self) -> str | None:
        if self.raw_output is None:
            return None
        return _sha256(self.raw_output.encode("utf-8"))

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "intent_ref": self.intent_ref,
            "outcome": self.outcome,
            "observed_at": self.observed_at,
            "raw_output": self.raw_output,
            "output_digest": self.output_digest,
            "analysis": (
                dict(self.analysis) if self.analysis is not None else None
            ),
            "validation_error": self.validation_error,
            "error_type": self.error_type,
            "backend": self.backend,
            "model_revision": self.model_revision,
            "qualification": self.qualification,
            "proposal_only": True,
            "execution_authorized": False,
            "scheduler_authorization_granted": False,
        }


@dataclass(frozen=True, slots=True)
class SDFInitialAnalysisPersistenceReceipt:
    invocation_ref: str
    intent_ref: str
    revision_ref: str
    record_kind: Literal["intent", "result"]
    readback_verified: bool
    replayed: bool

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.sdf_initial_analysis_persistence_receipt.v1",
            "invocation_ref": self.invocation_ref,
            "intent_ref": self.intent_ref,
            "revision_ref": self.revision_ref,
            "record_kind": self.record_kind,
            "readback_verified": self.readback_verified,
            "replayed": self.replayed,
            "scheduler_authorization_granted": False,
        }


async def persist_sdf_initial_analysis_intent_cellular(
    client: SDFInitialAnalysisCellClient,
    request: SDFIntakeInvocationRequest,
    intent: SDFInitialAnalysisIntent,
) -> SDFInitialAnalysisPersistenceReceipt:
    """Persist and reread the call intent before any model request is sent."""
    _require_client(client)
    if not isinstance(request, SDFIntakeInvocationRequest):
        raise TypeError("request must be SDFIntakeInvocationRequest")
    if not isinstance(intent, SDFInitialAnalysisIntent):
        raise TypeError("intent must be SDFInitialAnalysisIntent")
    if intent.invocation_ref != request.invocation_ref:
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis intent belongs to another invocation"
        )
    if await load_sdf_intake_invocation_cellular(
        client, request.invocation_ref
    ) != request:
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis intent is not anchored to the durable invocation"
        )

    expected_object = _intent_object(intent).to_mapping()
    expected_revision = _intent_revision(request, intent).to_mapping()
    existing_object, existing_revision = await _get_object_and_revision(
        client, intent.object_ref, intent.intent_revision_ref
    )
    _assert_same_or_absent(existing_object, expected_object, "intent object")
    _assert_same_or_absent(existing_revision, expected_revision, "intent revision")
    replayed = isinstance(existing_revision, Mapping)
    if not replayed:
        if existing_object is None:
            written_object = await client.execute(
                "context.object.put", expected_object
            )
            if written_object.get("entity_ref") != intent.object_ref:
                raise SDFInitialAnalysisPersistenceError(
                    "PostgreSQL did not confirm the initial-analysis intent object"
                )
        written_revision = await client.execute(
            "context.revision.put", expected_revision
        )
        if written_revision.get("entity_ref") != intent.intent_revision_ref:
            raise SDFInitialAnalysisPersistenceError(
                "PostgreSQL did not confirm the initial-analysis intent revision"
            )
    await _verify_bundle(
        client,
        intent.intent_revision_ref,
        expected_revision,
        {intent.object_ref: expected_object},
    )
    return SDFInitialAnalysisPersistenceReceipt(
        request.invocation_ref,
        intent.intent_ref,
        intent.intent_revision_ref,
        "intent",
        True,
        replayed,
    )


async def load_sdf_initial_analysis_intent_cellular(
    client: SDFInitialAnalysisCellClient,
    request: SDFIntakeInvocationRequest,
) -> SDFInitialAnalysisIntent | None:
    """Load the call intent, distinguishing absence from an incomplete result."""
    _require_client(client)
    suffix = request.suffix
    revision_ref = f"context-revision:sdf-initial-analysis-{suffix}:1"
    revision = (
        await client.execute("context.revision.get", {"revision_ref": revision_ref})
    ).get("revision")
    if revision is None:
        return None
    bundle = await client.execute(
        "context.revision.bundle.read", {"revision_ref": revision_ref}
    )
    raw_revision = bundle.get("revision")
    raw_objects = bundle.get("objects")
    if not isinstance(raw_revision, Mapping) or not isinstance(raw_objects, list):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis intent bundle is malformed"
        )
    if len(raw_objects) != 1 or not isinstance(raw_objects[0], Mapping):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis intent object is missing or ambiguous"
        )
    body = raw_objects[0].get("body")
    if not isinstance(body, str):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis intent body is missing"
        )
    mapping = _parse_canonical_json(body, "initial-analysis intent")
    intent = _intent_from_mapping(mapping)
    expected_object = _intent_object(intent).to_mapping()
    expected_revision = _intent_revision(request, intent).to_mapping()
    if intent.invocation_ref != request.invocation_ref:
        raise SDFInitialAnalysisPersistenceError(
            "persisted initial-analysis intent belongs to another invocation"
        )
    await _verify_bundle(
        client,
        revision_ref,
        expected_revision,
        {intent.object_ref: expected_object},
    )
    return intent


async def persist_sdf_initial_analysis_result_cellular(
    client: SDFInitialAnalysisCellClient,
    request: SDFIntakeInvocationRequest,
    intent: SDFInitialAnalysisIntent,
    result: SDFInitialAnalysisResult,
) -> SDFInitialAnalysisPersistenceReceipt:
    """Persist one terminal response or indeterminate outcome after the call."""
    _require_client(client)
    durable_intent = await load_sdf_initial_analysis_intent_cellular(
        client, request
    )
    if durable_intent != intent:
        raise SDFInitialAnalysisPersistenceError(
            "result does not match the read-back initial-analysis intent"
        )
    if not isinstance(result, SDFInitialAnalysisResult):
        raise TypeError("result must be SDFInitialAnalysisResult")
    if (
        result.intent_ref != intent.intent_ref
        or result.qualification != intent.qualification
    ):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis result identity or qualification differs"
        )
    expected_object = _result_object(intent, result).to_mapping()
    expected_revision = _result_revision(request, intent, result).to_mapping()
    existing_object, existing_revision = await _get_object_and_revision(
        client, intent.result_object_ref, intent.result_revision_ref
    )
    _assert_same_or_absent(existing_object, expected_object, "result object")
    _assert_same_or_absent(existing_revision, expected_revision, "result revision")
    replayed = isinstance(existing_revision, Mapping)
    if not replayed:
        if existing_object is None:
            written_object = await client.execute(
                "context.object.put", expected_object
            )
            if written_object.get("entity_ref") != intent.result_object_ref:
                raise SDFInitialAnalysisPersistenceError(
                    "PostgreSQL did not confirm the initial-analysis result object"
                )
        written_revision = await client.execute(
            "context.revision.put", expected_revision
        )
        if written_revision.get("entity_ref") != intent.result_revision_ref:
            raise SDFInitialAnalysisPersistenceError(
                "PostgreSQL did not confirm the initial-analysis result revision"
            )
    await _verify_bundle(
        client,
        intent.result_revision_ref,
        expected_revision,
        {
            intent.object_ref: _intent_object(intent).to_mapping(),
            intent.result_object_ref: expected_object,
        },
    )
    return SDFInitialAnalysisPersistenceReceipt(
        request.invocation_ref,
        intent.intent_ref,
        intent.result_revision_ref,
        "result",
        True,
        replayed,
    )


async def load_sdf_initial_analysis_result_cellular(
    client: SDFInitialAnalysisCellClient,
    request: SDFIntakeInvocationRequest,
) -> tuple[SDFInitialAnalysisIntent, SDFInitialAnalysisResult] | None:
    """Load an exact persisted outcome; never regenerate an existing call."""
    intent = await load_sdf_initial_analysis_intent_cellular(client, request)
    if intent is None:
        return None
    revision = (
        await client.execute(
            "context.revision.get",
            {"revision_ref": intent.result_revision_ref},
        )
    ).get("revision")
    if revision is None:
        return None
    bundle = await client.execute(
        "context.revision.bundle.read",
        {"revision_ref": intent.result_revision_ref},
    )
    raw_revision = bundle.get("revision")
    raw_objects = bundle.get("objects")
    if not isinstance(raw_revision, Mapping) or not isinstance(raw_objects, list):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis result bundle is malformed"
        )
    if len(raw_objects) != 2 or any(
        not isinstance(item, Mapping) for item in raw_objects
    ):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis result bundle has unexpected members"
        )
    objects = {
        str(item.get("object_ref")): item
        for item in raw_objects
        if isinstance(item, Mapping)
    }
    intent_object = objects.get(intent.object_ref)
    result_object = objects.get(intent.result_object_ref)
    if (
        not isinstance(intent_object, Mapping)
        or not isinstance(result_object, Mapping)
        or not isinstance(result_object.get("body"), str)
    ):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis result objects are missing"
        )
    intent_mapping = _parse_canonical_json(
        str(intent_object["body"]), "initial-analysis intent"
    )
    result_mapping = _parse_canonical_json(
        str(result_object["body"]), "initial-analysis result"
    )
    restored_intent = _intent_from_mapping(intent_mapping)
    restored_result = _result_from_mapping(result_mapping)
    if restored_intent != intent:
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis result references a different intent"
        )
    expected_revision = _result_revision(
        request, intent, restored_result
    ).to_mapping()
    await _verify_bundle(
        client,
        intent.result_revision_ref,
        expected_revision,
        {
            intent.object_ref: _intent_object(intent).to_mapping(),
            intent.result_object_ref: _result_object(
                intent, restored_result
            ).to_mapping(),
        },
    )
    return intent, restored_result


def _intent_object(intent: SDFInitialAnalysisIntent) -> ContextAuthorityObject:
    body = _canonical_json(intent.to_mapping())
    return ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=intent.object_ref,
        object_kind=SDF_INITIAL_ANALYSIS_INTENT_KIND,
        content_schema_ref=SDF_INITIAL_ANALYSIS_INTENT_SCHEMA,
        content_digest=_digest(body.encode("utf-8")),
        title=f"SDF initial-analysis intent {intent.invocation_ref}",
        body=body,
        media_type="application/json",
        byte_count=len(body.encode("utf-8")),
        metadata={
            "invocation_ref": intent.invocation_ref,
            "intent_ref": intent.intent_ref,
            "model_ref": intent.model_ref,
            "model_component_ref": intent.model_component_ref,
            "qualification": intent.qualification,
            "prompt_digest": intent.prompt_digest,
            "memory_recall_status": intent.memory_recall_status,
            "memory_source_refs": list(intent.memory_source_refs),
            "memory_recall_error_type": intent.memory_recall_error_type,
            "call_count": 1,
            "state": "intent_persisted",
            "scheduler_authorization_granted": False,
        },
    )


def _intent_revision(
    request: SDFIntakeInvocationRequest,
    intent: SDFInitialAnalysisIntent,
) -> ContextRevision:
    return ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=intent.intent_revision_ref,
        context_ref=intent.context_ref,
        parent_revision_refs=(request.revision_ref,),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=intent.object_ref,
                state="active",
            ),
        ),
        validation_status="proposed",
        significance="material",
        evidence_refs=tuple(dict.fromkeys((
            request.intake_revision_ref,
            request.authoritative_request_ref,
            request.subject_artifact_ref,
            request.source_proposal_ref,
            *intent.memory_source_refs,
        ))),
        created_at=intent.created_at,
        metadata={
            "invocation_ref": request.invocation_ref,
            "intent_ref": intent.intent_ref,
            "sequence": 1,
            "state": "intent_persisted",
            "prompt_digest": intent.prompt_digest,
            "model_ref": intent.model_ref,
            "qualification": intent.qualification,
            "memory_recall_status": intent.memory_recall_status,
            "memory_source_refs": list(intent.memory_source_refs),
            "memory_recall_error_type": intent.memory_recall_error_type,
            "scheduler_authorization_granted": False,
        },
    )


def _result_object(
    intent: SDFInitialAnalysisIntent,
    result: SDFInitialAnalysisResult,
) -> ContextAuthorityObject:
    body = _canonical_json(result.to_mapping())
    return ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=intent.result_object_ref,
        object_kind=SDF_INITIAL_ANALYSIS_RESULT_KIND,
        content_schema_ref=SDF_INITIAL_ANALYSIS_RECORD_SCHEMA,
        content_digest=_digest(body.encode("utf-8")),
        title=f"SDF initial-analysis result {intent.invocation_ref}",
        body=body,
        media_type="application/json",
        byte_count=len(body.encode("utf-8")),
        metadata={
            "invocation_ref": intent.invocation_ref,
            "intent_ref": intent.intent_ref,
            "outcome": result.outcome,
            "output_digest": result.output_digest,
            "model_ref": intent.model_ref,
            "model_revision": result.model_revision,
            "qualification": result.qualification,
            "proposal_only": True,
            "execution_authorized": False,
            "scheduler_authorization_granted": False,
        },
    )


def _result_revision(
    request: SDFIntakeInvocationRequest,
    intent: SDFInitialAnalysisIntent,
    result: SDFInitialAnalysisResult,
) -> ContextRevision:
    return ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=intent.result_revision_ref,
        context_ref=intent.context_ref,
        parent_revision_refs=(intent.intent_revision_ref,),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=intent.object_ref,
                state="active",
            ),
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=intent.result_object_ref,
                state="active",
            ),
        ),
        validation_status="proposed",
        significance="material",
        evidence_refs=tuple(dict.fromkeys((
            request.intake_revision_ref,
            request.authoritative_request_ref,
            request.subject_artifact_ref,
            request.source_proposal_ref,
            *intent.memory_source_refs,
        ))),
        created_at=result.observed_at,
        metadata={
            "invocation_ref": request.invocation_ref,
            "intent_ref": intent.intent_ref,
            "sequence": 2,
            "state": result.outcome,
            "result_object_ref": intent.result_object_ref,
            "output_digest": result.output_digest,
            "qualification": result.qualification,
            "memory_recall_status": intent.memory_recall_status,
            "memory_source_refs": list(intent.memory_source_refs),
            "scheduler_authorization_granted": False,
        },
    )


def _intent_from_mapping(value: Mapping[str, Any]) -> SDFInitialAnalysisIntent:
    keys = {
        "schema",
        "invocation_ref",
        "intent_ref",
        "request_ref",
        "model_ref",
        "model_component_ref",
        "qualification",
        "prompt_digest",
        "timeout_seconds",
        "memory_recall_status",
        "memory_source_refs",
        "memory_recall_error_type",
        "call_count",
        "created_at",
        "scheduler_authorization_granted",
    }
    if set(value) != keys or value.get("call_count") != 1 or (
        value.get("scheduler_authorization_granted") is not False
    ):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis intent mapping is not canonical"
        )
    intent = SDFInitialAnalysisIntent(
        invocation_ref=value.get("invocation_ref"),
        request_ref=value.get("request_ref"),
        model_ref=value.get("model_ref"),
        model_component_ref=value.get("model_component_ref"),
        qualification=value.get("qualification"),
        prompt_digest=value.get("prompt_digest"),
        timeout_seconds=value.get("timeout_seconds"),
        created_at=value.get("created_at"),
        memory_recall_status=value.get("memory_recall_status"),
        memory_source_refs=value.get("memory_source_refs"),
        memory_recall_error_type=value.get("memory_recall_error_type"),
        schema=value.get("schema"),
    )
    if (
        value.get("intent_ref") != intent.intent_ref
        or intent.to_mapping() != dict(value)
    ):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis intent identity or content differs"
        )
    return intent


def _result_from_mapping(value: Mapping[str, Any]) -> SDFInitialAnalysisResult:
    keys = {
        "schema",
        "intent_ref",
        "outcome",
        "observed_at",
        "raw_output",
        "output_digest",
        "analysis",
        "validation_error",
        "error_type",
        "backend",
        "model_revision",
        "qualification",
        "proposal_only",
        "execution_authorized",
        "scheduler_authorization_granted",
    }
    if (
        set(value) != keys
        or value.get("proposal_only") is not True
        or value.get("execution_authorized") is not False
        or value.get("scheduler_authorization_granted") is not False
    ):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis result mapping is not canonical"
        )
    result = SDFInitialAnalysisResult(
        intent_ref=value.get("intent_ref"),
        outcome=value.get("outcome"),
        observed_at=value.get("observed_at"),
        raw_output=value.get("raw_output"),
        analysis=value.get("analysis"),
        validation_error=value.get("validation_error"),
        error_type=value.get("error_type"),
        backend=value.get("backend"),
        model_revision=value.get("model_revision"),
        qualification=value.get("qualification"),
        schema=value.get("schema"),
    )
    if value.get("output_digest") != result.output_digest or (
        result.to_mapping() != dict(value)
    ):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis output digest or content differs"
        )
    return result


async def _get_object_and_revision(
    client: SDFInitialAnalysisCellClient,
    object_ref: str,
    revision_ref: str,
) -> tuple[object, object]:
    import asyncio

    object_result, revision_result = await asyncio.gather(
        client.execute("context.object.get", {"object_ref": object_ref}),
        client.execute("context.revision.get", {"revision_ref": revision_ref}),
    )
    return object_result.get("object"), revision_result.get("revision")


async def _verify_bundle(
    client: SDFInitialAnalysisCellClient,
    revision_ref: str,
    expected_revision: Mapping[str, object],
    expected_objects: Mapping[str, Mapping[str, object]],
) -> None:
    bundle = await client.execute(
        "context.revision.bundle.read", {"revision_ref": revision_ref}
    )
    raw_revision, raw_objects = bundle.get("revision"), bundle.get("objects")
    if not isinstance(raw_revision, Mapping) or dict(raw_revision) != dict(
        expected_revision
    ):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis revision readback mismatch"
        )
    if not isinstance(raw_objects, list):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis object readback is malformed"
        )
    actual = {
        str(item.get("object_ref")): dict(item)
        for item in raw_objects
        if isinstance(item, Mapping)
    }
    if (
        len(raw_objects) != len(expected_objects)
        or len(actual) != len(raw_objects)
        or actual
        != {
            key: dict(value) for key, value in expected_objects.items()
        }
    ):
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis object membership readback mismatch"
        )


def _parse_canonical_json(body: str, label: str) -> dict[str, Any]:
    try:
        value = json.loads(body)
    except json.JSONDecodeError as exc:
        raise SDFInitialAnalysisPersistenceError(
            f"{label} body is not valid JSON"
        ) from exc
    if not isinstance(value, Mapping) or _canonical_json(value) != body:
        raise SDFInitialAnalysisPersistenceError(
            f"{label} body is not canonical JSON"
        )
    return dict(value)


def _assert_same_or_absent(
    existing: object,
    expected: Mapping[str, Any],
    label: str,
) -> None:
    if existing is not None and (
        not isinstance(existing, Mapping) or dict(existing) != dict(expected)
    ):
        raise SDFInitialAnalysisPersistenceError(
            f"immutable initial-analysis {label} collision"
        )


def _require_client(client: SDFInitialAnalysisCellClient) -> None:
    if getattr(client, "supports_artifact_streams", False) is not True:
        raise SDFInitialAnalysisPersistenceError(
            "initial-analysis persistence requires PostgreSQL CELL_MESSAGE access"
        )


def _typed_ref(name: str, value: object, prefix: str) -> None:
    if (
        not isinstance(value, str)
        or not value.startswith(prefix)
        or len(value) <= len(prefix)
        or any(character.isspace() for character in value)
    ):
        raise SDFInitialAnalysisPersistenceError(
            f"{name} must be a typed reference with prefix {prefix}"
        )


def _digest_value(name: str, value: object) -> None:
    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(character not in "0123456789abcdef" for character in value)
    ):
        raise SDFInitialAnalysisPersistenceError(
            f"{name} must be a lowercase SHA-256 digest"
        )


def _utc_timestamp(value: object) -> None:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise SDFInitialAnalysisPersistenceError(
            "timestamp must be an explicit UTC ISO-8601 value"
        )
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise SDFInitialAnalysisPersistenceError(
            "timestamp must be ISO-8601 UTC"
        ) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise SDFInitialAnalysisPersistenceError(
            "timestamp must include a UTC offset"
        )


def _canonical_json(value: Mapping[str, Any]) -> str:
    return json.dumps(
        dict(value),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def _digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


__all__ = (
    "SDFInitialAnalysisCellClient",
    "SDFInitialAnalysisIntent",
    "SDFInitialAnalysisPersistenceError",
    "SDFInitialAnalysisPersistenceReceipt",
    "SDFInitialAnalysisResult",
    "load_sdf_initial_analysis_intent_cellular",
    "load_sdf_initial_analysis_result_cellular",
    "persist_sdf_initial_analysis_intent_cellular",
    "persist_sdf_initial_analysis_result_cellular",
)
