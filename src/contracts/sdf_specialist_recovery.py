"""Stable SDF run identity and immutable bounded-search recovery contracts.

These contracts describe resumable state only. They do not create persistence,
a gateway, a Scheduler hook or an execution path.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Literal

from contracts.sdf_specialist import (
    SDF_SEARCH_BUDGET_SCHEMA,
    SDFCandidateAssessment,
    SDFConsultation,
    SDFPlanCandidate,
    SDFSearchBudget,
)

SDF_RUN_IDENTITY_SCHEMA = "missipy.research.sdf_run_identity.v1"
SDF_INTAKE_RUN_IDENTITY_SCHEMA = "missipy.research.sdf_intake_run_identity.v1"
SDF_GATEWAY_OPERATION_RECEIPT_SCHEMA = (
    "missipy.research.sdf_gateway_operation_receipt.v1"
)
SDF_SEARCH_CHECKPOINT_SCHEMA_V1 = "missipy.research.sdf_search_checkpoint.v1"
SDF_SEARCH_CHECKPOINT_SCHEMA = "missipy.research.sdf_search_checkpoint.v2"
SDF_SEARCH_ALGORITHM_VERSION = "missipy.research.sdf_search_algorithm.v2"

SDF_GATEWAY_OPERATIONS = frozenset({"consult", "assess", "propose_variants"})
SDF_GATEWAY_OPERATION_STATES = frozenset({"prepared", "ambiguous", "acknowledged"})
SDF_SEARCH_STAGES = frozenset(
    {"ready", "consult", "assess", "propose_variants", "finished"}
)
SDF_STOP_REASONS = frozenset(
    {
        "frontier_exhausted",
        "candidate_budget",
        "depth_budget",
        "model_budget",
        "tool_budget",
        "consultation_budget",
    }
)

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")


class SDFRecoveryContractError(ValueError):
    """Raised when a stable SDF identity or recovery snapshot is invalid."""


def _canonical_digest(payload: dict[str, object]) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _validate_ref(name: str, value: object, prefix: str | None = None) -> None:
    if (
        not isinstance(value, str)
        or not _TYPED_REF_RE.fullmatch(value)
        or (prefix is not None and not value.startswith(prefix))
    ):
        suffix = "" if prefix is None else f" with prefix {prefix}"
        raise SDFRecoveryContractError(f"{name} must be a typed reference{suffix}")


def _validate_digest(name: str, value: object) -> None:
    if not isinstance(value, str) or not _SHA256_RE.fullmatch(value):
        raise SDFRecoveryContractError(f"{name} must be a lowercase SHA-256 digest")


def _validate_text(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise SDFRecoveryContractError(f"{name} must not be empty")


def _validate_count(name: str, value: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise SDFRecoveryContractError(f"{name} must be a non-negative integer")


def _unique_refs(name: str, values: tuple[str, ...]) -> tuple[str, ...]:
    refs = tuple(values)
    for value in refs:
        _validate_ref(name, value)
    if len(refs) != len(set(refs)):
        raise SDFRecoveryContractError(f"{name} must not contain duplicates")
    return refs


def _run_identity_payload(
    *,
    scheduler_command_ref: str,
    work_package_ref: str,
    source_proposal_ref: str,
    provenance_root_digest: str,
    scientist_ref: str,
) -> dict[str, object]:
    return {
        "schema": SDF_RUN_IDENTITY_SCHEMA,
        "scheduler_command_ref": scheduler_command_ref,
        "work_package_ref": work_package_ref,
        "source_proposal_ref": source_proposal_ref,
        "provenance_root_digest": provenance_root_digest,
        "scientist_ref": scientist_ref,
    }


@dataclass(frozen=True, slots=True)
class SDFRunIdentity:
    """Stable identity anchored in the claimed command and reread input lineage."""

    schema: str
    run_ref: str
    scheduler_command_ref: str
    work_package_ref: str
    source_proposal_ref: str
    provenance_root_digest: str
    scientist_ref: str

    def __post_init__(self) -> None:
        if self.schema != SDF_RUN_IDENTITY_SCHEMA:
            raise SDFRecoveryContractError("unsupported SDF run identity schema")
        _validate_ref("scheduler_command_ref", self.scheduler_command_ref)
        _validate_ref(
            "work_package_ref", self.work_package_ref, "research-work-package:"
        )
        _validate_ref("source_proposal_ref", self.source_proposal_ref)
        _validate_digest("provenance_root_digest", self.provenance_root_digest)
        _validate_ref("scientist_ref", self.scientist_ref, "research-scientist:")
        expected = "sdf-run:" + _canonical_digest(
            _run_identity_payload(
                scheduler_command_ref=self.scheduler_command_ref,
                work_package_ref=self.work_package_ref,
                source_proposal_ref=self.source_proposal_ref,
                provenance_root_digest=self.provenance_root_digest,
                scientist_ref=self.scientist_ref,
            )
        )
        if self.run_ref != expected:
            raise SDFRecoveryContractError(
                "run_ref does not match the canonical command and input identity"
            )

    @property
    def evidence_refs(self) -> tuple[str, ...]:
        return (
            self.scheduler_command_ref,
            self.work_package_ref,
            self.source_proposal_ref,
        )


def build_sdf_run_identity(
    *,
    scheduler_command_ref: str,
    work_package_ref: str,
    source_proposal_ref: str,
    provenance_root_digest: str,
    scientist_ref: str,
) -> SDFRunIdentity:
    """Build the same run reference for the same validated command/input lineage."""
    payload = _run_identity_payload(
        scheduler_command_ref=scheduler_command_ref,
        work_package_ref=work_package_ref,
        source_proposal_ref=source_proposal_ref,
        provenance_root_digest=provenance_root_digest,
        scientist_ref=scientist_ref,
    )
    return SDFRunIdentity(
        schema=SDF_RUN_IDENTITY_SCHEMA,
        run_ref="sdf-run:" + _canonical_digest(payload),
        scheduler_command_ref=scheduler_command_ref,
        work_package_ref=work_package_ref,
        source_proposal_ref=source_proposal_ref,
        provenance_root_digest=provenance_root_digest,
        scientist_ref=scientist_ref,
    )


@dataclass(frozen=True, slots=True)
class SDFIntakeRunIdentity:
    """Stable run identity anchored before any Scheduler command exists."""

    schema: str
    run_ref: str
    intake_ref: str
    intake_revision_ref: str
    authoritative_request_ref: str
    authoritative_request_digest: str
    work_package_ref: str
    source_proposal_ref: str
    provenance_root_digest: str
    scientist_ref: str

    def __post_init__(self) -> None:
        if self.schema != SDF_INTAKE_RUN_IDENTITY_SCHEMA:
            raise SDFRecoveryContractError(
                "unsupported SDF intake run identity schema"
            )
        _validate_ref("intake_ref", self.intake_ref, "github-research-intake:")
        _validate_ref(
            "intake_revision_ref",
            self.intake_revision_ref,
            "context-revision:",
        )
        _validate_ref(
            "authoritative_request_ref",
            self.authoritative_request_ref,
            "github-request:",
        )
        _validate_digest(
            "authoritative_request_digest", self.authoritative_request_digest
        )
        _validate_ref(
            "work_package_ref", self.work_package_ref, "research-work-package:"
        )
        _validate_ref("source_proposal_ref", self.source_proposal_ref)
        _validate_digest("provenance_root_digest", self.provenance_root_digest)
        _validate_ref("scientist_ref", self.scientist_ref, "research-scientist:")
        expected = "sdf-run:" + _canonical_digest(
            _intake_run_identity_payload(
                intake_ref=self.intake_ref,
                intake_revision_ref=self.intake_revision_ref,
                authoritative_request_ref=self.authoritative_request_ref,
                authoritative_request_digest=self.authoritative_request_digest,
                work_package_ref=self.work_package_ref,
                source_proposal_ref=self.source_proposal_ref,
                provenance_root_digest=self.provenance_root_digest,
                scientist_ref=self.scientist_ref,
            )
        )
        if self.run_ref != expected:
            raise SDFRecoveryContractError(
                "run_ref does not match the canonical intake identity"
            )

    @property
    def evidence_refs(self) -> tuple[str, ...]:
        return (
            self.intake_ref,
            self.intake_revision_ref,
            self.authoritative_request_ref,
            self.work_package_ref,
            self.source_proposal_ref,
        )


def _intake_run_identity_payload(
    *,
    intake_ref: str,
    intake_revision_ref: str,
    authoritative_request_ref: str,
    authoritative_request_digest: str,
    work_package_ref: str,
    source_proposal_ref: str,
    provenance_root_digest: str,
    scientist_ref: str,
) -> dict[str, object]:
    return {
        "schema": SDF_INTAKE_RUN_IDENTITY_SCHEMA,
        "intake_ref": intake_ref,
        "intake_revision_ref": intake_revision_ref,
        "authoritative_request_ref": authoritative_request_ref,
        "authoritative_request_digest": authoritative_request_digest,
        "work_package_ref": work_package_ref,
        "source_proposal_ref": source_proposal_ref,
        "provenance_root_digest": provenance_root_digest,
        "scientist_ref": scientist_ref,
    }


def build_sdf_intake_run_identity(
    *,
    intake_ref: str,
    intake_revision_ref: str,
    authoritative_request_ref: str,
    authoritative_request_digest: str,
    work_package_ref: str,
    source_proposal_ref: str,
    provenance_root_digest: str,
    scientist_ref: str,
) -> SDFIntakeRunIdentity:
    """Build an idempotent SDF identity from the accepted intake provenance."""
    payload = _intake_run_identity_payload(
        intake_ref=intake_ref,
        intake_revision_ref=intake_revision_ref,
        authoritative_request_ref=authoritative_request_ref,
        authoritative_request_digest=authoritative_request_digest,
        work_package_ref=work_package_ref,
        source_proposal_ref=source_proposal_ref,
        provenance_root_digest=provenance_root_digest,
        scientist_ref=scientist_ref,
    )
    return SDFIntakeRunIdentity(
        schema=SDF_INTAKE_RUN_IDENTITY_SCHEMA,
        run_ref="sdf-run:" + _canonical_digest(payload),
        intake_ref=intake_ref,
        intake_revision_ref=intake_revision_ref,
        authoritative_request_ref=authoritative_request_ref,
        authoritative_request_digest=authoritative_request_digest,
        work_package_ref=work_package_ref,
        source_proposal_ref=source_proposal_ref,
        provenance_root_digest=provenance_root_digest,
        scientist_ref=scientist_ref,
    )


def build_sdf_gateway_idempotency_key(
    *,
    run_ref: str,
    operation: Literal["consult", "assess", "propose_variants"],
    candidate_ref: str,
    recipient_ref: str,
) -> str:
    """Derive a stable operation key from the run, candidate, operation and target."""
    _validate_ref("run_ref", run_ref, "sdf-run:")
    _validate_ref("candidate_ref", candidate_ref, "sdf-candidate:")
    _validate_ref("recipient_ref", recipient_ref)
    if not isinstance(operation, str) or operation not in SDF_GATEWAY_OPERATIONS:
        raise SDFRecoveryContractError("unsupported SDF gateway operation")
    return "sdf-idempotency:" + _canonical_digest(
        {
            "schema": SDF_GATEWAY_OPERATION_RECEIPT_SCHEMA,
            "run_ref": run_ref,
            "operation": operation,
            "candidate_ref": candidate_ref,
            "recipient_ref": recipient_ref,
        }
    )


@dataclass(frozen=True, slots=True)
class SDFGatewayOperationReceipt:
    """Append-only evidence for one recipient-scoped gateway operation."""

    schema: str
    idempotency_key: str
    run_ref: str
    operation: Literal["consult", "assess", "propose_variants"]
    candidate_ref: str
    recipient_ref: str
    request_digest: str
    state: Literal["prepared", "ambiguous", "acknowledged"]
    gateway_receipt_ref: str | None = None
    response_digest: str | None = None
    result_refs: tuple[str, ...] = ()
    model_calls_used: int = 0
    consultations_used: int = 0
    tool_calls_used: int = 0

    def __post_init__(self) -> None:
        if self.schema != SDF_GATEWAY_OPERATION_RECEIPT_SCHEMA:
            raise SDFRecoveryContractError(
                "unsupported SDF gateway receipt schema"
            )
        _validate_ref("run_ref", self.run_ref, "sdf-run:")
        _validate_ref("candidate_ref", self.candidate_ref, "sdf-candidate:")
        _validate_ref("recipient_ref", self.recipient_ref)
        _validate_digest("request_digest", self.request_digest)
        expected_key = build_sdf_gateway_idempotency_key(
            run_ref=self.run_ref,
            operation=self.operation,
            candidate_ref=self.candidate_ref,
            recipient_ref=self.recipient_ref,
        )
        if self.idempotency_key != expected_key:
            raise SDFRecoveryContractError(
                "idempotency_key does not match the operation lineage"
            )
        if (
            not isinstance(self.state, str)
            or self.state not in SDF_GATEWAY_OPERATION_STATES
        ):
            raise SDFRecoveryContractError("unsupported gateway operation state")
        results = _unique_refs("result_refs", self.result_refs)
        object.__setattr__(self, "result_refs", results)
        for name in ("model_calls_used", "consultations_used", "tool_calls_used"):
            _validate_count(name, getattr(self, name))

        if self.state != "acknowledged":
            if (
                self.gateway_receipt_ref is not None
                or self.response_digest is not None
                or results
                or self.model_calls_used
                or self.consultations_used
                or self.tool_calls_used
            ):
                raise SDFRecoveryContractError(
                    "unacknowledged operations cannot claim a receipt, result or usage"
                )
            return

        _validate_ref("gateway_receipt_ref", self.gateway_receipt_ref)
        _validate_digest("response_digest", self.response_digest)
        expected_prefix = {
            "consult": "sdf-consultation:",
            "assess": "sdf-assessment:",
            "propose_variants": "sdf-candidate:",
        }[self.operation]
        if any(not value.startswith(expected_prefix) for value in results):
            raise SDFRecoveryContractError(
                "gateway result references do not match the operation"
            )
        if self.operation == "consult":
            if self.consultations_used != len(results):
                raise SDFRecoveryContractError(
                    "consultation usage must match the acknowledged result count"
                )
        elif self.consultations_used:
            raise SDFRecoveryContractError(
                "only consultation operations may consume consultation count"
            )
        if self.operation == "assess" and len(results) != 1:
            raise SDFRecoveryContractError(
                "an acknowledged assessment operation must return exactly "
                "one assessment"
            )


def _budget_payload(budget: SDFSearchBudget) -> dict[str, object]:
    return {
        "schema": budget.schema,
        "max_candidates": budget.max_candidates,
        "max_depth": budget.max_depth,
        "max_model_calls": budget.max_model_calls,
        "max_consultations": budget.max_consultations,
        "max_tool_calls": budget.max_tool_calls,
    }


def sdf_search_budget_digest(budget: SDFSearchBudget) -> str:
    """Return the deterministic digest of the complete operational budget."""
    if not isinstance(budget, SDFSearchBudget):
        raise TypeError("budget must be SDFSearchBudget")
    return _canonical_digest(_budget_payload(budget))


def _checkpoint_ref(run_ref: str, sequence: int) -> str:
    digest = run_ref.removeprefix("sdf-run:")
    return f"sdf-search-checkpoint:{digest}:{sequence}"


@dataclass(frozen=True, slots=True)
class SDFSearchCheckpoint:
    """Complete immutable snapshot of the bounded SDF exploration frontier."""

    schema: str
    checkpoint_ref: str
    run_identity: SDFRunIdentity | SDFIntakeRunIdentity
    sequence: int
    previous_checkpoint_ref: str | None
    previous_revision_ref: str | None
    algorithm_version: str
    budget: SDFSearchBudget
    budget_digest: str
    stage: Literal["ready", "consult", "assess", "propose_variants", "finished"]
    frontier_candidate_refs: tuple[str, ...]
    candidates: tuple[SDFPlanCandidate, ...]
    completed_candidate_refs: tuple[str, ...]
    consultations: tuple[SDFConsultation, ...]
    assessments: tuple[SDFCandidateAssessment, ...]
    operation_receipts: tuple[SDFGatewayOperationReceipt, ...]
    model_calls_used: int
    consultations_used: int
    tool_calls_used: int
    active_candidate_ref: str | None = None
    final_report_ref: str | None = None
    stop_reason: str | None = None
    started_at: str | None = None
    finished_at: str | None = None

    def __post_init__(self) -> None:
        if self.schema not in {
            SDF_SEARCH_CHECKPOINT_SCHEMA_V1,
            SDF_SEARCH_CHECKPOINT_SCHEMA,
        }:
            raise SDFRecoveryContractError("unsupported SDF checkpoint schema")
        if not isinstance(self.run_identity, (SDFRunIdentity, SDFIntakeRunIdentity)):
            raise TypeError("run_identity must be a command- or intake-anchored SDF identity")
        if not isinstance(self.budget, SDFSearchBudget):
            raise TypeError("budget must be SDFSearchBudget")
        if (
            isinstance(self.sequence, bool)
            or not isinstance(self.sequence, int)
            or self.sequence < 1
        ):
            raise SDFRecoveryContractError(
                "checkpoint sequence must be a positive integer"
            )
        if self.checkpoint_ref != _checkpoint_ref(
            self.run_identity.run_ref, self.sequence
        ):
            raise SDFRecoveryContractError(
                "checkpoint_ref must be deterministic for its run and sequence"
            )
        if self.sequence == 1:
            if (
                self.previous_checkpoint_ref is not None
                or self.previous_revision_ref is not None
            ):
                raise SDFRecoveryContractError(
                    "the first checkpoint cannot identify a previous "
                    "checkpoint or revision"
                )
        else:
            expected_parent = _checkpoint_ref(
                self.run_identity.run_ref, self.sequence - 1
            )
            if self.previous_checkpoint_ref != expected_parent:
                raise SDFRecoveryContractError(
                    "checkpoint lineage must reference the previous sequence "
                    "in the same run"
                )
            _validate_ref(
                "previous_revision_ref",
                self.previous_revision_ref,
                "context-revision:",
            )
        _validate_text("algorithm_version", self.algorithm_version)
        _validate_digest("budget_digest", self.budget_digest)
        if self.budget.schema != SDF_SEARCH_BUDGET_SCHEMA:
            raise SDFRecoveryContractError("unsupported checkpoint budget schema")
        if self.budget_digest != sdf_search_budget_digest(self.budget):
            raise SDFRecoveryContractError(
                "budget_digest does not match the budget mapping"
            )
        if not isinstance(self.stage, str) or self.stage not in SDF_SEARCH_STAGES:
            raise SDFRecoveryContractError("unsupported SDF checkpoint stage")

        candidates = tuple(self.candidates)
        if not candidates or not all(
            isinstance(item, SDFPlanCandidate) for item in candidates
        ):
            raise SDFRecoveryContractError(
                "checkpoint must retain at least one typed candidate"
            )
        candidate_by_ref = {item.candidate_ref: item for item in candidates}
        if len(candidate_by_ref) != len(candidates):
            raise SDFRecoveryContractError(
                "checkpoint candidate references must be unique"
            )
        root_candidates = tuple(item for item in candidates if item.depth == 0)
        if len(root_candidates) != 1:
            raise SDFRecoveryContractError(
                "checkpoint must retain exactly one root candidate"
            )
        if self.started_at is None and self.schema == SDF_SEARCH_CHECKPOINT_SCHEMA_V1:
            object.__setattr__(self, "started_at", root_candidates[0].created_at)
        elif (
            not isinstance(self.started_at, str)
            or not self.started_at.endswith("Z")
        ):
            raise SDFRecoveryContractError(
                "started_at must be an explicit UTC timestamp"
            )
        if self.finished_at is not None and (
            not isinstance(self.finished_at, str)
            or not self.finished_at.endswith("Z")
        ):
            raise SDFRecoveryContractError(
                "finished_at must be an explicit UTC timestamp"
            )
        if len(candidates) > self.budget.max_candidates:
            raise SDFRecoveryContractError("checkpoint exceeds the candidate budget")
        for candidate in candidates:
            if (
                candidate.work_package_ref != self.run_identity.work_package_ref
                or candidate.source_proposal_ref
                != self.run_identity.source_proposal_ref
            ):
                raise SDFRecoveryContractError(
                    "checkpoint candidate changed the run's source or work package"
                )
            if candidate.depth > self.budget.max_depth:
                raise SDFRecoveryContractError("checkpoint exceeds the depth budget")
            if (
                candidate.parent_candidate_ref is not None
                and candidate.parent_candidate_ref not in candidate_by_ref
            ):
                raise SDFRecoveryContractError(
                    "checkpoint candidate parent is absent from the retained lineage"
                )
        object.__setattr__(self, "candidates", candidates)

        frontier = _unique_refs(
            "frontier_candidate_refs", self.frontier_candidate_refs
        )
        completed = _unique_refs(
            "completed_candidate_refs", self.completed_candidate_refs
        )
        candidate_refs = set(candidate_by_ref)
        if not set(frontier).issubset(candidate_refs):
            raise SDFRecoveryContractError("frontier contains an unknown candidate")
        if not set(completed).issubset(candidate_refs):
            raise SDFRecoveryContractError(
                "completed set contains an unknown candidate"
            )
        if self.active_candidate_ref is not None:
            _validate_ref(
                "active_candidate_ref",
                self.active_candidate_ref,
                "sdf-candidate:",
            )
            if self.active_candidate_ref not in candidate_refs:
                raise SDFRecoveryContractError(
                    "active candidate is not in the checkpoint"
                )
        partitions = set(frontier) | set(completed)
        if self.active_candidate_ref is not None:
            if self.active_candidate_ref in partitions:
                raise SDFRecoveryContractError(
                    "active candidate cannot also be queued or completed"
                )
            partitions.add(self.active_candidate_ref)
        if partitions != candidate_refs or (
            len(frontier) + len(completed) + (self.active_candidate_ref is not None)
            != len(candidate_refs)
        ):
            raise SDFRecoveryContractError(
                "every candidate must be exactly queued, active or completed"
            )
        object.__setattr__(self, "frontier_candidate_refs", frontier)
        object.__setattr__(self, "completed_candidate_refs", completed)
        processed_candidate_refs = set(completed)
        if self.active_candidate_ref is not None:
            processed_candidate_refs.add(self.active_candidate_ref)
        for candidate in candidates:
            if (
                candidate.parent_candidate_ref is not None
                and candidate.parent_candidate_ref not in processed_candidate_refs
            ):
                raise SDFRecoveryContractError(
                    "candidate variants must descend from a processed or active parent"
                )

        consultations = tuple(self.consultations)
        if not all(isinstance(item, SDFConsultation) for item in consultations):
            raise SDFRecoveryContractError(
                "consultations must be typed SDFConsultation values"
            )
        consultation_by_ref = {item.consultation_ref: item for item in consultations}
        if len(consultation_by_ref) != len(consultations):
            raise SDFRecoveryContractError("consultation references must be unique")
        if any(item.candidate_ref not in candidate_refs for item in consultations):
            raise SDFRecoveryContractError(
                "consultation references an unknown candidate"
            )
        if any(
            item.candidate_ref not in processed_candidate_refs
            for item in consultations
        ):
            raise SDFRecoveryContractError(
                "consultations cannot belong to candidates still waiting "
                "in the frontier"
            )
        object.__setattr__(self, "consultations", consultations)

        assessments = tuple(self.assessments)
        if not all(isinstance(item, SDFCandidateAssessment) for item in assessments):
            raise SDFRecoveryContractError(
                "assessments must be typed SDFCandidateAssessment values"
            )
        assessment_by_ref = {item.assessment_ref: item for item in assessments}
        assessment_by_candidate = {item.candidate_ref: item for item in assessments}
        if (
            len(assessment_by_ref) != len(assessments)
            or len(assessment_by_candidate) != len(assessments)
        ):
            raise SDFRecoveryContractError(
                "assessment references and candidate ownership must be unique"
            )
        if any(item.candidate_ref not in candidate_refs for item in assessments):
            raise SDFRecoveryContractError("assessment references an unknown candidate")
        if not set(completed).issubset(assessment_by_candidate):
            raise SDFRecoveryContractError(
                "completed candidates must have an assessment"
            )
        expected_assessed_refs = set(completed)
        if self.stage == "propose_variants" and self.active_candidate_ref is not None:
            expected_assessed_refs.add(self.active_candidate_ref)
        if set(assessment_by_candidate) != expected_assessed_refs:
            raise SDFRecoveryContractError(
                "assessments must match completed candidates and the active "
                "variant-generation candidate"
            )
        object.__setattr__(self, "assessments", assessments)

        if self.stage == "ready":
            if self.active_candidate_ref is not None or not frontier:
                raise SDFRecoveryContractError(
                    "ready checkpoints require a non-empty frontier and "
                    "no active candidate"
                )
            if (
                self.final_report_ref is not None
                or self.stop_reason is not None
                or self.finished_at is not None
            ):
                raise SDFRecoveryContractError(
                    "ready checkpoints cannot claim final report, stop reason "
                    "or finish time"
                )
        elif self.stage == "finished":
            if (
                self.finished_at is None
                and self.schema != SDF_SEARCH_CHECKPOINT_SCHEMA_V1
            ):
                raise SDFRecoveryContractError(
                    "finished checkpoint requires a finished_at timestamp"
                )
            if self.active_candidate_ref is not None:
                raise SDFRecoveryContractError(
                    "finished checkpoints cannot retain an active candidate"
                )
            _validate_ref(
                "final_report_ref", self.final_report_ref, "sdf-search-report:"
            )
            if (
                not isinstance(self.stop_reason, str)
                or self.stop_reason not in SDF_STOP_REASONS
            ):
                raise SDFRecoveryContractError(
                    "finished checkpoint requires a valid stop reason"
                )
            if (
                self.stop_reason in {"frontier_exhausted", "depth_budget"}
                and frontier
            ):
                raise SDFRecoveryContractError(
                    "an exhausted or depth-limited final checkpoint cannot "
                    "retain a frontier"
                )
            if (
                self.stop_reason == "candidate_budget"
                and len(candidates) < self.budget.max_candidates
            ):
                raise SDFRecoveryContractError(
                    "candidate budget stop requires the candidate ceiling to be reached"
                )
            if (
                self.stop_reason == "model_budget"
                and self.model_calls_used < self.budget.max_model_calls
            ):
                raise SDFRecoveryContractError(
                    "model budget stop requires the model-call ceiling to be reached"
                )
            if (
                self.stop_reason == "tool_budget"
                and self.tool_calls_used < self.budget.max_tool_calls
            ):
                raise SDFRecoveryContractError(
                    "tool budget stop requires the tool-call ceiling to be reached"
                )
            if (
                self.stop_reason == "consultation_budget"
                and (
                    self.consultations_used < self.budget.max_consultations
                    or not frontier
                )
            ):
                raise SDFRecoveryContractError(
                    "consultation budget stop requires an exhausted consultation "
                    "ceiling and a pending frontier"
                )
            if self.stop_reason == "depth_budget" and not any(
                candidate.depth == self.budget.max_depth
                and candidate.candidate_ref in completed
                for candidate in candidates
            ):
                raise SDFRecoveryContractError(
                    "depth budget stop requires a completed candidate at max_depth"
                )
        else:
            if self.finished_at is not None:
                raise SDFRecoveryContractError(
                    "in-progress checkpoints cannot claim finished_at"
                )
            if self.active_candidate_ref is None:
                raise SDFRecoveryContractError(
                    "an in-progress stage requires an active candidate"
                )
            if self.final_report_ref is not None or self.stop_reason is not None:
                raise SDFRecoveryContractError(
                    "an in-progress checkpoint cannot identify a final report"
                )
            active_assessed = self.active_candidate_ref in assessment_by_candidate
            if self.stage in {"consult", "assess"} and active_assessed:
                raise SDFRecoveryContractError(
                    "consult/assess stage cannot already contain the active assessment"
                )
            if self.stage == "propose_variants" and not active_assessed:
                raise SDFRecoveryContractError(
                    "variant generation requires the active candidate assessment"
                )

        receipts = tuple(self.operation_receipts)
        if not all(
            isinstance(item, SDFGatewayOperationReceipt) for item in receipts
        ):
            raise SDFRecoveryContractError(
                "operation_receipts must contain typed gateway receipts"
            )
        receipt_keys = tuple(item.idempotency_key for item in receipts)
        if len(receipt_keys) != len(set(receipt_keys)):
            raise SDFRecoveryContractError("gateway idempotency keys must be unique")
        acknowledged_consultations: list[str] = []
        acknowledged_assessments: list[str] = []
        acknowledged_variants: list[str] = []
        for receipt in receipts:
            if receipt.run_ref != self.run_identity.run_ref:
                raise SDFRecoveryContractError("gateway receipt belongs to another run")
            if receipt.candidate_ref not in candidate_refs:
                raise SDFRecoveryContractError(
                    "gateway receipt references an unknown candidate"
                )
            if receipt.state != "acknowledged":
                if receipt.candidate_ref != self.active_candidate_ref:
                    raise SDFRecoveryContractError(
                        "unresolved gateway operations must belong to "
                        "the active candidate"
                    )
                expected_stage = {
                    "consult": "consult",
                    "assess": "assess",
                    "propose_variants": "propose_variants",
                }[receipt.operation]
                if self.stage != expected_stage:
                    raise SDFRecoveryContractError(
                        "unresolved gateway operation must match the checkpoint stage"
                    )
                continue
            if receipt.candidate_ref not in processed_candidate_refs:
                raise SDFRecoveryContractError(
                    "acknowledged operations must belong to a processed "
                    "or active candidate"
                )
            if receipt.operation == "consult":
                for result_ref in receipt.result_refs:
                    consultation = consultation_by_ref.get(result_ref)
                    if (
                        consultation is None
                        or consultation.candidate_ref != receipt.candidate_ref
                    ):
                        raise SDFRecoveryContractError(
                            "consultation receipt result is absent from "
                            "checkpoint state"
                        )
                    acknowledged_consultations.append(result_ref)
            elif receipt.operation == "assess":
                assessment = assessment_by_ref.get(receipt.result_refs[0])
                if (
                    assessment is None
                    or assessment.candidate_ref != receipt.candidate_ref
                    or assessment.model_call_count != receipt.model_calls_used
                    or assessment.tool_call_count != receipt.tool_calls_used
                ):
                    raise SDFRecoveryContractError(
                        "assessment receipt does not match checkpoint assessment"
                    )
                acknowledged_assessments.extend(receipt.result_refs)
            else:
                parent_ref = receipt.candidate_ref
                parent = candidate_by_ref[parent_ref]
                for result_ref in receipt.result_refs:
                    variant = candidate_by_ref.get(result_ref)
                    if (
                        variant is None
                        or variant.parent_candidate_ref != parent_ref
                        or variant.depth != parent.depth + 1
                    ):
                        raise SDFRecoveryContractError(
                            "variant receipt result is absent or has invalid lineage"
                        )
                    acknowledged_variants.append(result_ref)
        if (
            len(acknowledged_consultations) != len(set(acknowledged_consultations))
            or set(acknowledged_consultations) != set(consultation_by_ref)
        ):
            raise SDFRecoveryContractError(
                "every retained consultation must have one acknowledged gateway receipt"
            )
        if (
            len(acknowledged_assessments) != len(set(acknowledged_assessments))
            or set(acknowledged_assessments) != set(assessment_by_ref)
        ):
            raise SDFRecoveryContractError(
                "every retained assessment must have one acknowledged gateway receipt"
            )
        non_root_refs = candidate_refs - {root_candidates[0].candidate_ref}
        if (
            len(acknowledged_variants) != len(set(acknowledged_variants))
            or set(acknowledged_variants) != non_root_refs
        ):
            raise SDFRecoveryContractError(
                "every non-root candidate must have one acknowledged variant receipt"
            )
        object.__setattr__(self, "operation_receipts", receipts)

        expected_model_calls = sum(
            item.model_calls_used
            for item in receipts
            if item.state == "acknowledged"
        )
        expected_consultations = sum(
            item.consultations_used
            for item in receipts
            if item.state == "acknowledged"
        )
        expected_tool_calls = sum(
            item.tool_calls_used
            for item in receipts
            if item.state == "acknowledged"
        )
        for name in ("model_calls_used", "consultations_used", "tool_calls_used"):
            _validate_count(name, getattr(self, name))
        if (
            self.model_calls_used != expected_model_calls
            or self.consultations_used != expected_consultations
            or self.tool_calls_used != expected_tool_calls
        ):
            raise SDFRecoveryContractError(
                "checkpoint counters must equal acknowledged gateway usage"
            )
        if self.consultations_used != len(consultations):
            raise SDFRecoveryContractError(
                "consultation counter must equal the persisted consultation count"
            )
        if (
            self.model_calls_used > self.budget.max_model_calls
            or self.consultations_used > self.budget.max_consultations
            or self.tool_calls_used > self.budget.max_tool_calls
        ):
            raise SDFRecoveryContractError(
                "checkpoint exceeds its declared usage budget"
            )
        if self.stage == "finished" and any(
            item.state != "acknowledged" for item in receipts
        ):
            raise SDFRecoveryContractError(
                "a finished checkpoint cannot contain unresolved gateway operations"
            )

    @property
    def requires_gateway_receipt_reconciliation(self) -> bool:
        """True when a possibly-sent operation must be looked up before resuming."""
        return any(
            item.state in {"prepared", "ambiguous"}
            for item in self.operation_receipts
        )


def build_sdf_search_checkpoint(
    *,
    run_identity: SDFRunIdentity | SDFIntakeRunIdentity,
    sequence: int,
    previous_revision_ref: str | None,
    budget: SDFSearchBudget,
    stage: Literal["ready", "consult", "assess", "propose_variants", "finished"],
    frontier_candidate_refs: tuple[str, ...],
    candidates: tuple[SDFPlanCandidate, ...],
    completed_candidate_refs: tuple[str, ...],
    consultations: tuple[SDFConsultation, ...],
    assessments: tuple[SDFCandidateAssessment, ...],
    operation_receipts: tuple[SDFGatewayOperationReceipt, ...],
    model_calls_used: int,
    consultations_used: int,
    tool_calls_used: int,
    active_candidate_ref: str | None = None,
    final_report_ref: str | None = None,
    stop_reason: str | None = None,
    started_at: str | None = None,
    finished_at: str | None = None,
    algorithm_version: str = SDF_SEARCH_ALGORITHM_VERSION,
) -> SDFSearchCheckpoint:
    """Build a checkpoint with stable sequence and budget identities."""
    previous_checkpoint_ref = (
        None
        if sequence == 1
        else _checkpoint_ref(run_identity.run_ref, sequence - 1)
    )
    return SDFSearchCheckpoint(
        schema=SDF_SEARCH_CHECKPOINT_SCHEMA,
        checkpoint_ref=_checkpoint_ref(run_identity.run_ref, sequence),
        run_identity=run_identity,
        sequence=sequence,
        previous_checkpoint_ref=previous_checkpoint_ref,
        previous_revision_ref=previous_revision_ref,
        algorithm_version=algorithm_version,
        budget=budget,
        budget_digest=sdf_search_budget_digest(budget),
        stage=stage,
        frontier_candidate_refs=frontier_candidate_refs,
        candidates=candidates,
        completed_candidate_refs=completed_candidate_refs,
        consultations=consultations,
        assessments=assessments,
        operation_receipts=operation_receipts,
        model_calls_used=model_calls_used,
        consultations_used=consultations_used,
        tool_calls_used=tool_calls_used,
        active_candidate_ref=active_candidate_ref,
        final_report_ref=final_report_ref,
        stop_reason=stop_reason,
        started_at=(
            started_at
            if started_at is not None
            else next(item.created_at for item in candidates if item.depth == 0)
        ),
        finished_at=finished_at,
    )


__all__ = (
    "SDF_GATEWAY_OPERATIONS",
    "SDF_GATEWAY_OPERATION_RECEIPT_SCHEMA",
    "SDF_GATEWAY_OPERATION_STATES",
    "SDF_INTAKE_RUN_IDENTITY_SCHEMA",
    "SDF_RUN_IDENTITY_SCHEMA",
    "SDF_SEARCH_ALGORITHM_VERSION",
    "SDF_SEARCH_CHECKPOINT_SCHEMA",
    "SDF_SEARCH_CHECKPOINT_SCHEMA_V1",
    "SDF_SEARCH_STAGES",
    "SDF_STOP_REASONS",
    "SDFGatewayOperationReceipt",
    "SDFIntakeRunIdentity",
    "SDFRecoveryContractError",
    "SDFRunIdentity",
    "SDFSearchCheckpoint",
    "build_sdf_gateway_idempotency_key",
    "build_sdf_intake_run_identity",
    "build_sdf_run_identity",
    "build_sdf_search_checkpoint",
    "sdf_search_budget_digest",
)
