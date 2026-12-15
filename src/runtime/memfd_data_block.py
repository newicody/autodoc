"""Immutable Linux memfd blocks shared by components in one process.

The object owns one file descriptor. Consumers in the same process obtain
independent descriptor references with :meth:`duplicate`; closing one
reference does not invalidate the others. Inter-process descriptor transfer
is deliberately outside this module and must be added only at an identified
process boundary.
"""
from __future__ import annotations

import fcntl
import hashlib
import os
import stat
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Self

from contracts.data_handle import DATA_HANDLE_SCHEMA, DataHandle


class MemfdDataBlockError(RuntimeError):
    """Invalid or unavailable memfd data block."""


_REQUIRED_SEALS = (
    getattr(fcntl, "F_SEAL_WRITE", 0)
    | getattr(fcntl, "F_SEAL_GROW", 0)
    | getattr(fcntl, "F_SEAL_SHRINK", 0)
    | getattr(fcntl, "F_SEAL_SEAL", 0)
)


def memfd_available() -> bool:
    """Return whether this process supports sealable Linux memfd objects."""
    return (
        hasattr(os, "memfd_create")
        and hasattr(os, "MFD_ALLOW_SEALING")
        and _REQUIRED_SEALS != 0
        and hasattr(fcntl, "F_ADD_SEALS")
        and hasattr(fcntl, "F_GET_SEALS")
    )


@dataclass(slots=True)
class MemfdDataBlock:
    """One owned reference to an immutable memfd data block."""

    _fd: int
    handle: DataHandle

    @classmethod
    def create(
        cls,
        data: bytes | bytearray | memoryview,
        *,
        handle_id: str,
        content_schema: str,
        producer: str,
        zone: str,
        ttl_seconds: int | None = None,
        created_at: str | None = None,
    ) -> MemfdDataBlock:
        """Create a sealed block from one bytes-like value."""
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError("data must be bytes-like")
        return cls.create_from_chunks(
            (data,),
            handle_id=handle_id,
            content_schema=content_schema,
            producer=producer,
            zone=zone,
            ttl_seconds=ttl_seconds,
            created_at=created_at,
        )

    @classmethod
    def create_from_chunks(
        cls,
        chunks: Iterable[bytes | bytearray | memoryview],
        *,
        handle_id: str,
        content_schema: str,
        producer: str,
        zone: str,
        ttl_seconds: int | None = None,
        created_at: str | None = None,
    ) -> MemfdDataBlock:
        """Create and seal a block incrementally without buffering its payload."""
        if not memfd_available():
            raise MemfdDataBlockError("Linux sealable memfd support is unavailable")
        flags = os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING
        try:
            fd = os.memfd_create(f"missipy-{handle_id}", flags)
        except OSError as exc:
            raise MemfdDataBlockError(f"memfd_create failed: {exc}") from exc
        digest = hashlib.sha256()
        size_bytes = 0
        try:
            for chunk in chunks:
                if not isinstance(chunk, (bytes, bytearray, memoryview)):
                    raise TypeError("every data chunk must be bytes-like")
                view = memoryview(chunk)
                if not view.c_contiguous:
                    view = memoryview(bytes(view))
                view = view.cast("B")
                digest.update(view)
                offset = 0
                while offset < len(view):
                    try:
                        written = os.write(fd, view[offset:])
                    except OSError as exc:
                        raise MemfdDataBlockError(
                            f"could not write memfd data block: {exc}"
                        ) from exc
                    if written <= 0:
                        raise MemfdDataBlockError("memfd write made no progress")
                    offset += written
                    size_bytes += written
            handle = DataHandle(
                schema=DATA_HANDLE_SCHEMA,
                handle_id=handle_id,
                storage="memfd",
                uri=f"memfd://{handle_id}",
                content_schema=content_schema,
                size_bytes=size_bytes,
                hash="sha256:" + digest.hexdigest(),
                producer=producer,
                zone=zone,
                created_at=created_at or _utc_now(),
                ttl_seconds=ttl_seconds,
            )
            try:
                fcntl.fcntl(fd, fcntl.F_ADD_SEALS, _REQUIRED_SEALS)
            except OSError as exc:
                raise MemfdDataBlockError(
                    f"could not seal memfd data block: {exc}"
                ) from exc
            return cls(fd, handle)
        except Exception as primary_error:
            try:
                os.close(fd)
            except OSError as cleanup_error:
                primary_error.add_note(
                    f"memfd creation cleanup also failed: {cleanup_error!r}"
                )
            raise

    @classmethod
    def from_fd(
        cls,
        fd: int,
        handle: DataHandle,
        *,
        take_ownership: bool = False,
    ) -> MemfdDataBlock:
        """Attach to a sealed memfd; ownership transfers only on success."""
        if not isinstance(handle, DataHandle) or handle.storage != "memfd":
            raise TypeError("a memfd DataHandle is required")
        try:
            metadata = os.fstat(fd)
            seals = fcntl.fcntl(fd, fcntl.F_GET_SEALS)
        except OSError as exc:
            raise MemfdDataBlockError(f"descriptor is not a sealable memfd: {exc}") from exc
        if not stat.S_ISREG(metadata.st_mode):
            raise MemfdDataBlockError("memfd descriptor must reference a regular file")
        if metadata.st_size != handle.size_bytes:
            raise MemfdDataBlockError("memfd size does not match DataHandle.size_bytes")
        if seals & _REQUIRED_SEALS != _REQUIRED_SEALS:
            raise MemfdDataBlockError("memfd is not fully sealed against mutation")
        if take_ownership:
            owned_fd = fd
        else:
            try:
                owned_fd = os.dup(fd)
            except OSError as exc:
                raise MemfdDataBlockError(
                    f"could not duplicate memfd descriptor: {exc}"
                ) from exc
        try:
            return cls(owned_fd, handle)
        except Exception as primary_error:
            if take_ownership:
                # The wrapper was not created, so the caller still owns fd.
                raise
            try:
                os.close(owned_fd)
            except OSError as cleanup_error:
                primary_error.add_note(
                    f"memfd attachment cleanup also failed: {cleanup_error!r}"
                )
            raise

    @property
    def fd(self) -> int:
        """Return the owned descriptor, or fail after close."""
        if self._fd < 0:
            raise MemfdDataBlockError("memfd data block is closed")
        return self._fd

    def duplicate(self) -> MemfdDataBlock:
        """Give another in-process consumer an independently owned FD."""
        try:
            duplicate_fd = os.dup(self.fd)
        except OSError as exc:
            raise MemfdDataBlockError(
                f"could not duplicate memfd data block: {exc}"
            ) from exc
        try:
            return self.from_fd(duplicate_fd, self.handle, take_ownership=True)
        except Exception as primary_error:
            try:
                os.close(duplicate_fd)
            except OSError as cleanup_error:
                primary_error.add_note(
                    f"memfd duplicate cleanup also failed: {cleanup_error!r}"
                )
            raise

    def iter_chunks(self, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
        """Yield verified content chunks; digest validation completes on exhaustion."""
        if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size < 1:
            raise ValueError("chunk_size must be a positive integer")
        fd = self.fd
        expected_size = self.handle.size_bytes
        digest = hashlib.sha256()
        offset = 0
        while offset < expected_size:
            try:
                chunk = os.pread(fd, min(chunk_size, expected_size - offset), offset)
            except OSError as exc:
                raise MemfdDataBlockError(
                    f"could not read memfd data block: {exc}"
                ) from exc
            if not chunk:
                raise MemfdDataBlockError("memfd ended before the declared size")
            digest.update(chunk)
            offset += len(chunk)
            yield chunk
        actual_digest = "sha256:" + digest.hexdigest()
        if actual_digest != self.handle.hash:
            raise MemfdDataBlockError(
                "memfd content SHA-256 does not match DataHandle.hash"
            )

    def read_bytes(self) -> bytes:
        """Read and verify the complete block, retaining the legacy bytes API."""
        return b"".join(self.iter_chunks())

    def close(self) -> None:
        """Release this descriptor reference without retrying a failed close.

        Linux releases the descriptor number early in close(), even when the
        syscall later reports an error. Retrying could close an unrelated,
        subsequently reused descriptor, so ownership is relinquished first.
        """
        if self._fd >= 0:
            fd = self._fd
            self._fd = -1
            os.close(fd)

    def __enter__(self) -> Self:
        if self._fd < 0:
            raise MemfdDataBlockError("memfd data block is closed")
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc is None:
            self.close()
            return
        try:
            self.close()
        except BaseException as cleanup_error:  # noqa: BLE001 - preserve the body exception
            exc.add_note(
                f"memfd data block context cleanup also failed: {cleanup_error!r}"
            )


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds").replace(
        "+00:00", "Z"
    )
