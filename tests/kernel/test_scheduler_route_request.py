from __future__ import annotations

import asyncio

import pytest

from contracts.event import Event, EventType, Request
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler


@pytest.mark.asyncio
async def test_scheduler_retains_route_request_after_normal_policy_and_dispatch():
    event_bus = EventBus()
    scheduler = Scheduler(
        queue=PriorityQueue(),
        dispatcher=Dispatcher(event_bus),
        event_bus=event_bus,
        registry=Registry(),
    )
    reply = asyncio.get_running_loop().create_future()
    event = Event(
        type=EventType.SCHEDULER_ROUTE_REQUEST,
        source="git-exchange.copilot-refined",
        dest="scheduler",
        payload={"role": "copilot_refined", "payload": {"request": "refined"}},
        correlation_id="artifact-cycle-17-2",
        request=Request(reply=reply),
    )
    task = asyncio.create_task(scheduler.run())
    try:
        for _ in range(100):
            if scheduler.running:
                break
            await asyncio.sleep(0)
        await scheduler.emit(event)
        result = await asyncio.wait_for(reply, timeout=1)
        assert result["received"] is True
        assert scheduler.received_route_requests["artifact-cycle-17-2"] is event
    finally:
        if scheduler.running:
            await scheduler.shutdown()
        await asyncio.wait_for(task, timeout=1)
