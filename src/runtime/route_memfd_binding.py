"""Bind an authenticated Unix peer to an existing active ControlProxy route lease.

This is a validation boundary for the SCM_RIGHTS data plane. It does not grant
route permissions: the Scheduler must authorize the route before the caller
constructs the expected binding and invokes this check.
"""
from __future__ import annotations

import socket
import struct
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from runtime.controlproxy_route_lease import RouteLease
from runtime.memfd_data_block import MemfdDataBlock
from runtime.memfd_fd_transport import (
    recv_memfd_fds,
    send_memfd_fds,
)
from runtime.route_generation_memfd import RouteGenerationMemfdConsumer
from runtime.route_generation_table import route_handle_for_generation
from runtime.route_runtime_manager import RouteRuntimeManager


class RouteMemfdBindingError(RuntimeError):
    """The Unix peer or route lease does not match the expected binding."""


@dataclass(frozen=True, slots=True)
class UnixPeerCredentials:
    """Kernel-reported credentials of the process at the other socket endpoint."""

    pid: int
    uid: int
    gid: int

    def __post_init__(self) -> None:
        if not isinstance(self.pid, int) or isinstance(self.pid, bool) or self.pid < 1:
            raise ValueError("peer pid must be positive")
        if not isinstance(self.uid, int) or isinstance(self.uid, bool) or self.uid < 0:
            raise ValueError("peer uid must be non-negative")
        if not isinstance(self.gid, int) or isinstance(self.gid, bool) or self.gid < 0:
            raise ValueError("peer gid must be non-negative")


@dataclass(frozen=True, slots=True)
class RouteMemfdBinding:
    """Trusted expectation for one route-bound FD transfer.

    consumer_id identifies one live generation reference and must be unique
    across concurrent receives for the same route generation.
    """

    route_id: str
    route_handle: str
    generation: int
    lease_id: str
    holder: str
    scope: str
    event_id: str
    expected_peer: UnixPeerCredentials
    manager: RouteRuntimeManager
    consumer_id: str

    def __post_init__(self) -> None:
        for field_name in (
            "route_id",
            "route_handle",
            "lease_id",
            "holder",
            "scope",
            "event_id",
        ):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name} must be a non-empty string")
        if (
            isinstance(self.generation, bool)
            or not isinstance(self.generation, int)
            or self.generation < 1
        ):
            raise ValueError("generation must be a positive integer")
        if self.route_handle != route_handle_for_generation(
            self.route_id,
            self.generation,
        ):
            raise ValueError("route_handle must identify the supplied route generation")
        if not isinstance(self.manager, RouteRuntimeManager):
            raise TypeError("manager must be RouteRuntimeManager")
        if (
            not isinstance(self.consumer_id, str)
            or not self.consumer_id
            or len(self.consumer_id) > 128
            or any(
                char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-"
                for char in self.consumer_id
            )
        ):
            raise ValueError(
                "consumer_id must be a valid generation-consumer identifier"
            )
        if not isinstance(self.expected_peer, UnixPeerCredentials):
            raise TypeError("expected_peer must be UnixPeerCredentials")


def read_unix_peer_credentials(sock: socket.socket) -> UnixPeerCredentials:
    """Read Linux SO_PEERCRED from an already-connected AF_UNIX socket."""
    if not isinstance(sock, socket.socket):
        raise TypeError("sock must be a socket.socket")
    if sock.family != socket.AF_UNIX:
        raise RouteMemfdBindingError("route-bound memfd transport requires AF_UNIX")
    if sock.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) != socket.SOCK_SEQPACKET:
        raise RouteMemfdBindingError(
            "route-bound memfd transport requires SOCK_SEQPACKET"
        )
    if not hasattr(socket, "SO_PEERCRED"):
        raise RouteMemfdBindingError("SO_PEERCRED is unavailable on this platform")
    try:
        raw = sock.getsockopt(
            socket.SOL_SOCKET,
            socket.SO_PEERCRED,
            struct.calcsize("3i"),
        )
    except OSError as exc:
        raise RouteMemfdBindingError(
            f"could not read Unix peer credentials: {exc}"
        ) from exc
    pid, uid, gid = struct.unpack("3i", raw)
    try:
        return UnixPeerCredentials(pid=pid, uid=uid, gid=gid)
    except ValueError as exc:
        raise RouteMemfdBindingError(
            "kernel returned invalid Unix peer credentials"
        ) from exc


def validate_route_memfd_binding(
    sock: socket.socket,
    *,
    lease: RouteLease,
    binding: RouteMemfdBinding,
    now: datetime | None = None,
) -> UnixPeerCredentials:
    """Validate peer credentials and the current lease before FD handoff.

    The lease must be loaded from ControlFS immediately before this call.
    This function validates the supplied snapshot; it does not reload the
    lease file. The generation table and peer credentials are read live.
    """
    if not isinstance(lease, RouteLease):
        raise TypeError("lease must be a RouteLease")
    if not isinstance(binding, RouteMemfdBinding):
        raise TypeError("binding must be a RouteMemfdBinding")

    expected_lease_fields = (
        ("route_id", binding.route_id),
        ("route_handle", binding.route_handle),
        ("lease_id", binding.lease_id),
        ("holder", binding.holder),
        ("scope", binding.scope),
    )
    for field_name, expected in expected_lease_fields:
        if getattr(lease, field_name) != expected:
            raise RouteMemfdBindingError(
                f"route lease {field_name} does not match the transfer binding"
            )
    if lease.state != "active":
        raise RouteMemfdBindingError("route lease is not active")
    _validate_active_generation(binding, lease=lease)

    acquired_at = _parse_utc_timestamp(lease.acquired_at)
    instant = now or datetime.now(UTC)
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    expires_at = acquired_at + timedelta(seconds=lease.ttl_seconds)
    if instant.astimezone(UTC) >= expires_at:
        raise RouteMemfdBindingError("route lease has expired")

    peer = read_unix_peer_credentials(sock)
    if peer != binding.expected_peer:
        raise RouteMemfdBindingError(
            "Unix peer credentials do not match the authorized process"
        )
    return peer


def _validate_active_generation(
    binding: RouteMemfdBinding,
    *,
    lease: RouteLease,
) -> None:
    """Require the lease handle to identify the manager's active generation."""
    try:
        table = binding.manager.load_table(binding.route_id).payload
    except Exception as exc:  # noqa: BLE001 - reject an unreadable generation authority
        raise RouteMemfdBindingError(
            "route generation table could not be loaded"
        ) from exc

    if table.get("active_generation") != binding.generation:
        raise RouteMemfdBindingError("route generation is not active")
    records = table.get("generations")
    if not isinstance(records, list):
        raise RouteMemfdBindingError("route generation table has no valid records")
    matching = [
        record
        for record in records
        if isinstance(record, dict)
        and record.get("generation") == binding.generation
    ]
    if (
        len(matching) != 1
        or matching[0].get("state") != "active"
        or matching[0].get("route_handle") != binding.route_handle
        or matching[0].get("task_id") != lease.task_id
    ):
        raise RouteMemfdBindingError(
            "route generation record does not match the active transfer binding"
        )


def _parse_utc_timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise RouteMemfdBindingError(
            "route lease acquired_at is not a valid timestamp"
        ) from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise RouteMemfdBindingError("route lease acquired_at must be UTC")
    return parsed.astimezone(UTC)


def send_route_memfd_fds(
    sock: socket.socket,
    *,
    lease: RouteLease,
    binding: RouteMemfdBinding,
    blocks: tuple[MemfdDataBlock, ...],
    now: datetime | None = None,
) -> int:
    """Validate route, lease and peer, then send this event's memfd blocks."""
    validate_route_memfd_binding(sock, lease=lease, binding=binding, now=now)
    return send_memfd_fds(sock, event_id=binding.event_id, blocks=blocks)


def recv_route_memfd_fds(
    sock: socket.socket,
    *,
    lease: RouteLease,
    binding: RouteMemfdBinding,
    now: datetime | None = None,
) -> RouteGenerationMemfdConsumer:
    """Receive FDs and retain an active-generation reference for their lifetime.

    Validation happens before receipt. The manager then acquires the generation
    reference after the kernel has delivered the descriptors; if drainage wins
    that race, acquisition fails and every received descriptor is closed.
    """
    validate_route_memfd_binding(sock, lease=lease, binding=binding, now=now)
    delivery = recv_memfd_fds(sock, expected_event_id=binding.event_id)
    try:
        # Receipt may block; re-check the supplied lease snapshot's TTL and
        # the live generation table before acquiring the consumer reference.
        validate_route_memfd_binding(sock, lease=lease, binding=binding, now=now)
        consumer = RouteGenerationMemfdConsumer.acquire(
            manager=binding.manager,
            route_id=binding.route_id,
            generation=binding.generation,
            consumer_id=binding.consumer_id,
            blocks=delivery.blocks,
        )
    except BaseException as primary_error:
        try:
            delivery.close()
        except BaseException as cleanup_error:  # noqa: BLE001 - preserve acquisition failure
            primary_error.add_note(
                f"received descriptor cleanup also failed: {cleanup_error!r}"
            )
        raise

    try:
        delivery.close()
    except BaseException as primary_error:
        try:
            consumer.close()
        except BaseException as cleanup_error:  # noqa: BLE001 - preserve delivery cleanup failure
            primary_error.add_note(
                f"generation consumer rollback also failed: {cleanup_error!r}"
            )
        raise
    return consumer
