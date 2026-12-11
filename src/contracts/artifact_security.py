"""Cryptographic identity and local permission contracts for Git artifacts.

Cryptographic key resolution/verification is injected at the trust boundary.
This module owns only immutable identity and local principal/group policy data.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import Protocol

ARTIFACT_SIGNATURE_SCHEMA = "missipy.github.artifact_signature.v1"
ARTIFACT_ACCESS_POLICY_SCHEMA = "missipy.security.artifact_access_policy.v1"
_KEY_FINGERPRINT_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


class ArtifactSecurityError(ValueError):
    """Raised when an artifact identity or local access policy is invalid."""


@dataclass(frozen=True, slots=True)
class ArtifactSignatureProof:
    """Detached signature metadata carried by an incoming artifact."""

    key_id: str
    key_source: str
    algorithm: str
    value: str
    schema: str = ARTIFACT_SIGNATURE_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != ARTIFACT_SIGNATURE_SCHEMA:
            raise ArtifactSecurityError("unsupported artifact signature schema")
        for name, value in (
            ("key_id", self.key_id),
            ("algorithm", self.algorithm),
            ("signature", self.value),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ArtifactSecurityError(f"{name} must be non-empty")
        if not isinstance(self.key_source, str):
            raise ArtifactSecurityError("key_source must be text")

    @classmethod
    def from_mapping(cls, value: Mapping[str, object]) -> ArtifactSignatureProof:
        return cls(
            key_id=_required_text("key_id", value.get("key_id")),
            key_source=_optional_text(value.get("key_source")),
            algorithm=_required_text("algorithm", value.get("algorithm")),
            value=_required_text("value", value.get("value")),
            schema=_required_text("schema", value.get("schema")),
        )

    def to_mapping(self) -> dict[str, str]:
        return {
            "schema": self.schema,
            "key_id": self.key_id,
            "key_source": self.key_source,
            "algorithm": self.algorithm,
            "value": self.value,
        }


@dataclass(frozen=True, slots=True)
class VerifiedArtifactIdentity:
    """Identity produced only after a cryptographic verifier accepts a proof."""

    key_fingerprint: str
    key_source: str = ""

    def __post_init__(self) -> None:
        if not _KEY_FINGERPRINT_RE.fullmatch(self.key_fingerprint):
            raise ArtifactSecurityError("key_fingerprint must be sha256:<hex>")
        if not isinstance(self.key_source, str):
            raise ArtifactSecurityError("key_source must be text")


class ArtifactSignatureVerifier(Protocol):
    """Cryptographic adapter; XKMS resolution may be implemented behind it."""

    def verify(
        self,
        proof: ArtifactSignatureProof,
        signed_content: bytes,
    ) -> VerifiedArtifactIdentity:
        """Resolve the public key, verify the signature and return its fingerprint."""
        ...


def canonical_signed_artifact_bytes(artifact: Mapping[str, object]) -> bytes:
    """Canonical JSON bytes excluding only the detached signature value."""
    security = artifact.get("security")
    if not isinstance(security, Mapping):
        raise ArtifactSecurityError("artifact security object is required")
    raw_proof = security.get("signature")
    if not isinstance(raw_proof, Mapping):
        raise ArtifactSecurityError("artifact signature proof is required")
    proof = dict(raw_proof)
    if "value" not in proof:
        raise ArtifactSecurityError("artifact signature value is required")
    proof.pop("value")
    signed = dict(artifact)
    signed_security = dict(security)
    signed_security["signature"] = proof
    signed["security"] = signed_security
    try:
        return json.dumps(
            signed,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ArtifactSecurityError("signed artifact must be canonical JSON") from exc


def artifact_key_fingerprint(public_key: bytes) -> str:
    """Return the stable SHA-256 fingerprint of the exact public-key bytes."""
    if not isinstance(public_key, bytes) or not public_key:
        raise ArtifactSecurityError("public_key must be non-empty bytes")
    return f"sha256:{hashlib.sha256(public_key).hexdigest()}"


@dataclass(frozen=True, slots=True)
class ArtifactPrincipalBinding:
    """Local association between one public key and one Autodoc principal."""

    key_fingerprint: str
    principal_id: str
    groups: tuple[str, ...] = ()
    permissions: tuple[str, ...] = ()
    repositories: tuple[str, ...] = ()
    enabled: bool = True

    def __post_init__(self) -> None:
        if not _KEY_FINGERPRINT_RE.fullmatch(self.key_fingerprint):
            raise ArtifactSecurityError("principal key fingerprint is invalid")
        _require_identifier("principal_id", self.principal_id)
        for name in ("groups", "permissions", "repositories"):
            values = _normalized_identifiers(name, getattr(self, name))
            object.__setattr__(self, name, values)


@dataclass(frozen=True, slots=True)
class ArtifactGroupBinding:
    """Permissions granted to a local group, optionally repository-scoped."""

    group_id: str
    permissions: tuple[str, ...]
    repositories: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_identifier("group_id", self.group_id)
        object.__setattr__(
            self, "permissions", _normalized_identifiers("permissions", self.permissions)
        )
        object.__setattr__(
            self, "repositories", _normalized_identifiers("repositories", self.repositories)
        )


@dataclass(frozen=True, slots=True)
class ArtifactAuthorizationDecision:
    allowed: bool
    principal_id: str
    repository: str
    permission: str
    matched_groups: tuple[str, ...] = ()
    reason: str = ""

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": ARTIFACT_ACCESS_POLICY_SCHEMA,
            "allowed": self.allowed,
            "principal_id": self.principal_id,
            "repository": self.repository,
            "permission": self.permission,
            "matched_groups": list(self.matched_groups),
            "reason": self.reason,
        }


@dataclass(frozen=True, slots=True)
class ArtifactAccessPolicy:
    """Fail-closed local key → principal → groups → permissions policy."""

    principals: tuple[ArtifactPrincipalBinding, ...]
    groups: tuple[ArtifactGroupBinding, ...]

    def __post_init__(self) -> None:
        principals = tuple(self.principals)
        groups = tuple(self.groups)
        fingerprints = tuple(item.key_fingerprint for item in principals)
        group_ids = tuple(item.group_id for item in groups)
        if len(set(fingerprints)) != len(fingerprints):
            raise ArtifactSecurityError("public key fingerprint is mapped more than once")
        if len(set(group_ids)) != len(group_ids):
            raise ArtifactSecurityError("group_id is mapped more than once")
        known_groups = set(group_ids)
        for principal in principals:
            unknown = set(principal.groups) - known_groups
            if unknown:
                raise ArtifactSecurityError(
                    f"principal references unknown groups: {', '.join(sorted(unknown))}"
                )
        object.__setattr__(self, "principals", principals)
        object.__setattr__(self, "groups", groups)

    def authorize(
        self,
        identity: VerifiedArtifactIdentity,
        *,
        repository: str,
        permission: str,
    ) -> ArtifactAuthorizationDecision:
        """Resolve a verified key to local permissions; deny by default."""
        _require_identifier("repository", repository)
        _require_identifier("permission", permission)
        principal = next(
            (
                item for item in self.principals
                if item.key_fingerprint == identity.key_fingerprint
            ),
            None,
        )
        if principal is None:
            return ArtifactAuthorizationDecision(
                False, "", repository, permission, reason="unknown_key"
            )
        if not principal.enabled:
            return ArtifactAuthorizationDecision(
                False, principal.principal_id, repository, permission,
                reason="principal_disabled",
            )
        if principal.repositories and repository not in principal.repositories:
            return ArtifactAuthorizationDecision(
                False, principal.principal_id, repository, permission,
                reason="repository_scope_denied",
            )
        allowed = set(principal.permissions)
        matched_groups: list[str] = []
        groups_by_id = {item.group_id: item for item in self.groups}
        for group_id in principal.groups:
            group = groups_by_id[group_id]
            if group.repositories and repository not in group.repositories:
                continue
            if permission in group.permissions:
                allowed.add(permission)
                matched_groups.append(group_id)
        permitted = permission in allowed
        return ArtifactAuthorizationDecision(
            permitted,
            principal.principal_id,
            repository,
            permission,
            tuple(matched_groups),
            "permission_granted" if permitted else "permission_denied",
        )


def verify_artifact_identity(
    artifact: Mapping[str, object],
    verifier: ArtifactSignatureVerifier,
) -> VerifiedArtifactIdentity:
    """Verify a detached signature before local permission evaluation."""
    security = artifact.get("security")
    if not isinstance(security, Mapping):
        raise ArtifactSecurityError("artifact security object is required")
    raw_proof = security.get("signature")
    if not isinstance(raw_proof, Mapping):
        raise ArtifactSecurityError("artifact signature proof is required")
    proof = ArtifactSignatureProof.from_mapping(raw_proof)
    identity = verifier.verify(proof, canonical_signed_artifact_bytes(artifact))
    if not isinstance(identity, VerifiedArtifactIdentity):
        raise ArtifactSecurityError("signature verifier returned no verified identity")
    return identity


def _required_text(name: str, value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ArtifactSecurityError(f"{name} must be non-empty text")
    return value.strip()


def _optional_text(value: object) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ArtifactSecurityError("key_source must be text")
    return value.strip()


def _require_identifier(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ArtifactSecurityError(f"{name} must be a non-empty normalized identifier")


def _normalized_identifiers(name: str, values: Sequence[str]) -> tuple[str, ...]:
    normalized = tuple(values)
    for value in normalized:
        _require_identifier(name, value)
    if len(set(normalized)) != len(normalized):
        raise ArtifactSecurityError(f"{name} must not contain duplicates")
    return normalized
