from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncGenerator
from typing import Any

import pytest

from contracts.cell import CellState
from contracts.component import Component
from contracts.event import Event, EventType, Request
from contracts.hardware import HardwareHistoryRequest, HardwareSnapshotRequest
from contracts.telemetry import KernelProcessSnapshotRequest
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from observability.kernel_telemetry import KernelTelemetry
from observability.linux_hardware_collector import LinuxHardwareCollector
from observability.telemetry import SchedulerTelemetry
from runtime.component import ComponentProxy


async def _wait_for_tick_task(proxy: ComponentProxy) -> None:
    """Wait until Scheduler has started the registered component."""
    async with asyncio.timeout(1.0):
        while proxy._tick_task is None:
            await asyncio.sleep(0)


@pytest.mark.asyncio
async def test_scheduler_telemetry_stays_local_and_distinct_from_kernel_telemetry() -> None:
    bus = EventBus()
    events = bus.subscribe(EventType.CELL_MESSAGE)
    telemetry = SchedulerTelemetry()
    telemetry.events_dispatched = 12
    telemetry.current_queue_size = 3

    await telemetry.start(bus, interval_seconds=0.01)
    await asyncio.sleep(0.03)
    state = telemetry.to_cell_state()

    assert state.component_id == SchedulerTelemetry.COMPONENT_ID
    assert state.activity["events_dispatched"] == 12
    assert state.load["queue_depth"] == 3
    assert events.empty()
    assert KernelTelemetry.COMPONENT_ID != SchedulerTelemetry.COMPONENT_ID
    await telemetry.stop()
    bus.unsubscribe(events, EventType.CELL_MESSAGE)
    bus.close()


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
    try:
        for proxy in proxies:
            await _wait_for_tick_task(proxy)
        async with asyncio.timeout(2.0):
            while (await components[1].context())["retained_samples"] == 0:
                await asyncio.sleep(0)
        history = await bus.request(
            source="component:hardware-history-probe",
            dest=LinuxHardwareCollector.COMPONENT_ID,
            payload=HardwareHistoryRequest(limit=2),
            timeout=2.0,
        )
        assert history.payload["ok"] is True
        assert history.payload["selected_count"] >= 1
        samples = history.payload["samples"]
        assert samples
        metrics = {
            metric["metric"]
            for sample in samples
            for metric in sample["metrics"]
        }
        assert {"cpu.logical_count", "memory.total"} <= metrics
        assert registry.get(KernelTelemetry.COMPONENT_ID).state.name in {
            "RUNNING", "STARTED"
        }
        observed_events = []
        while not events.empty():
            observed_events.append(events.get_nowait())
        assert not any(
            isinstance(event.payload, CellState)
            and event.payload.component_id == LinuxHardwareCollector.COMPONENT_ID
            and event.payload.activity_type.startswith("hardware.")
            for event in observed_events
        )
    finally:
        await scheduler.shutdown()
        await running

    assert all(proxy.state.name == "STOPPED" for proxy in proxies)
    assert all(proxy._cell_message_queue is None for proxy in proxies)


class KernelProcessSnapshotRequester(Component):
    name = "component:kernel-process-snapshot-requester"

    def __init__(self) -> None:
        self.response: Event | None = None

    async def tick(self) -> AsyncGenerator[Event, Any]:
        self.response = yield Event(
            EventType.CELL_MESSAGE,
            source=self.name,
            dest=KernelTelemetry.COMPONENT_ID,
            payload=KernelProcessSnapshotRequest(),
            request=Request(timeout=2.0),
        )

    async def context(self) -> dict[str, Any]:
        return {"received_snapshot": self.response is not None}


@pytest.mark.asyncio
async def test_kernel_process_snapshot_request_uses_the_cellular_event_bus() -> None:
    bus = EventBus()
    registry = Registry()
    scheduler = Scheduler(
        PriorityQueue(), Dispatcher(bus), bus, registry, context_interval=60.0
    )
    kernel = ComponentProxy(
        KernelTelemetry(executable="missipy-bpftrace-not-installed"),
        scheduler,
    )
    requester_component = KernelProcessSnapshotRequester()
    requester = ComponentProxy(requester_component, scheduler)
    registry.register(kernel.name, kernel)
    registry.register(requester.name, requester)

    running = asyncio.create_task(scheduler.run())
    try:
        await _wait_for_tick_task(requester)
        await asyncio.wait_for(requester.wait(), timeout=3.0)
        response = requester_component.response
        assert response is not None
        assert response.correlation_id
        assert response.payload == {"ok": True, "processes": []}
        assert kernel.state.name in {"RUNNING", "STARTED"}
    finally:
        await scheduler.shutdown()
        await running


class HardwareSnapshotRequester(Component):
    name = "component:hardware-snapshot-requester"

    def __init__(self) -> None:
        self.response: Event | None = None

    async def tick(self) -> AsyncGenerator[Event, Any]:
        self.response = yield Event(
            EventType.CELL_MESSAGE,
            source=self.name,
            dest=LinuxHardwareCollector.COMPONENT_ID,
            payload=HardwareSnapshotRequest(),
            request=Request(timeout=2.0),
        )

    async def context(self) -> dict[str, Any]:
        return {"received_snapshot": self.response is not None}


@pytest.mark.asyncio
async def test_component_request_and_reply_use_only_the_cellular_event_bus(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "sysconf", lambda name: {
        "SC_PAGE_SIZE": 4096,
        "SC_PHYS_PAGES": 1000,
        "SC_AVPHYS_PAGES": 500,
    }[name])
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    monkeypatch.setattr(os, "getloadavg", lambda: (0.2, 0.1, 0.05))
    bus = EventBus()
    registry = Registry()
    scheduler = Scheduler(PriorityQueue(), Dispatcher(bus), bus, registry, context_interval=60.0)
    hardware = ComponentProxy(LinuxHardwareCollector(interval_seconds=60.0), scheduler)
    requester_component = HardwareSnapshotRequester()
    requester = ComponentProxy(requester_component, scheduler)
    registry.register(hardware.name, hardware)
    registry.register(requester.name, requester)

    running = asyncio.create_task(scheduler.run())
    try:
        await _wait_for_tick_task(requester)
        await asyncio.wait_for(requester.wait(), timeout=3.0)
        response = requester_component.response
        assert response is not None
        assert response.correlation_id
        assert response.payload["ok"] is True
        assert response.payload["snapshot"]["sample"]["schema"] == "missipy.hardware_sample.v1"
    finally:
        await scheduler.shutdown()
        await running


@pytest.mark.asyncio
async def test_component_hardware_history_is_returned_only_on_explicit_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "sysconf", lambda name: {
        "SC_PAGE_SIZE": 4096,
        "SC_PHYS_PAGES": 1000,
        "SC_AVPHYS_PAGES": 500,
    }[name])
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    monkeypatch.setattr(os, "getloadavg", lambda: (0.2, 0.1, 0.05))
    bus = EventBus()
    events = bus.subscribe(EventType.CELL_MESSAGE)
    registry = Registry()
    scheduler = Scheduler(PriorityQueue(), Dispatcher(bus), bus, registry, context_interval=60.0)
    component = LinuxHardwareCollector(interval_seconds=60.0)
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)
    running = asyncio.create_task(scheduler.run())

    try:
        await _wait_for_tick_task(proxy)
        async with asyncio.timeout(2.0):
            while (await component.context())["retained_samples"] == 0:
                await asyncio.sleep(0)
        response = await bus.request(
            source="component:cell-lens-requester",
            dest=LinuxHardwareCollector.COMPONENT_ID,
            payload=HardwareHistoryRequest(limit=2),
            timeout=2.0,
        )
        assert response.payload["ok"] is True
        assert response.payload["selected_count"] >= 1
        assert response.payload["samples"]
        assert response.payload["cells"]
        observed_events = []
        while not events.empty():
            observed_events.append(events.get_nowait())
        assert not any(
            isinstance(event.payload, CellState)
            and event.payload.component_id == LinuxHardwareCollector.COMPONENT_ID
            and event.payload.activity_type.startswith("hardware.")
            for event in observed_events
        )
    finally:
        await scheduler.shutdown()
        await running
        bus.unsubscribe(events, EventType.CELL_MESSAGE)


class BroadcastReceiver(Component):
    name = "component:cellular-broadcast-receiver"

    def __init__(self) -> None:
        self.received = asyncio.Event()
        self.message_count = 0

    async def tick(self) -> AsyncGenerator[Event, Any]:
        while True:
            await asyncio.sleep(30.0)
            yield Event(EventType.TICK, source=self.name)

    async def on_cell_message(self, event: Event) -> dict[str, bool]:
        if event.payload == {"kind": "test.broadcast"}:
            self.message_count += 1
            self.received.set()
        return {"ok": True}

    async def context(self) -> dict[str, Any]:
        return {"message_count": self.message_count}


class BroadcastPublisher(Component):
    name = "component:cellular-broadcast-publisher"

    def __init__(self) -> None:
        self.response: Any = "not-started"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        self.response = yield Event(
            EventType.CELL_MESSAGE,
            source=self.name,
            dest="*",
            payload={"kind": "test.broadcast"},
        )

    async def context(self) -> dict[str, Any]:
        return {"response": self.response}


@pytest.mark.asyncio
async def test_cellular_broadcast_is_fire_and_forget_but_reaches_subscribers() -> None:
    bus = EventBus()
    registry = Registry()
    scheduler = Scheduler(PriorityQueue(), Dispatcher(bus), bus, registry, context_interval=60.0)
    receiver_component = BroadcastReceiver()
    publisher_component = BroadcastPublisher()
    receiver = ComponentProxy(receiver_component, scheduler)
    publisher = ComponentProxy(publisher_component, scheduler)
    registry.register(receiver.name, receiver)
    registry.register(publisher.name, publisher)
    running = asyncio.create_task(scheduler.run())

    try:
        await asyncio.wait_for(receiver_component.received.wait(), timeout=2.0)
        await asyncio.wait_for(publisher.wait(), timeout=2.0)
        assert receiver_component.message_count == 1
        assert publisher_component.response is None
    finally:
        await scheduler.shutdown()
        await running
