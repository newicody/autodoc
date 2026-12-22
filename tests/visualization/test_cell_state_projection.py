from __future__ import annotations

from pathlib import Path

from context.cell_snapshot_journal import CellSnapshotJournalWriter
from context.cell_snapshot_journal_reader import (
    read_cell_snapshot_jsonl,
    tail_cell_snapshot_jsonl,
)
from contracts.cell import CellState
from visualization.cell_lens_projection import project_cell_snapshots


def test_cell_state_journal_records_are_read_and_projected_with_load(tmp_path: Path) -> None:
    path = tmp_path / "cells.jsonl"
    state = CellState(
        cell_id="cell:e5:1",
        component_id="component:e5",
        activity_type="embedding",
        observed_at="2026-12-01T04:10:00Z",
        activity={"model": "multilingual-e5-small", "phase": "encoding"},
        load={"active_jobs": 3, "queue_depth": 2},
        capabilities=("embedding",),
        interactions=({"kind": "request", "target": "component:postgres"},),
        freshness={"status": "fresh", "age_seconds": 0.1},
        provenance={"source": "openvino"},
        source_class="openvino",
    )
    CellSnapshotJournalWriter(path).append(state)

    result = read_cell_snapshot_jsonl(path)
    points = project_cell_snapshots(result.snapshots)

    assert result.ok is True
    assert len(result.snapshots) == 1
    point = points[0]
    assert point.cell_id == "cell:e5:1"
    assert point.component_id == "component:e5"
    assert point.activity_type == "embedding"
    assert point.load == {"active_jobs": 3, "queue_depth": 2}
    assert point.status == "fresh"
    assert point.size > 4.0



def test_cell_state_records_are_available_through_live_tail(tmp_path: Path) -> None:
    path = tmp_path / "cells.jsonl"
    state = CellState(
        cell_id="cell:worker:1",
        component_id="component:worker",
        activity_type="processing",
        observed_at="2026-12-01T04:11:00Z",
        activity={},
        load={"active_jobs": 1},
    )
    CellSnapshotJournalWriter(path).append(state)

    result = tail_cell_snapshot_jsonl(path)

    assert len(result.snapshots) == 1
    assert isinstance(result.snapshots[0], CellState)
    assert result.snapshots[0].component_id == "component:worker"



def test_missing_load_and_freshness_remain_unknown(tmp_path: Path) -> None:
    state = CellState(
        cell_id="cell:unknown:1",
        component_id="component:unknown",
        activity_type="idle",
        observed_at="2026-12-01T04:12:00Z",
        activity={},
        load={},
        freshness={},
    )
    CellSnapshotJournalWriter(tmp_path / "unknown.jsonl").append(state)
    result = read_cell_snapshot_jsonl(tmp_path / "unknown.jsonl")
    point = project_cell_snapshots(result.snapshots)[0]

    assert point.age is None
    assert point.health_score is None
    assert point.status == "unknown"
    assert point.size == 6.0



def test_process_and_hardware_cells_keep_separate_physical_load_semantics() -> None:
    process = CellState(
        cell_id="cell:process:bareaux:boot-123:123:9000",
        component_id="process:bareaux:boot-123:123:9000",
        activity_type="process",
        observed_at="2026-12-01T12:00:00Z",
        activity={"name": "worker"},
        load={"cpu.utilization": 50.0, "memory.rss_bytes": 4 * 1024 * 1024},
        freshness={"status": "fresh"},
        provenance={"host_ref": "host:bareaux", "process_ref": "process:bareaux:boot-123:123:9000"},
        source_class="process",
    )
    hardware = CellState(
        cell_id="hardware-cell:bareaux:cpu",
        component_id="resource:bareaux:cpu",
        activity_type="hardware.cpu",
        observed_at="2026-12-01T12:00:00Z",
        activity={"metrics": [{"metric": "cpu.utilization", "value": 42.0, "unit": "percent"}]},
        load={"cpu.utilization": {"value": 42.0, "unit": "percent"}},
        freshness={"state": "fresh"},
        provenance={"host_ref": "host:bareaux", "resource_ref": "resource:bareaux:cpu"},
        source_class="hardware",
    )

    process_point = project_cell_snapshots((process,))[0]
    hardware_point = project_cell_snapshots((hardware,))[0]

    assert process_point.process_ref == "process:bareaux:boot-123:123:9000"
    assert process_point.host_ref == hardware_point.host_ref == "host:bareaux"
    assert process_point.size > 6.0
    assert hardware_point.resource_ref == "resource:bareaux:cpu"
    assert hardware_point.status == "fresh"
    assert hardware_point.size > 6.0
