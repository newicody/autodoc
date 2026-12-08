from __future__ import annotations

import hashlib
import os
import tempfile
from dataclasses import replace

import pytest

from contracts.data_handle import DataHandle
from runtime.memfd_data_block import (
    MemfdDataBlock,
    MemfdDataBlockError,
    memfd_available,
)

pytestmark = pytest.mark.skipif(
    not memfd_available(),
    reason="Linux sealable memfd support is unavailable",
)


def _block():
    return MemfdDataBlock.create(
        b"shared document block\\x00with binary content",
        handle_id="block:document-001",
        content_schema="missipy.document.raw_bytes.v1",
        producer="component:document-parser",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )


def test_memfd_block_is_sealed_and_round_trips() -> None:
    with _block() as block:
        assert block.handle.storage == "memfd"
        assert block.handle.size_bytes == len(b"shared document block\\x00with binary content")
        assert block.handle.hash == "sha256:" + hashlib.sha256(
            b"shared document block\\x00with binary content"
        ).hexdigest()
        assert block.read_bytes() == b"shared document block\\x00with binary content"
        with pytest.raises(OSError):
            os.write(block.fd, b"mutation")


def test_memfd_create_wraps_write_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_write = os.write
    original_memfd_create = os.memfd_create
    original_close = os.close
    created_fds: list[int] = []

    def record_memfd_create(name: str, flags: int) -> int:
        fd = original_memfd_create(name, flags)
        created_fds.append(fd)
        return fd

    def fail_write(fd: int, data: bytes | memoryview) -> int:
        assert fd in created_fds
        raise OSError("injected memfd write failure")

    monkeypatch.setattr(os, "memfd_create", record_memfd_create)
    monkeypatch.setattr(os, "write", fail_write)
    try:
        with pytest.raises(
            MemfdDataBlockError,
            match="could not write memfd data block",
        ) as raised:
            MemfdDataBlock.create(
                b"write failure payload",
                handle_id="block:write-failure",
                content_schema="missipy.test.payload.v1",
                producer="component:test",
                zone="workers",
            )

        assert isinstance(raised.value.__cause__, OSError)
        assert "injected memfd write failure" in str(raised.value.__cause__)
        assert len(created_fds) == 1
        with pytest.raises(OSError):
            os.fstat(created_fds[0])
    finally:
        monkeypatch.setattr(os, "write", original_write)
        for fd in created_fds:
            try:
                original_close(fd)
            except OSError:
                pass


def test_memfd_create_wraps_sealing_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import fcntl

    original_fcntl = fcntl.fcntl
    original_memfd_create = os.memfd_create
    original_close = os.close
    created_fds: list[int] = []

    def record_memfd_create(name: str, flags: int) -> int:
        fd = original_memfd_create(name, flags)
        created_fds.append(fd)
        return fd

    def fail_sealing(fd: int, command: int, argument: int = 0) -> int:
        if command == fcntl.F_ADD_SEALS:
            raise OSError("injected memfd sealing failure")
        return original_fcntl(fd, command, argument)

    monkeypatch.setattr(os, "memfd_create", record_memfd_create)
    monkeypatch.setattr(fcntl, "fcntl", fail_sealing)
    try:
        with pytest.raises(
            MemfdDataBlockError,
            match="could not seal memfd data block",
        ) as raised:
            MemfdDataBlock.create(
                b"sealing failure payload",
                handle_id="block:sealing-failure",
                content_schema="missipy.test.payload.v1",
                producer="component:test",
                zone="workers",
            )

        assert isinstance(raised.value.__cause__, OSError)
        assert "injected memfd sealing failure" in str(raised.value.__cause__)
        assert len(created_fds) == 1
        with pytest.raises(OSError):
            os.fstat(created_fds[0])
    finally:
        monkeypatch.setattr(fcntl, "fcntl", original_fcntl)
        for fd in created_fds:
            try:
                original_close(fd)
            except OSError:
                pass


def test_memfd_block_can_be_shared_with_multiple_in_process_consumers() -> None:
    producer = _block()
    consumer_a = producer.duplicate()
    consumer_b = producer.duplicate()
    producer.close()
    try:
        assert consumer_a.fd != consumer_b.fd
        assert consumer_a.read_bytes() == consumer_b.read_bytes()
        consumer_a.close()
        assert consumer_b.read_bytes() == b"shared document block\\x00with binary content"
    finally:
        consumer_a.close()
        consumer_b.close()


def test_memfd_attach_rejects_mismatched_size_and_unsealed_file() -> None:
    with _block() as block:
        mismatched = replace(block.handle, size_bytes=block.handle.size_bytes + 1)
        with pytest.raises(MemfdDataBlockError, match="size"):
            MemfdDataBlock.from_fd(block.fd, mismatched)

    fd, path = tempfile.mkstemp()
    reference = _block()
    try:
        with pytest.raises(MemfdDataBlockError, match="sealable memfd"):
            MemfdDataBlock.from_fd(fd, reference.handle)
    finally:
        reference.close()
        os.close(fd)
        os.unlink(path)


def test_memfd_read_rejects_wrong_declared_hash() -> None:
    with _block() as block:
        wrong_hash = replace(block.handle, hash="sha256:" + ("0" * 64))
        attached = MemfdDataBlock.from_fd(block.fd, wrong_hash)
        try:
            with pytest.raises(MemfdDataBlockError, match="SHA-256"):
                attached.read_bytes()
        finally:
            attached.close()


def test_memfd_read_wraps_descriptor_read_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    block = _block()
    original_pread = os.pread

    def fail_pread(fd: int, size: int, offset: int) -> bytes:
        assert fd == block.fd
        raise OSError("injected memfd read failure")

    monkeypatch.setattr(os, "pread", fail_pread)
    try:
        with pytest.raises(
            MemfdDataBlockError,
            match="could not read memfd data block",
        ) as raised:
            block.read_bytes()

        assert isinstance(raised.value.__cause__, OSError)
        assert "injected memfd read failure" in str(raised.value.__cause__)
        monkeypatch.setattr(os, "pread", original_pread)
        assert block.read_bytes() == b"shared document block\\x00with binary content"
    finally:
        monkeypatch.setattr(os, "pread", original_pread)
        block.close()


def test_closed_memfd_reference_rejects_access() -> None:
    block = _block()
    block.close()
    with pytest.raises(MemfdDataBlockError, match="closed"):
        _ = block.fd


def test_memfd_duplicate_retains_owned_block_when_cleanup_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    producer = _block()
    original_close = os.close
    primary_error = MemfdDataBlockError("primary duplicate validation failure")
    duplicated_fds: list[int] = []
    close_attempts: list[int] = []

    def fail_from_fd(
        cls: type[MemfdDataBlock],
        fd: int,
        handle: DataHandle,
        *,
        take_ownership: bool = False,
    ) -> MemfdDataBlock:
        duplicated_fds.append(fd)
        raise primary_error

    def close(fd: int) -> None:
        close_attempts.append(fd)
        if fd in duplicated_fds:
            raise OSError("injected duplicate cleanup failure")
        original_close(fd)

    monkeypatch.setattr(
        MemfdDataBlock,
        "from_fd",
        classmethod(fail_from_fd),
    )
    monkeypatch.setattr(os, "close", close)
    try:
        with pytest.raises(
            MemfdDataBlockError,
            match="primary duplicate validation failure",
        ) as raised:
            producer.duplicate()

        assert raised.value is primary_error
        assert close_attempts == duplicated_fds
        pending_block = primary_error.__dict__["_missipy_pending_memfd_block"]
        assert isinstance(pending_block, MemfdDataBlock)
        assert pending_block.fd == duplicated_fds[0]
        assert pending_block.read_bytes() == producer.read_bytes()
        assert any(
            "injected duplicate cleanup failure" in note
            for note in primary_error.__notes__
        )

        monkeypatch.setattr(os, "close", original_close)
        pending_block.close()
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = pending_block.fd
    finally:
        monkeypatch.setattr(os, "close", original_close)
        producer.close()


def test_memfd_create_retains_owned_block_when_cleanup_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_memfd_create = os.memfd_create
    original_close = os.close
    original_fcntl = __import__("fcntl").fcntl
    created_fds: list[int] = []

    def fail_sealing(fd: int, command: int, argument: int = 0) -> int:
        import fcntl

        if command == fcntl.F_ADD_SEALS:
            raise OSError("injected memfd sealing failure")
        return original_fcntl(fd, command, argument)

    def close(fd: int) -> None:
        if fd in created_fds:
            raise OSError("injected memfd cleanup failure")
        original_close(fd)

    def memfd_create(name: str, flags: int) -> int:
        fd = original_memfd_create(name, flags)
        created_fds.append(fd)
        return fd

    import fcntl

    monkeypatch.setattr(os, "memfd_create", memfd_create)
    monkeypatch.setattr(fcntl, "fcntl", fail_sealing)
    monkeypatch.setattr(os, "close", close)
    try:
        with pytest.raises(
            MemfdDataBlockError,
            match="could not seal memfd data block",
        ) as raised:
            MemfdDataBlock.create(
                b"recoverable payload",
                handle_id="block:cleanup-failure",
                content_schema="missipy.test.payload.v1",
                producer="component:test",
                zone="workers",
            )

        assert isinstance(raised.value.__cause__, OSError)
        assert "injected memfd sealing failure" in str(raised.value.__cause__)
        assert len(created_fds) == 1
        pending_block = raised.value.__dict__["_missipy_pending_memfd_block"]
        assert isinstance(pending_block, MemfdDataBlock)
        assert pending_block.fd == created_fds[0]
        assert pending_block.read_bytes() == b"recoverable payload"
        assert any(
            "injected memfd cleanup failure" in note
            for note in raised.value.__notes__
        )

        monkeypatch.setattr(os, "close", original_close)
        pending_block.close()
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = pending_block.fd
    finally:
        monkeypatch.setattr(os, "close", original_close)
        for fd in created_fds:
            try:
                original_close(fd)
            except OSError:
                pass


def test_memfd_block_context_preserves_body_error_and_recovers_after_close_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    block = _block()
    original_close = MemfdDataBlock.close
    descriptor = block.fd
    primary_error = RuntimeError("block body failed")
    close_attempts: list[int] = []

    def fail_close(candidate: MemfdDataBlock) -> None:
        if candidate is block:
            close_attempts.append(candidate.fd)
            raise MemfdDataBlockError("injected context close failure")
        original_close(candidate)

    monkeypatch.setattr(MemfdDataBlock, "close", fail_close)
    try:
        with pytest.raises(RuntimeError, match="block body failed") as raised, block:
            raise primary_error

        assert raised.value is primary_error
        assert any(
            "data block context cleanup also failed" in note
            for note in primary_error.__notes__
        )
        assert close_attempts == [descriptor]
        assert block.fd == descriptor
        assert os.fstat(descriptor).st_size == block.handle.size_bytes
        assert block.read_bytes() == b"shared document block\\x00with binary content"

        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        block.close()
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = block.fd
        with pytest.raises(OSError):
            os.fstat(descriptor)
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        block.close()


def test_memfd_close_failure_retains_descriptor_for_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    block = _block()
    original_close = os.close
    close_attempts: list[int] = []
    descriptor = block.fd

    def fail_once(fd: int) -> None:
        close_attempts.append(fd)
        if len(close_attempts) == 1:
            raise OSError("injected first close failure")
        original_close(fd)

    monkeypatch.setattr(os, "close", fail_once)
    try:
        with pytest.raises(OSError, match="first close failure"):
            block.close()

        assert close_attempts == [descriptor]
        assert block.fd == descriptor
        assert os.fstat(descriptor).st_size == block.handle.size_bytes

        block.close()
        assert close_attempts == [descriptor, descriptor]
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = block.fd
        block.close()
    finally:
        monkeypatch.setattr(os, "close", original_close)
        block.close()




def test_memfd_duplicate_wraps_descriptor_duplication_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    producer = _block()

    def fail_dup(fd: int) -> int:
        assert fd == producer.fd
        raise OSError("injected duplicate failure")

    monkeypatch.setattr(os, "dup", fail_dup)
    try:
        with pytest.raises(
            MemfdDataBlockError,
            match="could not duplicate memfd data block",
        ) as raised:
            producer.duplicate()

        assert isinstance(raised.value.__cause__, OSError)
        assert "injected duplicate failure" in str(raised.value.__cause__)
        assert producer.read_bytes() == b"shared document block\\x00with binary content"
    finally:
        producer.close()



def test_memfd_from_fd_closes_duplicate_if_wrapper_construction_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    producer = _block()
    original_init = MemfdDataBlock.__init__
    original_dup = os.dup
    duplicated_fds: list[int] = []

    def record_dup(fd: int) -> int:
        duplicate_fd = original_dup(fd)
        duplicated_fds.append(duplicate_fd)
        return duplicate_fd

    def fail_init(
        candidate: MemfdDataBlock,
        fd: int,
        handle: DataHandle,
    ) -> None:
        raise RuntimeError("injected wrapper construction failure")

    monkeypatch.setattr(os, "dup", record_dup)
    monkeypatch.setattr(MemfdDataBlock, "__init__", fail_init)
    try:
        with pytest.raises(
            RuntimeError,
            match="wrapper construction failure",
        ):
            MemfdDataBlock.from_fd(producer.fd, producer.handle)

        assert len(duplicated_fds) == 1
        with pytest.raises(OSError):
            os.fstat(duplicated_fds[0])
        assert producer.read_bytes() == b"shared document block\\x00with binary content"
    finally:
        monkeypatch.setattr(MemfdDataBlock, "__init__", original_init)
        producer.close()


def test_memfd_from_fd_failed_wrapper_construction_keeps_transferred_fd(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    producer = _block()
    original_fd = producer.fd
    original_init = MemfdDataBlock.__init__

    def fail_init(
        candidate: MemfdDataBlock,
        fd: int,
        handle: DataHandle,
    ) -> None:
        raise RuntimeError("injected wrapper construction failure")

    monkeypatch.setattr(MemfdDataBlock, "__init__", fail_init)
    try:
        with pytest.raises(
            RuntimeError,
            match="wrapper construction failure",
        ):
            MemfdDataBlock.from_fd(
                original_fd,
                producer.handle,
                take_ownership=True,
            )

        assert producer.fd == original_fd
        assert os.fstat(original_fd).st_size == producer.handle.size_bytes
        assert producer.read_bytes() == b"shared document block\\x00with binary content"
    finally:
        monkeypatch.setattr(MemfdDataBlock, "__init__", original_init)
        producer.close()

def test_memfd_from_fd_without_ownership_duplicates_descriptor() -> None:
    producer = _block()
    attached = MemfdDataBlock.from_fd(producer.fd, producer.handle)
    try:
        assert attached.fd != producer.fd
        attached.close()
        assert producer.read_bytes() == b"shared document block\\x00with binary content"
    finally:
        attached.close()
        producer.close()



def test_memfd_from_fd_wraps_descriptor_duplication_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    producer = _block()

    def fail_dup(fd: int) -> int:
        assert fd == producer.fd
        raise OSError("injected descriptor duplication failure")

    monkeypatch.setattr(os, "dup", fail_dup)
    try:
        with pytest.raises(
            MemfdDataBlockError,
            match="could not duplicate memfd descriptor",
        ) as raised:
            MemfdDataBlock.from_fd(producer.fd, producer.handle)

        assert isinstance(raised.value.__cause__, OSError)
        assert "injected descriptor duplication failure" in str(raised.value.__cause__)
        assert producer.read_bytes() == b"shared document block\\x00with binary content"
    finally:
        producer.close()


def test_memfd_from_fd_failed_validation_does_not_take_ownership() -> None:
    producer = _block()
    original_fd = producer.fd
    mismatched = replace(producer.handle, size_bytes=producer.handle.size_bytes + 1)
    try:
        with pytest.raises(MemfdDataBlockError, match="size"):
            MemfdDataBlock.from_fd(
                original_fd,
                mismatched,
                take_ownership=True,
            )

        assert producer.fd == original_fd
        assert os.fstat(original_fd).st_size == producer.handle.size_bytes
        assert producer.read_bytes() == b"shared document block\\x00with binary content"
    finally:
        producer.close()

def test_memfd_from_fd_with_ownership_takes_original_descriptor() -> None:
    producer = _block()
    original_fd = producer.fd
    attached = MemfdDataBlock.from_fd(
        original_fd,
        producer.handle,
        take_ownership=True,
    )
    # Ownership has moved to the attached wrapper; prevent double close.
    producer._fd = -1
    try:
        assert attached.fd == original_fd
        assert attached.read_bytes() == b"shared document block\\x00with binary content"
        attached.close()
        with pytest.raises(OSError):
            os.fstat(original_fd)
    finally:
        attached.close()
        producer._fd = -1



def test_memfd_create_handles_partial_writes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_write = os.write
    block_data = b"partial writes must preserve every byte"
    write_sizes: list[int] = []

    def partial_write(fd: int, data: bytes | memoryview) -> int:
        chunk = bytes(data[: max(1, len(data) // 3)])
        written = original_write(fd, chunk)
        write_sizes.append(written)
        return written

    monkeypatch.setattr(os, "write", partial_write)
    block = MemfdDataBlock.create(
        block_data,
        handle_id="block:partial-write",
        content_schema="missipy.test.payload.v1",
        producer="component:test",
        zone="workers",
    )
    try:
        assert len(write_sizes) > 1
        assert block.read_bytes() == block_data
    finally:
        block.close()


def test_memfd_block_round_trips_empty_payload() -> None:
    block = MemfdDataBlock.create(
        b"",
        handle_id="block:empty-payload",
        content_schema="missipy.test.payload.v1",
        producer="component:test",
        zone="workers",
    )
    try:
        assert block.handle.size_bytes == 0
        assert block.handle.hash == "sha256:" + hashlib.sha256(b"").hexdigest()
        assert block.read_bytes() == b""
    finally:
        block.close()


def test_memfd_read_handles_partial_reads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    block = _block()
    original_pread = os.pread
    read_sizes: list[int] = []

    def partial_pread(fd: int, size: int, offset: int) -> bytes:
        chunk = original_pread(fd, max(1, size // 3), offset)
        read_sizes.append(len(chunk))
        return chunk

    monkeypatch.setattr(os, "pread", partial_pread)
    try:
        assert block.read_bytes() == b"shared document block\\x00with binary content"
        assert len(read_sizes) > 1
    finally:
        monkeypatch.setattr(os, "pread", original_pread)
        block.close()


def test_memfd_read_rejects_early_eof_after_partial_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    block = _block()
    original_pread = os.pread
    calls: list[int] = []

    def truncated_pread(fd: int, size: int, offset: int) -> bytes:
        calls.append(offset)
        if len(calls) == 1:
            return original_pread(fd, max(1, size // 2), offset)
        return b""

    monkeypatch.setattr(os, "pread", truncated_pread)
    try:
        with pytest.raises(
            MemfdDataBlockError,
            match="memfd ended before the declared size",
        ):
            block.read_bytes()

        assert calls == [0, max(1, block.handle.size_bytes // 2)]
    finally:
        monkeypatch.setattr(os, "pread", original_pread)
        assert block.read_bytes() == b"shared document block\\x00with binary content"
        block.close()


def test_memfd_read_verifies_hash_after_partial_reads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with _block() as producer:
        wrong_hash = replace(producer.handle, hash="sha256:" + ("0" * 64))
        attached = MemfdDataBlock.from_fd(producer.fd, wrong_hash)
        original_pread = os.pread
        read_sizes: list[int] = []

        def partial_pread(fd: int, size: int, offset: int) -> bytes:
            chunk = original_pread(fd, max(1, size // 3), offset)
            read_sizes.append(len(chunk))
            return chunk

        monkeypatch.setattr(os, "pread", partial_pread)
        try:
            with pytest.raises(MemfdDataBlockError, match="SHA-256"):
                attached.read_bytes()

            assert len(read_sizes) > 1
        finally:
            monkeypatch.setattr(os, "pread", original_pread)
            attached.close()

        assert producer.read_bytes() == b"shared document block\\x00with binary content"


def test_empty_memfd_read_still_verifies_declared_hash() -> None:
    producer = MemfdDataBlock.create(
        b"",
        handle_id="block:empty-wrong-hash",
        content_schema="missipy.test.payload.v1",
        producer="component:test",
        zone="workers",
    )
    wrong_hash = replace(producer.handle, hash="sha256:" + ("0" * 64))
    attached = MemfdDataBlock.from_fd(producer.fd, wrong_hash)
    try:
        with pytest.raises(MemfdDataBlockError, match="SHA-256"):
            attached.read_bytes()
        assert producer.read_bytes() == b""
    finally:
        attached.close()
        producer.close()


def test_memfd_context_manager_closes_reference_on_normal_exit() -> None:
    block = _block()
    descriptor = block.fd

    with block as entered:
        assert entered is block
        assert entered.read_bytes() == b"shared document block\\x00with binary content"
        assert entered.fd == descriptor

    with pytest.raises(MemfdDataBlockError, match="closed"):
        _ = block.fd
    with pytest.raises(OSError):
        os.fstat(descriptor)

    block.close()


def test_memfd_context_manager_rejects_closed_reference() -> None:
    block = _block()
    block.close()

    with pytest.raises(MemfdDataBlockError, match="closed"), block:
        pytest.fail("a closed memfd reference must not enter its context")

    block.close()



def test_memfd_context_manager_closes_reference_when_body_raises() -> None:
    block = _block()
    descriptor = block.fd
    primary_error = RuntimeError("context body failed")

    with pytest.raises(RuntimeError, match="context body failed") as raised, block:
        raise primary_error

    assert raised.value is primary_error
    with pytest.raises(MemfdDataBlockError, match="closed"):
        _ = block.fd
    with pytest.raises(OSError):
        os.fstat(descriptor)

    block.close()



def test_memfd_context_manager_propagates_normal_exit_close_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    block = _block()
    original_close = os.close
    descriptor = block.fd
    close_attempts: list[int] = []

    def fail_once(fd: int) -> None:
        close_attempts.append(fd)
        if len(close_attempts) == 1:
            raise OSError("injected context close failure")
        original_close(fd)

    monkeypatch.setattr(os, "close", fail_once)
    try:
        with pytest.raises(OSError, match="context close failure"), block:
            assert block.read_bytes() == b"shared document block\\x00with binary content"

        assert close_attempts == [descriptor]
        assert block.fd == descriptor
        assert os.fstat(descriptor).st_size == block.handle.size_bytes
        assert block.read_bytes() == b"shared document block\\x00with binary content"

        block.close()
        assert close_attempts == [descriptor, descriptor]
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = block.fd
    finally:
        monkeypatch.setattr(os, "close", original_close)
        block.close()

def test_memfd_context_preserves_base_exception_when_cleanup_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class StopExecution(BaseException):
        pass

    block = _block()
    original_close = MemfdDataBlock.close
    descriptor = block.fd
    primary_error = StopExecution("stop execution")

    def fail_close(candidate: MemfdDataBlock) -> None:
        if candidate is block:
            raise MemfdDataBlockError("injected cleanup failure")
        original_close(candidate)

    monkeypatch.setattr(MemfdDataBlock, "close", fail_close)
    try:
        with pytest.raises(StopExecution, match="stop execution") as raised, block:
            raise primary_error

        assert raised.value is primary_error
        assert any(
            "data block context cleanup also failed" in note
            for note in primary_error.__notes__
        )
        assert block.fd == descriptor
        assert os.fstat(descriptor).st_size == block.handle.size_bytes

        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        block.close()
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = block.fd
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        block.close()



def test_memfd_context_preserves_body_exception_when_cleanup_raises_base_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class StopExecution(BaseException):
        pass

    class CleanupAbort(BaseException):
        pass

    block = _block()
    original_close = MemfdDataBlock.close
    descriptor = block.fd
    primary_error = StopExecution("primary control exception")

    def abort_close(candidate: MemfdDataBlock) -> None:
        if candidate is block:
            raise CleanupAbort("cleanup control exception")
        original_close(candidate)

    monkeypatch.setattr(MemfdDataBlock, "close", abort_close)
    try:
        with (
            pytest.raises(StopExecution, match="primary control exception") as raised,
            block,
        ):
            raise primary_error

        assert raised.value is primary_error
        assert any(
            "data block context cleanup also failed" in note
            and "cleanup control exception" in note
            for note in primary_error.__notes__
        )
        assert block.fd == descriptor
        assert os.fstat(descriptor).st_size == block.handle.size_bytes

        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        block.close()
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = block.fd
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        block.close()



def test_memfd_context_propagates_base_exception_on_normal_cleanup_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class CleanupAbort(BaseException):
        pass

    block = _block()
    original_close = MemfdDataBlock.close
    descriptor = block.fd
    close_attempts: list[int] = []

    def abort_close(candidate: MemfdDataBlock) -> None:
        if candidate is block:
            close_attempts.append(candidate.fd)
            raise CleanupAbort("normal cleanup control exception")
        original_close(candidate)

    monkeypatch.setattr(MemfdDataBlock, "close", abort_close)
    try:
        with (
            pytest.raises(
                CleanupAbort,
                match="normal cleanup control exception",
            ),
            block,
        ):
            assert block.fd == descriptor

        assert close_attempts == [descriptor]
        assert block.fd == descriptor
        assert os.fstat(descriptor).st_size == block.handle.size_bytes
        assert block.read_bytes() == b"shared document block\\x00with binary content"

        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        block.close()
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = block.fd
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        block.close()


def test_memfd_close_retains_descriptor_when_base_exception_is_raised(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class CloseAbort(BaseException):
        pass

    block = _block()
    descriptor = block.fd
    original_close = os.close
    close_attempts: list[int] = []

    def abort_close(fd: int) -> None:
        if fd == descriptor:
            close_attempts.append(fd)
            raise CloseAbort("injected close control exception")
        original_close(fd)

    monkeypatch.setattr(os, "close", abort_close)
    try:
        with pytest.raises(CloseAbort, match="injected close control exception"):
            block.close()

        assert close_attempts == [descriptor]
        assert block.fd == descriptor
        assert block.read_bytes() == b"shared document block\\x00with binary content"

        monkeypatch.setattr(os, "close", original_close)
        block.close()
        with pytest.raises(OSError):
            os.fstat(descriptor)
    finally:
        monkeypatch.setattr(os, "close", original_close)
        if block._fd >= 0:
            block.close()



def test_memfd_context_propagates_base_exception_from_os_close(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class CloseAbort(BaseException):
        pass

    block = _block()
    descriptor = block.fd
    original_close = os.close
    close_attempts: list[int] = []

    def abort_once(fd: int) -> None:
        close_attempts.append(fd)
        if len(close_attempts) == 1:
            raise CloseAbort("context os.close control exception")
        original_close(fd)

    monkeypatch.setattr(os, "close", abort_once)
    try:
        with pytest.raises(
            CloseAbort,
            match="context os.close control exception",
        ), block:
            assert block.read_bytes() == b"shared document block\\x00with binary content"

        assert close_attempts == [descriptor]
        assert block.fd == descriptor
        assert os.fstat(descriptor).st_size == block.handle.size_bytes
        assert block.read_bytes() == b"shared document block\\x00with binary content"

        block.close()
        assert close_attempts == [descriptor, descriptor]
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = block.fd
    finally:
        monkeypatch.setattr(os, "close", original_close)
        if block._fd >= 0:
            block.close()


def test_memfd_context_preserves_body_error_when_os_close_raises_base_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class CloseAbort(BaseException):
        pass

    block = _block()
    descriptor = block.fd
    original_close = os.close
    primary_error = RuntimeError("context body remains primary")
    close_attempts: list[int] = []

    def abort_close(fd: int) -> None:
        close_attempts.append(fd)
        raise CloseAbort("context os.close control exception")

    monkeypatch.setattr(os, "close", abort_close)
    try:
        with pytest.raises(
            RuntimeError,
            match="context body remains primary",
        ) as raised, block:
            raise primary_error

        assert raised.value is primary_error
        assert close_attempts == [descriptor]
        assert any(
            "data block context cleanup also failed" in note
            and "context os.close control exception" in note
            for note in primary_error.__notes__
        )
        assert block.fd == descriptor
        assert os.fstat(descriptor).st_size == block.handle.size_bytes
        assert block.read_bytes() == b"shared document block\\x00with binary content"

        monkeypatch.setattr(os, "close", original_close)
        block.close()
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = block.fd
    finally:
        monkeypatch.setattr(os, "close", original_close)
        if block._fd >= 0:
            block.close()



def test_memfd_context_preserves_base_exception_when_os_close_raises_base_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class StopExecution(BaseException):
        pass

    class CloseAbort(BaseException):
        pass

    block = _block()
    descriptor = block.fd
    original_close = os.close
    primary_error = StopExecution("primary control exception remains primary")
    close_attempts: list[int] = []

    def abort_close(fd: int) -> None:
        close_attempts.append(fd)
        raise CloseAbort("system close control exception")

    monkeypatch.setattr(os, "close", abort_close)
    try:
        with pytest.raises(
            StopExecution,
            match="primary control exception remains primary",
        ) as raised, block:
            raise primary_error

        assert raised.value is primary_error
        assert close_attempts == [descriptor]
        assert any(
            "data block context cleanup also failed" in note
            and "system close control exception" in note
            for note in primary_error.__notes__
        )
        assert block.fd == descriptor
        assert os.fstat(descriptor).st_size == block.handle.size_bytes
        assert block.read_bytes() == b"shared document block\\x00with binary content"

        monkeypatch.setattr(os, "close", original_close)
        block.close()
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = block.fd
    finally:
        monkeypatch.setattr(os, "close", original_close)
        if block._fd >= 0:
            block.close()
