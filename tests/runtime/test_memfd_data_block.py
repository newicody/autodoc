from __future__ import annotations

import hashlib
import os
import tempfile
from dataclasses import replace

import pytest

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
        b"shared document block\x00with binary content",
        handle_id="block:document-001",
        content_schema="missipy.document.raw_bytes.v1",
        producer="component:document-parser",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )


def test_memfd_block_is_sealed_and_round_trips() -> None:
    with _block() as block:
        assert block.handle.storage == "memfd"
        assert block.handle.size_bytes == len(b"shared document block\x00with binary content")
        assert block.handle.hash == "sha256:" + hashlib.sha256(
            b"shared document block\x00with binary content"
        ).hexdigest()
        assert block.read_bytes() == b"shared document block\x00with binary content"
        with pytest.raises(OSError):
            os.write(block.fd, b"mutation")


def test_memfd_block_can_be_shared_with_multiple_in_process_consumers() -> None:
    producer = _block()
    consumer_a = producer.duplicate()
    consumer_b = producer.duplicate()
    producer.close()
    try:
        assert consumer_a.fd != consumer_b.fd
        assert consumer_a.read_bytes() == consumer_b.read_bytes()
        consumer_a.close()
        assert consumer_b.read_bytes() == b"shared document block\x00with binary content"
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


def test_closed_memfd_reference_rejects_access() -> None:
    block = _block()
    block.close()
    with pytest.raises(MemfdDataBlockError, match="closed"):
        _ = block.fd
