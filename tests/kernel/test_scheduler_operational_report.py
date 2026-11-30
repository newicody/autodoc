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
    def collect(self):
        return {"status": "partial", "metrics": [], "errors": []}


class Publisher:
    def __init__(self):
        self.reports = []

    def publish(self, report):
        self.reports.append(report)
        return {"status": "published", "path": "operational/report.json"}


@pytest.mark.asyncio
async def test_scheduler_emits_and_publishes_periodic_operational_report():
    bus = EventBus()
    registry = Registry()
    publisher = Publisher()
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(bus),
        bus,
        registry,
        context_interval=60.0,
        telemetry=NullTelemetry(),
        operational_interval=0.01,
        hardware_collector=Hardware(),
        operational_publisher=publisher,
    )
    reports = bus.subscribe(EventType.OPERATIONAL_REPORT)
    running = asyncio.create_task(scheduler.run())

    report_event = await asyncio.wait_for(reports.get(), timeout=1.0)
    await scheduler.shutdown()
    await running

    assert report_event.source == "scheduler"
    assert report_event.payload["schema"] == "missipy.server.operational_report.v1"
    assert report_event.payload["hardware"]["status"] == "partial"
    assert report_event.payload["git_publication"]["status"] == "published"
    assert len(publisher.reports) == 1
