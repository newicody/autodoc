from __future__ import annotations

import asyncio
from typing import cast

import pytest

from contracts.cell import CellState
from contracts.event import EventType

from context.autonomous_scheduler_openrc_service_0289 import (
    AutonomousSchedulerOpenRcService,
    build_autonomous_scheduler,
)
from kernel.scheduler import Scheduler


@pytest.mark.asyncio
async def test_autonomous_scheduler_starts_without_managed_services_and_stops_cleanly():
    scheduler = build_autonomous_scheduler()
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    service_task = asyncio.create_task(service.run(stop_event))
    for _ in range(256):
        if scheduler.running:
            break
        await asyncio.sleep(0)
    assert scheduler.running
    stop_event.set()
    receipt = await asyncio.wait_for(service_task, timeout=2)
    assert receipt.scheduler_started and receipt.scheduler_stopped
    assert receipt.scheduler_task_joined and not receipt.running_after
    assert not receipt.managed_services_required
    assert not receipt.service_runtime_started
    assert scheduler.dispatcher is not None and scheduler.event_bus is not None
    assert receipt.boundaries["git_exchange_artifact_watcher_owned"] is False


@pytest.mark.asyncio
async def test_autonomous_scheduler_service_rejects_noncanonical_scheduler():
    service = AutonomousSchedulerOpenRcService(scheduler=cast(Scheduler, object()))
    with pytest.raises(TypeError, match="Scheduler canonique"):
        await service.run(asyncio.Event())


@pytest.mark.asyncio
async def test_autonomous_scheduler_publishes_hardware_cells_without_operational_reporting():
    scheduler = build_autonomous_scheduler()
    events = scheduler.event_bus.subscribe(EventType.CELL_MESSAGE)
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    task = asyncio.create_task(service.run(stop_event))
    try:
        hardware_events = []
        while len(hardware_events) < 2:
            event = await asyncio.wait_for(events.get(), timeout=2)
            if (
                event.source.startswith("component:linux-hardware-collector:")
                and isinstance(event.payload, CellState)
            ):
                hardware_events.append(event)
        assert {event.payload.activity_type for event in hardware_events} == {
            "hardware.cpu",
            "hardware.memory",
        }
        assert scheduler.hardware_collector is not None
        assert scheduler.hardware_collector._publisher_task is not None
        assert not scheduler.hardware_collector._publisher_task.done()
        assert getattr(scheduler.telemetry, "_publisher_task", None) is None
        assert not hasattr(scheduler, "_operational_task")
    finally:
        stop_event.set()
        await asyncio.wait_for(task, timeout=2)
    assert scheduler.hardware_collector is not None
    assert scheduler.hardware_collector._publisher_task is None
