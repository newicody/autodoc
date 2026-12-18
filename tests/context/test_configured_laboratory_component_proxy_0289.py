from __future__ import annotations

import asyncio
import hashlib
from collections.abc import AsyncGenerator
from typing import Any

import pytest
from configobj import ConfigObj

from context.configured_laboratory_component_0289 import (
    DEFAULT_COMPONENTS_CONFIG,
    ConfiguredLaboratoryComponent,
)
from contracts.component import Component
from contracts.event import Event, EventType
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from runtime.component import ComponentProxy


class _CellRequesterComponent(Component):
    name = "component:test-laboratory-cell-requester"

    def __init__(self) -> None:
        self._cell_access: Any | None = None

    def bind_cell_access(self, access: Any) -> None:
        if self._cell_access is not None:
            raise RuntimeError("cell access is already bound")
        self._cell_access = access

    async def tick(self) -> AsyncGenerator[Event, Any]:
        await asyncio.Event().wait()
        yield Event(EventType.TICK, source=self.name)

    async def context(self) -> dict[str, Any]:
        return {"status": "ready"}

    async def request_laboratory_context(self) -> Event:
        if self._cell_access is None:
            raise RuntimeError("cell access is not bound")
        return await self._cell_access.request_cell(
            "component:laboratory-mathematics",
            {"kind": "laboratory.context.request"},
        )


@pytest.mark.asyncio
async def test_configured_laboratory_uses_component_proxy_cellular_memfd_path() -> None:
    registry = Registry()
    event_bus = EventBus()
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(event_bus),
        event_bus,
        registry,
        context_interval=60.0,
    )
    config_bytes = DEFAULT_COMPONENTS_CONFIG.read_bytes()
    config = ConfigObj(
        str(DEFAULT_COMPONENTS_CONFIG),
        encoding="utf-8",
        interpolation=False,
        list_values=True,
    )
    laboratory = ConfiguredLaboratoryComponent(
        "mathematics",
        configuration=config["laboratories"]["mathematics"],
        config_digest=hashlib.sha256(config_bytes).hexdigest(),
    )
    requester = _CellRequesterComponent()
    laboratory_proxy = ComponentProxy(laboratory, scheduler)
    requester_proxy = ComponentProxy(requester, scheduler)
    registry.register(laboratory_proxy.name, laboratory_proxy)
    registry.register(requester_proxy.name, requester_proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    try:
        await laboratory_proxy.start()
        await requester_proxy.start()

        response = await requester.request_laboratory_context()

        assert response.type is EventType.CELL_MESSAGE
        assert response.source == laboratory_proxy.name
        assert response.dest == requester_proxy.name
        assert response.payload["ok"] is True
        assert response.payload["context"]["laboratory_ref"] == (
            "laboratory:mathematics"
        )
        assert response.payload["context"]["execution_backend"] == (
            "not_configured"
        )
        # The proxy decodes and releases the JSON memfd envelope before
        # returning the Event; no separate binary result block is expected.
        assert response.data_handles == ()
        assert event_bus._memfd_deliveries == {}
    finally:
        await requester_proxy.stop()
        await laboratory_proxy.stop()
        await scheduler.shutdown()
        await scheduler_task
        event_bus.close()
