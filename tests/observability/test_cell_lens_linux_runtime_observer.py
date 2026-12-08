from __future__ import annotations

import asyncio
import json
from pathlib import Path

from context.event_bus_cell_lens_live_bridge_0284 import EventBusCellLensLiveBridge
from contracts.cell import CellState
from contracts.event import Event, EventType
from kernel.event_bus import EventBus
from observability.cell_lens_linux_runtime_observer import CellLensLinuxRuntimeObserver


class _Hardware:
    def __init__(self) -> None:
        self.collect_count = 0

    def collect(self) -> None:
        self.collect_count += 1

    def to_cell_states(self) -> tuple[CellState, ...]:
        return (
            CellState(
                cell_id="hardware-cell:test:cpu",
                component_id="resource:test:cpu",
                activity_type="hardware.cpu",
                observed_at="2026-12-01T00:00:00Z",
                activity={"utilization": 12.5},
                load={"cpu.utilization": 12.5},
                source_class="hardware",
            ),
        )


class _Processes:
    def __init__(self) -> None:
        self.collect_count = 0

    def collect(self) -> tuple[CellState, ...]:
        self.collect_count += 1
        return (
            CellState(
                cell_id="cell:process:test:1",
                component_id="process:test:boot:1:100",
                activity_type="process",
                observed_at="2026-12-01T00:00:00Z",
                activity={"name": "worker"},
                load={"memory.rss_bytes": 4096},
                source_class="process",
            ),
        )


def test_runtime_observer_publishes_initial_and_event_driven_host_cells(tmp_path: Path) -> None:
    journal = tmp_path / "cells.jsonl"

    async def scenario() -> tuple[CellLensLinuxRuntimeObserver, _Hardware, _Processes]:
        event_bus = EventBus()
        hardware = _Hardware()
        processes = _Processes()
        bridge = EventBusCellLensLiveBridge(event_bus, journal)
        observer = CellLensLinuxRuntimeObserver(
            event_bus,
            hardware_collector=hardware,
            process_collector=processes,
        )

        # The journal bridge starts first so the initial host snapshot is captured.
        await bridge.start()
        await observer.start()
        assert observer.snapshot_count == 1

        scheduler_state = CellState(
            cell_id="cell:scheduler:main",
            component_id="scheduler:main",
            activity_type="scheduler",
            observed_at="2026-12-01T00:00:00Z",
            activity={"status": "dispatching"},
            load={"queue_depth": 1},
            source_class="scheduler",
        )
        await event_bus.publish(
            Event(
                EventType.CELL_MESSAGE,
                source="scheduler:main",
                dest="*",
                payload=scheduler_state,
            )
        )
        assert observer._queue is not None
        await observer._queue.join()
        assert observer.snapshot_count == 1
        assert hardware.collect_count == 1
        assert processes.collect_count == 1

        component_state = CellState(
            cell_id="cell:component:inference",
            component_id="component:inference",
            activity_type="embedding",
            observed_at="2026-12-01T00:00:01Z",
            activity={"model": "multilingual-e5-small"},
            load={"active_jobs": 1},
            source_class="openvino",
        )
        await event_bus.publish(
            Event(
                EventType.CELL_MESSAGE,
                source="component:inference",
                dest="*",
                payload=component_state,
            )
        )
        assert observer._queue is not None
        await observer._queue.join()
        await bridge.flush()

        await observer.stop()
        await bridge.stop()
        return observer, hardware, processes

    observer, hardware, processes = asyncio.run(scenario())

    records = [
        json.loads(line)
        for line in journal.read_text(encoding="utf-8").splitlines()
    ]
    assert observer.snapshot_count == 2
    assert observer.published_cell_count == 4
    assert hardware.collect_count == 2
    assert processes.collect_count == 2
    assert len(records) == 6
    assert {record["source_class"] for record in records} == {"hardware", "process", "openvino", "scheduler"}
    assert observer.errors == ()
