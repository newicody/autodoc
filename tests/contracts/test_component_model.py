from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from dataclasses import replace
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
    resolve_component_model_properties,
)
from contracts.component_types import (
    ComponentScalarType,
    ComponentTypeGraphSpec,
    ComponentTypeKind,
    ComponentTypeSpec,
    ComponentTypeValidationError,
)
from contracts.event import Event, EventType


def _property(
    name: str = "repository",
    *,
    type_ref: str = "type:python.str.v1",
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
        type_ref=type_ref,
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
        "inheritance_constraint_json": None,
        "inheritance_unit": None,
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


def _parent_child_models(
    parent_property: ComponentPropertySpec,
    child_property: ComponentPropertySpec,
) -> tuple[ComponentModelSpec, ComponentModelSpec]:
    parent = ComponentModelSpec(
        model_ref="model:inheritance.parent",
        version=3,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Parent model for inheritance tests.",
        type_graph_ref="type-graph:inheritance.tests.v1",
        properties=(parent_property,),
        observability_profile_ref="observability:inheritance-tests.v1",
    )
    child = ComponentModelSpec(
        model_ref="model:inheritance.child",
        version=2,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Child model for inheritance tests.",
        parent_model_ref=parent.model_ref,
        parent_model_version=parent.version,
        type_graph_ref=parent.type_graph_ref,
        properties=(child_property,),
        observability_profile_ref="observability:inheritance-tests.v1",
    )
    return parent, child


def _inheritance_type_graph() -> ComponentTypeGraphSpec:
    return ComponentTypeGraphSpec(
        graph_ref="type-graph:inheritance.tests.v1",
        types=(
            ComponentTypeSpec(
                type_ref="type:python.str.v1",
                kind=ComponentTypeKind.SCALAR,
                description="String value.",
                scalar_type=ComponentScalarType.STRING,
                max_length=4096,
            ),
            ComponentTypeSpec(
                type_ref="type:python.number.v1",
                kind=ComponentTypeKind.SCALAR,
                description="Numeric value.",
                scalar_type=ComponentScalarType.NUMBER,
            ),
        ),
    )


def test_model_parent_reference_is_explicit_versioned_and_required_as_a_pair() -> None:
    with pytest.raises(ComponentModelValidationError, match="declared together"):
        ComponentModelSpec(
            model_ref="model:inheritance.child",
            version=2,
            metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
            purpose="Incomplete parent reference.",
            parent_model_ref="model:inheritance.parent",
        )

    parent, child = _parent_child_models(
        _property("repository", inheritance=ComponentPropertyInheritance.DEFAULT),
        _property("repository"),
    )
    assert child.parent_model_ref == parent.model_ref
    assert child.parent_model_version == parent.version
    assert child.to_mapping()["schema"] == "missipy.component.model.v3"


def test_default_inheritance_uses_parent_default_only_when_child_has_none() -> None:
    parent_property = _property(
        "repository",
        default_json='"parent"',
        inheritance=ComponentPropertyInheritance.DEFAULT,
        transmission=ComponentPropertyTransmission.EVENT_METADATA,
    )
    child_property = _property("repository")
    parent, child = _parent_child_models(parent_property, child_property)

    resolved = resolve_component_model_properties(child, parent)

    assert len(resolved) == 1
    assert resolved[0].default_json == '"parent"'
    assert resolved[0].default_origin_ref == parent_property.default_origin_ref


def test_default_inheritance_respects_child_default_and_security_restrictions() -> None:
    mutable_operations = frozenset({
        ComponentPropertyOperation.READ,
        ComponentPropertyOperation.WRITE,
    })
    parent_property = _property(
        "repository",
        default_json='"parent"',
        inheritance=ComponentPropertyInheritance.DEFAULT,
        visibility=ComponentPropertyVisibility.PUBLIC,
        mutability=ComponentPropertyMutability.CONFIGURATION,
        operations=mutable_operations,
        transmission=ComponentPropertyTransmission.EVENT_METADATA,
    )
    child_property = _property(
        "repository",
        default_json='"child"',
        visibility=ComponentPropertyVisibility.INTERNAL,
        mutability=ComponentPropertyMutability.IMMUTABLE,
        operations=frozenset({ComponentPropertyOperation.READ}),
        transmission=ComponentPropertyTransmission.LOCAL_ONLY,
    )
    parent, child = _parent_child_models(parent_property, child_property)

    resolved = resolve_component_model_properties(child, parent)[0]

    assert resolved.default_json == '"child"'
    assert resolved.visibility is ComponentPropertyVisibility.INTERNAL
    assert resolved.mutability is ComponentPropertyMutability.IMMUTABLE
    assert resolved.operations == frozenset({ComponentPropertyOperation.READ})


def test_override_inheritance_cannot_broaden_permissions_or_visibility() -> None:
    parent_property = _property(
        "repository",
        inheritance=ComponentPropertyInheritance.OVERRIDE,
        mutability=ComponentPropertyMutability.CONFIGURATION,
        operations=frozenset({
            ComponentPropertyOperation.READ,
            ComponentPropertyOperation.WRITE,
        }),
    )
    child_property = _property(
        "repository",
        mutability=ComponentPropertyMutability.CONFIGURATION,
        operations=frozenset({
            ComponentPropertyOperation.READ,
            ComponentPropertyOperation.WRITE,
            ComponentPropertyOperation.DELETE,
        }),
    )
    parent, child = _parent_child_models(parent_property, child_property)

    with pytest.raises(ComponentModelValidationError, match="expand access operations"):
        resolve_component_model_properties(child, parent)


def test_parent_reference_must_match_exact_model_version() -> None:
    parent, child = _parent_child_models(
        _property("repository", inheritance=ComponentPropertyInheritance.DEFAULT),
        _property("repository"),
    )
    wrong_parent = ComponentModelSpec(
        model_ref=parent.model_ref,
        version=parent.version + 1,
        metaclass_ref=parent.metaclass_ref,
        purpose=parent.purpose,
        type_graph_ref=parent.type_graph_ref,
        properties=parent.properties,
        observability_profile_ref=parent.observability_profile_ref,
    )

    with pytest.raises(ComponentModelValidationError, match="does not match"):
        resolve_component_model_properties(child, wrong_parent)


@pytest.mark.parametrize(
    ("policy", "parent_operand", "child_operand", "expected"),
    [
        (ComponentPropertyInheritance.INTERSECT, '["a","b"]', '["b","c"]', '["b"]'),
        (ComponentPropertyInheritance.MULTIPLY, "2", "3", "6"),
        (ComponentPropertyInheritance.MINIMUM, "15", "9", "9"),
    ],
)


def test_restrictive_inheritance_policies_resolve_typed_constraints(
    policy: ComponentPropertyInheritance,
    parent_operand: str,
    child_operand: str,
    expected: str,
) -> None:
    operations = frozenset({
        ComponentPropertyOperation.READ,
        ComponentPropertyOperation.WRITE,
    })
    is_intersection = policy is ComponentPropertyInheritance.INTERSECT
    parent_property = ComponentPropertySpec(
        name="limit",
        type_ref="type:python.str.v1" if is_intersection else "type:python.number.v1",
        description="Parent constrained property.",
        scope=ComponentPropertyScope.INSTANCE,
        mutability=ComponentPropertyMutability.CONFIGURATION,
        visibility=ComponentPropertyVisibility.PUBLIC,
        inheritance=policy,
        operations=operations,
        transmission=ComponentPropertyTransmission.EVENT_METADATA,
        observation=ComponentPropertyObservation.CHANGE_VALUE,
        inheritance_constraint_json=parent_operand,
        inheritance_unit=None if is_intersection else "test-unit",
    )
    child_property = ComponentPropertySpec(
        name="limit",
        type_ref=parent_property.type_ref,
        description="Child constrained property.",
        scope=ComponentPropertyScope.INSTANCE,
        mutability=ComponentPropertyMutability.CONFIGURATION,
        visibility=ComponentPropertyVisibility.INTERNAL,
        inheritance=policy,
        operations=operations,
        transmission=ComponentPropertyTransmission.LOCAL_ONLY,
        observation=ComponentPropertyObservation.CHANGE_METADATA,
        inheritance_constraint_json=child_operand,
        inheritance_unit=None if is_intersection else "test-unit",
    )
    parent, child = _parent_child_models(parent_property, child_property)
    resolved = resolve_component_model_properties(
        child,
        parent,
        type_graph=_inheritance_type_graph(),
    )[0]

    assert resolved.inheritance_constraint_json == expected
    assert resolved.visibility is ComponentPropertyVisibility.INTERNAL
    assert resolved.transmission is ComponentPropertyTransmission.LOCAL_ONLY
    assert resolved.observation is ComponentPropertyObservation.CHANGE_METADATA


def test_restrictive_inheritance_rejects_empty_intersection_and_missing_graph() -> None:
    parent_property = ComponentPropertySpec(
        name="limit",
        type_ref="type:python.str.v1",
        description="Parent allowed values.",
        scope=ComponentPropertyScope.INSTANCE,
        inheritance=ComponentPropertyInheritance.INTERSECT,
        inheritance_constraint_json='["a"]',
    )
    child_property = ComponentPropertySpec(
        name="limit",
        type_ref="type:python.str.v1",
        description="Child allowed values.",
        scope=ComponentPropertyScope.INSTANCE,
        inheritance=ComponentPropertyInheritance.INTERSECT,
        inheritance_constraint_json='["b"]',
    )
    parent, child = _parent_child_models(parent_property, child_property)

    with pytest.raises(ComponentModelValidationError, match="empty allowed-value set"):
        resolve_component_model_properties(
            child,
            parent,
            type_graph=_inheritance_type_graph(),
        )
    parent_property = replace(parent_property, inheritance_constraint_json='["a","b"]')
    child_property = replace(child_property, inheritance_constraint_json='["b"]')
    parent, child = _parent_child_models(parent_property, child_property)
    with pytest.raises(ComponentModelValidationError, match="requires the bound"):
        resolve_component_model_properties(child, parent)


def test_component_meta_resolves_an_explicit_parent_model_on_the_base_class() -> None:
    graph = _inheritance_type_graph()
    parent_property = _property(
        "repository",
        default_json='"parent"',
        inheritance=ComponentPropertyInheritance.DEFAULT,
    )
    parent_model = ComponentModelSpec(
        model_ref="model:class.parent",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Parent class model.",
        type_graph_ref=graph.graph_ref,
        properties=(parent_property,),
    )

    class ParentComponent(Component):
        __component_model_spec__ = parent_model
        __component_type_graph__ = graph
        name = "component:parent-modelled"

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {}

    child_property = _property("repository")
    child_model = ComponentModelSpec(
        model_ref="model:class.child",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Child class model.",
        parent_model_ref=parent_model.model_ref,
        parent_model_version=parent_model.version,
        type_graph_ref=parent_model.type_graph_ref,
        properties=(child_property,),
    )

    class ChildComponent(ParentComponent):
        __component_model_spec__ = child_model
        name = "component:child-modelled"

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {}

    assert (
        ChildComponent.__resolved_component_properties__[0].default_json == '"parent"'
    )


def test_component_meta_rejects_implicit_parent_model_inheritance() -> None:
    parent_model = ComponentModelSpec(
        model_ref="model:class.parent-without-link",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Parent class model without implicit inheritance.",
    )

    class ParentComponent(Component):
        __component_model_spec__ = parent_model
        name = "component:parent-without-link"

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {}

    with pytest.raises(TypeError, match="must declare parent_model_ref"):
        class ChildComponent(ParentComponent):
            __component_model_spec__ = _model()
            name = "component:child-without-link"

            async def tick(self) -> AsyncGenerator[Event, Any]:
                yield Event(EventType.TICK, source=self.name)

            async def context(self) -> dict[str, Any]:
                return {}


def test_component_meta_installs_typed_instance_property_descriptors() -> None:
    graph = _inheritance_type_graph()
    property_spec = ComponentPropertySpec(
        name="limit",
        type_ref="type:python.number.v1",
        description="A mutable typed runtime configuration value.",
        scope=ComponentPropertyScope.INSTANCE,
        mutability=ComponentPropertyMutability.CONFIGURATION,
        visibility=ComponentPropertyVisibility.PUBLIC,
        default_json="2",
        default_origin_ref="model:descriptor.runtime",
        operations=frozenset({
            ComponentPropertyOperation.READ,
            ComponentPropertyOperation.WRITE,
            ComponentPropertyOperation.DELETE,
        }),
        aliases=("threshold",),
    )
    model = ComponentModelSpec(
        model_ref="model:descriptor.runtime",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Runtime descriptor test.",
        type_graph_ref=graph.graph_ref,
        properties=(property_spec,),
    )

    class DescriptorComponent(Component):
        __component_model_spec__ = model
        __component_type_graph__ = graph
        name = "component:descriptor"

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {}

    component = DescriptorComponent()

    assert component.limit == 2
    assert component.threshold == 2
    assert DescriptorComponent.limit is property_spec
    component.threshold = 5
    assert component.limit == 5
    with pytest.raises(ComponentTypeValidationError):
        component.limit = "invalid"
    del component.limit
    assert component.limit == 2


def test_immutable_instance_property_accepts_one_initial_value_only() -> None:
    graph = _inheritance_type_graph()
    property_spec = _property("repository")
    model = ComponentModelSpec(
        model_ref="model:descriptor.initialized",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="One-time immutable instance initialization.",
        type_graph_ref=graph.graph_ref,
        properties=(property_spec,),
    )

    class InitializedComponent(Component):
        __component_model_spec__ = model
        __component_type_graph__ = graph
        name = "component:initialized"

        def __init__(self) -> None:
            self.repository = "newicody/projects"

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {}

    component = InitializedComponent()
    assert component.repository == "newicody/projects"
    with pytest.raises(AttributeError, match="not writable"):
        component.repository = "another/repository"


def test_computed_property_descriptor_validates_python_property() -> None:
    graph = _inheritance_type_graph()
    property_spec = _property(
        "score",
        type_ref="type:python.number.v1",
        scope=ComponentPropertyScope.COMPUTED,
        mutability=ComponentPropertyMutability.IMMUTABLE,
    )
    model = ComponentModelSpec(
        model_ref="model:descriptor.computed",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Validated computed property descriptor.",
        type_graph_ref=graph.graph_ref,
        properties=(property_spec,),
    )

    class ComputedComponent(Component):
        __component_model_spec__ = model
        __component_type_graph__ = graph
        name = "component:computed"

        def __init__(self, value: object) -> None:
            self._score = value

        @property
        def score(self) -> object:
            return self._score

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {}

    assert ComputedComponent(4).score == 4
    with pytest.raises(ComponentTypeValidationError):
        assert ComputedComponent("invalid").score


def test_descriptor_inheritance_uses_effective_parent_properties_recursively() -> None:
    graph = _inheritance_type_graph()
    parent_property = _property(
        "repository",
        default_json='"parent-value"',
        inheritance=ComponentPropertyInheritance.DEFAULT,
    )
    parent_model = ComponentModelSpec(
        model_ref="model:recursive.parent",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Root property model.",
        type_graph_ref=graph.graph_ref,
        properties=(parent_property,),
    )

    class ParentComponent(Component):
        __component_model_spec__ = parent_model
        __component_type_graph__ = graph
        name = "component:recursive-parent"

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {}

    child_model = ComponentModelSpec(
        model_ref="model:recursive.child",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Intermediate property model.",
        type_graph_ref=graph.graph_ref,
        parent_model_ref=parent_model.model_ref,
        parent_model_version=parent_model.version,
    )

    class ChildComponent(ParentComponent):
        __component_model_spec__ = child_model
        name = "component:recursive-child"

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {}

    grandchild_model = ComponentModelSpec(
        model_ref="model:recursive.grandchild",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Leaf property model.",
        type_graph_ref=graph.graph_ref,
        parent_model_ref=child_model.model_ref,
        parent_model_version=child_model.version,
    )

    class GrandchildComponent(ChildComponent):
        __component_model_spec__ = grandchild_model
        name = "component:recursive-grandchild"

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {}

    assert ParentComponent().repository == "parent-value"
    assert ChildComponent().repository == "parent-value"
    assert GrandchildComponent().repository == "parent-value"


def test_component_meta_requires_bound_type_graph() -> None:
    model = ComponentModelSpec(
        model_ref="model:descriptor.unbound",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="A property without a concrete type graph binding.",
        type_graph_ref="type-graph:descriptor.unbound.v1",
        properties=(_property("repository"),),
    )

    with pytest.raises(TypeError, match="require an explicit"):
        class UnboundComponent(Component):
            __component_model_spec__ = model
            name = "component:unbound"

            async def tick(self) -> AsyncGenerator[Event, Any]:
                yield Event(EventType.TICK, source=self.name)

            async def context(self) -> dict[str, Any]:
                return {}


def test_inherited_observation_requires_child_observability_profile() -> None:
    parent_property = _property(
        "repository",
        observation=ComponentPropertyObservation.CHANGE_METADATA,
        inheritance=ComponentPropertyInheritance.DEFAULT,
        mutability=ComponentPropertyMutability.CONFIGURATION,
        operations=frozenset({
            ComponentPropertyOperation.READ,
            ComponentPropertyOperation.WRITE,
        }),
    )
    parent, child = _parent_child_models(
        parent_property,
        _property("branch"),
    )
    child_without_profile = replace(child, observability_profile_ref=None)

    with pytest.raises(
        ComponentModelValidationError,
        match="effective observed properties require an observability_profile_ref",
    ):
        resolve_component_model_properties(child_without_profile, parent)


def test_inherited_computed_descriptor_is_not_rebound_on_child_class() -> None:
    graph = _inheritance_type_graph()
    property_spec = _property(
        "score",
        type_ref="type:python.number.v1",
        scope=ComponentPropertyScope.COMPUTED,
        mutability=ComponentPropertyMutability.IMMUTABLE,
    )
    parent_model = ComponentModelSpec(
        model_ref="model:computed-binding.parent",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Parent computed property model.",
        type_graph_ref=graph.graph_ref,
        properties=(property_spec,),
    )

    class CountedDescriptor:
        def __init__(self) -> None:
            self.owners: list[tuple[type, str]] = []

        def __set_name__(self, owner: type, name: str) -> None:
            self.owners.append((owner, name))

        def __get__(
            self,
            instance: object | None,
            owner: type | None = None,
        ) -> object:
            return self if instance is None else 7

    descriptor = CountedDescriptor()

    class ParentComponent(Component):
        __component_model_spec__ = parent_model
        __component_type_graph__ = graph
        name = "component:computed-binding-parent"
        score = descriptor

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {}

    child_property = _property(
        "score",
        type_ref="type:python.number.v1",
        scope=ComponentPropertyScope.COMPUTED,
        mutability=ComponentPropertyMutability.IMMUTABLE,
    )
    child_model = ComponentModelSpec(
        model_ref="model:computed-binding.child",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Child computed property model.",
        type_graph_ref=graph.graph_ref,
        properties=(child_property,),
        parent_model_ref=parent_model.model_ref,
        parent_model_version=parent_model.version,
    )

    class ChildComponent(ParentComponent):
        __component_model_spec__ = child_model
        name = "component:computed-binding-child"

        async def tick(self) -> AsyncGenerator[Event, Any]:
            yield Event(EventType.TICK, source=self.name)

        async def context(self) -> dict[str, Any]:
            return {}

    assert ParentComponent().score == 7
    assert ChildComponent().score == 7
    assert descriptor.owners == [(ParentComponent, "score")]
