from __future__ import annotations

import asyncio

import pytest

from contracts.event import (
    SCHEDULER_CLOCK_TICK_SCHEMA,
    SCHEDULER_CLOCK_TICK_SOURCE,
    Event,
    EventType,
)
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler


class ClockTickHandler:
    def __init__(self, scheduler: Scheduler) -> None:
        self.scheduler = scheduler
        self.calls = 0
        self.active = 0
        self.max_active = 0
        self.queue_depths: list[int] = []

    async def handle(self, event: Event) -> dict[str, int]:
        assert event.type is EventType.TICK
        assert event.source == SCHEDULER_CLOCK_TICK_SOURCE
        assert event.dest == "scheduler"
        assert event.payload == {"schema": SCHEDULER_CLOCK_TICK_SCHEMA}
        assert event.correlation_id
        assert event.request is not None
        assert event.request.reply is not None
        assert not event.request.reply.cancelled()

        self.active += 1
        self.max_active = max(self.max_active, self.active)
        self.queue_depths.append(self.scheduler.queue.qsize())
        try:
            await asyncio.sleep(0.02)
            self.calls += 1
            return {"tick": self.calls}
        finally:
            self.active -= 1


@pytest.mark.asyncio
async def test_clock_dispatches_correlated_ticks_without_overlap() -> None:
    event_bus = EventBus()
    dispatcher = Dispatcher(event_bus)
    scheduler = Scheduler(
        queue=PriorityQueue(),
        dispatcher=dispatcher,
        event_bus=event_bus,
        registry=Registry(),
        context_interval=0.005,
        cellular_producers_enabled=False,
    )
    handler = ClockTickHandler(scheduler)
    dispatcher.register(EventType.TICK, handler)

    scheduler_task = asyncio.create_task(scheduler.run())
    try:
        for _ in range(500):
            if handler.calls >= 3:
                break
            await asyncio.sleep(0.005)

        assert handler.calls >= 3
        assert handler.max_active == 1
        assert handler.queue_depths == [0] * len(handler.queue_depths)
    finally:
        if scheduler.running:
            await scheduler.shutdown()
        await asyncio.wait_for(scheduler_task, timeout=1)


@pytest.mark.asyncio
async def test_scheduler_does_not_emit_clock_tick_without_registered_consumer() -> None:
    event_bus = EventBus()
    observed_ticks = event_bus.subscribe(EventType.TICK)
    scheduler = Scheduler(
        queue=PriorityQueue(),
        dispatcher=Dispatcher(event_bus),
        event_bus=event_bus,
        registry=Registry(),
        context_interval=0.005,
        cellular_producers_enabled=False,
    )

    scheduler_task = asyncio.create_task(scheduler.run())
    try:
        for _ in range(5):
            await asyncio.sleep(0.01)
        assert observed_ticks.empty()
    finally:
        if scheduler.running:
            await scheduler.shutdown()
        await asyncio.wait_for(scheduler_task, timeout=1)
        event_bus.unsubscribe(observed_ticks, EventType.TICK)
