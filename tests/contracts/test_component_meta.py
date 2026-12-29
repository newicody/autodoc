from __future__ import annotations

import inspect
from abc import ABCMeta
from collections.abc import AsyncGenerator
from typing import Any

import pytest

from contracts.component import Component
from contracts.component_meta import (
    COMPONENT_META_ROOT_SPEC,
    ComponentMeta,
    ComponentMetaclassSpec,
    ComponentMetaFactoryMeta,
)
from contracts.event import Event, EventType


def _service_spec() -> ComponentMetaclassSpec:
    return ComponentMetaclassSpec(
        metaclass_ref="missipy.component.meta.service",
        version=1,
        parent_metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Service component family.",
    )


def test_component_uses_abc_compatible_root_metaclass() -> None:
    assert type(Component) is ComponentMeta
    assert issubclass(ComponentMeta, ABCMeta)
    assert isinstance(ComponentMeta, ComponentMetaFactoryMeta)
    assert inspect.isabstract(Component)


def test_metaclass_spec_is_immutable_and_has_a_stable_digest() -> None:
    first = _service_spec()
    second = _service_spec()

    assert first == second
    assert first.digest == second.digest
    assert first.digest.startswith("sha256:")
    with pytest.raises((AttributeError, TypeError)):
        first.version = 2  # type: ignore[misc]


def test_generated_metaclass_can_create_a_concrete_component() -> None:
    service_meta = ComponentMeta.derive(
        name="ServiceMeta",
        specification=_service_spec(),
    )

    class ExampleService(Component, metaclass=service_meta):
        name = "component:example-service"

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {"status": "ready"}

    instance = ExampleService()

    assert issubclass(service_meta, ComponentMeta)
    assert type(ExampleService) is service_meta
    assert isinstance(instance, Component)
    assert instance.name == "component:example-service"
    assert service_meta.__component_metaclass_spec__ == _service_spec()


def test_metaclass_derivation_is_recursively_available_from_generated_parent() -> None:
    service_meta = ComponentMeta.derive(
        name="ServiceMeta",
        specification=_service_spec(),
    )
    specialist_spec = ComponentMetaclassSpec(
        metaclass_ref="missipy.component.meta.service.specialist",
        version=1,
        parent_metaclass_ref=_service_spec().metaclass_ref,
        purpose="Specialized service component family.",
    )

    specialist_meta = service_meta.derive(
        name="SpecializedServiceMeta",
        specification=specialist_spec,
    )

    assert issubclass(specialist_meta, service_meta)
    assert specialist_meta.__component_metaclass_spec__ == specialist_spec
    assert specialist_meta.__component_metaclass_spec__.digest.startswith("sha256:")


def test_metaclass_generation_rejects_wrong_parent_and_multiple_bases() -> None:
    wrong_parent = ComponentMetaclassSpec(
        metaclass_ref="missipy.component.meta.invalid",
        version=1,
        parent_metaclass_ref="missipy.component.meta.unrelated",
        purpose="Invalid parent test.",
    )
    with pytest.raises(ValueError, match="parent must reference"):
        ComponentMeta.derive(
            name="InvalidMeta",
            specification=wrong_parent,
        )

    with pytest.raises(TypeError, match="exactly one parent"):
        ComponentMetaFactoryMeta(
            "MultipleParentMeta",
            (ComponentMeta, ABCMeta),
            {
                "__module__": __name__,
                "__component_metaclass_spec__": _service_spec(),
            },
        )


def test_metaclass_generation_rejects_missing_or_invalid_specification() -> None:
    with pytest.raises(TypeError, match="immutable ComponentMetaclassSpec"):
        ComponentMetaFactoryMeta(
            "UnspecifiedMeta",
            (ComponentMeta,),
            {"__module__": __name__},
        )

    with pytest.raises(ValueError, match="valid Python identifier"):
        ComponentMeta.derive(
            name="not-a-valid-name",
            specification=_service_spec(),
        )


def test_generated_metaclass_preserves_abstract_component_validation() -> None:
    service_meta = ComponentMeta.derive(
        name="ServiceMeta",
        specification=_service_spec(),
    )

    class IncompleteService(Component, metaclass=service_meta):
        name = "component:incomplete-service"

    with pytest.raises(TypeError, match="abstract"):
        IncompleteService()
