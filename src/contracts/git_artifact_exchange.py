"""Git-commit artifact transport contract for the one-shot Copilot framing exchange.

The repository commit is the asynchronous transport boundary: Copilot writes
its artifacts, the server writes its response, and each side reads the pushed
artifact from Git. This module is pure and performs no Git/network operation.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

SCHEMA = "missipy.github.git_artifact_exchange_envelope.v1"
CHAIN_SCHEMA = "missipy.github.git_artifact_exchange_chain.v1"
_REPOSITORY_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_ROLE_DETAILS = {
    "copilot_initial": ("copilot-initial.json", "copilot"),
    "server_response": ("server-response.json", "server"),
    "copilot_refined": ("copilot-refined.json", "copilot"),
    "copilot_server_plan": ("copilot-server-plan.json", "copilot"),
}
_ROLE_ORDER = ("copilot_initial", "server_response", "copilot_refined")


class GitArtifactExchangeError(ValueError):
    """Raised when a Git-backed exchange artifact is invalid or conflicting."""


@dataclass(frozen=True, slots=True)
class GitExchangeArtifact:
    repository: str
    issue_number: int
    cycle_ordinal: int
    role: str
    producer: str
    created_at: str
    payload: Mapping[str, Any]
    payload_digest: str
    artifact_path: str
    artifact_ref: str
    predecessor_ref: str = ""
    predecessor_digest: str = ""

    def to_mapping(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "repository": self.repository,
            "issue_number": self.issue_number,
            "cycle_ordinal": self.cycle_ordinal,
            "role": self.role,
            "producer": self.producer,
            "created_at": self.created_at,
            "payload": dict(self.payload),
            "payload_digest": self.payload_digest,
            "artifact_path": self.artifact_path,
            "artifact_ref": self.artifact_ref,
            "predecessor_ref": self.predecessor_ref,
            "predecessor_digest": self.predecessor_digest,
            "transport": "git_commit_push",
            "append_only": True,
            "github_actions_artifact_is_transport": False,
            "direct_copilot_server_call": False,
            "execution_authorized": False,
        }


def canonical_payload_digest(payload: Mapping[str, Any]) -> str:
    try:
        encoded = json.dumps(
            dict(payload),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise GitArtifactExchangeError("payload must be canonical JSON data") from exc
    return hashlib.sha256(encoded).hexdigest()


def artifact_path(issue_number: int, cycle_ordinal: int, role: str) -> str:
    _validate_positive_integer("issue_number", issue_number)
    _validate_positive_integer("cycle_ordinal", cycle_ordinal)
    if role not in _ROLE_DETAILS:
        raise GitArtifactExchangeError(f"unsupported exchange role: {role}")
    filename, _ = _ROLE_DETAILS[role]
    return (
        f"autodoc/exchanges/issues/{issue_number}/cycles/"
        f"{cycle_ordinal}/{filename}"
    )


def build_git_exchange_artifact(
    *,
    repository: str,
    issue_number: int,
    cycle_ordinal: int,
    role: str,
    payload: Mapping[str, Any],
    created_at: str,
    predecessor_ref: str = "",
    predecessor_digest: str = "",
) -> GitExchangeArtifact:
    repository = _required_repository(repository)
    _validate_positive_integer("issue_number", issue_number)
    _validate_positive_integer("cycle_ordinal", cycle_ordinal)
    if role not in _ROLE_DETAILS:
        raise GitArtifactExchangeError(f"unsupported exchange role: {role}")
    if not isinstance(payload, Mapping):
        raise GitArtifactExchangeError("payload must be an object")
    created_at = _required_text("created_at", created_at)
    _validate_timestamp(created_at)
    _, producer = _ROLE_DETAILS[role]
    path = artifact_path(issue_number, cycle_ordinal, role)
    expected_predecessor = _expected_predecessor(
        repository, issue_number, cycle_ordinal, role
    )
    if expected_predecessor is None:
        if predecessor_ref or predecessor_digest:
            raise GitArtifactExchangeError(
                "initial Copilot artifact must not have a predecessor"
            )
    else:
        expected_ref, _expected_role = expected_predecessor
        if predecessor_ref != expected_ref:
            raise GitArtifactExchangeError("predecessor_ref mismatch")
        if not _SHA256_RE.fullmatch(predecessor_digest):
            raise GitArtifactExchangeError("predecessor_digest must be sha256")
    digest = canonical_payload_digest(payload)
    ref = f"git-artifact:{repository}:{path}"
    return GitExchangeArtifact(
        repository=repository,
        issue_number=issue_number,
        cycle_ordinal=cycle_ordinal,
        role=role,
        producer=producer,
        created_at=created_at,
        payload=dict(payload),
        payload_digest=digest,
        artifact_path=path,
        artifact_ref=ref,
        predecessor_ref=predecessor_ref,
        predecessor_digest=predecessor_digest,
    )


def validate_git_exchange_artifact(value: Mapping[str, Any]) -> dict[str, Any]:
    if value.get("schema") != SCHEMA:
        raise GitArtifactExchangeError("unexpected Git exchange schema")
    repository = _required_repository(value.get("repository"))
    issue_number = _positive_integer("issue_number", value.get("issue_number"))
    cycle = _positive_integer("cycle_ordinal", value.get("cycle_ordinal"))
    role = _required_text("role", value.get("role"))
    if role not in _ROLE_DETAILS:
        raise GitArtifactExchangeError("unsupported exchange role")
    _, expected_producer = _ROLE_DETAILS[role]
    if value.get("producer") != expected_producer:
        raise GitArtifactExchangeError("producer does not match artifact role")
    path = artifact_path(issue_number, cycle, role)
    if value.get("artifact_path") != path:
        raise GitArtifactExchangeError("artifact_path is not canonical")
    expected_ref = f"git-artifact:{repository}:{path}"
    if value.get("artifact_ref") != expected_ref:
        raise GitArtifactExchangeError("artifact_ref mismatch")
    _validate_timestamp(_required_text("created_at", value.get("created_at")))
    payload = value.get("payload")
    if not isinstance(payload, Mapping):
        raise GitArtifactExchangeError("payload must be an object")
    digest = _required_text("payload_digest", value.get("payload_digest"))
    if not _SHA256_RE.fullmatch(digest):
        raise GitArtifactExchangeError("payload_digest must be sha256")
    if canonical_payload_digest(payload) != digest:
        raise GitArtifactExchangeError("payload_digest does not match payload")
    predecessor_ref = str(value.get("predecessor_ref", "")).strip()
    predecessor_digest = str(value.get("predecessor_digest", "")).strip()
    if role == "copilot_server_plan":
        _validate_server_plan_payload(
            payload, repository, issue_number, cycle, predecessor_digest
        )
    expected_predecessor = _expected_predecessor(
        repository, issue_number, cycle, role
    )
    if expected_predecessor is None:
        if predecessor_ref or predecessor_digest:
            raise GitArtifactExchangeError("initial artifact cannot have predecessor")
    else:
        expected_ref, _ = expected_predecessor
        if predecessor_ref != expected_ref:
            raise GitArtifactExchangeError("predecessor_ref mismatch")
        if not _SHA256_RE.fullmatch(predecessor_digest):
            raise GitArtifactExchangeError("predecessor_digest must be sha256")
    if value.get("transport") != "git_commit_push":
        raise GitArtifactExchangeError("exchange transport must be git_commit_push")
    for flag in (
        "append_only",
        "github_actions_artifact_is_transport",
        "direct_copilot_server_call",
        "execution_authorized",
    ):
        expected = {
            "append_only": True,
            "github_actions_artifact_is_transport": False,
            "direct_copilot_server_call": False,
            "execution_authorized": False,
        }[flag]
        if value.get(flag) is not expected:
            raise GitArtifactExchangeError(f"{flag} boundary violation")
    return dict(value)


def validate_git_exchange_chain(
    artifacts: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    if len(artifacts) != len(_ROLE_ORDER):
        raise GitArtifactExchangeError("initial exchange must contain exactly three artifacts")
    validated = tuple(validate_git_exchange_artifact(item) for item in artifacts)
    first, response, refined = validated
    identities = {
        (item["repository"], item["issue_number"], item["cycle_ordinal"])
        for item in validated
    }
    if len(identities) != 1:
        raise GitArtifactExchangeError("exchange artifacts must share one research cycle")
    if tuple(item["role"] for item in validated) != _ROLE_ORDER:
        raise GitArtifactExchangeError("exchange artifact order is invalid")
    if response["predecessor_digest"] != first["payload_digest"]:
        raise GitArtifactExchangeError("server response does not bind initial artifact digest")
    if refined["predecessor_digest"] != response["payload_digest"]:
        raise GitArtifactExchangeError("refined artifact does not bind server response digest")
    return {
        "schema": CHAIN_SCHEMA,
        "valid": True,
        "repository": first["repository"],
        "issue_number": first["issue_number"],
        "cycle_ordinal": first["cycle_ordinal"],
        "artifact_refs": [item["artifact_ref"] for item in validated],
        "artifact_digests": [item["payload_digest"] for item in validated],
        "transport": "git_commit_push",
        "exchange_count": 1,
        "recursive_clarification_allowed": False,
        "execution_authorized": False,
    }


def classify_existing_path(existing: Mapping[str, Any] | None, candidate: Mapping[str, Any]) -> str:
    """Return create/replay/collision without ever authorizing an overwrite."""
    validate_git_exchange_artifact(candidate)
    if existing is None:
        return "create"
    validate_git_exchange_artifact(existing)
    if existing.get("artifact_path") != candidate.get("artifact_path"):
        raise GitArtifactExchangeError("existing artifact path mismatch")
    if existing.get("payload_digest") == candidate.get("payload_digest"):
        return "replay"
    return "collision"


def _expected_predecessor(
    repository: str, issue_number: int, cycle: int, role: str
) -> tuple[str, str] | None:
    if role == "copilot_initial":
        return None
    predecessor_role = (
        "copilot_initial"
        if role in {"server_response", "copilot_server_plan"}
        else "server_response"
    )
    path = artifact_path(issue_number, cycle, predecessor_role)
    return f"git-artifact:{repository}:{path}", predecessor_role


def _validate_server_plan_payload(
    payload: Mapping[str, Any],
    repository: str,
    issue_number: int,
    cycle_ordinal: int,
    predecessor_digest: str,
) -> None:
    """Bind Copilot's research proposal to the exact Project result Issue."""
    server_issue_number = payload.get("server_issue_number")
    if (
        isinstance(server_issue_number, bool)
        or not isinstance(server_issue_number, int)
        or server_issue_number <= 0
    ):
        raise GitArtifactExchangeError("server_issue_number must be a positive integer")
    if payload.get("responds_to_issue_number") != issue_number:
        raise GitArtifactExchangeError("server plan parent issue mismatch")
    if payload.get("initial_artifact_digest") != predecessor_digest:
        raise GitArtifactExchangeError("server plan does not bind initial artifact digest")
    if payload.get("cycle_ordinal") != cycle_ordinal:
        raise GitArtifactExchangeError("server plan cycle identity mismatch")
    marker = payload.get("server_issue_marker")
    if not isinstance(marker, str) or not re.fullmatch(
        r"autodoc:server-result:[0-9a-f]{24}", marker
    ):
        raise GitArtifactExchangeError("server plan result Issue marker mismatch")
    issue_url = payload.get("server_issue_url")
    expected_issue_url = f"https://github.com/{repository}/issues/{server_issue_number}"
    if issue_url != expected_issue_url:
        raise GitArtifactExchangeError("server_issue_url does not match result Issue")
    if payload.get("schema") != "missipy.github.copilot_server_plan.v1":
        raise GitArtifactExchangeError("unexpected Copilot server-plan payload schema")
    proposal = payload.get("research_proposal")
    required_fields = {
        "objective", "expected_result", "resource_requirements",
        "candidate_components", "data_sources", "methods",
        "proposed_steps", "success_criteria",
    }
    if not isinstance(proposal, Mapping) or set(proposal) != required_fields:
        raise GitArtifactExchangeError("research_proposal does not match the exact schema")
    for field in ("objective", "expected_result"):
        value = proposal.get(field)
        if not isinstance(value, str) or not value.strip():
            raise GitArtifactExchangeError(f"research_proposal.{field} must be non-empty")
    for field in required_fields - {"objective", "expected_result"}:
        values = proposal.get(field)
        if not isinstance(values, list) or not all(
            isinstance(item, str) and item.strip() for item in values
        ):
            raise GitArtifactExchangeError(
                f"research_proposal.{field} must be an array of non-empty strings"
            )
    if not proposal["proposed_steps"] or not proposal["success_criteria"]:
        raise GitArtifactExchangeError("research proposal needs steps and success criteria")
    if payload.get("proposal_only") is not True:
        raise GitArtifactExchangeError("server plan must remain a proposal")
    if payload.get("execution_authorized") is not False:
        raise GitArtifactExchangeError("server plan cannot authorize execution")
    if (
        payload.get("trusted") is not False
        or payload.get("usable_as_authority") is not False
    ):
        raise GitArtifactExchangeError("Copilot server plan cannot be trusted as authority")


def _required_repository(value: object) -> str:
    text = _required_text("repository", value)
    if not _REPOSITORY_RE.fullmatch(text):
        raise GitArtifactExchangeError("repository must use owner/name")
    return text


def _required_text(name: str, value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise GitArtifactExchangeError(f"{name} must be a non-empty string")
    return value.strip()


def _positive_integer(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise GitArtifactExchangeError(f"{name} must be a positive integer")
    return value


def _validate_positive_integer(name: str, value: object) -> None:
    _positive_integer(name, value)


def _validate_timestamp(value: str) -> None:
    try:
        datetime.fromisoformat(value)
    except ValueError as exc:
        raise GitArtifactExchangeError("created_at must be an ISO-8601 timestamp") from exc


SCHEMA_V2 = "missipy.github.git_artifact_exchange_envelope.v2"
LINEAGE_PROOF_SCHEMA = "missipy.github.issue_lineage_proof.v1"
_ROLE_DETAILS_V2 = {
    "server_context": ("server-context.json", "server", None),
    "copilot_orientation": ("copilot-orientation.json", "copilot", "server_context"),
    "copilot_detailed_plan": (
        "copilot-detailed-plan.json", "copilot", "copilot_orientation"
    ),
    "server_adjudication": (
        "server-adjudication.json", "server", "copilot_detailed_plan"
    ),
}
_ISSUE_REF_RE = re.compile(
    r"^github-frame:([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/issues/([1-9][0-9]*)$"
)


@dataclass(frozen=True, slots=True)
class GitExchangeArtifactV2:
    """Immutable Issue-first Git exchange envelope."""

    repository: str
    root_issue_ref: str
    source_issue_ref: str
    result_issue_ref: str | None
    cycle_ordinal: int
    role: str
    producer: str
    created_at: str
    payload: Mapping[str, Any]
    payload_digest: str
    artifact_path: str
    artifact_ref: str
    lineage_proof: Mapping[str, Any]
    predecessor_ref: str = ""
    predecessor_digest: str = ""

    def to_mapping(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA_V2,
            "repository": self.repository,
            "root_issue_ref": self.root_issue_ref,
            "source_issue_ref": self.source_issue_ref,
            "result_issue_ref": self.result_issue_ref,
            "cycle_ordinal": self.cycle_ordinal,
            "role": self.role,
            "producer": self.producer,
            "created_at": self.created_at,
            "payload": dict(self.payload),
            "payload_digest": self.payload_digest,
            "artifact_path": self.artifact_path,
            "artifact_ref": self.artifact_ref,
            "lineage_proof": dict(self.lineage_proof),
            "predecessor_ref": self.predecessor_ref,
            "predecessor_digest": self.predecessor_digest,
            "transport": "git_commit_push",
            "append_only": True,
            "github_actions_artifact_is_transport": False,
            "direct_copilot_server_call": False,
            "execution_authorized": False,
        }


def artifact_path_v2(
    root_issue_number: int,
    cycle_ordinal: int,
    source_issue_number: int,
    role: str,
) -> str:
    """Return the canonical root-scoped v2 artifact path."""
    _validate_positive_integer("root_issue_number", root_issue_number)
    _validate_positive_integer("cycle_ordinal", cycle_ordinal)
    _validate_positive_integer("source_issue_number", source_issue_number)
    if role not in _ROLE_DETAILS_V2:
        raise GitArtifactExchangeError(f"unsupported v2 exchange role: {role}")
    filename, _, _ = _ROLE_DETAILS_V2[role]
    return (
        f"autodoc/exchanges/issues/{root_issue_number}/cycles/"
        f"{cycle_ordinal}/sources/{source_issue_number}/{filename}"
    )


def build_git_exchange_artifact_v2(
    *,
    repository: str,
    root_issue_ref: str,
    source_issue_ref: str,
    result_issue_ref: str | None,
    cycle_ordinal: int,
    role: str,
    payload: Mapping[str, Any],
    created_at: str,
    lineage_proof: Mapping[str, Any],
    predecessor_ref: str = "",
    predecessor_digest: str = "",
) -> GitExchangeArtifactV2:
    """Build a v2 envelope; lineage evidence is structurally checked only."""
    repository = _required_repository(repository)
    _validate_positive_integer("cycle_ordinal", cycle_ordinal)
    root_number = _issue_number_from_ref(root_issue_ref, repository, "root_issue_ref")
    source_number = _issue_number_from_ref(
        source_issue_ref, repository, "source_issue_ref"
    )
    result_number = (
        None
        if result_issue_ref is None
        else _issue_number_from_ref(result_issue_ref, repository, "result_issue_ref")
    )
    if result_number in {root_number, source_number}:
        raise GitArtifactExchangeError(
            "result_issue_ref must differ from root and source"
        )
    if role not in _ROLE_DETAILS_V2:
        raise GitArtifactExchangeError(f"unsupported v2 exchange role: {role}")
    if not isinstance(payload, Mapping):
        raise GitArtifactExchangeError("payload must be an object")
    created_at = _required_text("created_at", created_at)
    _validate_timestamp(created_at)
    _validate_lineage_proof(
        lineage_proof, repository, root_number, source_number, result_number
    )
    _, producer, predecessor_role = _ROLE_DETAILS_V2[role]
    path = artifact_path_v2(root_number, cycle_ordinal, source_number, role)
    if predecessor_role is None:
        if predecessor_ref or predecessor_digest:
            raise GitArtifactExchangeError(
                "server context artifact must not have a predecessor"
            )
    else:
        expected_path = artifact_path_v2(
            root_number, cycle_ordinal, source_number, predecessor_role
        )
        expected_ref = f"git-artifact:{repository}:{expected_path}"
        if predecessor_ref != expected_ref:
            raise GitArtifactExchangeError("predecessor_ref mismatch")
        if not _SHA256_RE.fullmatch(predecessor_digest):
            raise GitArtifactExchangeError("predecessor_digest must be sha256")
    return GitExchangeArtifactV2(
        repository=repository,
        root_issue_ref=root_issue_ref,
        source_issue_ref=source_issue_ref,
        result_issue_ref=result_issue_ref,
        cycle_ordinal=cycle_ordinal,
        role=role,
        producer=producer,
        created_at=created_at,
        payload=dict(payload),
        payload_digest=canonical_payload_digest(payload),
        artifact_path=path,
        artifact_ref=f"git-artifact:{repository}:{path}",
        lineage_proof=dict(lineage_proof),
        predecessor_ref=predecessor_ref,
        predecessor_digest=predecessor_digest,
    )


def validate_git_exchange_artifact_v2(value: Mapping[str, Any]) -> dict[str, Any]:
    """Validate v2 identity, path, digest, lineage proof shape and boundaries."""
    if value.get("schema") != SCHEMA_V2:
        raise GitArtifactExchangeError("unexpected Git exchange v2 schema")
    repository = _required_repository(value.get("repository"))
    root_ref = _required_text("root_issue_ref", value.get("root_issue_ref"))
    source_ref = _required_text("source_issue_ref", value.get("source_issue_ref"))
    root_number = _issue_number_from_ref(root_ref, repository, "root_issue_ref")
    source_number = _issue_number_from_ref(source_ref, repository, "source_issue_ref")
    result_ref = value.get("result_issue_ref")
    result_number = (
        None
        if result_ref is None
        else _issue_number_from_ref(result_ref, repository, "result_issue_ref")
    )
    if result_number in {root_number, source_number}:
        raise GitArtifactExchangeError(
            "result_issue_ref must differ from root and source"
        )
    cycle = _positive_integer("cycle_ordinal", value.get("cycle_ordinal"))
    role = _required_text("role", value.get("role"))
    if role not in _ROLE_DETAILS_V2:
        raise GitArtifactExchangeError("unsupported v2 exchange role")
    _, expected_producer, predecessor_role = _ROLE_DETAILS_V2[role]
    if value.get("producer") != expected_producer:
        raise GitArtifactExchangeError("producer does not match v2 artifact role")
    path = artifact_path_v2(root_number, cycle, source_number, role)
    if value.get("artifact_path") != path:
        raise GitArtifactExchangeError("v2 artifact_path is not canonical")
    if value.get("artifact_ref") != f"git-artifact:{repository}:{path}":
        raise GitArtifactExchangeError("v2 artifact_ref mismatch")
    _validate_timestamp(_required_text("created_at", value.get("created_at")))
    payload = value.get("payload")
    if not isinstance(payload, Mapping):
        raise GitArtifactExchangeError("payload must be an object")
    digest = _required_text("payload_digest", value.get("payload_digest"))
    if not _SHA256_RE.fullmatch(digest):
        raise GitArtifactExchangeError("payload_digest must be sha256")
    if canonical_payload_digest(payload) != digest:
        raise GitArtifactExchangeError("payload_digest does not match payload")
    proof = value.get("lineage_proof")
    if not isinstance(proof, Mapping):
        raise GitArtifactExchangeError("lineage_proof must be an object")
    _validate_lineage_proof(
        proof, repository, root_number, source_number, result_number
    )
    predecessor_ref = value.get("predecessor_ref", "")
    predecessor_digest = value.get("predecessor_digest", "")
    if not isinstance(predecessor_ref, str) or not isinstance(predecessor_digest, str):
        raise GitArtifactExchangeError("predecessor fields must be strings")
    if predecessor_role is None:
        if predecessor_ref or predecessor_digest:
            raise GitArtifactExchangeError(
                "server context artifact must not have a predecessor"
            )
    else:
        expected_path = artifact_path_v2(
            root_number, cycle, source_number, predecessor_role
        )
        if predecessor_ref != f"git-artifact:{repository}:{expected_path}":
            raise GitArtifactExchangeError("predecessor_ref mismatch")
        if not _SHA256_RE.fullmatch(predecessor_digest):
            raise GitArtifactExchangeError("predecessor_digest must be sha256")
    _validate_transport_flags(value)
    return dict(value)


def _issue_number_from_ref(value: object, repository: str, field: str) -> int:
    text = _required_text(field, value)
    match = _ISSUE_REF_RE.fullmatch(text)
    if match is None or f"{match.group(1)}/{match.group(2)}" != repository:
        raise GitArtifactExchangeError(
            f"{field} must be a canonical Issue ref in repository"
        )
    return int(match.group(3))


def _validate_lineage_proof(
    proof: Mapping[str, Any],
    repository: str,
    root_number: int,
    source_number: int,
    result_number: int | None,
) -> None:
    if not isinstance(proof, Mapping):
        raise GitArtifactExchangeError("lineage_proof must be an object")
    if proof.get("schema") != LINEAGE_PROOF_SCHEMA:
        raise GitArtifactExchangeError("unexpected lineage proof schema")
    _validate_utc_timestamp(proof.get("verified_at"), "lineage_proof.verified_at")
    ancestry = proof.get("source_ancestry")
    if not isinstance(ancestry, list):
        raise GitArtifactExchangeError("source_ancestry must be an array")
    if len(ancestry) > 32:
        raise GitArtifactExchangeError("source ancestry exceeds maximum depth")
    current_parent = root_number
    visited = {root_number}
    for edge in ancestry:
        if not isinstance(edge, Mapping):
            raise GitArtifactExchangeError("source ancestry edge must be an object")
        parent = _issue_number_from_ref(
            edge.get("parent_issue_ref"), repository, "parent_issue_ref"
        )
        child = _issue_number_from_ref(
            edge.get("child_issue_ref"), repository, "child_issue_ref"
        )
        if parent != current_parent or child in visited or child == parent:
            raise GitArtifactExchangeError(
                "source ancestry is not a direct acyclic chain"
            )
        _validate_lineage_edge_timestamp(edge, repository, child)
        current_parent = child
        visited.add(child)
    if current_parent != source_number:
        raise GitArtifactExchangeError(
            "source ancestry does not terminate at source Issue"
        )
    result_parent = proof.get("result_parent")
    if result_number is None:
        if result_parent is not None:
            raise GitArtifactExchangeError("result_parent requires result_issue_ref")
    else:
        if not isinstance(result_parent, Mapping):
            raise GitArtifactExchangeError("result_parent is required for result Issue")
        parent = _issue_number_from_ref(
            result_parent.get("parent_issue_ref"), repository, "result parent"
        )
        child = _issue_number_from_ref(
            result_parent.get("child_issue_ref"), repository, "result child"
        )
        if parent != root_number or child != result_number:
            raise GitArtifactExchangeError(
                "result Issue must be a direct child of root"
            )
        _validate_lineage_edge_timestamp(result_parent, repository, child)


def _validate_lineage_edge_timestamp(
    edge: Mapping[str, Any], repository: str, child_number: int
) -> None:
    owner, name = repository.split("/", 1)
    expected_endpoint = f"/repos/{owner}/{name}/issues/{child_number}/parent"
    if edge.get("verification_endpoint") != expected_endpoint:
        raise GitArtifactExchangeError("lineage verification endpoint mismatch")
    _validate_utc_timestamp(edge.get("observed_at"), "lineage edge observed_at")


def _validate_utc_timestamp(value: object, field: str) -> None:
    text = _required_text(field, value)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise GitArtifactExchangeError(
            f"{field} must be an ISO-8601 UTC timestamp"
        ) from exc
    if parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0:
        raise GitArtifactExchangeError(f"{field} must be UTC")


def _validate_transport_flags(value: Mapping[str, Any]) -> None:
    expected_flags = {
        "transport": "git_commit_push",
        "append_only": True,
        "github_actions_artifact_is_transport": False,
        "direct_copilot_server_call": False,
        "execution_authorized": False,
    }
    for field, expected in expected_flags.items():
        actual = value.get(field)
        if field == "transport":
            valid = actual == expected
        else:
            valid = type(actual) is bool and actual is expected
        if not valid:
            raise GitArtifactExchangeError(f"{field} boundary violation")



def validate_git_exchange_chain_v2(
    artifacts: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Validate the ordered four-artifact v2 pipeline and exact digest links."""
    expected_roles = (
        "server_context",
        "copilot_orientation",
        "copilot_detailed_plan",
        "server_adjudication",
    )
    if len(artifacts) != len(expected_roles):
        raise GitArtifactExchangeError(
            "v2 research pipeline must contain exactly four artifacts"
        )
    validated = tuple(validate_git_exchange_artifact_v2(item) for item in artifacts)
    first = validated[0]
    identity = (
        first["repository"],
        first["root_issue_ref"],
        first["source_issue_ref"],
        first["result_issue_ref"],
        first["cycle_ordinal"],
    )
    if tuple(item["role"] for item in validated) != expected_roles:
        raise GitArtifactExchangeError("v2 research pipeline order is invalid")
    for index, item in enumerate(validated):
        item_identity = (
            item["repository"],
            item["root_issue_ref"],
            item["source_issue_ref"],
            item["result_issue_ref"],
            item["cycle_ordinal"],
        )
        if item_identity != identity:
            raise GitArtifactExchangeError(
                "v2 pipeline artifacts must share one Issue lineage and cycle"
            )
        if index == 0:
            continue
        predecessor = validated[index - 1]
        if (
            item["predecessor_ref"] != predecessor["artifact_ref"]
            or item["predecessor_digest"] != predecessor["payload_digest"]
        ):
            raise GitArtifactExchangeError(
                "v2 artifact does not bind its exact predecessor"
            )
    return {
        "schema": "missipy.github.git_artifact_exchange_chain.v2",
        "valid": True,
        "repository": first["repository"],
        "root_issue_ref": first["root_issue_ref"],
        "source_issue_ref": first["source_issue_ref"],
        "result_issue_ref": first["result_issue_ref"],
        "cycle_ordinal": first["cycle_ordinal"],
        "artifact_refs": [item["artifact_ref"] for item in validated],
        "artifact_digests": [item["payload_digest"] for item in validated],
        "transport": "git_commit_push",
        "execution_authorized": False,
    }
