from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from contracts.cell import CellState
from contracts.event import EventType
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from observability.linux_hardware_collector import LinuxHardwareCollector
from observability.telemetry import KernelTelemetry


@pytest.mark.asyncio
async def test_kernel_telemetry_publishes_its_own_cell_state() -> None:
    bus = EventBus()
    events = bus.subscribe(EventType.CELL_MESSAGE)
    telemetry = KernelTelemetry()
    telemetry.events_dispatched = 12
    telemetry.current_queue_size = 3

    await telemetry.publish_cell_state(bus)

    event = await asyncio.wait_for(events.get(), timeout=0.2)
    assert event.source == KernelTelemetry.COMPONENT_ID
    assert event.dest == "*"
    assert isinstance(event.payload, CellState)
    assert event.payload.activity["events_dispatched"] == 12
    assert event.payload.load["queue_depth"] == 3


def test_linux_hardware_collector_exposes_cpu_and_memory_cell_states(tmp_path: Path) -> None:
    (tmp_path / "stat").write_text("cpu 100 0 50 850 0 0 0 0 0 0\n", encoding="ascii")
    (tmp_path / "meminfo").write_text(
        "MemTotal: 1000 kB\nMemAvailable: 250 kB\n", encoding="ascii"
    )
    collector = LinuxHardwareCollector(proc_root=tmp_path)
    collector.collect()
    (tmp_path / "stat").write_text("cpu 150 0 75 1275 0 0 0 0 0 0\n", encoding="ascii")
    collector.collect()

    states = collector.to_cell_states()
    assert {state.activity_type for state in states} == {"hardware.cpu", "hardware.memory"}
    assert all(state.component_id == collector.COMPONENT_ID for state in states)
    assert all(state.provenance["scheduler_capacity_inferred"] is False for state in states)
    assert all(state.provenance["scheduler_snapshot"]["availability"] == "unknown" for state in states)


@pytest.mark.asyncio
async def test_scheduler_starts_and_stops_both_cellular_producers(tmp_path: Path) -> None:
    (tmp_path / "stat").write_text("cpu 100 0 50 850 0 0 0 0 0 0\n", encoding="ascii")
    (tmp_path / "meminfo").write_text(
        "MemTotal: 1000 kB\nMemAvailable: 250 kB\n", encoding="ascii"
    )
    bus = EventBus()
    events = bus.subscribe(EventType.CELL_MESSAGE)
    telemetry = KernelTelemetry()
    hardware = LinuxHardwareCollector(proc_root=tmp_path)
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(bus),
        bus,
        Registry(),
        context_interval=60.0,
        operational_interval=60.0,
        telemetry=telemetry,
        hardware_collector=hardware,
    )
    running = asyncio.create_task(scheduler.run())

    received = []
    for _ in range(3):
        received.append(await asyncio.wait_for(events.get(), timeout=1.0))
    assert {event.source for event in received} == {
        KernelTelemetry.COMPONENT_ID,
        hardware.COMPONENT_ID,
    }
    assert sum(
        isinstance(event.payload, CellState)
        and event.payload.activity_type.startswith("hardware.")
        for event in received
    ) == 2

    await scheduler.shutdown()
    await running
    assert telemetry._publisher_task is None
    assert hardware._publisher_task is None
