"""Inter-process transfer of sealed memfd descriptors over Unix sockets.

The EventBus remains process-local. This adapter transfers only the data plane:
the caller sends the correlated CELL_MESSAGE through its existing control
path and uses this module to pass the referenced descriptors to the authorized
peer over an already-connected AF_UNIX/SOCK_SEQPACKET socket.
"""
from __future__ import annotations

import json
import socket
from dataclasses import dataclass
from typing import Self

from contracts.data_handle import DataHandle
from runtime.memfd_data_block import MemfdDataBlock, MemfdDataBlockError

_MEMFD_FD_PACKET_SCHEMA = "missipy.memfd.fd_packet.v1"
_DEFAULT_MAX_PACKET_BYTES = 1_048_576
_DEFAULT_MAX_FDS = 64


class MemfdFdTransportError(RuntimeError):
    """Invalid or failed inter-process memfd descriptor transfer."""


@dataclass(slots=True)
class MemfdFdDelivery:
    """Receiver-owned memfd descriptors correlated with one cellular event."""

    event_id: str
    blocks: tuple[MemfdDataBlock, ...]
    _closed: bool = False

    @property
    def data_handles(self) -> tuple[DataHandle, ...]:
        if self._closed:
            raise MemfdFdTransportError("memfd FD delivery is closed")
        return tuple(block.handle for block in self.blocks)

    @property
    def closed(self) -> bool:
        return self._closed

    def close(self) -> None:
        if self._closed:
            return
        errors: list[Exception] = []
        for block in self.blocks:
            try:
                block.close()
            except Exception as exc:  # noqa: BLE001 - close every received descriptor
                errors.append(exc)
        self.blocks = ()
        self._closed = True
        if errors:
            raise MemfdFdTransportError(
                f"could not close every received memfd ({len(errors)} failure(s))"
            ) from ExceptionGroup("memfd FD delivery close failures", errors)

    def __enter__(self) -> Self:
        if self._closed:
            raise MemfdFdTransportError("memfd FD delivery is closed")
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc is None:
            self.close()
            return
        try:
            self.close()
        except Exception as cleanup_error:  # noqa: BLE001 - preserve body failure
            exc.add_note(f"memfd FD delivery cleanup also failed: {cleanup_error!r}")


def _validate_socket(sock: socket.socket) -> None:
    if not isinstance(sock, socket.socket):
        raise TypeError("sock must be a socket.socket")
    if sock.family != socket.AF_UNIX:
        raise MemfdFdTransportError("SCM_RIGHTS transport requires an AF_UNIX socket")
    if sock.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) != socket.SOCK_SEQPACKET:
        raise MemfdFdTransportError(
            "SCM_RIGHTS memfd transport requires SOCK_SEQPACKET"
        )
    if not hasattr(socket, "send_fds") or not hasattr(socket, "recv_fds"):
        raise MemfdFdTransportError(
            "Python socket.send_fds/recv_fds support is unavailable"
        )


def send_memfd_fds(
    sock: socket.socket,
    *,
    event_id: str,
    blocks: tuple[MemfdDataBlock, ...],
    max_packet_bytes: int = _DEFAULT_MAX_PACKET_BYTES,
) -> int:
    """Send DataHandle metadata and sealed memfd FDs as one seqpacket.

    The caller retains ownership of every producer block. The peer receives
    independent descriptor references. Event/control delivery and peer
    authorization remain the caller's responsibility.
    """
    _validate_socket(sock)
    if not isinstance(event_id, str) or not event_id.strip():
        raise ValueError("event_id must be non-empty")
    supplied = tuple(blocks)
    if not supplied:
        raise ValueError("at least one memfd block is required")
    if any(not isinstance(block, MemfdDataBlock) for block in supplied):
        raise TypeError("all blocks must be MemfdDataBlock instances")
    handles = tuple(block.handle for block in supplied)
    if len({handle.handle_id for handle in handles}) != len(handles):
        raise ValueError("memfd handle ids must be unique")
    if isinstance(max_packet_bytes, bool) or not isinstance(max_packet_bytes, int) or max_packet_bytes < 1:
        raise ValueError("max_packet_bytes must be positive")

    packet = json.dumps(
        {
            "schema": _MEMFD_FD_PACKET_SCHEMA,
            "event_id": event_id,
            "data_handles": [handle.to_mapping() for handle in handles],
        },
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(packet) > max_packet_bytes:
        raise MemfdFdTransportError("memfd FD metadata packet exceeds configured limit")
    try:
        sent = socket.send_fds(sock, [packet], [block.fd for block in supplied])
    except OSError as exc:
        raise MemfdFdTransportError(f"SCM_RIGHTS descriptor send failed: {exc}") from exc
    if sent != len(packet):
        raise MemfdFdTransportError(
            f"SOCK_SEQPACKET sent {sent} of {len(packet)} metadata bytes"
        )
    return sent


def recv_memfd_fds(
    sock: socket.socket,
    *,
    expected_event_id: str | None = None,
    max_packet_bytes: int = _DEFAULT_MAX_PACKET_BYTES,
    max_fds: int = _DEFAULT_MAX_FDS,
) -> MemfdFdDelivery:
    """Receive, validate and take ownership of one correlated memfd FD packet."""
    _validate_socket(sock)
    if isinstance(max_packet_bytes, bool) or not isinstance(max_packet_bytes, int) or max_packet_bytes < 1:
        raise ValueError("max_packet_bytes must be positive")
    if isinstance(max_fds, bool) or not isinstance(max_fds, int) or max_fds < 1:
        raise ValueError("max_fds must be positive")

    received_fds: list[int] = []
    attached: list[MemfdDataBlock] = []
    try:
        packet, received_fds, flags, _address = sock.recv_fds(
            max_packet_bytes,
            max_fds,
        )
        if flags & (getattr(socket, "MSG_TRUNC", 0) | getattr(socket, "MSG_CTRUNC", 0)):
            raise MemfdFdTransportError("truncated SCM_RIGHTS packet or descriptor list")
        if not packet:
            raise MemfdFdTransportError("peer closed before sending a memfd FD packet")
        try:
            metadata = json.loads(packet.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise MemfdFdTransportError("memfd FD packet metadata is not valid JSON") from exc
        if not isinstance(metadata, dict) or metadata.get("schema") != _MEMFD_FD_PACKET_SCHEMA:
            raise MemfdFdTransportError("unsupported memfd FD packet schema")
        event_id = metadata.get("event_id")
        if not isinstance(event_id, str) or not event_id:
            raise MemfdFdTransportError("memfd FD packet has no event identity")
        if expected_event_id is not None and event_id != expected_event_id:
            raise MemfdFdTransportError("memfd FD packet does not match the expected event")
        raw_handles = metadata.get("data_handles")
        if not isinstance(raw_handles, list) or not raw_handles:
            raise MemfdFdTransportError("memfd FD packet must describe at least one DataHandle")
        if len(raw_handles) != len(received_fds):
            raise MemfdFdTransportError(
                "received descriptor count does not match DataHandle count"
            )
        if len(received_fds) > max_fds:
            raise MemfdFdTransportError("received descriptor count exceeds configured limit")

        handles = tuple(
            DataHandle.from_mapping(raw)
            for raw in raw_handles
            if isinstance(raw, dict)
        )
        if len(handles) != len(raw_handles):
            raise MemfdFdTransportError("every received DataHandle must be an object")
        if any(handle.storage != "memfd" for handle in handles):
            raise MemfdFdTransportError("SCM_RIGHTS packet may contain only memfd handles")
        if len({handle.handle_id for handle in handles}) != len(handles):
            raise MemfdFdTransportError("received memfd handle ids must be unique")

        for index, (fd, handle) in enumerate(zip(received_fds, handles, strict=True)):
            try:
                block = MemfdDataBlock.from_fd(fd, handle, take_ownership=True)
            except (MemfdDataBlockError, OSError, TypeError, ValueError):
                # from_fd retains caller ownership when validation fails.
                raise
            received_fds[index] = -1
            attached.append(block)

        received_fds.clear()
        return MemfdFdDelivery(event_id=event_id, blocks=tuple(attached))
    except Exception as primary_error:
        for block in attached:
            try:
                block.close()
            except Exception as cleanup_error:  # noqa: BLE001 - continue descriptor rollback
                primary_error.add_note(f"received memfd rollback also failed: {cleanup_error!r}")
        for fd in received_fds:
            if fd >= 0:
                try:
                    socket.close(fd)
                except OSError as cleanup_error:
                    primary_error.add_note(f"raw received FD cleanup also failed: {cleanup_error!r}")
        if isinstance(primary_error, MemfdFdTransportError):
            raise
        if isinstance(primary_error, (DataHandle.__class__,)):
            raise
        raise MemfdFdTransportError(
            f"could not validate received memfd FD packet: {primary_error}"
        ) from primary_error
