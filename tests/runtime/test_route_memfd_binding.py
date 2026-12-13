"""Tests for route-bound Unix peer credential validation."""
from __future__ import annotations

import socket
import struct
from datetime import datetime, timezone

import pytest

from runtime.controlproxy_route_lease import RouteLease
from runtime.route_memfd_binding import (
    RouteMemfdBinding,
    RouteMemfdBindingError,
    UnixPeerCredentials,
    validate_route_memfd_binding,
)

pytestmark = pytest.mark.skipif(
    not hasattr(socket, "SO_PEERCRED"), reason="Linux SO_PEERCRED required"
)


def _lease(*, state: str = "active", ttl_seconds: int = 300) -> RouteLease:
    return RouteLease(
        schema="missipy.controlproxy.route_lease.v1",
        lease_id="lease:route-a:g1:worker-a",
        route_id="route-a",
        route_handle="handle-a",
        task_id="task-a",
        holder="worker-a",
        scope="route.write",
        state=state,  # type: ignore[arg-type]
        acquired_at="2026-12-13T00:00:00Z",
        ttl_seconds=ttl_seconds,
        updated_at="2026-12-13T00:00:00Z",
    )


def _peer_for(sock: socket.socket) -> UnixPeerCredentials:
    raw = sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
    pid, uid, gid = struct.unpack("3i", raw)
    return UnixPeerCredentials(pid=pid, uid=uid, gid=gid)


def _binding(peer: UnixPeerCredentials) -> RouteMemfdBinding:
    return RouteMemfdBinding(
        route_id="route-a",
        route_handle="handle-a",
        lease_id="lease:route-a:g1:worker-a",
        holder="worker-a",
        scope="route.write",
        event_id="event-a",
        expected_peer=peer,
    )


@pytest.mark.skipif(not hasattr(socket, "SO_PEERCRED"), reason="Linux SO_PEERCRED required")
def test_route_binding_accepts_matching_socket_peer_and_active_lease() -> None:
    receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        peer = _peer_for(receiver)
        validated = validate_route_memfd_binding(
            receiver,
            lease=_lease(),
            binding=_binding(peer),
            now=datetime(2026, 12, 13, 0, 1, tzinfo=timezone.utc),
        )
        assert validated == peer
    finally:
        receiver.close()
        sender.close()


@pytest.mark.skipif(not hasattr(socket, "SO_PEERCRED"), reason="Linux SO_PEERCRED required")
def test_route_binding_rejects_wrong_peer_credentials() -> None:
    receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        with pytest.raises(RouteMemfdBindingError, match="credentials"):
            validate_route_memfd_binding(
                receiver,
                lease=_lease(),
                binding=_binding(UnixPeerCredentials(pid=999999, uid=0, gid=0)),
                now=datetime(2026, 12, 13, 0, 1, tzinfo=timezone.utc),
            )
    finally:
        receiver.close()
        sender.close()


def test_route_binding_rejects_non_active_lease() -> None:
    receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        peer = _peer_for(receiver)
        with pytest.raises(RouteMemfdBindingError, match="not active"):
            validate_route_memfd_binding(
                receiver,
                lease=_lease(state="draining"),
                binding=_binding(peer),
                now=datetime(2026, 12, 13, 0, 1, tzinfo=timezone.utc),
            )
    finally:
        receiver.close()
        sender.close()


def test_route_binding_rejects_expired_lease() -> None:
    receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        peer = _peer_for(receiver)
        with pytest.raises(RouteMemfdBindingError, match="expired"):
            validate_route_memfd_binding(
                receiver,
                lease=_lease(ttl_seconds=30),
                binding=_binding(peer),
                now=datetime(2026, 12, 13, 0, 1, tzinfo=timezone.utc),
            )
    finally:
        receiver.close()
        sender.close()


def test_route_binding_rejects_mismatched_route_lease_identity() -> None:
    receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        peer = _peer_for(receiver)
        binding = _binding(peer)
        wrong_binding = RouteMemfdBinding(
            route_id=binding.route_id,
            route_handle=binding.route_handle,
            lease_id="lease:wrong",
            holder=binding.holder,
            scope=binding.scope,
            event_id=binding.event_id,
            expected_peer=binding.expected_peer,
        )
        with pytest.raises(RouteMemfdBindingError, match="lease_id"):
            validate_route_memfd_binding(
                receiver,
                lease=_lease(),
                binding=wrong_binding,
                now=datetime(2026, 12, 13, 0, 1, tzinfo=timezone.utc),
            )
    finally:
        receiver.close()
        sender.close()
