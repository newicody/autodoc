"""Typed, durable request to start pre-admission SDF analysis from an intake."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

SDF_INTAKE_INVOCATION_SCHEMA = "missipy.research.sdf_intake_invocation.v1"
SDF_RESEARCH_SPECIALIST_COMPONENT_REF = "component:sdf-research-specialist"
SDF_INTAKE_INVOCATION_COMMAND_KIND = "sdf.intake.invoke"
SDF_INTAKE_INVOCATION_ACK_KIND = "sdf.intake.invocation.ack"
SDF_INTAKE_INVOCATION_ACK_SCHEMA = "missipy.research.sdf_intake_invocation_ack.v1"
SDF_INTAKE_INVOCATION_COMMAND_SCHEMA = (
    "missipy.research.sdf_intake_invocation_command.v2"
)
SDF_INTAKE_INVOCATION_RESULT_SCHEMA = (
    "missipy.research.sdf_intake_invocation_result.v1"
)
SDF_INTAKE_INVOCATION_STATUS_SCHEMA = (
    "missipy.research.sdf_intake_invocation_status.v1"
)
SDF_INTAKE_INVOCATION_STATES = frozenset(
    {"requested", "blocked", "started", "completed", "failed"}
)

_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class SDFIntakeInvocationContractError(ValueError):
    """Raised when an intake-triggered SDF request is malformed."""


def _required_ref(name: str, value: object, prefix: str | None = None) -> None:
    if (
        not isinstance(value, str)
        or not _TYPED_REF_RE.fullmatch(value)
        or (prefix is not None and not value.startswith(prefix))
    ):
        suffix = "" if prefix is None else f" with prefix {prefix}"
        raise SDFIntakeInvocationContractError(
            f"{name} must be a typed reference{suffix}"
        )


def _required_digest(name: str, value: object) -> None:
    if not isinstance(value, str) or not _SHA256_RE.fullmatch(value):
        raise SDFIntakeInvocationContractError(
            f"{name} must be a lowercase SHA-256 digest"
        )


def _canonical_digest(payload: Mapping[str, object]) -> str:
    encoded = json.dumps(
        dict(payload),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True, slots=True)
class SDFIntakeInvocationRequest:
    """Immutable SDF request anchored in the human-authored intake.

    The Copilot proposal reference is retained for lineage only. The authority
    for the analysis is the separately identified human request and its digest.
    """

    schema: str
    invocation_ref: str
    intake_ref: str
    intake_revision_ref: str
    work_package_ref: str
    authoritative_request_ref: str
    authoritative_request_digest: str
    source_proposal_ref: str
    subject_artifact_ref: str
    scientist_ref: str
    created_at: str

    def __post_init__(self) -> None:
        if self.schema != SDF_INTAKE_INVOCATION_SCHEMA:
            raise SDFIntakeInvocationContractError(
                "unsupported SDF intake invocation schema"
            )
        _required_ref("intake_ref", self.intake_ref, "github-research-intake:")
        _required_ref(
            "intake_revision_ref",
            self.intake_revision_ref,
            "context-revision:",
        )
        _required_ref(
            "work_package_ref",
            self.work_package_ref,
            "research-work-package:",
        )
        _required_ref(
            "authoritative_request_ref",
            self.authoritative_request_ref,
            "github-request:",
        )
        _required_digest(
            "authoritative_request_digest",
            self.authoritative_request_digest,
        )
        _required_ref("source_proposal_ref", self.source_proposal_ref)
        _required_ref(
            "subject_artifact_ref", self.subject_artifact_ref, "artifact:"
        )
        _required_ref(
            "scientist_ref", self.scientist_ref, "research-scientist:"
        )
        _required_ref("invocation_ref", self.invocation_ref, "sdf-intake-invocation:")
        if not isinstance(self.created_at, str) or not self.created_at.endswith("Z"):
            raise SDFIntakeInvocationContractError(
                "created_at must be an explicit UTC timestamp"
            )
        try:
            datetime.fromisoformat(self.created_at)
        except ValueError as exc:
            raise SDFIntakeInvocationContractError(
                "created_at must be an ISO-8601 UTC timestamp"
            ) from exc
        expected = "sdf-intake-invocation:" + _canonical_digest(
            self.identity_payload()
        )
        if self.invocation_ref != expected:
            raise SDFIntakeInvocationContractError(
                "invocation_ref does not match the canonical intake identity"
            )

    def identity_payload(self) -> dict[str, object]:
        return {
            "schema": SDF_INTAKE_INVOCATION_SCHEMA,
            "intake_ref": self.intake_ref,
            "intake_revision_ref": self.intake_revision_ref,
            "work_package_ref": self.work_package_ref,
            "authoritative_request_ref": self.authoritative_request_ref,
            "authoritative_request_digest": self.authoritative_request_digest,
            "source_proposal_ref": self.source_proposal_ref,
            "subject_artifact_ref": self.subject_artifact_ref,
            "scientist_ref": self.scientist_ref,
            "created_at": self.created_at,
        }

    @property
    def suffix(self) -> str:
        return self.invocation_ref.removeprefix("sdf-intake-invocation:")

    @property
    def context_ref(self) -> str:
        return f"context:sdf-intake-invocation-{self.suffix}"

    @property
    def object_ref(self) -> str:
        return f"sdf-intake-invocation-object:{self.suffix}"

    @property
    def revision_ref(self) -> str:
        return f"context-revision:sdf-intake-invocation-{self.suffix}:1"

    def to_mapping(self) -> dict[str, object]:
        return {
            **self.identity_payload(),
            "invocation_ref": self.invocation_ref,
        }


def build_sdf_intake_invocation_request(
    *,
    intake_ref: str,
    intake_revision_ref: str,
    work_package_ref: str,
    authoritative_request_ref: str,
    authoritative_request_digest: str,
    source_proposal_ref: str,
    subject_artifact_ref: str,
    scientist_ref: str,
    created_at: str,
) -> SDFIntakeInvocationRequest:
    """Create the same invocation reference for an exact intake replay."""
    payload = {
        "schema": SDF_INTAKE_INVOCATION_SCHEMA,
        "intake_ref": intake_ref,
        "intake_revision_ref": intake_revision_ref,
        "work_package_ref": work_package_ref,
        "authoritative_request_ref": authoritative_request_ref,
        "authoritative_request_digest": authoritative_request_digest,
        "source_proposal_ref": source_proposal_ref,
        "subject_artifact_ref": subject_artifact_ref,
        "scientist_ref": scientist_ref,
        "created_at": created_at,
    }
    return SDFIntakeInvocationRequest(
        **payload,
        invocation_ref="sdf-intake-invocation:" + _canonical_digest(payload),
    )


def build_sdf_intake_invocation_request_from_source_artifact(
    *,
    intake_ref: str,
    intake_revision_ref: str,
    work_package_ref: str,
    request_artifact_ref: str,
    authoritative_request_digest: str,
    source_proposal_ref: str,
    subject_artifact_ref: str,
    scientist_ref: str,
    created_at: str,
) -> SDFIntakeInvocationRequest:
    """Bind a verified source Issue artifact to its durable SDF invocation."""
    return build_sdf_intake_invocation_request(
        intake_ref=intake_ref,
        intake_revision_ref=intake_revision_ref,
        work_package_ref=work_package_ref,
        authoritative_request_ref=request_artifact_ref,
        authoritative_request_digest=authoritative_request_digest,
        source_proposal_ref=source_proposal_ref,
        subject_artifact_ref=subject_artifact_ref,
        scientist_ref=scientist_ref,
        created_at=created_at,
    )


def sdf_intake_invocation_request_from_mapping(
    value: Mapping[str, Any],
) -> SDFIntakeInvocationRequest:
    """Rebuild and strictly validate one invocation request mapping."""
    keys = frozenset(
        {
            "schema",
            "invocation_ref",
            "intake_ref",
            "intake_revision_ref",
            "work_package_ref",
            "authoritative_request_ref",
            "authoritative_request_digest",
            "source_proposal_ref",
            "subject_artifact_ref",
            "scientist_ref",
            "created_at",
        }
    )
    if not isinstance(value, Mapping) or set(value) != keys:
        raise SDFIntakeInvocationContractError(
            "SDF intake invocation mapping has missing or unknown fields"
        )
    request = SDFIntakeInvocationRequest(**dict(value))
    if request.to_mapping() != dict(value):
        raise SDFIntakeInvocationContractError(
            "SDF intake invocation mapping is not canonical"
        )
    return request


__all__ = (
    "SDF_INTAKE_INVOCATION_ACK_KIND",
    "SDF_INTAKE_INVOCATION_ACK_SCHEMA",
    "SDF_INTAKE_INVOCATION_COMMAND_KIND",
    "SDF_INTAKE_INVOCATION_COMMAND_SCHEMA",
    "SDF_INTAKE_INVOCATION_RESULT_SCHEMA",
    "SDF_INTAKE_INVOCATION_SCHEMA",
    "SDF_INTAKE_INVOCATION_STATES",
    "SDF_INTAKE_INVOCATION_STATUS_SCHEMA",
    "SDF_RESEARCH_SPECIALIST_COMPONENT_REF",
    "SDFIntakeInvocationContractError",
    "SDFIntakeInvocationRequest",
    "build_sdf_intake_invocation_request",
    "build_sdf_intake_invocation_request_from_source_artifact",
    "sdf_intake_invocation_request_from_mapping",
)
