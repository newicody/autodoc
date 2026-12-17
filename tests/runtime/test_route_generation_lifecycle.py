from __future__ import annotations

import json
from pathlib import Path

import pytest

from runtime.controlproxy_prepare import (
    ROUTE_PREPARE_STATUS_SCHEMA,
    RoutePrepareDecision,
)
from runtime.route_generation_lifecycle import (
    ROUTE_GENERATION_CLEANUP_SCHEMA,
    RouteGenerationLifecycleError,
    acquire_route_generation_consumer,
    activate_route_generation,
    cleanup_closed_route_generation,
    mark_route_generation_closed,
    mark_route_generation_draining,
    release_route_generation_consumer,
    route_generation_cleanup_path,
    switch_active_route_generation,
)
from runtime.route_generation_table import (
    load_route_generation_table,
    materialize_route_generation_candidate,
    route_generation_status_path,
)


def _decision(
    *,
    route_id: str = "route-a",
    generation: int = 1,
    action: str = "create_route_generation",
    slot_size: int = 512,
    slot_count: int = 2,
) -> RoutePrepareDecision:
    return RoutePrepareDecision(
        schema=ROUTE_PREPARE_STATUS_SCHEMA,
        request_id=f"prep:{route_id}:g{generation}",
        route_id=route_id,
        route_handle=f"{route_id}@g{generation}",
        task_id="task-a",
        zone="workers",
        status="ready",
        action=action,  # type: ignore[arg-type]
        reason="pytest generation lifecycle",
        required_frame_bytes=128,
        current_generation=(generation - 1) if generation > 1 else None,
        next_generation=generation,
        current_slot_size=None,
        slot_size=slot_size,
        slot_count=slot_count,
        max_frame_bytes=slot_size,
        max_ring_bytes=slot_size * slot_count * 8,
        max_prepare_ms=25,
        drain_timeout_ms=100,
        lease_switch_timeout_ms=10,
        notify="eventfd",
        overflow_policy="reject",
        decided_at="2026-07-05T00:00:00Z",
    )


def test_route_generation_lifecycle_drains_closes_and_cleans_runtime_dir(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"

    candidate = materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(generation=1),
    )
    runtime_route_dir = Path(candidate.record.runtime_route_dir)
    ring_path = Path(candidate.record.ring_path)
    assert runtime_route_dir.exists()
    assert ring_path.exists()

    active = activate_route_generation(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
    )
    assert active.previous_state == "candidate"
    assert active.record.state == "active"
    assert active.table.active_generation == 1

    draining = mark_route_generation_draining(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
    )
    assert draining.previous_state == "active"
    assert draining.record.state == "draining"
    assert draining.table.active_generation is None

    closed = mark_route_generation_closed(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
    )
    assert closed.previous_state == "draining"
    assert closed.record.state == "closed"

    status = json.loads(route_generation_status_path(controlfs_root, "route-a", 1).read_text(encoding="utf-8"))
    assert status["state"] == "closed"

    cleanup = cleanup_closed_route_generation(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        route_id="route-a",
        generation=1,
        cleaned_at="2026-07-05T01:00:00Z",
    )
    assert cleanup.schema == ROUTE_GENERATION_CLEANUP_SCHEMA
    assert cleanup.removed_runtime_route_dir is True
    assert not runtime_route_dir.exists()
    assert not ring_path.exists()

    cleanup_payload = json.loads(route_generation_cleanup_path(controlfs_root, "route-a", 1).read_text(encoding="utf-8"))
    assert cleanup_payload["schema"] == ROUTE_GENERATION_CLEANUP_SCHEMA
    assert cleanup_payload["generation"] == 1
    assert cleanup_payload["removed_runtime_route_dir"] is True

    loaded = load_route_generation_table(controlfs_root, "route-a")
    assert loaded.active_generation is None
    assert loaded.generations[0].state == "closed"


def test_route_generation_lifecycle_rejects_unsafe_transitions(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(generation=1),
    )

    with pytest.raises(RouteGenerationLifecycleError, match="cleanup is allowed for closed generations only"):
        cleanup_closed_route_generation(
            controlfs_root=controlfs_root,
            runtime_root=runtime_root,
            route_id="route-a",
            generation=1,
        )

    with pytest.raises(RouteGenerationLifecycleError, match="only draining generations"):
        mark_route_generation_closed(
            controlfs_root=controlfs_root,
            route_id="route-a",
            generation=1,
        )

    activate_route_generation(controlfs_root=controlfs_root, route_id="route-a", generation=1)
    with pytest.raises(RouteGenerationLifecycleError, match="only candidate generations"):
        activate_route_generation(controlfs_root=controlfs_root, route_id="route-a", generation=1)


def test_route_generation_lifecycle_requires_active_generation_to_drain_before_next_active(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"

    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(generation=1),
    )
    activate_route_generation(controlfs_root=controlfs_root, route_id="route-a", generation=1)

    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(generation=2, action="create_next_generation", slot_size=1024),
    )

    with pytest.raises(RouteGenerationLifecycleError, match="another active generation must be drained first"):
        activate_route_generation(controlfs_root=controlfs_root, route_id="route-a", generation=2)


def test_generation_consumer_references_block_close_until_released(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    materialize_route_generation_candidate(controlfs_root=controlfs_root, runtime_root=runtime_root, decision=_decision())
    activate_route_generation(controlfs_root=controlfs_root, route_id="route-a", generation=1)
    acquired = acquire_route_generation_consumer(
        controlfs_root=controlfs_root, route_id="route-a", generation=1, consumer_id="component:reader-1"
    )
    assert acquired.record.active_consumers == ("component:reader-1",)
    draining = mark_route_generation_draining(controlfs_root=controlfs_root, route_id="route-a", generation=1)
    assert draining.record.state == "draining"
    with pytest.raises(RouteGenerationLifecycleError, match="consumers still hold references"):
        mark_route_generation_closed(controlfs_root=controlfs_root, route_id="route-a", generation=1)
    with pytest.raises(RouteGenerationLifecycleError, match="active generation"):
        acquire_route_generation_consumer(
            controlfs_root=controlfs_root, route_id="route-a", generation=1, consumer_id="component:reader-2"
        )
    released = release_route_generation_consumer(
        controlfs_root=controlfs_root, route_id="route-a", generation=1, consumer_id="component:reader-1"
    )
    assert released.record.active_consumers == ()
    closed = mark_route_generation_closed(controlfs_root=controlfs_root, route_id="route-a", generation=1)
    assert closed.record.state == "closed"
    cleanup = cleanup_closed_route_generation(
        controlfs_root=controlfs_root, runtime_root=runtime_root, route_id="route-a", generation=1
    )
    assert cleanup.removed_runtime_route_dir is True


def test_generation_consumer_release_rejects_unknown_reference(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    materialize_route_generation_candidate(controlfs_root=controlfs_root, runtime_root=runtime_root, decision=_decision())
    activate_route_generation(controlfs_root=controlfs_root, route_id="route-a", generation=1)
    with pytest.raises(RouteGenerationLifecycleError, match="does not hold"):
        release_route_generation_consumer(
            controlfs_root=controlfs_root, route_id="route-a", generation=1, consumer_id="component:unknown"
        )


@pytest.mark.parametrize("invalid_consumer_id", ["", "invalid/consumer", "x" * 129])
def test_generation_consumer_release_rejects_invalid_id_without_releasing_lease(
    tmp_path: Path,
    invalid_consumer_id: str,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(),
    )
    activate_route_generation(controlfs_root=controlfs_root, route_id="route-a", generation=1)
    acquire_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-preserved",
    )

    with pytest.raises(RouteGenerationLifecycleError, match="consumer_id"):
        release_route_generation_consumer(
            controlfs_root=controlfs_root,
            route_id="route-a",
            generation=1,
            consumer_id=invalid_consumer_id,
        )

    loaded = load_route_generation_table(controlfs_root, "route-a")
    assert loaded.generations[0].active_consumers == ("component:reader-preserved",)


def test_generation_consumer_acquisition_rejects_duplicate_without_changing_lease(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(),
    )
    activate_route_generation(controlfs_root=controlfs_root, route_id="route-a", generation=1)
    acquired = acquire_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-existing",
    )
    assert acquired.record.active_consumers == ("component:reader-existing",)

    with pytest.raises(RouteGenerationLifecycleError, match="already holds"):
        acquire_route_generation_consumer(
            controlfs_root=controlfs_root,
            route_id="route-a",
            generation=1,
            consumer_id="component:reader-existing",
        )

    loaded = load_route_generation_table(controlfs_root, "route-a")
    assert loaded.generations[0].active_consumers == ("component:reader-existing",)


def test_generation_consumer_release_rejects_repeated_release_without_mutation(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(),
    )
    activate_route_generation(controlfs_root=controlfs_root, route_id="route-a", generation=1)
    acquire_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-once",
    )

    released = release_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-once",
    )
    assert released.record.active_consumers == ()

    with pytest.raises(RouteGenerationLifecycleError, match="does not hold"):
        release_route_generation_consumer(
            controlfs_root=controlfs_root,
            route_id="route-a",
            generation=1,
            consumer_id="component:reader-once",
        )

    loaded = load_route_generation_table(controlfs_root, "route-a")
    assert loaded.generations[0].active_consumers == ()
    assert loaded.generations[0].state == "active"


def test_generation_consumer_release_preserves_other_active_leases(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(),
    )
    activate_route_generation(controlfs_root=controlfs_root, route_id="route-a", generation=1)
    acquire_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-a",
    )
    acquire_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-b",
    )

    released = release_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-a",
    )

    assert released.record.active_consumers == ("component:reader-b",)
    loaded = load_route_generation_table(controlfs_root, "route-a")
    assert loaded.generations[0].active_consumers == ("component:reader-b",)
    assert loaded.generations[0].state == "active"


def test_draining_generation_stays_open_until_all_consumers_release(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(),
    )
    activate_route_generation(controlfs_root=controlfs_root, route_id="route-a", generation=1)
    for consumer_id in ("component:reader-a", "component:reader-b"):
        acquire_route_generation_consumer(
            controlfs_root=controlfs_root,
            route_id="route-a",
            generation=1,
            consumer_id=consumer_id,
        )

    draining = mark_route_generation_draining(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
    )
    assert draining.record.active_consumers == ("component:reader-a", "component:reader-b")

    released = release_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-a",
    )
    assert released.record.active_consumers == ("component:reader-b",)

    with pytest.raises(RouteGenerationLifecycleError, match="consumers still hold references"):
        mark_route_generation_closed(
            controlfs_root=controlfs_root,
            route_id="route-a",
            generation=1,
        )

    loaded = load_route_generation_table(controlfs_root, "route-a")
    assert loaded.generations[0].state == "draining"
    assert loaded.generations[0].active_consumers == ("component:reader-b",)

    release_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-b",
    )
    closed = mark_route_generation_closed(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
    )
    assert closed.record.state == "closed"



def test_generation_consumer_release_is_rejected_after_close_without_mutation(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(),
    )
    activate_route_generation(controlfs_root=controlfs_root, route_id="route-a", generation=1)
    acquire_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-a",
    )
    mark_route_generation_draining(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
    )
    release_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-a",
    )
    mark_route_generation_closed(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
    )

    with pytest.raises(
        RouteGenerationLifecycleError,
        match="consumer release requires an active or draining generation",
    ):
        release_route_generation_consumer(
            controlfs_root=controlfs_root,
            route_id="route-a",
            generation=1,
            consumer_id="component:reader-a",
        )

    loaded = load_route_generation_table(controlfs_root, "route-a")
    assert loaded.generations[0].state == "closed"
    assert loaded.generations[0].active_consumers == ()
    status = json.loads(
        route_generation_status_path(controlfs_root, "route-a", 1).read_text(encoding="utf-8")
    )
    assert status["state"] == "closed"
    assert status["active_consumers"] == []



def test_generation_switch_drains_previous_generation_without_losing_consumers(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(generation=1),
    )
    activate_route_generation(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
    )
    acquire_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-g1",
    )
    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(
            generation=2,
            action="create_next_generation",
            slot_size=1024,
        ),
    )

    switched = switch_active_route_generation(
        controlfs_root=controlfs_root,
        route_id="route-a",
        previous_generation=1,
        next_generation=2,
    )

    assert switched.table.active_generation == 2
    assert switched.previous_record.state == "draining"
    assert switched.previous_record.active_consumers == ("component:reader-g1",)
    assert switched.active_record.state == "active"
    with pytest.raises(RouteGenerationLifecycleError, match="consumers still hold"):
        mark_route_generation_closed(
            controlfs_root=controlfs_root,
            route_id="route-a",
            generation=1,
        )

    released = release_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-g1",
    )
    assert released.record.active_consumers == ()
    closed = mark_route_generation_closed(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
    )
    assert closed.record.state == "closed"
    table = load_route_generation_table(controlfs_root, "route-a")
    assert table.active_generation == 2
    assert [record.state for record in table.generations] == ["closed", "active"]


def test_route_generation_activation_replay_is_idempotent_for_current_generation(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(generation=1),
    )

    activated = activate_route_generation(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
    )
    replay = activate_route_generation(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
    )

    assert activated.record.state == "active"
    assert replay.record == activated.record
    assert replay.table == activated.table
    assert replay.previous_state == "active"
    assert replay.action == "activate"


def test_route_generation_switch_replay_is_idempotent_after_commit(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(generation=1),
    )
    activate_route_generation(
        controlfs_root=controlfs_root,
        route_id="route-a",
        generation=1,
    )
    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(
            generation=2,
            action="create_next_generation",
            slot_size=1024,
        ),
    )

    switched = switch_active_route_generation(
        controlfs_root=controlfs_root,
        route_id="route-a",
        previous_generation=1,
        next_generation=2,
    )
    replay = switch_active_route_generation(
        controlfs_root=controlfs_root,
        route_id="route-a",
        previous_generation=1,
        next_generation=2,
    )

    assert replay.table == switched.table
    assert replay.previous_record == switched.previous_record
    assert replay.active_record == switched.active_record
    assert replay.previous_record.state == "draining"
    assert replay.active_record.state == "active"
    assert replay.table.active_generation == 2


def test_route_generation_switch_replay_rejects_non_adjacent_stale_predecessor(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    for generation, action, slot_size in (
        (1, "create_route_generation", 512),
        (2, "create_next_generation", 1024),
        (3, "create_next_generation", 2048),
    ):
        materialize_route_generation_candidate(
            controlfs_root=controlfs_root,
            runtime_root=runtime_root,
            decision=_decision(
                generation=generation,
                action=action,
                slot_size=slot_size,
            ),
        )
        if generation == 1:
            activate_route_generation(
                controlfs_root=controlfs_root,
                route_id="route-a",
                generation=1,
            )
        else:
            switch_active_route_generation(
                controlfs_root=controlfs_root,
                route_id="route-a",
                previous_generation=generation - 1,
                next_generation=generation,
            )

    with pytest.raises(
        RouteGenerationLifecycleError,
        match="previous generation is not the route's active generation",
    ):
        switch_active_route_generation(
            controlfs_root=controlfs_root,
            route_id="route-a",
            previous_generation=1,
            next_generation=3,
        )

    table = load_route_generation_table(controlfs_root, "route-a")
    assert table.active_generation == 3
    assert [record.state for record in table.generations] == [
        "draining",
        "draining",
        "active",
    ]

