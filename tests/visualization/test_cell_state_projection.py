from __future__ import annotations

from pathlib import Path

from context.cell_snapshot_journal import CellSnapshotJournalWriter
from context.cell_snapshot_journal_reader import read_cell_snapshot_jsonl, tail_cell_snapshot_jsonl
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
