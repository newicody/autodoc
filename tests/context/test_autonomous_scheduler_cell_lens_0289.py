from __future__ import annotations

import json
from pathlib import Path

import pytest

from contracts.cell import CellState
from contracts.event import Event, EventType
from context.autonomous_scheduler_cell_lens_0289 import AutonomousSchedulerCellLens0289
from context.autonomous_scheduler_openrc_service_0289 import build_autonomous_scheduler


class _Processes:
    def __init__(self) -> None:
        self.calls = 0

    def collect(self) -> tuple[CellState, ...]:
        self.calls += 1
        return (
            CellState(
                cell_id="process-cell:test:1",
                component_id="process:test:boot:1:100",
                activity_type="process",
                observed_at="2026-12-01T00:00:00Z",
                activity={"name": "scheduler"},
                load={"memory.rss_bytes": 4096},
                source_class="process",
            ),
        )


@pytest.mark.asyncio
async def test_active_0289_cell_lens_uses_scheduler_event_bus_and_stops_cleanly(
    tmp_path: Path,
) -> None:
    scheduler = build_autonomous_scheduler()
    journal = tmp_path / "cells.jsonl"
    transport = tmp_path / "transport.jsonl"
    processes = _Processes()
    cell_lens = AutonomousSchedulerCellLens0289(
        scheduler,
        journal,
        transport_journal_path=transport,
        process_collector=processes,  # type: ignore[arg-type]
    )

    assert cell_lens.bridge._event_bus is scheduler.event_bus
    assert cell_lens.observer._event_bus is scheduler.event_bus

    await cell_lens.start()
    assert cell_lens.started
    assert cell_lens.observer.snapshot_count == 1

    await scheduler.event_bus.publish(
        Event(
            type=EventType.CELL_MESSAGE,
            source="component:inference",
            dest="*",
            payload=CellState(
                cell_id="cell:component:inference",
                component_id="component:inference",
                activity_type="embedding",
                observed_at="2026-12-01T00:00:01Z",
                activity={"model": "multilingual-e5-small"},
                load={"active_jobs": 1},
                source_class="openvino",
            ),
        )
    )
    assert cell_lens.observer._queue is not None
    await cell_lens.observer._queue.join()
    await cell_lens.bridge.flush()

    await cell_lens.stop()
    assert not cell_lens.started
    assert processes.calls == 2

    cell_records = [
        json.loads(line) for line in journal.read_text(encoding="utf-8").splitlines()
    ]
    transport_records = [
        json.loads(line) for line in transport.read_text(encoding="utf-8").splitlines()
    ]
    assert {record["source_class"] for record in cell_records} == {
        "hardware", "process", "openvino"
    }
    assert len(transport_records) >= 5
    assert all(record["schema"] == "missipy.cell_transport_event.v1" for record in transport_records)
