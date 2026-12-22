from __future__ import annotations

from typing import cast

import pytest

from contracts.component_hierarchy import ComponentResourceBudget
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from runtime.component import ComponentProxy


def _proxy(name: str) -> ComponentProxy:
    return cast(ComponentProxy, type("ProxyStub", (), {"name": name})())


def _scheduler(registry: Registry) -> Scheduler:
    event_bus = EventBus()
    return Scheduler(
        queue=PriorityQueue(),
        dispatcher=Dispatcher(event_bus),
        event_bus=event_bus,
        registry=registry,
    )


def test_scheduler_resolves_all_ancestor_resource_shares() -> None:
    registry = Registry()
    root = _proxy("component:missipy-root")
    integration = _proxy("component:git-exchange")
    local_process = _proxy("component:local-process")
    registry.register(
        root.name,
        root,
        resource_budget=ComponentResourceBudget(
            cpu_share=0.5,
            memory_share=0.8,
            io_share=0.6,
            pids_share=0.5,
        ),
    )
    registry.register(
        integration.name,
        integration,
        parent_component_ref=root.name,
        resource_budget=ComponentResourceBudget(
            cpu_share=0.4,
            memory_share=0.5,
            io_share=0.5,
            pids_share=0.5,
        ),
    )
    registry.register(
        local_process.name,
        local_process,
        parent_component_ref=integration.name,
        resource_budget=ComponentResourceBudget(
            cpu_share=0.25,
            memory_share=0.5,
            io_share=0.5,
            pids_share=0.5,
        ),
    )

    effective = _scheduler(registry).effective_component_resource_budget(
        local_process.name
    )

    assert effective.cpu_share == pytest.approx(0.05)
    assert effective.memory_share == pytest.approx(0.2)
    assert effective.io_share == pytest.approx(0.15)
    assert effective.pids_share == pytest.approx(0.125)


def test_scheduler_rejects_resource_budget_lookup_for_unknown_component() -> None:
    scheduler = _scheduler(Registry())

    with pytest.raises(KeyError, match="component:missing"):
        scheduler.effective_component_resource_budget("component:missing")
