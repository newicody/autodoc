"""Pre-admission SDF report submission to the canonical Scheduler B."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from contracts.sdf_specialist import SDFSearchReport
from contracts.sdf_specialist_recovery import (
    SDFIntakeRunIdentity,
    SDFSearchCheckpoint,
)

SDF_SCHEDULER_REPORT_SUBMISSION_SCHEMA = (
    "missipy.scheduler.sdf_research_report_submission.v1"
)

_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class SDFSchedulerReportSubmissionError(ValueError):
    """Raised when an SDF report handoff does not match its finished checkpoint."""


def _digest(value: Mapping[str, object]) -> str:
    encoded = json.dumps(
        dict(value),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _require_ref(name: str, value: object, prefix: str | None = None) -> None:
    if (
        not isinstance(value, str)
        or _TYPED_REF_RE.fullmatch(value) is None
        or (prefix is not None and not value.startswith(prefix))
    ):
        suffix = "" if prefix is None else f" with prefix {prefix}"
        raise SDFSchedulerReportSubmissionError(
            f"{name} must be a typed reference{suffix}"
        )


def _require_utc(name: str, value: object) -> None:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise SDFSchedulerReportSubmissionError(
            f"{name} must be an explicit UTC timestamp"
        )
    try:
        timestamp = datetime.fromisoformat(value)
    except ValueError as exc:
        raise SDFSchedulerReportSubmissionError(
            f"{name} must be ISO-8601"
        ) from exc
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise SDFSchedulerReportSubmissionError(
            f"{name} must include a UTC offset"
        )


@dataclass(frozen=True, slots=True)
class SDFSchedulerReportSubmission:
    """Reference-only notification backed by the immutable SQL checkpoint."""

    schema: str
    invocation_ref: str
    run_ref: str
    intake_ref: str
    intake_revision_ref: str
    work_package_ref: str
    authoritative_request_ref: str
    authoritative_request_digest: str
    source_proposal_ref: str
    scientist_ref: str
    report_ref: str
    checkpoint_ref: str
    checkpoint_revision_ref: str
    checkpoint_sequence: int
    finished_at: str
    submission_ref: str

    def __post_init__(self) -> None:
        if self.schema != SDF_SCHEDULER_REPORT_SUBMISSION_SCHEMA:
            raise SDFSchedulerReportSubmissionError(
                "unsupported SDF Scheduler report submission schema"
            )
        _require_ref("invocation_ref", self.invocation_ref, "sdf-intake-invocation:")
        _require_ref("run_ref", self.run_ref, "sdf-run:")
        _require_ref("intake_ref", self.intake_ref, "github-research-intake:")
        _require_ref("intake_revision_ref", self.intake_revision_ref, "context-revision:")
        _require_ref(
            "work_package_ref", self.work_package_ref, "research-work-package:"
        )
        _require_ref(
            "authoritative_request_ref",
            self.authoritative_request_ref,
            "github-request:",
        )
        _require_ref("source_proposal_ref", self.source_proposal_ref)
        _require_ref("scientist_ref", self.scientist_ref, "research-scientist:")
        _require_ref("report_ref", self.report_ref, "sdf-search-report:")
        _require_ref("checkpoint_ref", self.checkpoint_ref, "sdf-search-checkpoint:")
        _require_ref(
            "checkpoint_revision_ref",
            self.checkpoint_revision_ref,
            "context-revision:",
        )
        if (
            not isinstance(self.authoritative_request_digest, str)
            or _SHA256_RE.fullmatch(self.authoritative_request_digest) is None
        ):
            raise SDFSchedulerReportSubmissionError(
                "authoritative_request_digest must be a lowercase SHA-256"
            )
        if (
            isinstance(self.checkpoint_sequence, bool)
            or not isinstance(self.checkpoint_sequence, int)
            or self.checkpoint_sequence < 1
        ):
            raise SDFSchedulerReportSubmissionError(
                "checkpoint_sequence must be a positive integer"
            )
        _require_utc("finished_at", self.finished_at)
        run_digest = self.run_ref.removeprefix("sdf-run:")
        if (
            self.checkpoint_ref
            != f"sdf-search-checkpoint:{run_digest}:{self.checkpoint_sequence}"
            or self.checkpoint_revision_ref
            != (
                f"context-revision:sdf-run-{run_digest}:"
                f"{self.checkpoint_sequence}"
            )
        ):
            raise SDFSchedulerReportSubmissionError(
                "checkpoint references do not match the run and sequence"
            )
        expected = "sdf-report-submission:" + _digest(self.identity_payload())
        if self.submission_ref != expected:
            raise SDFSchedulerReportSubmissionError(
                "submission_ref does not match its canonical identity"
            )

    def identity_payload(self) -> dict[str, object]:
        return {
            "schema": SDF_SCHEDULER_REPORT_SUBMISSION_SCHEMA,
            "invocation_ref": self.invocation_ref,
            "run_ref": self.run_ref,
            "intake_ref": self.intake_ref,
            "intake_revision_ref": self.intake_revision_ref,
            "work_package_ref": self.work_package_ref,
            "authoritative_request_ref": self.authoritative_request_ref,
            "authoritative_request_digest": self.authoritative_request_digest,
            "source_proposal_ref": self.source_proposal_ref,
            "scientist_ref": self.scientist_ref,
            "report_ref": self.report_ref,
            "checkpoint_ref": self.checkpoint_ref,
            "checkpoint_revision_ref": self.checkpoint_revision_ref,
            "checkpoint_sequence": self.checkpoint_sequence,
            "finished_at": self.finished_at,
            "proposal_only": True,
            "execution_authorized": False,
            "scheduler_admission_granted": False,
        }

    @property
    def payload_digest(self) -> str:
        return _digest(self.identity_payload())

    def to_mapping(self) -> dict[str, object]:
        return {
            **self.identity_payload(),
            "submission_ref": self.submission_ref,
            "payload_digest": self.payload_digest,
        }


def build_sdf_scheduler_report_submission(
    *,
    invocation_ref: str,
    checkpoint: SDFSearchCheckpoint,
    report: SDFSearchReport,
) -> SDFSchedulerReportSubmission:
    """Build a stable report notification from a verified finished checkpoint."""
    if not isinstance(checkpoint, SDFSearchCheckpoint):
        raise TypeError("checkpoint must be SDFSearchCheckpoint")
    if not isinstance(report, SDFSearchReport):
        raise TypeError("report must be SDFSearchReport")
    identity = checkpoint.run_identity
    if not isinstance(identity, SDFIntakeRunIdentity):
        raise SDFSchedulerReportSubmissionError(
            "SDF report handoff requires an intake-anchored run identity"
        )
    if (
        checkpoint.stage != "finished"
        or checkpoint.final_report_ref != report.report_ref
        or checkpoint.stop_reason != report.stop_reason
        or checkpoint.started_at != report.started_at
        or checkpoint.finished_at != report.finished_at
        or checkpoint.model_calls_used != report.model_calls_used
        or checkpoint.consultations_used != report.consultations_used
        or checkpoint.tool_calls_used != report.tool_calls_used
        or tuple(item.candidate_ref for item in checkpoint.candidates)
        != report.candidate_refs
        or tuple(item.assessment_ref for item in checkpoint.assessments)
        != report.assessment_refs
        or tuple(item.consultation_ref for item in checkpoint.consultations)
        != report.consultation_refs
        or report.source_proposal_ref != identity.source_proposal_ref
        or report.scientist_ref != identity.scientist_ref
    ):
        raise SDFSchedulerReportSubmissionError(
            "SDF report does not match its finished SQL checkpoint"
        )
    if not isinstance(checkpoint.finished_at, str):
        raise SDFSchedulerReportSubmissionError(
            "finished checkpoint has no terminal timestamp"
        )
    run_digest = identity.run_ref.removeprefix("sdf-run:")
    checkpoint_revision_ref = (
        f"context-revision:sdf-run-{run_digest}:{checkpoint.sequence}"
    )
    fields = {
        "schema": SDF_SCHEDULER_REPORT_SUBMISSION_SCHEMA,
        "invocation_ref": invocation_ref,
        "run_ref": identity.run_ref,
        "intake_ref": identity.intake_ref,
        "intake_revision_ref": identity.intake_revision_ref,
        "work_package_ref": identity.work_package_ref,
        "authoritative_request_ref": identity.authoritative_request_ref,
        "authoritative_request_digest": identity.authoritative_request_digest,
        "source_proposal_ref": identity.source_proposal_ref,
        "scientist_ref": identity.scientist_ref,
        "report_ref": report.report_ref,
        "checkpoint_ref": checkpoint.checkpoint_ref,
        "checkpoint_revision_ref": checkpoint_revision_ref,
        "checkpoint_sequence": checkpoint.sequence,
        "finished_at": checkpoint.finished_at,
    }
    submission_ref = "sdf-report-submission:" + _digest({
        **fields,
        "proposal_only": True,
        "execution_authorized": False,
        "scheduler_admission_granted": False,
    })
    return SDFSchedulerReportSubmission(
        **fields,
        submission_ref=submission_ref,
    )


def sdf_scheduler_report_submission_from_mapping(
    value: Mapping[str, Any],
) -> SDFSchedulerReportSubmission:
    keys = frozenset({
        "schema",
        "invocation_ref",
        "run_ref",
        "intake_ref",
        "intake_revision_ref",
        "work_package_ref",
        "authoritative_request_ref",
        "authoritative_request_digest",
        "source_proposal_ref",
        "scientist_ref",
        "report_ref",
        "checkpoint_ref",
        "checkpoint_revision_ref",
        "checkpoint_sequence",
        "finished_at",
        "submission_ref",
        "payload_digest",
        "proposal_only",
        "execution_authorized",
        "scheduler_admission_granted",
    })
    if not isinstance(value, Mapping) or set(value) != keys:
        raise SDFSchedulerReportSubmissionError(
            "SDF Scheduler report submission has missing or unknown fields"
        )
    if (
        value.get("proposal_only") is not True
        or value.get("execution_authorized") is not False
        or value.get("scheduler_admission_granted") is not False
    ):
        raise SDFSchedulerReportSubmissionError(
            "SDF report submission must remain strictly pre-admission"
        )
    fields = {
        key: value[key]
        for key in keys
        if key not in {
            "submission_ref",
            "payload_digest",
            "proposal_only",
            "execution_authorized",
            "scheduler_admission_granted",
        }
    }
    submission = SDFSchedulerReportSubmission(
        **fields,
        submission_ref=value["submission_ref"],
    )
    if (
        submission.to_mapping() != dict(value)
        or submission.payload_digest != value["payload_digest"]
    ):
        raise SDFSchedulerReportSubmissionError(
            "SDF Scheduler report submission mapping is not canonical"
        )
    return submission


__all__ = (
    "SDF_SCHEDULER_REPORT_SUBMISSION_SCHEMA",
    "SDFSchedulerReportSubmission",
    "SDFSchedulerReportSubmissionError",
    "build_sdf_scheduler_report_submission",
    "sdf_scheduler_report_submission_from_mapping",
)
