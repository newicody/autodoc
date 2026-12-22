from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace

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
from context.specialist_memory_qdrant_component import (
    SPECIALIST_MEMORY_QDRANT_COMPONENT_REF,
    SpecialistMemoryQdrantComponent,
)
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


def _application_configuration() -> SimpleNamespace:
    root = Path(__file__).resolve().parents[2]
    laboratory_ids = (
        "mechanical-analytical",
        "physics",
        "technical-drawing",
        "mathematics",
        "rendering-production",
        "drawing",
        "video",
        "schematics",
        "music",
    )
    return SimpleNamespace(
        scheduler=SimpleNamespace(poll_interval_seconds=60.0),
        paths={
            "repository_root": str(root),
            "controlfs_root": str(root / ".var" / "controlfs"),
        },
        components={"laboratories": {item: {} for item in laboratory_ids}},
        components_digest="test-components-digest",
        config_root=root / "config",
    )


def _binding() -> tuple[LovePostgreSqlAuthorityBinding, _CloseProbe]:
    probe = _CloseProbe()
    binding = LovePostgreSqlAuthorityBinding(
        authority_store=probe,  # type: ignore[arg-type]
        shared_adapter_port=object(),  # type: ignore[arg-type]
        receipt=SimpleNamespace(sql_authority_ref="sql-authority:test"),  # type: ignore[arg-type]
    )
    return binding, probe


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
    await proxy.start()
    try:
        assert proxy._tick_task is not None
        assert component.binding is binding
        assert (await component.context())["status"] == "ready"
        assert close_probe.close_count == 0
    finally:
        await proxy.stop()

    assert binding.closed
    assert close_probe.close_count == 1
    assert proxy.state.name == "STOPPED"


@pytest.mark.asyncio
async def test_postgresql_component_is_registered_by_canonical_scheduler_builder() -> None:
    binding, close_probe = _binding()
    component = LovePostgreSqlAuthorityComponent(lambda: binding)
    scheduler = build_autonomous_scheduler(
        postgresql_component=component,
        application_configuration=_application_configuration(),
    )
    proxy = scheduler.registry.get(LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF)

    assert isinstance(proxy, ComponentProxy)
    assert proxy._real is component
    assert scheduler.dispatcher.event_bus is scheduler.event_bus
    assert scheduler.registry.get(LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF) is proxy

    await proxy.start()
    try:
        assert proxy._tick_task is not None
        assert component.binding is binding
    finally:
        await proxy.stop()

    assert close_probe.close_count == 1


def test_canonical_scheduler_registers_optional_shared_qdrant_component() -> None:
    class _AllowMemoryScope:
        def authorize_memory_scope(
            self,
            *,
            caller_component_ref: str,
            operation: str,
            memory_metadata: Mapping[str, str],
            memory_access_context: Mapping[str, object],
            message_metadata: Mapping[str, object],
        ) -> bool:
            return True

    component = SpecialistMemoryQdrantComponent(
        lambda: None,  # type: ignore[arg-type]
        embedding_space_ref="embedding-space:e5-small-v1",
        scope_authorizer=_AllowMemoryScope(),
    )

    scheduler = build_autonomous_scheduler(
        specialist_memory_qdrant_component=component,
        application_configuration=_application_configuration(),
    )
    proxy = scheduler.registry.get(SPECIALIST_MEMORY_QDRANT_COMPONENT_REF)

    assert isinstance(proxy, ComponentProxy)
    assert proxy._real is component
    assert scheduler.dispatcher.event_bus is scheduler.event_bus
    assert SPECIALIST_MEMORY_QDRANT_COMPONENT_REF in scheduler.registry.all()


def test_canonical_scheduler_does_not_require_postgresql_component() -> None:
    scheduler = build_autonomous_scheduler(
        application_configuration=_application_configuration(),
    )

    assert LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF not in scheduler.registry.all()
    assert SPECIALIST_MEMORY_QDRANT_COMPONENT_REF not in scheduler.registry.all()
