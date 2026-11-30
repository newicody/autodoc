import asyncio

import pytest

from contracts.event import EventType
from contracts.telemetry import NullTelemetry
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler


class Hardware:
    def __init__(self):
        self.collect_count = 0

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
    )
    reports = bus.subscribe(EventType.OPERATIONAL_REPORT)
    running = asyncio.create_task(scheduler.run())

    await asyncio.sleep(0.05)
    assert reports.empty()
    assert hardware.collect_count == 0
    assert publisher.reports == []

    await scheduler.shutdown()
    await running
