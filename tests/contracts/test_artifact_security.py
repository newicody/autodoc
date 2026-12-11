from __future__ import annotations

import hashlib

import pytest

from contracts.artifact_security import (
    ArtifactAccessPolicy,
    ArtifactGroupBinding,
    ArtifactPrincipalBinding,
    ArtifactSecurityError,
    ArtifactSignatureProof,
    VerifiedArtifactIdentity,
    artifact_key_fingerprint,
    canonical_signed_artifact_bytes,
)


def _identity() -> VerifiedArtifactIdentity:
    return VerifiedArtifactIdentity("sha256:" + "a" * 64)


def test_local_principal_group_permissions_are_resolved_by_key_fingerprint():
    policy = ArtifactAccessPolicy(
        principals=(
            ArtifactPrincipalBinding(
                key_fingerprint=_identity().key_fingerprint,
                principal_id="copilot-project-a",
                groups=("research",),
                repositories=("newicody/projects",),
            ),
        ),
        groups=(
            ArtifactGroupBinding(
                group_id="research",
                permissions=("exchange.initial.submit", "exchange.resources.prepare"),
                repositories=("newicody/projects",),
            ),
        ),
    )

    allowed = policy.authorize(
        _identity(),
        repository="newicody/projects",
        permission="exchange.resources.prepare",
    )
    denied = policy.authorize(
        _identity(),
        repository="newicody/projects",
        permission="research.execute",
    )

    assert allowed.allowed is True
    assert allowed.principal_id == "copilot-project-a"
    assert allowed.matched_groups == ("research",)
    assert denied.allowed is False
    assert denied.reason == "permission_denied"


def test_policy_denies_unknown_disabled_and_out_of_scope_keys():
    policy = ArtifactAccessPolicy(
        principals=(
            ArtifactPrincipalBinding(
                key_fingerprint=_identity().key_fingerprint,
                principal_id="disabled-user",
                enabled=False,
                permissions=("exchange.initial.submit",),
            ),
        ),
        groups=(),
    )
    assert policy.authorize(
        _identity(), repository="newicody/projects",
        permission="exchange.initial.submit",
    ).reason == "principal_disabled"
    unknown = VerifiedArtifactIdentity("sha256:" + "b" * 64)
    assert policy.authorize(
        unknown, repository="newicody/projects",
        permission="exchange.initial.submit",
    ).reason == "unknown_key"


def test_artifact_signature_canonicalization_excludes_only_signature_value():
    artifact = {
        "repository": "newicody/projects",
        "payload": {"objective": "analyse"},
        "security": {
            "signature": {
                "schema": "missipy.github.artifact_signature.v1",
                "key_id": "sha256:" + "a" * 64,
                "key_source": "https://keys.example/xkms",
                "algorithm": "Ed25519",
                "value": "signature-one",
            }
        },
    }
    changed_signature = {
        **artifact,
        "security": {
            "signature": {**artifact["security"]["signature"], "value": "signature-two"}
        },
    }
    assert canonical_signed_artifact_bytes(artifact) == canonical_signed_artifact_bytes(
        changed_signature
    )
    changed_payload = {**artifact, "payload": {"objective": "different"}}
    assert canonical_signed_artifact_bytes(artifact) != canonical_signed_artifact_bytes(
        changed_payload
    )


def test_signature_proof_requires_explicit_algorithm_and_value():
    with pytest.raises(ArtifactSecurityError, match="algorithm"):
        ArtifactSignatureProof.from_mapping({
            "schema": "missipy.github.artifact_signature.v1",
            "key_id": "key-1",
            "key_source": "",
            "value": "signature",
        })


def test_public_key_fingerprint_is_stable_sha256():
    key = b"public-key"
    assert artifact_key_fingerprint(key) == "sha256:" + hashlib.sha256(key).hexdigest()
