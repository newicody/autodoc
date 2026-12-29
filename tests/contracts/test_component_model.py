from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from typing import Any

import pytest

from contracts.component import Component
from contracts.component_meta import (
    COMPONENT_META_ROOT_SPEC,
    ComponentMeta,
    ComponentMetaclassSpec,
)
from contracts.component_model import (
    ComponentIOContractSpec,
    ComponentModelSpec,
    ComponentModelValidationError,
    ComponentPropertyInheritance,
    ComponentPropertyMutability,
    ComponentPropertyObservation,
    ComponentPropertyOperation,
    ComponentPropertyScope,
    ComponentPropertySpec,
    ComponentPropertyTransmission,
    ComponentPropertyVisibility,
)
from contracts.event import Event, EventType


def _property(
    name: str = "repository",
    *,
    default_json: str | None = None,
    default_origin_ref: str | None = None,
    scope: ComponentPropertyScope = ComponentPropertyScope.INSTANCE,
    mutability: ComponentPropertyMutability = ComponentPropertyMutability.IMMUTABLE,
    visibility: ComponentPropertyVisibility = ComponentPropertyVisibility.PUBLIC,
    inheritance: ComponentPropertyInheritance = ComponentPropertyInheritance.NEVER,
    operations: frozenset[ComponentPropertyOperation] = frozenset({
        ComponentPropertyOperation.READ,
    }),
    transmission: ComponentPropertyTransmission = (
        ComponentPropertyTransmission.LOCAL_ONLY
    ),
    observation: ComponentPropertyObservation = ComponentPropertyObservation.NONE,
) -> ComponentPropertySpec:
    return ComponentPropertySpec(
        name=name,
        type_ref="type:python.str.v1",
        description=f"Typed test property {name}.",
        scope=scope,
        mutability=mutability,
        visibility=visibility,
        default_json=default_json,
        default_origin_ref=(
            default_origin_ref
            if default_origin_ref is not None
            else "model:example.github-integration"
            if default_json is not None
            else None
        ),
        inheritance=inheritance,
        operations=operations,
        transmission=transmission,
        observation=observation,
    )


def _model(
    properties: tuple[ComponentPropertySpec, ...] = (),
    *,
    metaclass_ref: str = COMPONENT_META_ROOT_SPEC.metaclass_ref,
) -> ComponentModelSpec:
    return ComponentModelSpec(
        model_ref="model:example.github-integration",
        version=1,
        metaclass_ref=metaclass_ref,
        purpose="Example integration component model.",
        type_graph_ref="type-graph:example.component.v1",
        properties=properties,
        capability_refs=("capability:github.exchange",),
        input_contracts=(
            ComponentIOContractSpec("contract:github.candidate.v1", "type:python.str.v1"),
        ),
        output_contracts=(
            ComponentIOContractSpec("contract:github.intake.v1", "type:python.str.v1"),
        ),
        communication_profile_refs=("communication:cellular.v1",),
        lifecycle_profile_ref="lifecycle:component.v1",
        observability_profile_ref="observability:component.v1",
        resource_profile_ref="resource:component.v1",
        security_profile_ref="security:component.v1",
        provenance_refs=("audit:component-model-example",),
    )


def test_property_spec_is_immutable_and_has_canonical_typed_metadata() -> None:
    property_spec = _property(
        default_json='"newicody/projects"',
        inheritance=ComponentPropertyInheritance.DEFAULT,
        transmission=ComponentPropertyTransmission.EVENT_METADATA,
    )

    assert property_spec.to_mapping() == {
        "name": "repository",
        "type_ref": "type:python.str.v1",
        "description": "Typed test property repository.",
        "scope": "instance",
        "mutability": "immutable",
        "visibility": "public",
        "default_json": '"newicody/projects"',
        "default_origin_ref": "model:example.github-integration",
        "inheritance": "default",
        "operations": ["read"],
        "transmission": "event_metadata",
        "observation": "none",
        "aliases": [],
        "validator_refs": [],
        "provenance_refs": [],
    }
    with pytest.raises((AttributeError, TypeError)):
        property_spec.name = "branch"  # type: ignore[misc]


def test_model_digest_is_stable_and_independent_of_property_declaration_order() -> None:
    first = _model((_property("repository"), _property("branch")))
    second = _model((_property("branch"), _property("repository")))

    assert first.digest == second.digest
    assert first.digest.startswith("sha256:")
    assert json.dumps(first.to_mapping(), sort_keys=True) == json.dumps(
        second.to_mapping(),
        sort_keys=True,
    )


def test_model_rejects_duplicate_property_names_and_alias_collisions() -> None:
    with pytest.raises(ComponentModelValidationError, match="duplicate property name"):
        _model((_property("repository"), _property("repository")))

    first = ComponentPropertySpec(
        name="repository",
        type_ref="type:python.str.v1",
        description="Repository name.",
        scope=ComponentPropertyScope.INSTANCE,
        aliases=("repo",),
    )
    second = _property("repo")
    with pytest.raises(ComponentModelValidationError, match="aliases collide"):
        _model((first, second))


def test_property_rejects_mutability_scope_and_access_contradictions() -> None:
    with pytest.raises(ComponentModelValidationError, match="must be immutable"):
        _property(
            scope=ComponentPropertyScope.MODEL,
            mutability=ComponentPropertyMutability.CONFIGURATION,
        )

    with pytest.raises(ComponentModelValidationError, match="immutable properties"):
        _property(
            operations=frozenset({
                ComponentPropertyOperation.READ,
                ComponentPropertyOperation.WRITE,
            })
        )

    with pytest.raises(ComponentModelValidationError, match="cannot be inherited"):
        _property(
            scope=ComponentPropertyScope.RUNTIME,
            mutability=ComponentPropertyMutability.RUNTIME,
            inheritance=ComponentPropertyInheritance.DEFAULT,
        )


def test_secret_property_cannot_carry_default_or_transmission() -> None:
    with pytest.raises(
        ComponentModelValidationError,
        match="cannot declare an inline default",
    ):
        _property(
            visibility=ComponentPropertyVisibility.SECRET,
            default_json='"not-a-secret-placeholder"',
        )

    with pytest.raises(ComponentModelValidationError, match="must remain local"):
        _property(
            visibility=ComponentPropertyVisibility.SECRET,
            transmission=ComponentPropertyTransmission.DATA_HANDLE,
        )


def test_default_values_must_be_canonical_json() -> None:
    _property(default_json='{"a":1,"b":2}')
    with pytest.raises(ComponentModelValidationError, match="canonical JSON"):
        _property(default_json='{"b": 2, "a": 1}')
    with pytest.raises(ComponentModelValidationError, match="canonical JSON"):
        _property(default_json="NaN")


def test_component_model_is_attached_to_the_declaring_class() -> None:
    model_spec = _model()

    class ModelledComponent(Component):
        __component_model_spec__ = model_spec
        name = "component:modelled"

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {"status": "ready"}

    assert type(ModelledComponent) is ComponentMeta
    assert ModelledComponent.__component_model_spec__ is model_spec
    assert ModelledComponent().name == "component:modelled"


def test_generated_metaclass_validates_its_own_model_reference() -> None:
    service_meta = ComponentMeta.derive(
        name="ServiceMeta",
        specification=ComponentMetaclassSpec(
            metaclass_ref="missipy.component.meta.service",
            version=1,
            parent_metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
            purpose="Service component family.",
        ),
    )
    model_spec = _model(metaclass_ref="missipy.component.meta.service")

    class ModelledService(Component, metaclass=service_meta):
        __component_model_spec__ = model_spec
        name = "component:modelled-service"

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {"status": "ready"}

    assert type(ModelledService) is service_meta
    assert ModelledService.__component_model_spec__ is model_spec


def test_component_metaclass_rejects_model_for_another_metaclass() -> None:
    with pytest.raises(TypeError, match="must match the creating metaclass"):
        class InvalidModelComponent(Component):
            __component_model_spec__ = _model(
                metaclass_ref="missipy.component.meta.service"
            )
            name = "component:invalid-model"

            async def tick(self) -> AsyncGenerator[Event, Any]:
                yield Event(EventType.TICK, source=self.name)

            async def context(self) -> dict[str, Any]:
                return {"status": "invalid"}


def test_model_spec_rejects_invalid_references_and_mutable_collections() -> None:
    with pytest.raises(ComponentModelValidationError, match="normalized reference"):
        ComponentModelSpec(
            model_ref="model:",
            version=1,
            metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
            purpose="Invalid empty model reference suffix.",
        )

    with pytest.raises(ComponentModelValidationError, match="versioned type"):
        ComponentPropertySpec(
            name="repository",
            type_ref="str",
            description="Invalid unversioned type.",
            scope=ComponentPropertyScope.INSTANCE,
        )

    with pytest.raises(
        ComponentModelValidationError,
        match="properties must be a tuple",
    ):
        ComponentModelSpec(
            model_ref="model:invalid",
            version=1,
            metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
            purpose="Invalid mutable property collection.",
            properties=[_property("repository")],  # type: ignore[arg-type]
        )


def test_property_change_observation_is_explicit_and_respects_visibility() -> None:
    mutable_operations = frozenset({
        ComponentPropertyOperation.READ,
        ComponentPropertyOperation.WRITE,
    })
    metadata = _property(
        observation=ComponentPropertyObservation.CHANGE_METADATA,
        visibility=ComponentPropertyVisibility.SENSITIVE,
        mutability=ComponentPropertyMutability.CONFIGURATION,
        operations=mutable_operations,
    )
    assert metadata.to_mapping()["observation"] == "change_metadata"

    value = _property(
        observation=ComponentPropertyObservation.CHANGE_VALUE,
        visibility=ComponentPropertyVisibility.PUBLIC,
        transmission=ComponentPropertyTransmission.EVENT_METADATA,
        mutability=ComponentPropertyMutability.CONFIGURATION,
        operations=mutable_operations,
    )
    assert value.to_mapping()["observation"] == "change_value"

    with pytest.raises(ComponentModelValidationError, match="observability_profile_ref"):
        ComponentModelSpec(
            model_ref="model:example.unprofiled-observed",
            version=1,
            metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
            purpose="Observed properties require a profile.",
            type_graph_ref="type-graph:example.unprofiled-observed.v1",
            properties=(metadata,),
        )

    observed_model = ComponentModelSpec(
        model_ref="model:example.observed",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="A model with declared property-change observations.",
        type_graph_ref="type-graph:example.observed.v1",
        properties=(metadata,),
        observability_profile_ref="observability:component-log.v1",
    )
    assert observed_model.observability_profile_ref == "observability:component-log.v1"


def test_value_observation_cannot_expose_sensitive_or_local_only_properties() -> None:
    mutable_operations = frozenset({
        ComponentPropertyOperation.READ,
        ComponentPropertyOperation.WRITE,
    })
    with pytest.raises(ComponentModelValidationError, match="public property visibility"):
        _property(
            visibility=ComponentPropertyVisibility.INTERNAL,
            observation=ComponentPropertyObservation.CHANGE_VALUE,
            transmission=ComponentPropertyTransmission.EVENT_METADATA,
            mutability=ComponentPropertyMutability.CONFIGURATION,
            operations=mutable_operations,
        )
    with pytest.raises(ComponentModelValidationError, match="event_metadata transmission"):
        _property(
            visibility=ComponentPropertyVisibility.PUBLIC,
            observation=ComponentPropertyObservation.CHANGE_VALUE,
            mutability=ComponentPropertyMutability.CONFIGURATION,
            operations=mutable_operations,
        )
    with pytest.raises(ComponentModelValidationError, match="metadata observations only"):
        _property(
            visibility=ComponentPropertyVisibility.SENSITIVE,
            observation=ComponentPropertyObservation.CHANGE_VALUE,
            transmission=ComponentPropertyTransmission.EVENT_METADATA,
            mutability=ComponentPropertyMutability.CONFIGURATION,
            operations=mutable_operations,
        )
    with pytest.raises(ComponentModelValidationError, match="cannot emit change observations"):
        _property(
            visibility=ComponentPropertyVisibility.SECRET,
            observation=ComponentPropertyObservation.CHANGE_METADATA,
            scope=ComponentPropertyScope.RUNTIME,
            mutability=ComponentPropertyMutability.RUNTIME,
            operations=mutable_operations,
        )


def test_immutable_property_cannot_emit_change_observations() -> None:
    with pytest.raises(ComponentModelValidationError, match="must be mutable or computed"):
        _property(observation=ComponentPropertyObservation.CHANGE_METADATA)


def test_typed_input_and_output_contracts_require_a_named_type_graph() -> None:
    with pytest.raises(ComponentModelValidationError, match="require type_graph_ref"):
        ComponentModelSpec(
            model_ref="model:example.unbound-contracts",
            version=1,
            metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
            purpose="An input contract without a graph binding.",
            input_contracts=(
                ComponentIOContractSpec(
                    "contract:example.request.v1",
                    "type:python.str.v1",
                ),
            ),
        )
