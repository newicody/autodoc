"""Bind an authenticated Unix peer to an existing active ControlProxy route lease.

This is a validation boundary for the SCM_RIGHTS data plane. It does not grant
route permissions: the Scheduler must authorize the route before the caller
constructs the expected binding and invokes this check.
"""
from __future__ import annotations

import socket
import struct
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from runtime.controlproxy_route_lease import RouteLease
from runtime.memfd_data_block import MemfdDataBlock
from runtime.memfd_fd_transport import (
    MemfdFdDelivery,
    recv_memfd_fds,
    send_memfd_fds,
)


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
    """Trusted Scheduler-side expectation for one route-bound FD transfer."""

    route_id: str
    route_handle: str
    lease_id: str
    holder: str
    scope: str
    event_id: str
    expected_peer: UnixPeerCredentials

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
    Callers should validate before each send/receive operation; this check
    cannot prevent a lease transition occurring after it returns.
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

    acquired_at = _parse_utc_timestamp(lease.acquired_at)
    instant = now or datetime.now(timezone.utc)
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    expires_at = acquired_at + timedelta(seconds=lease.ttl_seconds)
    if instant.astimezone(timezone.utc) >= expires_at:
        raise RouteMemfdBindingError("route lease has expired")

    peer = read_unix_peer_credentials(sock)
    if peer != binding.expected_peer:
        raise RouteMemfdBindingError(
            "Unix peer credentials do not match the authorized process"
        )
    return peer


def _parse_utc_timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise RouteMemfdBindingError(
            "route lease acquired_at is not a valid timestamp"
        ) from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise RouteMemfdBindingError("route lease acquired_at must be UTC")
    return parsed.astimezone(timezone.utc)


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
) -> MemfdFdDelivery:
    """Validate route, lease and peer, then receive only the bound event."""
    validate_route_memfd_binding(sock, lease=lease, binding=binding, now=now)
    return recv_memfd_fds(sock, expected_event_id=binding.event_id)
