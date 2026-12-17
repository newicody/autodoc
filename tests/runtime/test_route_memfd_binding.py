from __future__ import annotations

import os
import socket
import struct
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import runtime.route_memfd_binding as route_memfd_binding
from runtime.controlproxy_prepare import (
    ROUTE_PREPARE_STATUS_SCHEMA,
    RoutePrepareDecision,
)
from runtime.controlproxy_route_lease import RouteLease
from runtime.memfd_data_block import MemfdDataBlock, memfd_available
from runtime.route_generation_lifecycle import RouteGenerationLifecycleError
from runtime.route_generation_memfd import RouteGenerationMemfdConsumer
from runtime.route_memfd_binding import (
    RouteMemfdBinding,
    RouteMemfdBindingError,
    UnixPeerCredentials,
    recv_route_memfd_fds,
    send_route_memfd_fds,
    validate_route_memfd_binding,
)
from runtime.route_runtime_manager import RouteRuntimeManager

pytestmark = pytest.mark.skipif(
    not hasattr(socket, "SO_PEERCRED")
    or not memfd_available()
    or not hasattr(socket, "send_fds")
    or not hasattr(socket, "recv_fds"),
    reason="Linux SO_PEERCRED, memfd and SCM_RIGHTS helpers required",
)


def _decision() -> RoutePrepareDecision:
    return RoutePrepareDecision(
        schema=ROUTE_PREPARE_STATUS_SCHEMA,
        request_id="prep:route-a:g1",
        route_id="route-a",
        route_handle="route-a@g1",
        task_id="task-a",
        zone="workers",
        status="ready",
        action="create_route_generation",
        reason="test active route generation",
        required_frame_bytes=128,
        current_generation=None,
        next_generation=1,
        current_slot_size=None,
        slot_size=512,
        slot_count=2,
        max_frame_bytes=512,
        max_ring_bytes=1024,
        max_prepare_ms=25,
        drain_timeout_ms=100,
        lease_switch_timeout_ms=10,
        notify="eventfd",
        overflow_policy="reject",
        decided_at="2026-12-13T00:00:00Z",
    )


def _active_manager(tmp_path: Path) -> RouteRuntimeManager:
    manager = RouteRuntimeManager.from_roots(
        controlfs_root=tmp_path / "controlfs",
        runtime_root=tmp_path / "runtime",
    )
    manager.materialize_generation(_decision())
    manager.activate_generation(route_id="route-a", generation=1)
    return manager


def _lease(
    *,
    state: str = "active",
    ttl_seconds: int = 300,
    task_id: str = "task-a",
) -> RouteLease:
    return RouteLease(
        schema="missipy.controlproxy.route_lease.v1",
        lease_id="lease:route-a:g1:worker-a",
        route_id="route-a",
        route_handle="route-a@g1",
        task_id=task_id,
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


def _binding(
    peer: UnixPeerCredentials,
    manager: RouteRuntimeManager,
) -> RouteMemfdBinding:
    return RouteMemfdBinding(
        route_id="route-a",
        route_handle="route-a@g1",
        generation=1,
        lease_id="lease:route-a:g1:worker-a",
        holder="worker-a",
        scope="route.write",
        event_id="event-a",
        expected_peer=peer,
        manager=manager,
        consumer_id="component:route-reader",
    )


def _block() -> MemfdDataBlock:
    return MemfdDataBlock.create(
        b"route-generation-payload",
        handle_id="block:route-generation",
        content_schema="missipy.test.route_generation.v1",
        producer="component:route-writer",
        zone="workers",
        created_at="2026-12-13T00:00:00Z",
    )


def test_route_binding_accepts_matching_socket_peer_active_lease_and_generation(
    tmp_path: Path,
) -> None:
    manager = _active_manager(tmp_path)
    receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        peer = _peer_for(receiver)
        validated = validate_route_memfd_binding(
            receiver,
            lease=_lease(),
            binding=_binding(peer, manager),
            now=datetime(2026, 12, 13, 0, 1, tzinfo=UTC),
        )
        assert validated == peer
    finally:
        receiver.close()
        sender.close()


def test_route_binding_rejects_wrong_peer_credentials(tmp_path: Path) -> None:
    manager = _active_manager(tmp_path)
    receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        with pytest.raises(RouteMemfdBindingError, match="credentials"):
            validate_route_memfd_binding(
                receiver,
                lease=_lease(),
                binding=_binding(
                    UnixPeerCredentials(pid=999999, uid=0, gid=0),
                    manager,
                ),
                now=datetime(2026, 12, 13, 0, 1, tzinfo=UTC),
            )
    finally:
        receiver.close()
        sender.close()


def test_route_binding_rejects_non_active_lease(tmp_path: Path) -> None:
    manager = _active_manager(tmp_path)
    receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        peer = _peer_for(receiver)
        with pytest.raises(RouteMemfdBindingError, match="not active"):
            validate_route_memfd_binding(
                receiver,
                lease=_lease(state="draining"),
                binding=_binding(peer, manager),
                now=datetime(2026, 12, 13, 0, 1, tzinfo=UTC),
            )
    finally:
        receiver.close()
        sender.close()


def test_route_binding_rejects_expired_lease(tmp_path: Path) -> None:
    manager = _active_manager(tmp_path)
    receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        peer = _peer_for(receiver)
        with pytest.raises(RouteMemfdBindingError, match="expired"):
            validate_route_memfd_binding(
                receiver,
                lease=_lease(ttl_seconds=30),
                binding=_binding(peer, manager),
                now=datetime(2026, 12, 13, 0, 1, tzinfo=UTC),
            )
    finally:
        receiver.close()
        sender.close()


def test_route_binding_rejects_handle_that_does_not_match_generation(
    tmp_path: Path,
) -> None:
    manager = _active_manager(tmp_path)
    receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        peer = _peer_for(receiver)
        with pytest.raises(ValueError, match="route_handle must identify"):
            RouteMemfdBinding(
                route_id="route-a",
                route_handle="route-a@g1",
                generation=2,
                lease_id="lease:route-a:g1:worker-a",
                holder="worker-a",
                scope="route.write",
                event_id="event-a",
                expected_peer=peer,
                manager=manager,
                consumer_id="component:route-reader",
            )
    finally:
        receiver.close()
        sender.close()


def test_route_binding_rejects_mismatched_route_lease_identity(tmp_path: Path) -> None:
    manager = _active_manager(tmp_path)
    receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        peer = _peer_for(receiver)
        binding = _binding(peer, manager)
        wrong_binding = RouteMemfdBinding(
            route_id=binding.route_id,
            route_handle=binding.route_handle,
            generation=binding.generation,
            lease_id="lease:wrong",
            holder=binding.holder,
            scope=binding.scope,
            event_id=binding.event_id,
            expected_peer=binding.expected_peer,
            manager=binding.manager,
            consumer_id=binding.consumer_id,
        )
        with pytest.raises(RouteMemfdBindingError, match="lease_id"):
            validate_route_memfd_binding(
                receiver,
                lease=_lease(),
                binding=wrong_binding,
                now=datetime(2026, 12, 13, 0, 1, tzinfo=UTC),
            )
    finally:
        receiver.close()
        sender.close()


def test_route_binding_rejects_lease_for_another_task_on_same_route_generation(
    tmp_path: Path,
) -> None:
    manager = _active_manager(tmp_path)
    receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        peer = _peer_for(receiver)
        with pytest.raises(RouteMemfdBindingError, match="generation record"):
            validate_route_memfd_binding(
                receiver,
                lease=_lease(task_id="task-other"),
                binding=_binding(peer, manager),
                now=datetime(2026, 12, 13, 0, 1, tzinfo=UTC),
            )
    finally:
        receiver.close()
        sender.close()


def test_route_binding_rejects_lease_for_generation_that_is_no_longer_active(
    tmp_path: Path,
) -> None:
    manager = _active_manager(tmp_path)
    manager.mark_draining(route_id="route-a", generation=1)
    receiver, sender = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    try:
        peer = _peer_for(receiver)
        with pytest.raises(RouteMemfdBindingError, match="generation is not active"):
            validate_route_memfd_binding(
                receiver,
                lease=_lease(),
                binding=_binding(peer, manager),
                now=datetime(2026, 12, 13, 0, 1, tzinfo=UTC),
            )
    finally:
        receiver.close()
        sender.close()


def test_scm_rights_receive_acquires_generation_until_consumer_closes(
    tmp_path: Path,
) -> None:
    manager = _active_manager(tmp_path)
    sender, receiver = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    producer = _block()
    consumer: RouteGenerationMemfdConsumer | None = None
    try:
        send_route_memfd_fds(
            sender,
            lease=_lease(),
            binding=_binding(_peer_for(sender), manager),
            blocks=(producer,),
            now=datetime(2026, 12, 13, 0, 1, tzinfo=UTC),
        )
        consumer = recv_route_memfd_fds(
            receiver,
            lease=_lease(),
            binding=_binding(_peer_for(receiver), manager),
            now=datetime(2026, 12, 13, 0, 1, tzinfo=UTC),
        )

        assert consumer.data_handles == (producer.handle,)
        assert consumer.blocks[0].read_bytes() == b"route-generation-payload"
        assert (
            manager.load_table("route-a").payload["generations"][0]["active_consumers"]
            == ["component:route-reader"]
        )

        manager.mark_draining(route_id="route-a", generation=1)
        with pytest.raises(RouteGenerationLifecycleError, match="consumers"):
            manager.mark_closed(route_id="route-a", generation=1)

        consumer.close()
        assert consumer.closed
        assert (
            manager.load_table("route-a").payload["generations"][0]["active_consumers"]
            == []
        )
        manager.mark_closed(route_id="route-a", generation=1)
    finally:
        if consumer is not None:
            consumer.close()
        producer.close()
        sender.close()
        receiver.close()


def test_scm_rights_receive_closes_descriptors_when_drain_wins_acquisition_race(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    sender, receiver = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    producer = _block()
    received_fds: list[int] = []
    original_receive = route_memfd_binding.recv_memfd_fds
    original_acquire = RouteGenerationMemfdConsumer.acquire

    def track_receive(*args: Any, **kwargs: Any) -> Any:
        delivery = original_receive(*args, **kwargs)
        received_fds.extend(block.fd for block in delivery.blocks)
        return delivery

    def drain_before_acquire(
        _consumer_type: type[RouteGenerationMemfdConsumer],
        **kwargs: Any,
    ) -> RouteGenerationMemfdConsumer:
        manager.mark_draining(route_id="route-a", generation=1)
        return original_acquire(**kwargs)

    monkeypatch.setattr(route_memfd_binding, "recv_memfd_fds", track_receive)
    monkeypatch.setattr(RouteGenerationMemfdConsumer, "acquire", drain_before_acquire)
    try:
        send_route_memfd_fds(
            sender,
            lease=_lease(),
            binding=_binding(_peer_for(sender), manager),
            blocks=(producer,),
            now=datetime(2026, 12, 13, 0, 1, tzinfo=UTC),
        )
        with pytest.raises(RouteGenerationLifecycleError, match="active generation"):
            recv_route_memfd_fds(
                receiver,
                lease=_lease(),
                binding=_binding(_peer_for(receiver), manager),
                now=datetime(2026, 12, 13, 0, 1, tzinfo=UTC),
            )

        assert len(received_fds) == 1
        with pytest.raises(OSError):
            os.fstat(received_fds[0])
        assert (
            manager.load_table("route-a").payload["generations"][0]["active_consumers"]
            == []
        )
    finally:
        producer.close()
        sender.close()
        receiver.close()


def test_scm_rights_receive_revalidates_lease_after_receipt_and_closes_fds(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    sender, receiver = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
    producer = _block()
    received_fds: list[int] = []
    validation_calls = 0
    original_receive = route_memfd_binding.recv_memfd_fds
    original_validate = route_memfd_binding.validate_route_memfd_binding

    def track_receive(*args: Any, **kwargs: Any) -> Any:
        delivery = original_receive(*args, **kwargs)
        received_fds.extend(block.fd for block in delivery.blocks)
        return delivery

    def expire_after_receipt(*args: Any, **kwargs: Any) -> UnixPeerCredentials:
        nonlocal validation_calls
        validation_calls += 1
        if validation_calls == 2:
            raise RouteMemfdBindingError("lease expired after descriptor receipt")
        return original_validate(*args, **kwargs)

    try:
        send_route_memfd_fds(
            sender,
            lease=_lease(),
            binding=_binding(_peer_for(sender), manager),
            blocks=(producer,),
            now=datetime(2026, 12, 13, 0, 1, tzinfo=UTC),
        )
        monkeypatch.setattr(route_memfd_binding, "recv_memfd_fds", track_receive)
        monkeypatch.setattr(
            route_memfd_binding,
            "validate_route_memfd_binding",
            expire_after_receipt,
        )

        with pytest.raises(
            RouteMemfdBindingError,
            match="expired after descriptor receipt",
        ):
            recv_route_memfd_fds(
                receiver,
                lease=_lease(),
                binding=_binding(_peer_for(receiver), manager),
                now=datetime(2026, 12, 13, 0, 1, tzinfo=UTC),
            )

        assert validation_calls == 2
        assert len(received_fds) == 1
        with pytest.raises(OSError):
            os.fstat(received_fds[0])
        assert (
            manager.load_table("route-a").payload["generations"][0]["active_consumers"]
            == []
        )
    finally:
        producer.close()
        sender.close()
        receiver.close()

