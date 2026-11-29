from __future__ import annotations

import asyncio

import pytest

from contracts.event import Event, EventType, Request
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler


class ComponentContext:
    async def context(self) -> dict[str, object]:
        return {"availability": "available", "revision": 3}


@pytest.mark.asyncio
async def test_scheduler_routes_correlated_context_request_to_registered_component() -> None:
    event_bus = EventBus()
    registry = Registry()
    registry.register("component:alpha", ComponentContext())  # type: ignore[arg-type]
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(event_bus),
        event_bus,
        registry,
        context_interval=3600,
    )
    reply: asyncio.Future[object] = asyncio.get_running_loop().create_future()
    await scheduler.emit(
        Event(
            EventType.CONTEXT_REQUEST,
            source="context.collector",
            dest="component:alpha",
            request=Request(reply=reply, timeout=1.0),
        )
    )

    runner = asyncio.create_task(scheduler.run())
    try:
        result = await asyncio.wait_for(reply, timeout=1.0)
        assert result == {
            "ok": True,
            "context": {"availability": "available", "revision": 3},
        }
    finally:
        await scheduler.shutdown()
        await asyncio.wait_for(runner, timeout=1.0)


@pytest.mark.asyncio
async def test_scheduler_returns_component_local_context_failure_without_fabricating_state() -> None:
    class FailingComponent:
        async def context(self) -> dict[str, object]:
            raise RuntimeError("private component detail")

    event_bus = EventBus()
    registry = Registry()
    registry.register("component:broken", FailingComponent())  # type: ignore[arg-type]
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(event_bus),
        event_bus,
        registry,
        context_interval=3600,
    )
    reply: asyncio.Future[object] = asyncio.get_running_loop().create_future()
    await scheduler.emit(
        Event(
            EventType.CONTEXT_REQUEST,
            source="context.collector",
            dest="component:broken",
            request=Request(reply=reply, timeout=1.0),
        )
    )

    runner = asyncio.create_task(scheduler.run())
    try:
        result = await asyncio.wait_for(reply, timeout=1.0)
        assert result == {
            "ok": False,
            "error": "component_context_failed",
            "component": "component:broken",
            "error_type": "RuntimeError",
        }
    finally:
        await scheduler.shutdown()
        await asyncio.wait_for(runner, timeout=1.0)
