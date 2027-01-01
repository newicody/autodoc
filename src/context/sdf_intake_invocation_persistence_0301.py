"""PostgreSQL-cell persistence for intake-triggered SDF requests and receipts."""
from __future__ import annotations

import hashlib
import json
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
from contracts.data_handle import DataHandle
from contracts.sdf_intake_invocation_0301 import (
    SDF_INTAKE_INVOCATION_SCHEMA,
    SDF_INTAKE_INVOCATION_STATES,
    SDF_INTAKE_INVOCATION_STATUS_SCHEMA,
    SDFIntakeInvocationRequest,
    sdf_intake_invocation_request_from_mapping,
)

SDF_INTAKE_INVOCATION_OBJECT_KIND = "sdf_intake_invocation"
SDF_INTAKE_INVOCATION_STATUS_OBJECT_KIND = "sdf_intake_invocation_status"

_ALLOWED_STATUS_TRANSITIONS = {
    "requested": frozenset({"blocked", "started", "failed"}),
    "blocked": frozenset({"blocked", "started", "failed"}),
    "started": frozenset({"blocked", "started", "completed", "failed"}),
    "failed": frozenset({"blocked", "started", "failed"}),
    "completed": frozenset(),
}


class SDFIntakeInvocationPersistenceError(RuntimeError):
    """Raised when an invocation or its status cannot be committed and reread."""


class SDFInvocationCellClient(Protocol):
    @property
    def supports_artifact_streams(self) -> bool: ...

    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        *,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> dict[str, Any]: ...


@dataclass(frozen=True, slots=True)
class SDFIntakeInvocationReceipt:
    invocation_ref: str
    object_ref: str
    revision_ref: str
    status: str
    readback_verified: bool
    replayed: bool

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.sdf_intake_invocation_receipt.v1",
            "invocation_ref": self.invocation_ref,
            "object_ref": self.object_ref,
            "revision_ref": self.revision_ref,
            "status": self.status,
            "readback_verified": self.readback_verified,
            "replayed": self.replayed,
            "scheduler_authorization_granted": False,
        }


@dataclass(frozen=True, slots=True)
class SDFIntakeInvocationStatusReceipt:
    invocation_ref: str
    status: str
    reason: str | None
    revision_ref: str
    sequence: int
    readback_verified: bool
    replayed: bool

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.research.sdf_intake_invocation_status_receipt.v1",
            "invocation_ref": self.invocation_ref,
            "status": self.status,
            "reason": self.reason,
            "revision_ref": self.revision_ref,
            "sequence": self.sequence,
            "readback_verified": self.readback_verified,
            "replayed": self.replayed,
            "scheduler_authorization_granted": False,
        }


async def persist_sdf_intake_invocation_cellular(
    client: SDFInvocationCellClient,
    request: SDFIntakeInvocationRequest,
) -> SDFIntakeInvocationReceipt:
    """Commit a durable invocation child revision after the accepted intake."""
    _require_cell_client(client)
    if not isinstance(request, SDFIntakeInvocationRequest):
        raise TypeError("request must be SDFIntakeInvocationRequest")
    parent = (await client.execute(
        "context.revision.get", {"revision_ref": request.intake_revision_ref}
    )).get("revision")
    if (
        not isinstance(parent, Mapping)
        or parent.get("revision_ref") != request.intake_revision_ref
        or parent.get("validation_status") != "accepted"
        or not isinstance(parent.get("metadata"), Mapping)
        or parent["metadata"].get("intake_ref") != request.intake_ref
        or parent["metadata"].get("work_package_ref") != request.work_package_ref
    ):
        raise SDFIntakeInvocationPersistenceError(
            "the exact accepted intake revision is unavailable"
        )

    obj = _request_object(request)
    revision = _request_revision(request)
    old_obj, old_revision = await _gather(
        client.execute("context.object.get", {"object_ref": request.object_ref}),
        client.execute("context.revision.get", {"revision_ref": request.revision_ref}),
    )
    existing_obj = old_obj.get("object")
    existing_revision = old_revision.get("revision")
    _assert_same_or_absent(existing_obj, obj.to_mapping(), "invocation object")
    _assert_same_or_absent(
        existing_revision, revision.to_mapping(), "invocation revision"
    )
    replayed = isinstance(existing_revision, Mapping)
    if not replayed:
        if existing_obj is None:
            written = await client.execute("context.object.put", obj.to_mapping())
            if written.get("entity_ref") != obj.object_ref:
                raise SDFIntakeInvocationPersistenceError(
                    "PostgreSQL did not confirm the SDF invocation object"
                )
        written = await client.execute(
            "context.revision.put", revision.to_mapping()
        )
        if written.get("entity_ref") != request.revision_ref:
            raise SDFIntakeInvocationPersistenceError(
                "PostgreSQL did not confirm the SDF invocation revision"
            )
    await _verify_bundle(
        client,
        request.revision_ref,
        revision.to_mapping(),
        {obj.object_ref: obj.to_mapping()},
    )
    return SDFIntakeInvocationReceipt(
        request.invocation_ref, obj.object_ref, request.revision_ref,
        "requested", True, replayed,
    )


async def load_sdf_intake_invocation_cellular(
    client: SDFInvocationCellClient,
    invocation_ref: str,
) -> SDFIntakeInvocationRequest:
    """Reload and verify the exact immutable invocation from PostgreSQL."""
    _require_cell_reader(client)
    if not isinstance(invocation_ref, str) or not invocation_ref.startswith(
        "sdf-intake-invocation:"
    ):
        raise SDFIntakeInvocationPersistenceError("invocation_ref is malformed")
    suffix = invocation_ref.removeprefix("sdf-intake-invocation:")
    revision_ref = f"context-revision:sdf-intake-invocation-{suffix}:1"
    object_ref = f"sdf-intake-invocation-object:{suffix}"
    bundle = await client.execute(
        "context.revision.bundle.read", {"revision_ref": revision_ref}
    )
    raw_revision, raw_objects = bundle.get("revision"), bundle.get("objects")
    if not isinstance(raw_revision, Mapping) or not isinstance(raw_objects, list):
        raise SDFIntakeInvocationPersistenceError(
            "durable SDF invocation bundle is missing or malformed"
        )
    metadata = raw_revision.get("metadata")
    if (
        raw_revision.get("revision_ref") != revision_ref
        or raw_revision.get("context_ref") != f"context:sdf-intake-invocation-{suffix}"
        or raw_revision.get("validation_status") != "proposed"
        or not isinstance(metadata, Mapping)
        or metadata.get("invocation_ref") != invocation_ref
        or metadata.get("sequence") != 1
        or metadata.get("state") != "requested"
    ):
        raise SDFIntakeInvocationPersistenceError(
            "durable SDF invocation revision identity is inconsistent"
        )
    if raw_revision.get("parent_revision_refs") is None:
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation is not linked to its intake revision"
        )
    expected_membership = [{
        "schema": CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
        "object_ref": object_ref,
        "state": "active",
        "replacement_ref": None,
    }]
    if raw_revision.get("memberships") != expected_membership:
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation revision membership is incomplete"
        )
    if len(raw_objects) != 1 or not isinstance(raw_objects[0], Mapping):
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation object is absent or ambiguous"
        )
    raw_object = raw_objects[0]
    body = raw_object.get("body")
    if (
        raw_object.get("object_ref") != object_ref
        or raw_object.get("object_kind") != SDF_INTAKE_INVOCATION_OBJECT_KIND
        or raw_object.get("content_schema_ref") != SDF_INTAKE_INVOCATION_SCHEMA
        or not isinstance(body, str)
        or raw_object.get("content_digest") != _digest(body.encode("utf-8"))
        or raw_object.get("byte_count") != len(body.encode("utf-8"))
    ):
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation object metadata or digest is inconsistent"
        )
    try:
        payload = json.loads(body)
        if not isinstance(payload, Mapping) or _canonical_json(payload) != body:
            raise ValueError("non-canonical request body")
        request = sdf_intake_invocation_request_from_mapping(payload)
    except (TypeError, ValueError, KeyError) as exc:
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation request payload is invalid"
        ) from exc
    expected_revision = _request_revision(request).to_mapping()
    expected_object = _request_object(request).to_mapping()
    if (
        request.invocation_ref != invocation_ref
        or request.object_ref != object_ref
        or request.revision_ref != revision_ref
        or dict(raw_revision) != expected_revision
        or dict(raw_object) != expected_object
    ):
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation is not bound to its exact intake revision"
        )
    return request


async def persist_sdf_intake_invocation_status_cellular(
    client: SDFInvocationCellClient,
    request: SDFIntakeInvocationRequest,
    *,
    status: Literal["blocked", "started", "completed", "failed"],
    reason: str | None,
    observed_at: str,
) -> SDFIntakeInvocationStatusReceipt:
    """Append an immutable status revision, reusing the existing context authority."""
    _require_cell_client(client)
    if not isinstance(request, SDFIntakeInvocationRequest):
        raise TypeError("request must be SDFIntakeInvocationRequest")
    durable_request = await load_sdf_intake_invocation_cellular(
        client,
        request.invocation_ref,
    )
    if durable_request != request:
        raise SDFIntakeInvocationPersistenceError(
            "status transition request differs from the durable invocation"
        )
    if status not in SDF_INTAKE_INVOCATION_STATES - {"requested"}:
        raise SDFIntakeInvocationPersistenceError("unsupported invocation status")
    if status in {"blocked", "failed"} and (
        not isinstance(reason, str) or not reason.strip()
    ):
        raise SDFIntakeInvocationPersistenceError(
            f"{status} invocations require an explicit reason"
        )
    if reason is not None and (not isinstance(reason, str) or len(reason) > 512):
        raise SDFIntakeInvocationPersistenceError("invocation reason is invalid")
    if not isinstance(observed_at, str) or not observed_at.endswith("Z"):
        raise SDFIntakeInvocationPersistenceError(
            "observed_at must be an explicit UTC timestamp"
        )
    try:
        timestamp = datetime.fromisoformat(observed_at)
    except ValueError as exc:
        raise SDFIntakeInvocationPersistenceError(
            "observed_at must be an ISO-8601 UTC timestamp"
        ) from exc
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise SDFIntakeInvocationPersistenceError(
            "observed_at must include a UTC offset"
        )
    listed = await client.execute(
        "context.revision.list", {"context_ref": request.context_ref}
    )
    raw_revisions = listed.get("revisions")
    if not isinstance(raw_revisions, list) or not raw_revisions:
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation has no durable request revision"
        )
    by_sequence: dict[int, Mapping[str, Any]] = {}
    for raw in raw_revisions:
        if not isinstance(raw, Mapping) or not isinstance(raw.get("metadata"), Mapping):
            raise SDFIntakeInvocationPersistenceError("status revision is malformed")
        meta = raw["metadata"]
        sequence = meta.get("sequence")
        if (
            meta.get("invocation_ref") != request.invocation_ref
            or isinstance(sequence, bool) or not isinstance(sequence, int)
            or sequence < 1
            or meta.get("state") not in SDF_INTAKE_INVOCATION_STATES
            or meta.get("scheduler_authorization_granted") is not False
            or raw.get("context_ref") != request.context_ref
            or raw.get("revision_ref") != (
                f"context-revision:sdf-intake-invocation-{request.suffix}:{sequence}"
            )
            or raw.get("parent_revision_refs") != (
                [request.intake_revision_ref]
                if sequence == 1
                else [
                    f"context-revision:sdf-intake-invocation-{request.suffix}:{sequence - 1}"
                ]
            )
            or sequence in by_sequence
        ):
            raise SDFIntakeInvocationPersistenceError(
                "status history contains an unrelated or duplicate revision"
            )
        by_sequence[sequence] = raw
    latest_sequence = max(by_sequence)
    if set(by_sequence) != set(range(1, latest_sequence + 1)):
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation status history is not contiguous"
        )
    previous_state = "requested"
    for sequence in range(1, latest_sequence + 1):
        raw_revision = by_sequence[sequence]
        metadata = raw_revision["metadata"]
        if sequence == 1:
            expected_revision = _request_revision(request).to_mapping()
        else:
            state = metadata.get("state")
            reason_value = metadata.get("reason")
            status_ref = metadata.get("status_object_ref")
            observed_value = metadata.get("observed_at")
            if (
                state not in {"blocked", "started", "completed", "failed"}
                or state not in _ALLOWED_STATUS_TRANSITIONS[previous_state]
                or (reason_value is not None and not isinstance(reason_value, str))
                or (state in {"blocked", "failed"} and not reason_value)
                or not isinstance(status_ref, str)
            ):
                raise SDFIntakeInvocationPersistenceError(
                    "status history contains an invalid state transition"
                )
            expected_object = _build_status_object(
                request,
                status=state,
                reason=reason_value,
            )
            if expected_object.object_ref != status_ref:
                raise SDFIntakeInvocationPersistenceError(
                    "status history object reference is not canonical"
                )
            expected_revision = _build_status_revision(
                request,
                sequence=sequence,
                status=state,
                reason=reason_value,
                observed_at=observed_value,
                status_object_ref=status_ref,
            ).to_mapping()
            previous_state = str(state)
        if dict(raw_revision) != expected_revision:
            raise SDFIntakeInvocationPersistenceError(
                "status history revision differs from its canonical transition"
            )
    first = by_sequence[1]
    first_metadata = first["metadata"]
    if (
        first.get("revision_ref") != request.revision_ref
        or first_metadata.get("state") != "requested"
        or first_metadata.get("reason") is not None
    ):
        raise SDFIntakeInvocationPersistenceError(
            "status history does not begin with the exact request revision"
        )
    latest = by_sequence[latest_sequence]
    latest_meta = latest["metadata"]
    latest_state = str(latest_meta.get("state"))
    if latest_meta.get("state") == status and latest_meta.get("reason") == reason:
        status_object_ref = latest_meta.get("status_object_ref")
        if not isinstance(status_object_ref, str):
            raise SDFIntakeInvocationPersistenceError(
                "terminal status revision has no status object reference"
            )
        expected_status_object = _build_status_object(
            request,
            status=str(latest_state),
            reason=latest_meta.get("reason"),
        )
        expected_status_revision = _build_status_revision(
            request,
            sequence=latest_sequence,
            status=str(latest_state),
            reason=latest_meta.get("reason"),
            observed_at=latest_meta.get("observed_at"),
            status_object_ref=status_object_ref,
        )
        if dict(latest) != expected_status_revision.to_mapping():
            raise SDFIntakeInvocationPersistenceError(
                "replayed status revision differs from its canonical transition"
            )
        await _verify_bundle(
            client,
            str(latest["revision_ref"]),
            expected_status_revision.to_mapping(),
            {
                request.object_ref: _request_object(request).to_mapping(),
                status_object_ref: expected_status_object.to_mapping(),
            },
        )
        return SDFIntakeInvocationStatusReceipt(
            request.invocation_ref, status, reason, str(latest["revision_ref"]),
            latest_sequence, True, True,
        )
    if status not in _ALLOWED_STATUS_TRANSITIONS[latest_state]:
        raise SDFIntakeInvocationPersistenceError(
            f"invalid SDF invocation transition: {latest_state} -> {status}"
        )

    sequence = latest_sequence + 1
    status_object = _build_status_object(
        request,
        status=status,
        reason=reason,
    )
    status_object_ref = status_object.object_ref
    existing = (await client.execute(
        "context.object.get", {"object_ref": status_object_ref}
    )).get("object")
    _assert_same_or_absent(existing, status_object.to_mapping(), "status object")
    if existing is None:
        written = await client.execute("context.object.put", status_object.to_mapping())
        if written.get("entity_ref") != status_object_ref:
            raise SDFIntakeInvocationPersistenceError(
                "PostgreSQL did not confirm the invocation status object"
            )

    revision = _build_status_revision(
        request,
        sequence=sequence,
        status=status,
        reason=reason,
        observed_at=observed_at,
        status_object_ref=status_object_ref,
    )
    revision_ref = revision.revision_ref
    written = await client.execute("context.revision.put", revision.to_mapping())
    if written.get("entity_ref") != revision_ref:
        raise SDFIntakeInvocationPersistenceError(
            "PostgreSQL did not confirm the invocation status revision"
        )
    await _verify_bundle(
        client, revision_ref, revision.to_mapping(),
        {
            request.object_ref: _request_object(request).to_mapping(),
            status_object_ref: status_object.to_mapping(),
        },
    )
    return SDFIntakeInvocationStatusReceipt(
        request.invocation_ref, status, reason, revision_ref, sequence, True, False,
    )



async def load_sdf_intake_invocation_status_cellular(
    client: SDFInvocationCellClient,
    request: SDFIntakeInvocationRequest,
) -> SDFIntakeInvocationStatusReceipt:
    """Reload and verify the latest append-only status of one SDF invocation."""
    _require_cell_client(client)
    if not isinstance(request, SDFIntakeInvocationRequest):
        raise TypeError("request must be SDFIntakeInvocationRequest")
    durable_request = await load_sdf_intake_invocation_cellular(
        client,
        request.invocation_ref,
    )
    if durable_request != request:
        raise SDFIntakeInvocationPersistenceError(
            "status lookup request differs from the durable invocation"
        )
    listed = await client.execute(
        "context.revision.list", {"context_ref": request.context_ref}
    )
    raw_revisions = listed.get("revisions")
    if not isinstance(raw_revisions, list) or not raw_revisions:
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation has no durable status history"
        )
    latest: Mapping[str, Any] | None = None
    latest_sequence = 0
    for raw_revision in raw_revisions:
        if not isinstance(raw_revision, Mapping):
            raise SDFIntakeInvocationPersistenceError(
                "SDF invocation status list contains a malformed revision"
            )
        metadata = raw_revision.get("metadata")
        sequence = metadata.get("sequence") if isinstance(metadata, Mapping) else None
        if (
            isinstance(sequence, bool)
            or not isinstance(sequence, int)
            or sequence < 1
        ):
            raise SDFIntakeInvocationPersistenceError(
                "SDF invocation status list contains an invalid sequence"
            )
        if sequence > latest_sequence:
            latest = raw_revision
            latest_sequence = sequence
    if latest is None:
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation latest status is missing"
        )
    metadata = latest.get("metadata")
    if not isinstance(metadata, Mapping):
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation latest status metadata is malformed"
        )
    state = metadata.get("state")
    reason = metadata.get("reason")
    observed_at = metadata.get("observed_at")
    if latest_sequence == 1 and state == "requested":
        if len(raw_revisions) != 1:
            raise SDFIntakeInvocationPersistenceError(
                "requested SDF invocation unexpectedly has additional status revisions"
            )
        revision = _request_revision(request)
        if dict(latest) != revision.to_mapping():
            raise SDFIntakeInvocationPersistenceError(
                "SDF invocation request revision differs from its canonical form"
            )
        await _verify_bundle(
            client,
            request.revision_ref,
            revision.to_mapping(),
            {request.object_ref: _request_object(request).to_mapping()},
        )
        return SDFIntakeInvocationStatusReceipt(
            request.invocation_ref, "requested", None,
            request.revision_ref, 1, True, True,
        )
    if (
        state not in {"blocked", "started", "completed", "failed"}
        or (reason is not None and not isinstance(reason, str))
        or not isinstance(observed_at, str)
    ):
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation latest status fields are invalid"
        )
    return await persist_sdf_intake_invocation_status_cellular(
        client,
        request,
        status=state,
        reason=reason,
        observed_at=observed_at,
    )


def _build_status_object(
    request: SDFIntakeInvocationRequest,
    *,
    status: Literal["blocked", "started", "completed", "failed"],
    reason: str | None,
) -> ContextAuthorityObject:
    reason_digest = hashlib.sha256((reason or "").encode("utf-8")).hexdigest()[:12]
    object_ref = (
        f"sdf-intake-invocation-status:{request.suffix}:{status}-{reason_digest}"
    )
    body = _canonical_json(
        {
            "schema": SDF_INTAKE_INVOCATION_STATUS_SCHEMA,
            "status_ref": object_ref,
            "invocation_ref": request.invocation_ref,
            "status": status,
            "reason": reason,
        }
    )
    return ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=object_ref,
        object_kind=SDF_INTAKE_INVOCATION_STATUS_OBJECT_KIND,
        content_schema_ref=SDF_INTAKE_INVOCATION_STATUS_SCHEMA,
        content_digest=_digest(body.encode("utf-8")),
        title=f"SDF invocation {status}",
        body=body,
        media_type="application/json",
        byte_count=len(body.encode("utf-8")),
        metadata={
            "invocation_ref": request.invocation_ref,
            "state": status,
            "reason": reason,
            "scheduler_authorization_granted": False,
        },
    )


def _build_status_revision(
    request: SDFIntakeInvocationRequest,
    *,
    sequence: int,
    status: Literal["blocked", "started", "completed", "failed"],
    reason: str | None,
    observed_at: object,
    status_object_ref: str,
) -> ContextRevision:
    if not isinstance(observed_at, str) or not observed_at.endswith("Z"):
        raise SDFIntakeInvocationPersistenceError(
            "status revision timestamp must be UTC"
        )
    try:
        timestamp = datetime.fromisoformat(observed_at)
    except ValueError as exc:
        raise SDFIntakeInvocationPersistenceError(
            "status revision timestamp must be ISO-8601 UTC"
        ) from exc
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise SDFIntakeInvocationPersistenceError(
            "status revision timestamp must carry a UTC offset"
        )
    revision_ref = (
        f"context-revision:sdf-intake-invocation-{request.suffix}:{sequence}"
    )
    return ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=revision_ref,
        context_ref=request.context_ref,
        parent_revision_refs=(
            request.intake_revision_ref
            if sequence == 1
            else f"context-revision:sdf-intake-invocation-{request.suffix}:{sequence - 1}",
        ),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=request.object_ref,
                state="active",
            ),
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=status_object_ref,
                state="active",
            ),
        ),
        validation_status="proposed",
        significance="material",
        evidence_refs=(
            request.intake_revision_ref,
            request.authoritative_request_ref,
            request.subject_artifact_ref,
        ),
        created_at=observed_at,
        metadata={
            "invocation_ref": request.invocation_ref,
            "sequence": sequence,
            "state": status,
            "reason": reason,
            "status_object_ref": status_object_ref,
            "observed_at": observed_at,
            "scheduler_authorization_granted": False,
        },
    )


async def _verify_bundle(
    client: SDFInvocationCellClient,
    revision_ref: str,
    expected_revision: Mapping[str, object],
    expected_objects: Mapping[str, Mapping[str, object]],
) -> None:
    bundle = await client.execute(
        "context.revision.bundle.read", {"revision_ref": revision_ref}
    )
    raw_revision, raw_objects = bundle.get("revision"), bundle.get("objects")
    if not isinstance(raw_revision, Mapping) or dict(raw_revision) != dict(expected_revision):
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation revision readback mismatch"
        )
    if not isinstance(raw_objects, list):
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation object readback is malformed"
        )
    actual = {
        str(item.get("object_ref")): dict(item)
        for item in raw_objects if isinstance(item, Mapping)
    }
    if actual != {key: dict(value) for key, value in expected_objects.items()}:
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation object membership readback mismatch"
        )


async def _gather(first: Any, second: Any) -> tuple[Any, Any]:
    import asyncio
    left, right = await asyncio.gather(first, second)
    return left, right


def _request_object(request: SDFIntakeInvocationRequest) -> ContextAuthorityObject:
    body = _canonical_json(request.to_mapping())
    return ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=request.object_ref,
        object_kind=SDF_INTAKE_INVOCATION_OBJECT_KIND,
        content_schema_ref=SDF_INTAKE_INVOCATION_SCHEMA,
        content_digest=_digest(body.encode()),
        title=f"SDF invocation for {request.intake_ref}",
        body=body,
        media_type="application/json",
        byte_count=len(body.encode()),
        metadata={
            "invocation_ref": request.invocation_ref,
            "intake_ref": request.intake_ref,
            "intake_revision_ref": request.intake_revision_ref,
            "work_package_ref": request.work_package_ref,
            "authoritative_request_ref": request.authoritative_request_ref,
            "authoritative_request_digest": request.authoritative_request_digest,
            "source_proposal_ref": request.source_proposal_ref,
            "subject_artifact_ref": request.subject_artifact_ref,
            "scientist_ref": request.scientist_ref,
            "state": "requested",
            "copilot_proposal_is_authority": False,
            "scheduler_authorization_granted": False,
        },
    )


def _request_revision(request: SDFIntakeInvocationRequest) -> ContextRevision:
    return ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=request.revision_ref,
        context_ref=request.context_ref,
        parent_revision_refs=(request.intake_revision_ref,),
        memberships=(ContextRevisionMembership(
            schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
            object_ref=request.object_ref,
            state="active",
        ),),
        validation_status="proposed",
        significance="material",
        evidence_refs=(
            request.intake_revision_ref,
            request.authoritative_request_ref,
            request.subject_artifact_ref,
            request.work_package_ref,
            request.source_proposal_ref,
        ),
        created_at=request.created_at,
        metadata={
            "invocation_ref": request.invocation_ref,
            "intake_ref": request.intake_ref,
            "intake_revision_ref": request.intake_revision_ref,
            "work_package_ref": request.work_package_ref,
            "sequence": 1,
            "state": "requested",
            "reason": None,
            "scheduler_authorization_granted": False,
        },
    )


def _require_cell_reader(client: SDFInvocationCellClient) -> None:
    """Require only typed SQL reads; this loader never transfers CAS bytes."""
    if not callable(getattr(client, "execute", None)):
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation read requires the PostgreSQL cellular client"
        )


def _require_cell_client(client: SDFInvocationCellClient) -> None:
    if getattr(client, "supports_artifact_streams", False) is not True:
        raise SDFIntakeInvocationPersistenceError(
            "SDF invocation requires component-scoped PostgreSQL CELL_MESSAGE/memfd access"
        )


def _assert_same_or_absent(
    existing: object,
    expected: Mapping[str, Any],
    label: str,
) -> None:
    if existing is not None and (
        not isinstance(existing, Mapping) or dict(existing) != dict(expected)
    ):
        raise SDFIntakeInvocationPersistenceError(f"immutable {label} collision")


def _canonical_json(value: Mapping[str, Any]) -> str:
    return json.dumps(
        dict(value), ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False,
    )


def _digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


__all__ = (
    "SDFIntakeInvocationPersistenceError",
    "SDFIntakeInvocationReceipt",
    "SDFIntakeInvocationStatusReceipt",
    "load_sdf_intake_invocation_cellular",
    "load_sdf_intake_invocation_status_cellular",
    "persist_sdf_intake_invocation_cellular",
    "persist_sdf_intake_invocation_status_cellular",
)
