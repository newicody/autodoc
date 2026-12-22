from __future__ import annotations

from pathlib import Path

import pytest

import runtime.route_generation_table as route_generation_table_module
from runtime.controlproxy_prepare import (
    ROUTE_PREPARE_STATUS_SCHEMA,
    RoutePrepareDecision,
)
from runtime.route_generation_table import (
    RouteGenerationRecord,
    RouteGenerationTableError,
    load_route_generation_table,
    materialize_route_generation_candidate,
    next_generation_for_route,
    route_generation_state_path,
    route_generation_status_path,
    route_handle_for_generation,
)
from runtime.route_paths import route_dir_for_handle


def _decision(
    *,
    route_id: str = "route-a",
    generation: int = 1,
    action: str = "create_route_generation",
    slot_size: int = 512,
    slot_count: int = 2,
    status: str = "ready",
) -> RoutePrepareDecision:
    return RoutePrepareDecision(
        schema=ROUTE_PREPARE_STATUS_SCHEMA,
        request_id=f"prep:{route_id}:g{generation}",
        route_id=route_id,
        route_handle=f"{route_id}@g{generation}",
        task_id="task-a",
        zone="workers",
        status=status,  # type: ignore[arg-type]
        action=action,  # type: ignore[arg-type]
        reason="pytest generation allocation",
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


def test_generation_table_allocates_metadata_g1_then_g2_without_mmap_artifacts(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"

    first = materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(generation=1, slot_size=512, slot_count=2),
    )

    g1_runtime_dir = Path(first.record.runtime_route_dir)
    assert first.record.generation == 1
    assert first.record.state == "candidate"
    assert first.record.route_handle == "route-a@g1"
    assert first.record.slot_size == 512
    assert first.record.slot_count == 2
    assert first.record.ring_path is None
    assert first.record.mmap_status_path is None
    assert not g1_runtime_dir.exists()
    assert first.table.active_generation is None
    assert first.table.next_generation == 2
    assert route_generation_state_path(controlfs_root, "route-a").exists()
    assert route_generation_status_path(controlfs_root, "route-a", 1).exists()

    second = materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(
            generation=2,
            action="create_next_generation",
            slot_size=1024,
            slot_count=3,
        ),
    )

    assert not g1_runtime_dir.exists()
    assert second.record.route_handle == "route-a@g2"
    assert second.record.slot_size == 1024
    assert second.record.slot_count == 3
    assert second.record.ring_path is None
    assert second.record.mmap_status_path is None
    assert not Path(second.record.runtime_route_dir).exists()
    assert second.table.next_generation == 3
    assert [record.generation for record in second.table.generations] == [1, 2]
    assert next_generation_for_route(controlfs_root, "route-a") == 3


def test_generation_table_reads_legacy_mmap_paths_without_requiring_files(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    materialized = materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(),
    )
    raw = materialized.record.to_mapping()
    raw["ring_path"] = str(Path(materialized.record.runtime_route_dir) / "ring.bin")
    raw["mmap_status_path"] = str(
        Path(materialized.record.runtime_route_dir) / "status.json"
    )

    legacy = RouteGenerationRecord.from_mapping(raw)

    assert legacy.ring_path == raw["ring_path"]
    assert legacy.mmap_status_path == raw["mmap_status_path"]
    assert legacy.to_mapping()["ring_path"] == raw["ring_path"]
    assert legacy.to_mapping()["mmap_status_path"] == raw["mmap_status_path"]

    partial = dict(raw)
    partial.pop("mmap_status_path")
    with pytest.raises(RouteGenerationTableError, match="must be supplied together"):
        RouteGenerationRecord.from_mapping(partial)


@pytest.mark.parametrize(
    ("decision", "message"),
    [
        (_decision(status="denied"), "only ready decisions"),
        (_decision(action="reuse_active"), "allocate generations"),
        (_decision(generation=1, route_id="route-a"), "table next_generation"),
    ],
)
def test_generation_table_rejects_invalid_or_stale_allocations(
    tmp_path: Path,
    decision: RoutePrepareDecision,
    message: str,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"

    if message == "table next_generation":
        materialize_route_generation_candidate(
            controlfs_root=controlfs_root,
            runtime_root=runtime_root,
            decision=_decision(generation=1),
        )

    with pytest.raises(RouteGenerationTableError, match=message):
        materialize_route_generation_candidate(
            controlfs_root=controlfs_root,
            runtime_root=runtime_root,
            decision=decision,
        )


def test_generation_table_rejects_wrong_handle_for_allocated_generation(tmp_path: Path) -> None:
    decision = _decision(generation=1)
    wrong = RoutePrepareDecision(
        **{
            **decision.to_mapping(),
            "route_handle": "route-a@g2",
            "current_generation": decision.current_generation,
            "current_slot_size": decision.current_slot_size,
            "slot_count": decision.slot_count,
            "max_frame_bytes": decision.max_frame_bytes,
            "notify": decision.notify,
            "overflow_policy": decision.overflow_policy,
        }
    )

    with pytest.raises(RouteGenerationTableError, match="route_handle"):
        materialize_route_generation_candidate(
            controlfs_root=tmp_path / "controlfs",
            runtime_root=tmp_path / "runtime",
            decision=wrong,
        )


def test_generation_table_roundtrip_and_handle_helpers(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"

    assert route_handle_for_generation("route-a", 3) == "route-a@g3"
    assert next_generation_for_route(controlfs_root, "route-a") == 1

    materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=_decision(generation=1),
    )

    loaded = load_route_generation_table(controlfs_root, "route-a")
    assert loaded.route_id == "route-a"
    assert loaded.next_generation == 2
    assert loaded.generations[0].route_handle == "route-a@g1"



def test_generation_table_recovers_interrupted_uncommitted_candidate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    decision = _decision(generation=1)
    original_write_table = route_generation_table_module.write_route_generation_table
    calls = 0

    def fail_candidate_commit(
        controlfs: Path | str,
        table: route_generation_table_module.RouteGenerationTable,
    ) -> Path:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("simulated crash before candidate table commit")
        return original_write_table(controlfs, table)

    monkeypatch.setattr(
        route_generation_table_module,
        "write_route_generation_table",
        fail_candidate_commit,
    )
    with pytest.raises(OSError, match="simulated crash"):
        materialize_route_generation_candidate(
            controlfs_root=controlfs_root,
            runtime_root=runtime_root,
            decision=decision,
        )

    orphan_dir = route_dir_for_handle(runtime_root, "route-a@g1")
    assert not orphan_dir.exists()
    assert route_generation_status_path(controlfs_root, "route-a", 1).is_file()
    assert load_route_generation_table(controlfs_root, "route-a").generations == ()

    monkeypatch.setattr(
        route_generation_table_module,
        "write_route_generation_table",
        original_write_table,
    )
    recovered = materialize_route_generation_candidate(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
        decision=decision,
    )

    assert recovered.record.generation == 1
    assert recovered.record.state == "candidate"
    assert recovered.table.next_generation == 2
    assert len(recovered.table.generations) == 1
    assert recovered.record.ring_path is None
    assert recovered.record.mmap_status_path is None
    assert not Path(recovered.record.runtime_route_dir).exists()


def test_generation_table_fails_closed_on_orphan_without_authoritative_state(
    tmp_path: Path,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    orphan_dir = route_dir_for_handle(runtime_root, "route-a@g1")
    orphan_dir.mkdir(parents=True)
    (orphan_dir / "ring.bin").write_bytes(b"partial")

    with pytest.raises(
        RouteGenerationTableError,
        match="without an authoritative generation table",
    ):
        materialize_route_generation_candidate(
            controlfs_root=controlfs_root,
            runtime_root=runtime_root,
            decision=_decision(generation=1),
        )

    assert (orphan_dir / "ring.bin").read_bytes() == b"partial"


def test_generation_table_refuses_partial_cleanup_when_unexpected_artifacts_exist(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    decision = _decision(generation=1)
    original_write_table = route_generation_table_module.write_route_generation_table
    calls = 0

    def fail_candidate_commit(
        controlfs: Path | str,
        table: route_generation_table_module.RouteGenerationTable,
    ) -> Path:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("simulated crash before candidate table commit")
        return original_write_table(controlfs, table)

    monkeypatch.setattr(
        route_generation_table_module,
        "write_route_generation_table",
        fail_candidate_commit,
    )
    with pytest.raises(OSError, match="simulated crash"):
        materialize_route_generation_candidate(
            controlfs_root=controlfs_root,
            runtime_root=runtime_root,
            decision=decision,
        )
    monkeypatch.setattr(
        route_generation_table_module,
        "write_route_generation_table",
        original_write_table,
    )

    status_path = route_generation_status_path(controlfs_root, "route-a", 1)
    generation_dir = status_path.parent
    runtime_route_dir = route_dir_for_handle(runtime_root, "route-a@g1")
    temporary_status = generation_dir / ".status.json.interrupted.tmp"
    runtime_route_dir.mkdir(parents=True)
    unexpected_runtime_file = runtime_route_dir / "worker.sock"
    temporary_status.write_text("partial", encoding="utf-8")
    unexpected_runtime_file.write_text("unexpected", encoding="utf-8")

    with pytest.raises(
        RouteGenerationTableError,
        match="unexpected files",
    ):
        materialize_route_generation_candidate(
            controlfs_root=controlfs_root,
            runtime_root=runtime_root,
            decision=decision,
        )

    assert temporary_status.read_text(encoding="utf-8") == "partial"
    assert unexpected_runtime_file.read_text(encoding="utf-8") == "unexpected"
    assert status_path.is_file()
