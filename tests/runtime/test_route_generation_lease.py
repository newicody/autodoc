from __future__ import annotations

from pathlib import Path

import pytest

from runtime.controlproxy_prepare import (
    ROUTE_PREPARE_STATUS_SCHEMA,
    RoutePrepareDecision,
)
from runtime.controlproxy_route_lease import (
    RouteLeaseError,
    acquire_route_generation_lease,
    load_route_generation_lease,
    route_generation_lease_path,
    transition_route_generation_lease,
)
from runtime.route_runtime_manager import RouteRuntimeManager


def _decision(
    *,
    generation: int,
    action: str,
    slot_size: int,
) -> RoutePrepareDecision:
    return RoutePrepareDecision(
        schema=ROUTE_PREPARE_STATUS_SCHEMA,
        request_id=f"prep:route-a:g{generation}",
        route_id="route-a",
        route_handle=f"route-a@g{generation}",
        task_id="task-a",
        zone="workers",
        status="ready",
        action=action,  # type: ignore[arg-type]
        reason="generation-scoped route lease test",
        required_frame_bytes=128,
        current_generation=generation - 1 if generation > 1 else None,
        next_generation=generation,
        current_slot_size=512 if generation > 1 else None,
        slot_size=slot_size,
        slot_count=2,
        max_frame_bytes=slot_size,
        max_ring_bytes=slot_size * 2,
        max_prepare_ms=25,
        drain_timeout_ms=100,
        lease_switch_timeout_ms=10,
        notify="eventfd",
        overflow_policy="reject",
        decided_at="2026-12-17T00:00:00Z",
    )


def test_generation_leases_coexist_across_an_atomic_route_switch(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    manager = RouteRuntimeManager.from_roots(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
    )
    first_candidate = manager.materialize_generation(
        _decision(generation=1, action="create_route_generation", slot_size=512)
    )
    first_runtime_dir = Path(first_candidate.payload["record"]["runtime_route_dir"])
    manager.activate_generation(route_id="route-a", generation=1)

    first, first_reused = acquire_route_generation_lease(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        holder="worker-a",
        scope="route.write",
        task_id="task-a",
        acquired_at="2026-12-17T00:01:00Z",
    )
    assert first_reused is False
    transition_route_generation_lease(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        next_state="active",
        transitioned_at="2026-12-17T00:01:01Z",
    )
    manager.acquire_consumer(
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-g1",
    )

    manager.materialize_generation(
        _decision(
            generation=2,
            action="create_next_generation",
            slot_size=1024,
        )
    )
    second, second_reused = acquire_route_generation_lease(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=2,
        holder="worker-a",
        scope="route.write",
        task_id="task-a",
        acquired_at="2026-12-17T00:02:00Z",
    )
    assert second_reused is False
    assert second.state == "leased"
    assert first.lease_id != second.lease_id
    first_lease_path = route_generation_lease_path(controlfs_root, "route-a", 1)
    assert first_lease_path.exists()
    assert route_generation_lease_path(controlfs_root, "route-a", 2).exists()

    manager.switch_generation(
        route_id="route-a",
        previous_generation=1,
        next_generation=2,
    )
    transition_route_generation_lease(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        next_state="draining",
        transitioned_at="2026-12-17T00:02:01Z",
    )
    transition_route_generation_lease(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=2,
        next_state="active",
        transitioned_at="2026-12-17T00:02:02Z",
    )

    old_lease = load_route_generation_lease(controlfs_root, "route-a", 1)
    new_lease = load_route_generation_lease(controlfs_root, "route-a", 2)
    assert old_lease.state == "draining"
    assert new_lease.state == "active"
    assert old_lease.route_handle == "route-a@g1"
    assert new_lease.route_handle == "route-a@g2"

    released = manager.release_consumer(
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-g1",
    )
    assert released.status == "closed"
    assert load_route_generation_lease(controlfs_root, "route-a", 1).state == "closed"
    assert first_lease_path.exists()
    assert not first_runtime_dir.exists()


def test_generation_lease_replay_is_idempotent_but_identity_conflicts_fail(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    manager = RouteRuntimeManager.from_roots(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
    )
    manager.materialize_generation(
        _decision(generation=1, action="create_route_generation", slot_size=512)
    )

    first, reused = acquire_route_generation_lease(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        holder="worker-a",
        scope="route.write",
        task_id="task-a",
    )
    replay, replayed = acquire_route_generation_lease(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        holder="worker-a",
        scope="route.write",
        task_id="task-a",
    )

    assert reused is False
    assert replayed is True
    assert replay == first

    with pytest.raises(RouteLeaseError, match="holder"):
        acquire_route_generation_lease(
            controlfs_root=controlfs_root,
            route_id="route-a",
            generation=1,
            holder="worker-b",
            scope="route.write",
            task_id="task-a",
        )
