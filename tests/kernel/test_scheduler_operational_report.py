import asyncio

import pytest

from contracts.cell import CellState
from contracts.event import EventType
from contracts.telemetry import NullTelemetry
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import SCHEDULER_RUNTIME_COMPONENT_SPECS, Scheduler


class Hardware:
    def __init__(self):
        self.collect_count = 0

    async def start(self, event_bus, *, interval_seconds: float = 30.0) -> None:
        return None

    async def stop(self) -> None:
        return None

    def collect(self):
        self.collect_count += 1
        return {"status": "partial", "metrics": [], "errors": []}


class Publisher:
    def __init__(self):
        self.reports = []

    def publish(self, report):
        self.reports.append(report)
        return {"status": "published", "path": "operational/report.json"}


@pytest.mark.asyncio
async def test_scheduler_publishes_actual_kernel_inventory_without_broadcasting():
    bus = EventBus()
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(bus),
        bus,
        Registry(),
        context_interval=60.0,
        telemetry=NullTelemetry(),
    )
    cells = bus.subscribe(EventType.CELL_MESSAGE)
    component_inbox = bus.subscribe_component("component:unrelated")
    running = asyncio.create_task(scheduler.run())

    observed = []
    for _ in range(10):  # Scheduler + seven kernel objects + two registered handlers.
        event = await asyncio.wait_for(cells.get(), timeout=1.0)
        cells.task_done()
        assert event.dest == "observer:cell-lens"
        assert isinstance(event.payload, CellState)
        assert event.source == event.payload.component_id
        observed.append(event.payload)

    refs = {state.component_id for state in observed}
    assert {
        "scheduler:main",
        "component:dispatcher",
        "component:eventbus",
        "component:priority-queue",
        "component:registry",
        "component:context-engine",
        "component:policy-engine",
        "component:scheduler-telemetry",
        "handler:dispatcher:context_request",
        "handler:dispatcher:scheduler_route_request",
    } <= refs
    assert all(state.provenance.get("runtime_instance") is True
               for state in observed if state.component_id != "scheduler:main")
    assert {spec[0] for spec in SCHEDULER_RUNTIME_COMPONENT_SPECS} >= {
        "component:dispatcher", "component:eventbus", "component:priority-queue",
        "component:registry", "component:context-engine", "component:policy-engine",
        "component:scheduler-telemetry", "component:hardware-collector",
    }
    assert component_inbox.empty()

    await scheduler.shutdown()
    await running


@pytest.mark.asyncio
async def test_scheduler_stays_silent_without_an_explicit_operational_request():
    bus = EventBus()
    hardware = Hardware()
    publisher = Publisher()
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(bus),
        bus,
        Registry(),
        context_interval=60.0,
        telemetry=NullTelemetry(),
        hardware_collector=hardware,
        cellular_producers_enabled=False,
    )
    reports = bus.subscribe(EventType.OPERATIONAL_REPORT)
    running = asyncio.create_task(scheduler.run())

    await asyncio.sleep(0.05)
    assert reports.empty()
    assert hardware.collect_count == 0
    assert publisher.reports == []

    await scheduler.shutdown()
    await running


@pytest.mark.asyncio
async def test_scheduler_publishes_its_own_cell_state_on_canonical_event_bus():
    bus = EventBus()
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(bus),
        bus,
        Registry(),
        context_interval=60.0,
        telemetry=NullTelemetry(),
    )
    cells = bus.subscribe(EventType.CELL_MESSAGE)
    component_inbox = bus.subscribe_component("component:unrelated")
    running = asyncio.create_task(scheduler.run())

    event = await asyncio.wait_for(cells.get(), timeout=1.0)
    cells.task_done()
    assert isinstance(event.payload, CellState)
    assert event.source == "scheduler:main"
    assert event.payload.activity_type == "scheduler"
    assert event.payload.activity["status"] == "running"
    assert event.payload.activity["cell_lens"]["component_name"] == "Scheduler canonique"
    assert event.payload.component_id == "scheduler:main"
    assert event.dest == "observer:cell-lens"
    assert component_inbox.empty()
    assert event.payload.load["queue_depth"] == 0

    await scheduler.shutdown()
    await running
