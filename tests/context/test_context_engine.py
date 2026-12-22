from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from typing import Any, cast

import pytest

from context.collector import ContextCollector
from context.engine import ContextEngine
from contracts.component import Component
from contracts.context import GlobalContextSnapshot
from contracts.event import Event, EventType
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from runtime.component import ComponentProxy


class ContextComponent(Component):
    name = "Ctx"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        yield Event(EventType.TICK, source=self.name)

    async def context(self) -> dict[str, Any]:
        return {"status": "ok", "load": 1}


@pytest.mark.asyncio
async def test_context_engine_uses_event_path_for_snapshot() -> None:
    registry = Registry()
    bus = EventBus()
    dispatcher = Dispatcher(bus)
    scheduler = Scheduler(PriorityQueue(), dispatcher, bus, registry, context_interval=60.0)

    proxy = ComponentProxy(ContextComponent(), scheduler)
    registry.register(proxy.name, proxy)
    replies = bus.subscribe(EventType.CONTEXT_REPLY)

    scheduler_task = asyncio.create_task(scheduler.run())
    try:
        engine = ContextEngine(registry, scheduler, bus)
        snapshot = cast(GlobalContextSnapshot, await engine.execute_tick())
        reply_event = await asyncio.wait_for(replies.get(), timeout=1.0)

        assert "Ctx" in snapshot.components
        assert snapshot.components["Ctx"]["proxy_state"] == "RUNNING"
        assert snapshot.components["Ctx"]["component"]["status"] == "ok"
        assert reply_event.type == EventType.CONTEXT_REPLY
        assert reply_event.source == "Ctx"
        assert engine.last_inference_context is not None
        assert engine.last_inference_context.features["component_count"] == 1
    finally:
        await scheduler.shutdown()
        await scheduler_task


class SecondContextComponent(Component):
    name = "Ctx2"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        yield Event(EventType.TICK, source=self.name)

    async def context(self) -> dict[str, Any]:
        return {"status": "ready", "load": 2}


@pytest.mark.asyncio
async def test_context_collector_broadcasts_once_and_correlates_each_reply() -> None:
    registry = Registry()
    bus = EventBus()
    dispatcher = Dispatcher(bus)
    scheduler = Scheduler(PriorityQueue(), dispatcher, bus, registry, context_interval=60.0)
    first = ComponentProxy(ContextComponent(), scheduler)
    second = ComponentProxy(SecondContextComponent(), scheduler)
    registry.register(first.name, first)
    registry.register(second.name, second)
    observed = bus.subscribe(EventType.CONTEXT_REPLY)

    scheduler_task = asyncio.create_task(scheduler.run())
    try:
        collector = cast(ContextCollector, scheduler.context_engine.collector)
        contexts = await collector.collect()
        replies = [await asyncio.wait_for(observed.get(), timeout=1.0) for _ in range(2)]

        assert set(contexts) == {"Ctx", "Ctx2"}
        assert cast(dict[str, object], contexts["Ctx"]["component"])["status"] == "ok"
        assert cast(dict[str, object], contexts["Ctx2"]["component"])["status"] == "ready"
        assert len({reply.correlation_id for reply in replies}) == 1
        assert {reply.source for reply in replies} == {"Ctx", "Ctx2"}
    finally:
        await scheduler.shutdown()
        await scheduler_task


@pytest.mark.asyncio
async def test_context_collector_can_address_one_component() -> None:
    registry = Registry()
    bus = EventBus()
    dispatcher = Dispatcher(bus)
    scheduler = Scheduler(PriorityQueue(), dispatcher, bus, registry, context_interval=60.0)
    first = ComponentProxy(ContextComponent(), scheduler)
    second = ComponentProxy(SecondContextComponent(), scheduler)
    registry.register(first.name, first)
    registry.register(second.name, second)

    scheduler_task = asyncio.create_task(scheduler.run())
    try:
        collector = cast(ContextCollector, scheduler.context_engine.collector)
        contexts = await collector.collect("Ctx2")
        assert set(contexts) == {"Ctx2"}
        assert cast(dict[str, object], contexts["Ctx2"]["component"])["status"] == "ready"
    finally:
        await scheduler.shutdown()
        await scheduler_task
