"""Immutable content-addressed storage for PostgreSQL-owned artifacts.

The filesystem stores opaque bytes; PostgreSQL stores only the descriptor and
provenance. Writes and reads are streamed so large artifacts are never
materialized as one Python bytes object.
"""
from __future__ import annotations

import hashlib
import os
import re
import tempfile
from collections.abc import Iterable, Iterator
from pathlib import Path

from context.context_revision_sql_authority_0287 import ContextArtifactDescriptor

_STORAGE_REF_PREFIX = "cas:sha256:"
_DIGEST_RE = re.compile(r"^sha256:([0-9a-f]{64})$")


class ContextArtifactContentStoreError(RuntimeError):
    """Artifact content is unavailable, corrupt, or could not be persisted."""


class ContextArtifactContentStore:
    """Small CAS filesystem adapter owned by the PostgreSQL component binding."""

    def __init__(self, root: str | os.PathLike[str]) -> None:
        self._root = Path(root).expanduser()
        if self._root.is_symlink():
            raise ContextArtifactContentStoreError(
                "artifact CAS root must not be a symbolic link"
            )
        self._root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self._root.is_dir() or self._root.stat().st_mode & 0o077:
            raise ContextArtifactContentStoreError(
                "artifact CAS root must be a private, non-symlink directory"
            )

    @staticmethod
    def storage_ref_for_digest(content_digest: str) -> str:
        match = _DIGEST_RE.fullmatch(content_digest)
        if match is None:
            raise ValueError("content_digest must be a lowercase SHA-256 digest")
        return _STORAGE_REF_PREFIX + match.group(1)

    def put_chunks(
        self,
        chunks: Iterable[bytes | bytearray | memoryview],
        *,
        content_digest: str,
        byte_count: int,
    ) -> str:
        """Persist a verified stream before its SQL descriptor is committed."""
        storage_ref = self.storage_ref_for_digest(content_digest)
        if isinstance(byte_count, bool) or not isinstance(byte_count, int) or byte_count < 0:
            raise ValueError("byte_count must be a non-negative integer")
        digest_hex = content_digest.removeprefix("sha256:")
        self._ensure_root()
        target = self._path_for_digest(digest_hex)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if target.parent.is_symlink() or target.parent.stat().st_mode & 0o077:
            raise ContextArtifactContentStoreError(
                "artifact CAS shard must be a private, non-symlink directory"
            )
        fd, temporary_name = tempfile.mkstemp(prefix=".artifact-", dir=target.parent)
        temporary = Path(temporary_name)
        digest = hashlib.sha256()
        size = 0
        try:
            for chunk in chunks:
                if not isinstance(chunk, (bytes, bytearray, memoryview)):
                    raise TypeError("artifact chunks must be bytes-like")
                view = memoryview(chunk)
                if not view.c_contiguous:
                    view = memoryview(bytes(view))
                view = view.cast("B")
                digest.update(view)
                offset = 0
                while offset < len(view):
                    written = os.write(fd, view[offset:])
                    if written <= 0:
                        raise ContextArtifactContentStoreError(
                            "artifact CAS write made no progress"
                        )
                    offset += written
                    size += written
            os.fsync(fd)
            os.close(fd)
            fd = -1
            if size != byte_count or digest.hexdigest() != digest_hex:
                raise ContextArtifactContentStoreError(
                    "artifact bytes do not match the declared size and SHA-256"
                )
            if target.exists():
                self._verify_existing(target, digest_hex, byte_count)
                temporary.unlink()
            else:
                os.chmod(temporary, 0o600)
                os.replace(temporary, target)
                directory_fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            return storage_ref
        except BaseException:
            if fd >= 0:
                os.close(fd)
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
            raise

    def iter_chunks(
        self,
        descriptor: ContextArtifactDescriptor,
        *,
        chunk_size: int = 1024 * 1024,
    ) -> Iterator[bytes]:
        """Read an immutable CAS object while verifying size and digest."""
        if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size < 1:
            raise ValueError("chunk_size must be a positive integer")
        digest_hex = descriptor.content_digest.removeprefix("sha256:")
        expected_ref = self.storage_ref_for_digest(descriptor.content_digest)
        if descriptor.storage_ref != expected_ref:
            raise ContextArtifactContentStoreError(
                "artifact storage_ref does not match its content digest"
            )
        self._ensure_root()
        path = self._path_for_digest(digest_hex)
        if (
            path.parent.is_symlink()
            or path.parent.stat().st_mode & 0o077
            or path.is_symlink()
            or not path.is_file()
        ):
            raise ContextArtifactContentStoreError(
                "artifact CAS target is missing or is not a regular file"
            )
        digest = hashlib.sha256()
        size = 0
        try:
            with path.open("rb", buffering=0) as stream:
                while True:
                    chunk = stream.read(chunk_size)
                    if not chunk:
                        break
                    digest.update(chunk)
                    size += len(chunk)
                    yield chunk
        except OSError as exc:
            raise ContextArtifactContentStoreError(
                "artifact content could not be read from CAS"
            ) from exc
        if size != descriptor.byte_count or digest.hexdigest() != digest_hex:
            raise ContextArtifactContentStoreError(
                "stored artifact failed size or SHA-256 verification"
            )

    def verify(self, descriptor: ContextArtifactDescriptor) -> None:
        for _chunk in self.iter_chunks(descriptor):
            pass

    def _ensure_root(self) -> None:
        if self._root.is_symlink():
            raise ContextArtifactContentStoreError(
                "artifact CAS root must not be a symbolic link"
            )
        self._root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self._root.is_dir() or self._root.stat().st_mode & 0o077:
            raise ContextArtifactContentStoreError(
                "artifact CAS root must be a private directory"
            )

    def _path_for_digest(self, digest_hex: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{64}", digest_hex):
            raise ValueError("invalid SHA-256 digest")
        return self._root / digest_hex[:2] / digest_hex[2:]

    @staticmethod
    def _verify_existing(path: Path, digest_hex: str, byte_count: int) -> None:
        if path.is_symlink() or not path.is_file():
            raise ContextArtifactContentStoreError(
                "existing CAS target is not a regular file"
            )
        digest = hashlib.sha256()
        size = 0
        with path.open("rb", buffering=0) as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
                size += len(chunk)
        if size != byte_count or digest.hexdigest() != digest_hex:
            raise ContextArtifactContentStoreError(
                "existing CAS target conflicts with its content address"
            )


__all__ = (
    "ContextArtifactContentStore",
    "ContextArtifactContentStoreError",
)
