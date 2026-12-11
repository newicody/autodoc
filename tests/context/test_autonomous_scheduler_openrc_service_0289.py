from __future__ import annotations

import asyncio
from typing import cast

import pytest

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
async def test_autonomous_scheduler_registers_hardware_and_ebpf_as_components():
    scheduler = build_autonomous_scheduler()
    components = scheduler.registry.all()
    assert set(components) == {
        "component:kernel-telemetry",
        "component:linux-hardware-collector",
    }
    assert all(type(proxy).__name__ == "ComponentProxy" for proxy in components.values())
    assert not hasattr(scheduler, "hardware_collector")

    events = scheduler.event_bus.subscribe()
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    task = asyncio.create_task(service.run(stop_event))
    try:
        hardware_states = []
        while not hardware_states:
            event = await asyncio.wait_for(events.get(), timeout=2)
            payload = event.payload
            if (
                getattr(payload, "component_id", None)
                == "component:linux-hardware-collector"
                and getattr(payload, "activity_type", "").startswith("hardware.")
            ):
                hardware_states.append(payload)
        assert hardware_states
        assert {state.activity_type for state in hardware_states} & {
            "hardware.cpu", "hardware.memory"
        }
    finally:
        stop_event.set()
        await asyncio.wait_for(task, timeout=3)
    assert not scheduler.running
