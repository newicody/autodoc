from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from types import SimpleNamespace
from typing import Any

import pytest

from context.autonomous_scheduler_openrc_service_0289 import (
    build_autonomous_scheduler,
)
from context.love_postgresql_authority_binding_0287 import (
    LovePostgreSqlAuthorityBinding,
)
from context.love_postgresql_authority_component_0287 import (
    LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF,
    LovePostgreSqlAuthorityComponent,
)
from contracts.component import Component
from contracts.event import Event, EventType
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from runtime.component import ComponentProxy


class _CloseProbe:
    def __init__(self) -> None:
        self.close_count = 0

    def close(self) -> None:
        self.close_count += 1


def _binding() -> tuple[LovePostgreSqlAuthorityBinding, _CloseProbe]:
    probe = _CloseProbe()
    binding = LovePostgreSqlAuthorityBinding(
        authority_store=probe,  # type: ignore[arg-type]
        shared_adapter_port=object(),  # type: ignore[arg-type]
        receipt=SimpleNamespace(sql_authority_ref="sql-authority:test"),  # type: ignore[arg-type]
    )
    return binding, probe


class _NoopComponent(Component):
    name = "component:postgresql-test-sibling"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)

    async def context(self) -> dict[str, Any]:
        return {}


@pytest.mark.asyncio
async def test_postgresql_component_owns_binding_until_proxy_finalization() -> None:
    binding, close_probe = _binding()
    component = LovePostgreSqlAuthorityComponent(lambda: binding)
    bus = EventBus()
    registry = Registry()
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(bus),
        bus,
        registry,
        context_interval=60.0,
    )
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)
    running = asyncio.create_task(scheduler.run())

    try:
        async with asyncio.timeout(2.0):
            while proxy._tick_task is None:
                await asyncio.sleep(0)
        assert component.binding is binding
        assert (await component.context())["status"] == "ready"
        assert close_probe.close_count == 0
    finally:
        await scheduler.shutdown()
        await running

    assert binding.closed
    assert close_probe.close_count == 1
    assert proxy.state.name == "STOPPED"


@pytest.mark.asyncio
async def test_postgresql_component_is_registered_by_canonical_scheduler_builder() -> None:
    binding, close_probe = _binding()
    component = LovePostgreSqlAuthorityComponent(lambda: binding)
    scheduler = build_autonomous_scheduler(postgresql_component=component)
    proxy = scheduler.registry.get(LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF)

    assert isinstance(proxy, ComponentProxy)
    assert proxy._real is component
    assert scheduler.dispatcher.event_bus is scheduler.event_bus
    assert scheduler.registry.get(LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF) is proxy

    running = asyncio.create_task(scheduler.run())
    try:
        async with asyncio.timeout(2.0):
            while proxy._tick_task is None:
                await asyncio.sleep(0)
        assert component.binding is binding
    finally:
        await scheduler.shutdown()
        await running

    assert close_probe.close_count == 1


def test_canonical_scheduler_does_not_require_postgresql_component() -> None:
    scheduler = build_autonomous_scheduler()

    assert LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF not in scheduler.registry.all()
