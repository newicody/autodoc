from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Mapping
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from context.autonomous_scheduler_openrc_service_0289 import (
    build_autonomous_scheduler,
)
from context.context_revision_sql_authority_0287 import (
    CONTEXT_REVISION_SCHEMA,
    ContextAuthorityObject,
    ContextRevision,
)
from context.love_postgresql_authority_binding_0287 import (
    LovePostgreSqlAuthorityBinding,
)
from context.love_postgresql_authority_component_0287 import (
    LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF,
    LovePostgreSqlAuthorityComponent,
)
from context.postgresql_cell_client_0287 import (
    _specialist_memory_space_objects,
    _specialist_memory_space_revision,
    _specialist_memory_space_revision_refs,
)
from context.specialist_memory_qdrant_component import (
    SPECIALIST_MEMORY_QDRANT_COMPONENT_REF,
    SpecialistMemoryQdrantComponent,
)
from contracts.component import Component
from contracts.event import Event, EventType
from contracts.specialist_e5_profile import E5EmbeddingSpace, SpecialistE5Profile
from contracts.specialist_memory_space import SpecialistMemorySpace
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
    model_ref = "model:multilingual-e5-small"
    model_dir = root / ".var" / "test-models" / "multilingual-e5-small"
    e5_model = {
        "ref": model_ref,
        "task": "embedding",
        "enabled": True,
        "model_id": "intfloat/multilingual-e5-small",
        "tokenizer_id": "intfloat/multilingual-e5-small",
        "preprocessing_revision": "missipy-e5-preprocess-v1",
        "pooling": "mean",
        "qdrant_distance": "cosine",
        "dimension": 384,
        "max_sequence_length": 128,
        "normalized": True,
        "query_prefix": "query:",
        "passage_prefix": "passage:",
        "device": "CPU",
        "tokenizer": "transformers.multilingual-e5-small",
    }
    return SimpleNamespace(
        scheduler=SimpleNamespace(poll_interval_seconds=60.0),
        paths={
            "repository_root": str(root),
            "controlfs_root": str(root / ".var" / "controlfs"),
        },
        components={"laboratories": {item: {} for item in laboratory_ids}},
        components_digest="test-components-digest",
        config_root=root / "config",
        language_models={"multilingual_e5_small": e5_model},
        manual_runtime_settings=SimpleNamespace(
            model_ref=model_ref,
            openvino=SimpleNamespace(
                model_dir=str(model_dir),
                model_xml=str(model_dir / "openvino_model.xml"),
                device="CPU",
                dimension=384,
                query_prefix="query:",
                passage_prefix="passage:",
            ),
        ),
    )


class _SpecialistIdentityComponent(Component):
    def __init__(self, name: str, specialist_ref: str | None) -> None:
        self.name = name
        self.specialist_ref = specialist_ref

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)
        await asyncio.Event().wait()

    async def context(self) -> dict[str, Any]:
        return {"component_ref": self.name}


class _MemoryObjectStore:
    def __init__(self, objects: tuple[ContextAuthorityObject, ...]) -> None:
        self._objects = {item.object_ref: item for item in objects}

    def get_object(self, object_ref: str) -> ContextAuthorityObject | None:
        return self._objects.get(object_ref)


def _specialist_memory_fixture() -> tuple[
    SpecialistMemorySpace,
    SpecialistE5Profile,
    tuple[ContextAuthorityObject, ...],
    Any,
]:
    embedding_space = E5EmbeddingSpace(
        embedding_space_ref="embedding-space:sdf-authority-test-v1",
        model_id="intfloat/multilingual-e5-small",
        model_revision="sha256:" + "a" * 64,
        tokenizer_id="intfloat/multilingual-e5-small",
        tokenizer_revision="sha256:" + "b" * 64,
        preprocessing_revision="missipy-e5-preprocess-v1",
        pooling="mean",
        dimension=384,
        normalized=True,
        query_prefix="query:",
        passage_prefix="passage:",
        max_sequence_length=128,
        distance_metric="cosine",
    )
    profile = SpecialistE5Profile(
        profile_ref="specialist-e5-profile:sdf-authority-test-methods-v1",
        specialist_ref="specialist:sdf",
        instance_ref="e5-instance:sdf-authority-test-methods-v1",
        memory_type="methods",
        embedding_space=embedding_space,
    )
    memory_space = SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:sdf-authority-test-v1",
        scope="personal",
        profile_refs=(profile.profile_ref,),
        owner_specialist_ref="specialist:sdf",
    )
    objects = _specialist_memory_space_objects(memory_space, (profile,))
    context_ref, revision_ref = _specialist_memory_space_revision_refs(
        memory_space.memory_space_ref
    )
    revision = _specialist_memory_space_revision(
        memory_space,
        objects,
        context_ref=context_ref,
        revision_ref=revision_ref,
        created_at="2026-12-23T06:00:00Z",
        provenance_refs=("evidence:sdf-memory-authority-test",),
    )
    return memory_space, profile, objects, revision


def _postgres_component_with_registered_specialists() -> tuple[
    LovePostgreSqlAuthorityComponent,
    str,
    str,
]:
    binding, _probe = _binding()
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
    authority_proxy = ComponentProxy(component, scheduler)
    registry.register(authority_proxy.name, authority_proxy)

    sdf_root = _SpecialistIdentityComponent(
        "component:sdf-memory-owner",
        "specialist:sdf",
    )
    sdf_proxy = ComponentProxy(sdf_root, scheduler)
    registry.register(sdf_proxy.name, sdf_proxy)

    sdf_writer = _SpecialistIdentityComponent(
        "component:sdf-memory-writer",
        None,
    )
    sdf_writer_proxy = ComponentProxy(sdf_writer, scheduler)
    registry.register(
        sdf_writer_proxy.name,
        sdf_writer_proxy,
        parent_component_ref=sdf_proxy.name,
    )

    other_root = _SpecialistIdentityComponent(
        "component:other-memory-owner",
        "specialist:other",
    )
    other_proxy = ComponentProxy(other_root, scheduler)
    registry.register(other_proxy.name, other_proxy)

    other_writer = _SpecialistIdentityComponent(
        "component:other-memory-writer",
        None,
    )
    other_writer_proxy = ComponentProxy(other_writer, scheduler)
    registry.register(
        other_writer_proxy.name,
        other_writer_proxy,
        parent_component_ref=other_proxy.name,
    )
    return component, sdf_writer_proxy.name, other_writer_proxy.name


def _binding() -> tuple[LovePostgreSqlAuthorityBinding, _CloseProbe]:
    probe = _CloseProbe()
    binding = LovePostgreSqlAuthorityBinding(
        authority_store=probe,  # type: ignore[arg-type]
        shared_adapter_port=object(),  # type: ignore[arg-type]
        receipt=SimpleNamespace(sql_authority_ref="sql-authority:test"),  # type: ignore[arg-type]
    )
    return binding, probe


def test_postgresql_authority_enforces_memory_object_and_manifest_ownership() -> None:
    component, sdf_writer_ref, other_writer_ref = (
        _postgres_component_with_registered_specialists()
    )
    memory_space, _profile, objects, revision = _specialist_memory_fixture()
    store = _MemoryObjectStore(objects)
    sdf_event = Event(
        type=EventType.CELL_MESSAGE,
        source=sdf_writer_ref,
        dest=LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF,
        payload={},
    )
    other_event = Event(
        type=EventType.CELL_MESSAGE,
        source=other_writer_ref,
        dest=LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF,
        payload={},
    )

    for item in objects:
        component._authorize_specialist_memory_write(
            sdf_event,
            "context.object.put",
            item.to_mapping(),
        )
    component._authorize_specialist_memory_write(
        sdf_event,
        "context.revision.put",
        revision.to_mapping(),
    )
    component._verify_specialist_memory_revision(revision, store)
    component._verify_specialist_memory_revision(
        ContextRevision(
            schema=CONTEXT_REVISION_SCHEMA,
            revision_ref="context-revision:general-context-v1",
            context_ref="context:general-context",
            parent_revision_refs=(),
            memberships=(),
            validation_status="proposed",
            significance="material",
            created_at="2026-12-23T06:00:00Z",
        ),
        store,
    )

    with pytest.raises(PermissionError, match="not a child"):
        component._authorize_specialist_memory_write(
            other_event,
            "context.object.put",
            objects[0].to_mapping(),
        )
    with pytest.raises(PermissionError, match="not a child"):
        component._authorize_specialist_memory_write(
            other_event,
            "context.revision.put",
            revision.to_mapping(),
        )

    assert memory_space.owner_specialist_ref == "specialist:sdf"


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
