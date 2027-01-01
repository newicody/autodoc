"""Versioned contracts for the independent Poubelle GitHub-intake component."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping

POUBELLE_COMPONENT_REF = "component:poubelle"
SDF_RESEARCH_SPECIALIST_COMPONENT_REF = "component:sdf-research-specialist"
GIT_EXCHANGE_COMPONENT_REF = "component:git-exchange"

# Historical transport contract. Current intake uses POUBELLE_INTAKE_REQUEST_KIND.
SDF_POUBELLE_CANDIDATE_KIND = "sdf.poubelle.intake.candidate"
SDF_POUBELLE_CANDIDATE_SCHEMA = "missipy.sdf.poubelle_intake_candidate.v1"

POUBELLE_CANDIDATE_KINDS = frozenset({"copilot_orientation", "legacy_server_plan"})
POUBELLE_INTAKE_REQUEST_KIND = "poubelle.intake.prepare"
POUBELLE_INTAKE_REQUEST_SCHEMA = "missipy.poubelle.intake_request.v1"
POUBELLE_INTAKE_RESULT_KIND = "poubelle.intake.prepare.result"
POUBELLE_INTAKE_RESULT_SCHEMA = "missipy.poubelle.intake_result.v1"
POUBELLE_INTAKE_PARAMETERS_SCHEMA = "missipy.poubelle.intake_parameters.v1"

POUBELLE_INTAKE_REQUEST_TIMEOUT_SECONDS = 300.0


def build_poubelle_intake_request_ref(
    candidate_kind: str,
    artifact: Mapping[str, object],
    source_revision: str,
) -> str:
    """Return a stable request reference for candidate identity across Git replays."""
    if (
        not isinstance(candidate_kind, str)
        or candidate_kind not in POUBELLE_CANDIDATE_KINDS
    ):
        raise ValueError("candidate_kind is not supported by Poubelle intake")
    if not isinstance(artifact, Mapping):
        raise TypeError("artifact must be a mapping")
    artifact_ref = artifact.get("artifact_ref")
    payload_digest = artifact.get("payload_digest")
    if not isinstance(artifact_ref, str) or not artifact_ref.strip():
        raise ValueError("artifact_ref must be a non-empty string")
    if (
        not isinstance(payload_digest, str)
        or len(payload_digest) != 64
        or any(character not in "0123456789abcdef" for character in payload_digest)
    ):
        raise ValueError("payload_digest must be a lowercase SHA-256 digest")
    if (
        not isinstance(source_revision, str)
        or not source_revision.startswith("git-commit:")
    ):
        raise ValueError("source_revision must identify a Git commit")
    # The observed branch HEAD is provenance, not candidate identity: it can
    # advance between scans of the same immutable Git artifact.
    identity = {
        "candidate_kind": candidate_kind,
        "artifact_ref": artifact_ref,
        "payload_digest": payload_digest,
    }
    encoded = json.dumps(
        identity,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return "poubelle-intake-request:" + hashlib.sha256(encoded).hexdigest()[:24]


__all__ = (
    "GIT_EXCHANGE_COMPONENT_REF",
    "POUBELLE_CANDIDATE_KINDS",
    "POUBELLE_COMPONENT_REF",
    "POUBELLE_INTAKE_PARAMETERS_SCHEMA",
    "POUBELLE_INTAKE_REQUEST_KIND",
    "POUBELLE_INTAKE_REQUEST_SCHEMA",
    "POUBELLE_INTAKE_REQUEST_TIMEOUT_SECONDS",
    "POUBELLE_INTAKE_RESULT_KIND",
    "POUBELLE_INTAKE_RESULT_SCHEMA",
    "SDF_POUBELLE_CANDIDATE_KIND",
    "SDF_POUBELLE_CANDIDATE_SCHEMA",
    "SDF_RESEARCH_SPECIALIST_COMPONENT_REF",
    "build_poubelle_intake_request_ref",
)
