from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from typing import Any

import pytest

from contracts.component import Component
from contracts.event import Event, EventType
from contracts.replay import EventLogSnapshot, EventRecord
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.lifecycle import LifecycleManager
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from observability.recorder import EventRecorder, EventRecorderCapacityError
from runtime.component import ComponentProxy


@pytest.mark.asyncio
async def test_event_recorder_captures_event_bus_without_request_channel() -> None:
    bus = EventBus()
    recorder = EventRecorder(bus)
    await recorder.start()

    event = Event(EventType.TICK, source="probe", payload={"value": 1})
    await bus.publish(event)
    await recorder.wait_for_count(1)
    await recorder.stop()

    snapshot = recorder.snapshot()

    assert isinstance(snapshot, EventLogSnapshot)
    assert snapshot.count == 1
    assert snapshot.last_event_type == "TICK"
    assert isinstance(snapshot.records[0], EventRecord)
    assert snapshot.records[0].id == event.id
    assert snapshot.records[0].type == "TICK"
    assert snapshot.records[0].source == "probe"
    assert snapshot.records[0].payload_repr == "{'value': 1}"


@pytest.mark.asyncio
async def test_event_recorder_stops_observing_cleanly_at_capacity() -> None:
    bus = EventBus()
    recorder = EventRecorder(bus, max_records=1)
    await recorder.start()

    first = Event(EventType.LOAD, source="first")
    await bus.publish(first)
    await recorder.wait_for_count(1)

    await bus.publish(Event(EventType.START, source="overflow"))
    assert recorder._task is not None
    await recorder._task

    assert recorder.saturated is True
    assert recorder.running is False
    assert [record.source for record in recorder.records()] == ["first"]

    await bus.publish(Event(EventType.STOP, source="after-saturation"))
    assert recorder._queue.empty()
    with pytest.raises(EventRecorderCapacityError):
        await recorder.start()


def test_event_recorder_release_requires_acknowledgement_and_frees_capacity() -> None:
    bus = EventBus()
    recorder = EventRecorder(bus, max_records=2)
    first = Event(EventType.LOAD, source="first")
    second = Event(EventType.START, source="second")
    recorder._append(first)
    recorder._append(second)

    with pytest.raises(ValueError, match="acknowledged"):
        recorder.release([first.id])
    assert [record.id for record in recorder.records()] == [first.id, second.id]

    assert recorder.acknowledge([first.id]) == 1
    assert recorder.release([first.id]) == 1
    assert [record.id for record in recorder.records()] == [second.id]
    assert recorder.acknowledge([second.id]) == 1
    assert recorder.release([second.id]) == 1
    assert recorder.records() == ()

    third = Event(EventType.STOP, source="third")
    recorder._append(third)
    assert [record.id for record in recorder.records()] == [third.id]


@pytest.mark.asyncio
async def test_event_recorder_resumes_only_after_explicit_release_and_restart() -> None:
    bus = EventBus()
    recorder = EventRecorder(bus, max_records=1)
    await recorder.start()
    first = Event(EventType.LOAD, source="first")
    await bus.publish(first)
    await recorder.wait_for_count(1)

    await bus.publish(Event(EventType.START, source="overflow"))
    assert recorder._task is not None
    await recorder._task
    assert recorder.saturated is True

    assert recorder.acknowledge([first.id]) == 1
    assert recorder.release([first.id]) == 1
    assert recorder.saturated is False
    await recorder.start()

    third = Event(EventType.STOP, source="after-release")
    await bus.publish(third)
    await recorder.wait_for_count(1)
    await recorder.stop()
    assert [record.id for record in recorder.records()] == [third.id]


def test_event_recorder_release_is_atomic_for_mixed_acknowledgement_state() -> None:
    recorder = EventRecorder(EventBus(), max_records=2)
    first = Event(EventType.LOAD, source="first")
    second = Event(EventType.START, source="second")
    recorder._append(first)
    recorder._append(second)
    recorder.acknowledge([first.id])

    with pytest.raises(ValueError, match="acknowledged"):
        recorder.release([first.id, second.id])

    assert [record.id for record in recorder.records()] == [first.id, second.id]
    assert recorder.select(pending_only=True)[0].id == second.id


def test_event_recorder_rejects_overflow_without_evicting_records() -> None:
    bus = EventBus()
    recorder = EventRecorder(bus, max_records=2)
    first = Event(EventType.LOAD, source="a")
    second = Event(EventType.START, source="b")
    third = Event(EventType.STOP, source="c")
    recorder._append(first)
    recorder._append(second)

    with pytest.raises(EventRecorderCapacityError):
        recorder._append(third)

    records = recorder.snapshot().records
    assert len(records) == 2
    assert [record.source for record in records] == ["a", "b"]
    assert recorder.select(limit=1, newest_first=True)[0].source == "b"
    assert recorder.acknowledge([first.id]) == 1
    assert [record.source for record in recorder.select(pending_only=True)] == ["b"]


class RecorderProbe(Component):
    name = "RecorderProbe"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        yield Event(EventType.TICK, source=self.name, payload="record me")

    async def context(self) -> dict[str, Any]:
        return {"name": self.name}


@pytest.mark.asyncio
async def test_event_recorder_observes_scheduler_roundtrip() -> None:
    registry = Registry()
    bus = EventBus()
    dispatcher = Dispatcher(bus)
    lifecycle = LifecycleManager()
    lifecycle.register_handlers(dispatcher)
    recorder = EventRecorder(bus)
    scheduler = Scheduler(
        PriorityQueue(),
        dispatcher,
        bus,
        registry,
        context_interval=60.0,
    )
    component = RecorderProbe()
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)

    await recorder.start()
    scheduler_task = asyncio.create_task(scheduler.run())
    await proxy.start()
    await proxy.wait()
    await scheduler.shutdown()
    await scheduler_task
    await recorder.wait_for_count(4)
    await recorder.stop()

    event_types = [record.type for record in recorder.snapshot().records]

    assert "LOAD" in event_types
    assert "START" in event_types
    assert "TICK" in event_types
    assert "STOP" in event_types
