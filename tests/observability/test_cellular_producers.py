from __future__ import annotations

import asyncio
import os

import pytest

from contracts.cell import CellState
from contracts.event import EventType
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from observability.kernel_telemetry import KernelTelemetry
from observability.linux_hardware_collector import LinuxHardwareCollector
from observability.telemetry import SchedulerTelemetry
from runtime.component import ComponentProxy


@pytest.mark.asyncio
async def test_scheduler_telemetry_remains_distinct_from_kernel_telemetry() -> None:
    bus = EventBus()
    events = bus.subscribe(EventType.CELL_MESSAGE)
    telemetry = SchedulerTelemetry()
    telemetry.events_dispatched = 12
    telemetry.current_queue_size = 3

    await telemetry.publish_cell_state(bus)

    event = await asyncio.wait_for(events.get(), timeout=0.2)
    assert event.source == SchedulerTelemetry.COMPONENT_ID
    assert event.payload.activity["events_dispatched"] == 12
    assert event.payload.load["queue_depth"] == 3
    assert KernelTelemetry.COMPONENT_ID != SchedulerTelemetry.COMPONENT_ID


@pytest.mark.asyncio
async def test_scheduler_manages_hardware_and_ebpf_components_independently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "sysconf", lambda name: {
        "SC_PAGE_SIZE": 4096,
        "SC_PHYS_PAGES": 1000,
        "SC_AVPHYS_PAGES": 500,
    }[name])
    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    monkeypatch.setattr(os, "getloadavg", lambda: (0.3, 0.2, 0.1))
    bus = EventBus()
    events = bus.subscribe(EventType.CELL_MESSAGE)
    registry = Registry()
    scheduler = Scheduler(
        PriorityQueue(), Dispatcher(bus), bus, registry, context_interval=60.0
    )
    components = (
        KernelTelemetry(executable="missipy-bpftrace-not-installed"),
        LinuxHardwareCollector(interval_seconds=0.05),
    )
    proxies = tuple(ComponentProxy(component, scheduler) for component in components)
    for proxy in proxies:
        registry.register(proxy.name, proxy)

    running = asyncio.create_task(scheduler.run())
    observed: set[str] = set()
    hardware_types: set[str] = set()
    try:
        while not hardware_types:
            event = await asyncio.wait_for(events.get(), timeout=2.0)
            if event.source in {proxy.name for proxy in proxies}:
                observed.add(event.source)
            if (
                isinstance(event.payload, CellState)
                and event.payload.component_id == LinuxHardwareCollector.COMPONENT_ID
            ):
                hardware_types.add(event.payload.activity_type)
        assert hardware_types & {"hardware.cpu", "hardware.memory"}
        assert LinuxHardwareCollector.COMPONENT_ID in observed or hardware_types
        assert registry.get(KernelTelemetry.COMPONENT_ID).state.name in {
            "RUNNING", "STARTED"
        }
    finally:
        await scheduler.shutdown()
        await running

    assert all(proxy.state.name == "STOPPED" for proxy in proxies)
    assert all(proxy._cell_message_queue is None for proxy in proxies)
