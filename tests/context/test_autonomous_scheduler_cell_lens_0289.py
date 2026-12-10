from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import cast

import pytest

from context.autonomous_scheduler_cell_lens_0289 import (
    AutonomousSchedulerCellLens0289,
    _SchedulerObservationPort,
)
from context.autonomous_scheduler_openrc_service_0289 import build_autonomous_scheduler
from contracts.cell import CellState
from contracts.event import Event, EventType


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
        cast(_SchedulerObservationPort, scheduler),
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
    assert {record["source_class"] for record in cell_records} == {
        "hardware", "process", "openvino"
    }
    # Component CellState publications are data cells, not transport edges.
    # The request/reply test below exercises the separate transport journal.
    assert not transport.exists()



@pytest.mark.asyncio
async def test_active_0289_cell_lens_observes_scheduler_eventbus_request_reply(
    tmp_path: Path,
) -> None:
    scheduler = build_autonomous_scheduler()
    journal = tmp_path / "cells.jsonl"
    transport = tmp_path / "transport.jsonl"
    cell_lens = AutonomousSchedulerCellLens0289(
        scheduler,
        journal,
        transport_journal_path=transport,
        process_collector=_Processes(),  # type: ignore[arg-type]
    )
    await cell_lens.start()
    inbox = scheduler.event_bus.subscribe_component("component:echo")

    async def echo_once() -> None:
        request = await asyncio.wait_for(inbox.get(), timeout=1.0)
        try:
            assert request.payload == {"kind": "ping", "probe": "active-0289"}
            await scheduler.event_bus.reply(
                request,
                source="component:echo",
                payload={"kind": "pong", "received": "ping"},
            )
        finally:
            inbox.task_done()

    receiver = asyncio.create_task(echo_once())
    try:
        response = await scheduler.event_bus.request(
            source="component:probe",
            dest="component:echo",
            payload={"kind": "ping", "probe": "active-0289"},
            timeout=1.0,
        )
        await receiver
        await cell_lens.bridge.flush()
    finally:
        scheduler.event_bus.unsubscribe_component("component:echo")
        await cell_lens.stop()

    records = [
        json.loads(line)
        for line in transport.read_text(encoding="utf-8").splitlines()
    ]
    exchange = [
        record for record in records
        if record["source"] in {"component:probe", "component:echo"}
    ]
    assert response.payload == {"kind": "pong", "received": "ping"}
    assert response.correlation_id
    assert len(exchange) == 2
    request_record, reply_record = exchange
    assert (request_record["source"], request_record["destination"]) == (
        "component:probe", "component:echo"
    )
    assert (reply_record["source"], reply_record["destination"]) == (
        "component:echo", "component:probe"
    )
    assert request_record["event_type"] == reply_record["event_type"] == "CELL_MESSAGE"
    assert request_record["correlation_id"] == reply_record["correlation_id"]
    assert cell_lens.bridge.stats.transport_written_count >= 2
    assert cell_lens.bridge.stats.dropped_count == 0
