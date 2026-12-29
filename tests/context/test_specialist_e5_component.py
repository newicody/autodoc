from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from types import SimpleNamespace
from typing import Any

import pytest

from context.sdf_component_models import (
    SDF_COMPONENT_MODEL,
    SPECIALIST_E5_COMPONENT_MODEL,
)
from context.sdf_research_specialist_component_0301 import (
    SDFResearchSpecialistComponent,
)
from context.specialist_e5_cell_client import SpecialistE5CellClient
from context.specialist_e5_component import (
    SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_KIND,
    SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_SCHEMA,
    SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_KIND,
    SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_SCHEMA,
    SPECIALIST_SDF_E5_COMPONENT_REF,
    SpecialistE5EmbeddingComponent,
    SpecialistE5Runtime,
    SpecialistE5RuntimeIdentity,
    build_configured_specialist_e5_component,
    build_specialist_e5_component,
)
from contracts.component import Component
from contracts.component_meta import ComponentMeta
from contracts.event import Event, EventType
from contracts.specialist_e5_profile import E5EmbeddingSpace, SpecialistE5Profile
from contracts.specialist_memory_space import SpecialistMemorySpace
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from runtime.component import ComponentProxy


def _profile(*, model_revision: str = "sha256:model-revision") -> SpecialistE5Profile:
    return SpecialistE5Profile(
        profile_ref="specialist-e5-profile:sdf-methods-v1",
        specialist_ref="specialist:sdf",
        instance_ref="e5-instance:sdf-methods-v1",
        memory_type="methods",
        embedding_space=E5EmbeddingSpace(
            embedding_space_ref="embedding-space:e5-small-v1",
            model_id="intfloat/multilingual-e5-small",
            model_revision=model_revision,
            tokenizer_id="intfloat/multilingual-e5-small",
            tokenizer_revision="sha256:tokenizer-revision",
            preprocessing_revision="missipy-e5-preprocess-v1",
            pooling="mean",
            dimension=384,
            normalized=True,
            query_prefix="query:",
            passage_prefix="passage:",
            max_sequence_length=128,
        ),
    )


def _space(profile: SpecialistE5Profile) -> SpecialistMemorySpace:
    return SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:sdf-personal",
        scope="personal",
        profile_refs=(profile.profile_ref,),
        owner_specialist_ref="specialist:sdf",
    )


def _identity(*, model_revision: str = "sha256:model-revision") -> SpecialistE5RuntimeIdentity:
    return SpecialistE5RuntimeIdentity(
        model_id="intfloat/multilingual-e5-small",
        model_revision=model_revision,
        tokenizer_id="intfloat/multilingual-e5-small",
        tokenizer_revision="sha256:tokenizer-revision",
        preprocessing_revision="missipy-e5-preprocess-v1",
        pooling="mean",
        dimension=384,
        normalized=True,
        query_prefix="query:",
        passage_prefix="passage:",
        max_sequence_length=128,
        distance_metric="cosine",
    )


class _Vector:
    def __init__(self) -> None:
        self.values = (1.0, *([0.0] * 383))
        self.dimension = len(self.values)
        self.normalized = True
        self.pooling = "mean"


class _Pipeline:
    def __init__(self) -> None:
        self.texts: list[str] = []

    async def embed_text(self, text: str) -> Any:
        self.texts.append(text)
        return SimpleNamespace(vector=_Vector())


@dataclass(frozen=True)
class _Snapshot:
    memory_space: SpecialistMemorySpace
    profiles: tuple[SpecialistE5Profile, ...]
    revision: Any
    provenance_refs: tuple[str, ...]


class _MemoryReader:
    def __init__(self, space: SpecialistMemorySpace, profile: SpecialistE5Profile) -> None:
        self.snapshot = _Snapshot(
            memory_space=space,
            profiles=(profile,),
            revision=SimpleNamespace(
                validation_status="accepted",
                evidence_refs=("evidence:sdf-memory-owner",),
            ),
            provenance_refs=("evidence:sdf-memory-owner",),
        )

    async def get_specialist_memory_space(self, memory_space_ref: str) -> Any:
        assert memory_space_ref == self.snapshot.memory_space.memory_space_ref
        return self.snapshot


class _AllowScope:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def authorize_memory_scope(self, **kwargs: Any) -> bool:
        self.calls.append(kwargs)
        return True


class _Caller(Component):
    name = "component:sdf-memory-caller"

    def __init__(self, space: SpecialistMemorySpace, profile: SpecialistE5Profile) -> None:
        self.space = space
        self.profile = profile
        self.cell_access: Any | None = None
        self.result = None
        self.identity_result = None
        self.specialist_ref = "specialist:sdf"

    def bind_cell_access(self, access: Any) -> None:
        self.cell_access = access

    async def request_runtime_identity(self) -> None:
        assert self.cell_access is not None
        response = await self.cell_access.request_cell(
            SPECIALIST_SDF_E5_COMPONENT_REF,
            {
                "kind": SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_KIND,
                "schema": SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_SCHEMA,
                "operation": "runtime_identity",
            },
            metadata={
                "request_purpose": "specialist_memory_profile_provisioning",
                "data_operation": "e5.specialist_memory.runtime_identity",
            },
        )
        self.identity_result = response.payload

    async def embed(self, *, role: str = "query") -> None:
        assert self.cell_access is not None
        self.result = await SpecialistE5CellClient(
            self.cell_access,
            component_ref=SPECIALIST_SDF_E5_COMPONENT_REF,
        ).embed_text(
            "relation durable",
            role=role,
            request_ref="qdrant-query:sdf-methods",
            memory_space=self.space,
            profile=self.profile,
            timeout=3.0,
        )

    async def initialize(self) -> None:
        return None

    async def tick(self):
        if False:
            yield Event(EventType.TICK, source=self.name)
        await asyncio.Event().wait()

    async def context(self):
        return {"component_ref": self.name}


def _scheduler() -> tuple[Scheduler, EventBus]:
    bus = EventBus()
    scheduler = Scheduler(
        queue=PriorityQueue(),
        dispatcher=Dispatcher(bus),
        event_bus=bus,
        registry=Registry(),
        context_interval=60.0,
    )
    return scheduler, bus


@pytest.mark.parametrize(
    ("role", "expected_text"),
    (
        ("query", "query: relation durable"),
        ("passage", "passage: relation durable"),
    ),
)
@pytest.mark.asyncio
async def test_specialist_e5_uses_cell_message_and_memfd_for_real_proxy_round_trip(
    role: str,
    expected_text: str,
) -> None:
    profile = _profile()
    space = _space(profile)
    pipeline = _Pipeline()
    authorizer = _AllowScope()
    component = SpecialistE5EmbeddingComponent(
        component_ref=SPECIALIST_SDF_E5_COMPONENT_REF,
        specialist_ref="specialist:sdf",
        runtime_factory=lambda: SpecialistE5Runtime(pipeline, _identity()),
        scope_authorizer=authorizer,
        memory_space_reader=_MemoryReader(space, profile),
    )
    caller = _Caller(space, profile)
    scheduler, bus = _scheduler()
    e5_proxy = ComponentProxy(component, scheduler)
    caller_proxy = ComponentProxy(caller, scheduler)
    scheduler.registry.register(e5_proxy.name, e5_proxy)
    scheduler.registry.register(caller_proxy.name, caller_proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    try:
        await e5_proxy.start()
        await caller_proxy.start()
        await asyncio.wait_for(caller.embed(role=role), timeout=3.0)

        assert caller.result is not None
        assert caller.result.values == (1.0, *([0.0] * 383))
        assert caller.result.dimension == 384
        assert pipeline.texts == [expected_text]
        assert authorizer.calls[0]["operation"] == "embed"
        assert authorizer.calls[0]["message_metadata"]["data_operation"] == (
            "e5.specialist_memory.embed"
        )
        assert e5_proxy.active_data_handles == ()
        assert caller_proxy.active_data_handles == ()
        assert bus._memfd_deliveries == {}
        context = await component.context()
        assert context["runtime_status"] == "loaded"
        assert context["completed_requests"] == 1
    finally:
        await caller_proxy.stop()
        await e5_proxy.stop()
        await scheduler.shutdown()
        await scheduler_task


def test_runtime_identity_rejects_a_profile_from_another_model_revision() -> None:
    profile = _profile(model_revision="sha256:other-model-revision")
    assert _identity().compatible_with(profile) is False


def test_e5_component_is_dedicated_to_its_declared_specialist() -> None:
    profile = _profile()
    space = _space(profile)
    component = SpecialistE5EmbeddingComponent(
        component_ref=SPECIALIST_SDF_E5_COMPONENT_REF,
        specialist_ref="specialist:sdf",
        runtime_factory=lambda: SpecialistE5Runtime(_Pipeline(), _identity()),
        scope_authorizer=_AllowScope(),
        memory_space_reader=_MemoryReader(space, profile),
    )

    assert component.name == "component:specialist-sdf-e5"
    assert component.specialist_ref == "specialist:sdf"


@pytest.mark.asyncio
async def test_runtime_identity_is_exposed_only_to_the_registered_owner_specialist(
) -> None:
    profile = _profile()
    space = _space(profile)
    component = SpecialistE5EmbeddingComponent(
        component_ref=SPECIALIST_SDF_E5_COMPONENT_REF,
        specialist_ref="specialist:sdf",
        runtime_factory=lambda: SpecialistE5Runtime(_Pipeline(), _identity()),
        scope_authorizer=_AllowScope(),
        memory_space_reader=_MemoryReader(space, profile),
    )
    caller = _Caller(space, profile)
    foreign = _Caller(space, profile)
    foreign.name = "component:foreign-specialist-caller"
    foreign.specialist_ref = "specialist:other"
    scheduler, _bus = _scheduler()
    e5_proxy = ComponentProxy(component, scheduler)
    caller_proxy = ComponentProxy(caller, scheduler)
    foreign_proxy = ComponentProxy(foreign, scheduler)
    scheduler.registry.register(e5_proxy.name, e5_proxy)
    scheduler.registry.register(caller_proxy.name, caller_proxy)
    scheduler.registry.register(foreign_proxy.name, foreign_proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    try:
        await e5_proxy.start()
        await caller_proxy.start()
        await foreign_proxy.start()

        await asyncio.wait_for(caller.request_runtime_identity(), timeout=3.0)
        assert caller.identity_result is not None
        assert caller.identity_result["kind"] == (
            SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_KIND
        )
        assert caller.identity_result["schema"] == (
            SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_SCHEMA
        )
        assert caller.identity_result["specialist_ref"] == "specialist:sdf"
        assert caller.identity_result["runtime_identity"] == _identity().to_mapping()
        assert caller_proxy.active_data_handles == ()

        await asyncio.wait_for(foreign.request_runtime_identity(), timeout=3.0)
        assert foreign.identity_result["error"] == "component_cell_message_failed"
        assert foreign_proxy.active_data_handles == ()
    finally:
        await foreign_proxy.stop()
        await caller_proxy.stop()
        await e5_proxy.stop()
        await scheduler.shutdown()
        await scheduler_task


def test_sdf_and_e5_use_independent_generative_models_without_inheritance() -> None:
    sdf_class = SDFResearchSpecialistComponent
    e5_class = SpecialistE5EmbeddingComponent

    assert type(sdf_class) is ComponentMeta
    assert type(e5_class) is ComponentMeta
    assert sdf_class.__component_model_spec__ is SDF_COMPONENT_MODEL
    assert e5_class.__component_model_spec__ is SPECIALIST_E5_COMPONENT_MODEL
    assert getattr(e5_class, "__component_model_parent_spec__", None) is None
    assert SPECIALIST_E5_COMPONENT_MODEL.parent_model_ref is None
    assert SPECIALIST_E5_COMPONENT_MODEL.parent_model_version is None
    assert not issubclass(e5_class, sdf_class)
    assert e5_class.__resolved_component_properties__ == ()
    assert (
        "capability:inference.embedding"
        in SPECIALIST_E5_COMPONENT_MODEL.capability_refs
    )

    wrong_parent = replace(
        SDF_COMPONENT_MODEL,
        model_ref="model:missipy.specialist.unrelated",
    )
    with pytest.raises(TypeError, match="explicit model parent"):
        class InvalidSDFE5(Component, metaclass=ComponentMeta):
            __component_model_spec__ = SPECIALIST_E5_COMPONENT_MODEL
            __component_model_parent_spec__ = wrong_parent


def test_each_specialist_gets_a_distinct_e5_identity_using_the_standard_model() -> None:
    application_configuration = SimpleNamespace(
        manual_runtime_settings=SimpleNamespace(model_ref="model:e5"),
        language_models={"e5": {"ref": "model:e5"}},
    )
    runtime_factory = lambda: SpecialistE5Runtime(_Pipeline(), _identity())

    sdf_e5 = build_specialist_e5_component(
        application_configuration,
        component_ref="component:specialist-sdf-e5",
        specialist_ref="specialist:sdf",
        runtime_factory=runtime_factory,
        scope_authorizer=_AllowScope(),
    )
    future_e5 = build_specialist_e5_component(
        application_configuration,
        component_ref="component:specialist-future-e5",
        specialist_ref="specialist:future",
        runtime_factory=runtime_factory,
        scope_authorizer=_AllowScope(),
    )

    assert sdf_e5 is not future_e5
    assert sdf_e5.name == "component:specialist-sdf-e5"
    assert future_e5.name == "component:specialist-future-e5"
    assert sdf_e5.specialist_ref == "specialist:sdf"
    assert future_e5.specialist_ref == "specialist:future"
    assert type(sdf_e5) is type(future_e5) is SpecialistE5EmbeddingComponent
    assert (
        type(sdf_e5).__component_model_spec__
        is type(future_e5).__component_model_spec__
        is SPECIALIST_E5_COMPONENT_MODEL
    )


def test_configured_specialist_e5_builder_uses_each_stable_ini_identity() -> None:
    application_configuration = SimpleNamespace(
        components={
            "specialists": {
                "sdf": {
                    "ref": "specialist:sdf",
                    "component_ref": "component:sdf-research-specialist",
                    "e5_component_ref": "component:sdf-e5-stable",
                },
                "future": {
                    "ref": "specialist:future",
                    "component_ref": "component:future-specialist",
                    "e5_component_ref": "component:future-e5-stable",
                },
            }
        },
        manual_runtime_settings=SimpleNamespace(model_ref="model:e5"),
        language_models={"e5": {"ref": "model:e5"}},
    )
    runtime_factory = lambda: SpecialistE5Runtime(_Pipeline(), _identity())

    sdf_component = build_configured_specialist_e5_component(
        application_configuration,
        specialist_key="sdf",
        runtime_factory=runtime_factory,
        scope_authorizer=_AllowScope(),
    )
    future_component = build_configured_specialist_e5_component(
        application_configuration,
        specialist_key="future",
        runtime_factory=runtime_factory,
        scope_authorizer=_AllowScope(),
    )

    assert sdf_component.name == "component:sdf-e5-stable"
    assert sdf_component.specialist_ref == "specialist:sdf"
    assert future_component.name == "component:future-e5-stable"
    assert future_component.specialist_ref == "specialist:future"
    assert sdf_component is not future_component
    assert type(sdf_component) is type(future_component) is SpecialistE5EmbeddingComponent
    assert (
        type(sdf_component).__component_model_spec__
        is type(future_component).__component_model_spec__
        is SPECIALIST_E5_COMPONENT_MODEL
    )


def test_configured_specialist_e5_builder_rejects_reused_e5_identity() -> None:
    application_configuration = SimpleNamespace(
        components={
            "specialists": {
                "sdf": {
                    "ref": "specialist:sdf",
                    "component_ref": "component:sdf-research-specialist",
                    "e5_component_ref": "component:shared-e5",
                },
                "future": {
                    "ref": "specialist:future",
                    "component_ref": "component:future-specialist",
                    "e5_component_ref": "component:shared-e5",
                },
            }
        },
        manual_runtime_settings=SimpleNamespace(model_ref="model:e5"),
        language_models={"e5": {"ref": "model:e5"}},
    )

    with pytest.raises(ValueError, match="E5 component identity collides"):
        build_configured_specialist_e5_component(
            application_configuration,
            specialist_key="sdf",
            runtime_factory=lambda: SpecialistE5Runtime(_Pipeline(), _identity()),
            scope_authorizer=_AllowScope(),
        )
