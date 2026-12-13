from __future__ import annotations

import os
import socket

import pytest

from runtime.memfd_data_block import MemfdDataBlock, memfd_available
from runtime.memfd_fd_transport import (
    MemfdFdTransportError,
    recv_memfd_fds,
    send_memfd_fds,
)

pytestmark = pytest.mark.skipif(
    not memfd_available()
    or not hasattr(socket, "send_fds")
    or not hasattr(socket, "recv_fds")
    or not hasattr(socket, "SOCK_SEQPACKET"),
    reason="Linux memfd and Python SCM_RIGHTS helpers are unavailable",
)


def _block(handle_id: str, payload: bytes) -> MemfdDataBlock:
    return MemfdDataBlock.create(
        payload,
        handle_id=handle_id,
        content_schema="missipy.test.binary.v1",
        producer="component:sender",
        zone="workers",
        created_at="2026-12-13T00:00:00Z",
    )


def test_scm_rights_transfers_sealed_memfd_without_copying_payload() -> None:
    sender, receiver = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    producer = _block("block:transfer-001", b"large-payload-placeholder")
    try:
        sent = send_memfd_fds(
            sender,
            event_id="event:transfer-001",
            blocks=(producer,),
        )
        assert sent > 0
        with recv_memfd_fds(
            receiver,
            expected_event_id="event:transfer-001",
        ) as delivery:
            assert delivery.event_id == "event:transfer-001"
            assert delivery.data_handles == (producer.handle,)
            assert delivery.blocks[0].fd != producer.fd
            assert delivery.blocks[0].read_bytes() == b"large-payload-placeholder"
            assert producer.read_bytes() == b"large-payload-placeholder"
    finally:
        producer.close()
        sender.close()
        receiver.close()


def test_scm_rights_rejects_event_identity_mismatch_and_closes_received_fds() -> None:
    sender, receiver = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    producer = _block("block:transfer-002", b"payload")
    received: list[int] = []
    original_recv_fds = socket.recv_fds

    def record_received(sock, bufsize, maxfds, flags=0):
        packet, fds, message_flags, address = original_recv_fds(
            sock, bufsize, maxfds, flags
        )
        received.extend(fds)
        return packet, fds, message_flags, address

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(socket, "recv_fds", record_received)
    try:
        send_memfd_fds(
            sender,
            event_id="event:actual",
            blocks=(producer,),
        )
        with pytest.raises(MemfdFdTransportError, match="expected event"):
            recv_memfd_fds(receiver, expected_event_id="event:other")
        assert len(received) == 1
        with pytest.raises(OSError):
            os.fstat(received[0])
    finally:
        monkeypatch.undo()
        producer.close()
        sender.close()
        receiver.close()


def test_scm_rights_requires_unix_seqpacket_socket() -> None:
    left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    producer = _block("block:transfer-003", b"payload")
    try:
        with pytest.raises(MemfdFdTransportError, match="SOCK_SEQPACKET"):
            send_memfd_fds(left, event_id="event:stream", blocks=(producer,))
    finally:
        producer.close()
        left.close()
        right.close()
