"""Durable Scheduler acknowledgement for a pre-admission SDF report."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from context.context_revision_sql_authority_0287 import (
    CONTEXT_AUTHORITY_OBJECT_SCHEMA,
    CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    ContextAuthorityObject,
    ContextRevision,
    ContextRevisionMembership,
)
from contracts.scheduler import CANONICAL_SCHEDULER_REF
from contracts.sdf_scheduler_report_0311 import (
    SDFSchedulerReportSubmission,
)

SDF_SCHEDULER_REPORT_RECEIPT_SCHEMA = (
    "missipy.scheduler.sdf_research_report_receipt.v1"
)
SDF_SCHEDULER_REPORT_OBJECT_KIND = "sdf_scheduler_report_receipt"


class SDFSchedulerReportPersistenceError(RuntimeError):
    """Raised when the Scheduler report acknowledgement cannot be verified."""


class SDFSchedulerReportCellClient(Protocol):
    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        **kwargs: Any,
    ) -> dict[str, Any]: ...


@dataclass(frozen=True, slots=True)
class SDFSchedulerReportReceipt:
    """Durable evidence that Scheduler B read and retained a finished report."""

    submission_ref: str
    receipt_ref: str
    object_ref: str
    revision_ref: str
    status: str
    readback_verified: bool
    replayed: bool

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": SDF_SCHEDULER_REPORT_RECEIPT_SCHEMA,
            "submission_ref": self.submission_ref,
            "receipt_ref": self.receipt_ref,
            "object_ref": self.object_ref,
            "revision_ref": self.revision_ref,
            "status": self.status,
            "readback_verified": self.readback_verified,
            "replayed": self.replayed,
            "scheduler_admission_performed": False,
            "candidate_graph_created": False,
            "specialist_execution_started": False,
        }


def _canonical_json(value: Mapping[str, object]) -> str:
    return json.dumps(
        dict(value),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def _digest(value: Mapping[str, object]) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _object_and_revision(
    submission: SDFSchedulerReportSubmission,
) -> tuple[ContextAuthorityObject, ContextRevision, str]:
    identity = submission.submission_ref.removeprefix("sdf-report-submission:")
    receipt_ref = f"sdf-scheduler-report-receipt:{identity}"
    object_ref = f"sdf-scheduler-report-object:{identity}"
    context_ref = f"context:sdf-scheduler-report-{identity}"
    revision_ref = f"context-revision:sdf-scheduler-report-{identity}:1"
    body_mapping = {
        "schema": SDF_SCHEDULER_REPORT_RECEIPT_SCHEMA,
        "receipt_ref": receipt_ref,
        "submission": submission.to_mapping(),
        "state": "received",
        "scheduler_ref": CANONICAL_SCHEDULER_REF,
        "scheduler_admission_performed": False,
        "candidate_graph_created": False,
        "specialist_execution_started": False,
    }
    body = _canonical_json(body_mapping)
    item = ContextAuthorityObject(
        schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
        object_ref=object_ref,
        object_kind=SDF_SCHEDULER_REPORT_OBJECT_KIND,
        content_schema_ref=SDF_SCHEDULER_REPORT_RECEIPT_SCHEMA,
        content_digest="sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest(),
        title=f"Scheduler receipt for SDF report {submission.report_ref}",
        body=body,
        media_type="application/json",
        byte_count=len(body.encode("utf-8")),
        metadata={
            "submission_ref": submission.submission_ref,
            "run_ref": submission.run_ref,
            "report_ref": submission.report_ref,
            "checkpoint_ref": submission.checkpoint_ref,
            "checkpoint_revision_ref": submission.checkpoint_revision_ref,
            "scheduler_ref": CANONICAL_SCHEDULER_REF,
            "state": "received",
            "proposal_only": True,
            "execution_authorized": False,
            "scheduler_admission_performed": False,
        },
    )
    revision = ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=revision_ref,
        context_ref=context_ref,
        parent_revision_refs=(submission.checkpoint_revision_ref,),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=object_ref,
                state="active",
            ),
        ),
        validation_status="proposed",
        significance="material",
        evidence_refs=(
            submission.intake_ref,
            submission.intake_revision_ref,
            submission.authoritative_request_ref,
            submission.work_package_ref,
            submission.source_proposal_ref,
            submission.report_ref,
            submission.checkpoint_ref,
            submission.checkpoint_revision_ref,
        ),
        created_at=submission.finished_at,
        metadata={
            "submission_ref": submission.submission_ref,
            "run_ref": submission.run_ref,
            "report_ref": submission.report_ref,
            "checkpoint_ref": submission.checkpoint_ref,
            "checkpoint_revision_ref": submission.checkpoint_revision_ref,
            "sequence": 1,
            "state": "received",
            "scheduler_ref": CANONICAL_SCHEDULER_REF,
            "scheduler_admission_performed": False,
        },
    )
    return item, revision, receipt_ref


async def persist_sdf_scheduler_report_receipt_cellular(
    client: SDFSchedulerReportCellClient,
    submission: SDFSchedulerReportSubmission,
) -> SDFSchedulerReportReceipt:
    """Append and exactly reread a Scheduler receipt through generic SQL operations."""
    if not isinstance(submission, SDFSchedulerReportSubmission):
        raise TypeError("submission must be SDFSchedulerReportSubmission")
    object_value, revision, receipt_ref = _object_and_revision(submission)
    object_payload = object_value.to_mapping()
    revision_payload = revision.to_mapping()

    old_object_response, old_revision_response = await _gather(
        client.execute(
            "context.object.get",
            {"object_ref": object_value.object_ref},
        ),
        client.execute(
            "context.revision.get",
            {"revision_ref": revision.revision_ref},
        ),
    )
    old_object = old_object_response.get("object")
    old_revision = old_revision_response.get("revision")
    _assert_same_or_absent(old_object, object_payload, "Scheduler report receipt object")
    _assert_same_or_absent(
        old_revision,
        revision_payload,
        "Scheduler report receipt revision",
    )
    replayed = isinstance(old_revision, Mapping)
    if old_object is None:
        written = await client.execute("context.object.put", object_payload)
        if written.get("entity_ref") != object_value.object_ref:
            raise SDFSchedulerReportPersistenceError(
                "PostgreSQL did not confirm the Scheduler report receipt object"
            )
    if old_revision is None:
        written = await client.execute(
            "context.revision.put",
            revision_payload,
        )
        if written.get("entity_ref") != revision.revision_ref:
            raise SDFSchedulerReportPersistenceError(
                "PostgreSQL did not confirm the Scheduler report receipt revision"
            )
    await _verify_bundle(
        client,
        revision.revision_ref,
        revision_payload,
        {object_value.object_ref: object_payload},
    )
    return SDFSchedulerReportReceipt(
        submission_ref=submission.submission_ref,
        receipt_ref=receipt_ref,
        object_ref=object_value.object_ref,
        revision_ref=revision.revision_ref,
        status="replay" if replayed else "recorded",
        readback_verified=True,
        replayed=replayed,
    )


async def _gather(*awaitables: Any) -> tuple[Any, ...]:
    import asyncio

    return tuple(await asyncio.gather(*awaitables))


def _assert_same_or_absent(
    existing: object,
    expected: Mapping[str, object],
    name: str,
) -> None:
    if existing is not None and (
        not isinstance(existing, Mapping) or dict(existing) != dict(expected)
    ):
        raise SDFSchedulerReportPersistenceError(
            f"{name} conflicts with its immutable SQL identity"
        )


async def _verify_bundle(
    client: SDFSchedulerReportCellClient,
    revision_ref: str,
    expected_revision: Mapping[str, object],
    expected_objects: Mapping[str, Mapping[str, object]],
) -> None:
    bundle = await client.execute(
        "context.revision.bundle.read",
        {"revision_ref": revision_ref},
    )
    raw_revision = bundle.get("revision")
    raw_objects = bundle.get("objects")
    if (
        not isinstance(raw_revision, Mapping)
        or dict(raw_revision) != dict(expected_revision)
        or not isinstance(raw_objects, list)
    ):
        raise SDFSchedulerReportPersistenceError(
            "Scheduler report receipt readback bundle is missing or divergent"
        )
    matching: dict[str, Mapping[str, object]] = {}
    for raw in raw_objects:
        if isinstance(raw, Mapping) and isinstance(raw.get("object_ref"), str):
            matching[str(raw["object_ref"])] = raw
    if (
        len(matching) != len(raw_objects)
        or set(matching) != set(expected_objects)
    ):
        raise SDFSchedulerReportPersistenceError(
            "Scheduler report receipt bundle object set is incomplete"
        )
    for object_ref, expected in expected_objects.items():
        raw = matching[object_ref]
        if dict(raw) != dict(expected):
            raise SDFSchedulerReportPersistenceError(
                "Scheduler report receipt object readback is divergent"
            )
        body = raw.get("body")
        content_digest = raw.get("content_digest")
        if (
            not isinstance(body, str)
            or not isinstance(content_digest, str)
            or "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()
            != content_digest
            or raw.get("byte_count") != len(body.encode("utf-8"))
        ):
            raise SDFSchedulerReportPersistenceError(
                "Scheduler report receipt body failed digest or size verification"
            )


__all__ = (
    "SDF_SCHEDULER_REPORT_OBJECT_KIND",
    "SDF_SCHEDULER_REPORT_RECEIPT_SCHEMA",
    "SDFSchedulerReportPersistenceError",
    "SDFSchedulerReportReceipt",
    "persist_sdf_scheduler_report_receipt_cellular",
)
