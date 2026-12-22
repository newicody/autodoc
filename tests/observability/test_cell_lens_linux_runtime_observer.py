from __future__ import annotations

import asyncio
import json
from pathlib import Path

from context.event_bus_cell_lens_live_bridge_0284 import EventBusCellLensLiveBridge
from contracts.cell import CellState
from contracts.event import Event, EventType
from kernel.event_bus import EventBus
from observability.cell_lens_linux_runtime_observer import CellLensLinuxRuntimeObserver


def test_runtime_observer_is_passive_and_records_no_duplicate_cells(tmp_path: Path) -> None:
    journal = tmp_path / "cells.jsonl"

    async def scenario() -> CellLensLinuxRuntimeObserver:
        event_bus = EventBus()
        bridge = EventBusCellLensLiveBridge(event_bus, journal)
        observer = CellLensLinuxRuntimeObserver(event_bus)
        await bridge.start()
        await observer.start()

        for source, activity, source_class in (
            ("scheduler:main", "scheduler", "scheduler"),
            ("component:kernel-telemetry", "process", "process"),
            ("component:linux-hardware-collector", "hardware.cpu", "hardware"),
        ):
            state = CellState(
                cell_id=f"cell:{activity}",
                component_id=source,
                activity_type=activity,
                observed_at="2026-12-11T00:00:00Z",
                activity={"status": "observed"},
                load={},
                source_class=source_class,
            )
            await event_bus.publish(Event(
                EventType.CELL_MESSAGE,
                source=source,
                dest="*",
                payload=state,
            ))
        assert observer._queue is not None
        await observer._queue.join()
        await bridge.flush()
        await observer.stop()
        await bridge.stop()
        return observer

    observer = asyncio.run(scenario())
    records = [
        json.loads(line)
        for line in journal.read_text(encoding="utf-8").splitlines()
    ]
    assert observer.observed_cell_count == 3
    assert observer.published_cell_count == 0
    assert len(records) == 3
    assert {record["source_class"] for record in records} == {
        "scheduler", "process", "hardware"
    }
    assert observer.errors == ()
