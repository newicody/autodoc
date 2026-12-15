from __future__ import annotations

import hashlib
import os

import pytest

from context.context_artifact_content_store_0287 import (
    ContextArtifactContentStore,
    ContextArtifactContentStoreError,
)
from context.context_revision_sql_authority_0287 import (
    CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
    ContextArtifactDescriptor,
)


def _descriptor(raw: bytes) -> ContextArtifactDescriptor:
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    return ContextArtifactDescriptor(
        schema=CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
        artifact_ref="artifact:cas-test",
        content_schema_ref="missipy.artifact.raw.v1",
        content_digest=digest,
        storage_ref=ContextArtifactContentStore.storage_ref_for_digest(digest),
        media_type="application/octet-stream",
        byte_count=len(raw),
        created_at="2026-12-15T00:00:00Z",
    )


def test_cas_stream_write_and_read_are_content_addressed(tmp_path) -> None:
    raw = (b"opaque-artifact-" * 8192) + b"end"
    descriptor = _descriptor(raw)
    store = ContextArtifactContentStore(tmp_path / "artifacts")

    storage_ref = store.put_chunks(
        (raw[offset : offset + 777] for offset in range(0, len(raw), 777)),
        content_digest=descriptor.content_digest,
        byte_count=descriptor.byte_count,
    )

    assert storage_ref == descriptor.storage_ref
    assert b"".join(store.iter_chunks(descriptor, chunk_size=1021)) == raw
    path = (
        tmp_path
        / "artifacts"
        / descriptor.content_digest.removeprefix("sha256:")[:2]
        / descriptor.content_digest.removeprefix("sha256:")[2:]
    )
    assert path.is_file()
    assert os.stat(path).st_mode & 0o777 == 0o600


def test_cas_rejects_digest_or_size_mismatch_without_publishing(tmp_path) -> None:
    raw = b"content whose digest must be checked"
    descriptor = _descriptor(raw)
    store = ContextArtifactContentStore(tmp_path / "artifacts")

    with pytest.raises(ContextArtifactContentStoreError, match="size and SHA-256"):
        store.put_chunks(
            (raw,),
            content_digest=descriptor.content_digest,
            byte_count=len(raw) + 1,
        )

    digest_hex = descriptor.content_digest.removeprefix("sha256:")
    assert not (
        tmp_path / "artifacts" / digest_hex[:2] / digest_hex[2:]
    ).exists()


def test_cas_read_detects_content_corruption(tmp_path) -> None:
    raw = b"immutable content"
    descriptor = _descriptor(raw)
    store = ContextArtifactContentStore(tmp_path / "artifacts")
    store.put_chunks(
        (raw,),
        content_digest=descriptor.content_digest,
        byte_count=len(raw),
    )
    digest_hex = descriptor.content_digest.removeprefix("sha256:")
    path = tmp_path / "artifacts" / digest_hex[:2] / digest_hex[2:]
    path.chmod(0o600)
    path.write_bytes(b"tampered")

    with pytest.raises(ContextArtifactContentStoreError, match="verification"):
        store.verify(descriptor)
