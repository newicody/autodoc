from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from contracts.component_meta import COMPONENT_META_ROOT_SPEC
from contracts.component_model import (
    ComponentIOContractSpec,
    ComponentModelSpec,
    ComponentPropertyInheritance,
    ComponentPropertyScope,
    ComponentPropertySpec,
)
from contracts.component_types import (
    COMPONENT_TYPE_GRAPH_SCHEMA,
    ComponentScalarType,
    ComponentTypeFieldSpec,
    ComponentTypeGraphSpec,
    ComponentTypeKind,
    ComponentTypeSpec,
    ComponentTypeValidationError,
)


def _scalar(
    suffix: str,
    scalar_type: ComponentScalarType,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
    min_length: int | None = None,
    max_length: int | None = None,
) -> ComponentTypeSpec:
    if scalar_type is ComponentScalarType.STRING and max_length is None:
        max_length = 4096
    return ComponentTypeSpec(
        type_ref=f"type:example.{suffix}.v1",
        kind=ComponentTypeKind.SCALAR,
        scalar_type=scalar_type,
        description=f"{suffix} scalar.",
        minimum=minimum,
        maximum=maximum,
        min_length=min_length,
        max_length=max_length,
    )


def test_scalar_constraints_validate_values_and_reject_boolean_as_integer() -> None:
    integer = _scalar("count", ComponentScalarType.INTEGER, minimum=0, maximum=8)
    text = _scalar(
        "name",
        ComponentScalarType.STRING,
        min_length=2,
        max_length=8,
    )
    graph = ComponentTypeGraphSpec((integer, text))

    graph.validate_value(integer.type_ref, 4)
    graph.validate_value(text.type_ref, "repo_1")
    with pytest.raises(ComponentTypeValidationError, match="integer"):
        graph.validate_value(integer.type_ref, True)
    with pytest.raises(ComponentTypeValidationError, match="maximum"):
        graph.validate_value(integer.type_ref, 9)
    with pytest.raises(ComponentTypeValidationError, match="max_length"):
        graph.validate_value(text.type_ref, "too_long_name")


def test_graph_is_immutable_and_digest_is_independent_of_definition_order() -> None:
    string = _scalar("text", ComponentScalarType.STRING)
    integer = _scalar("number", ComponentScalarType.INTEGER)
    first = ComponentTypeGraphSpec((string, integer))
    second = ComponentTypeGraphSpec((integer, string))

    assert first.digest == second.digest
    assert first.digest.startswith("sha256:")
    assert first.to_mapping()["schema"] == COMPONENT_TYPE_GRAPH_SCHEMA
    with pytest.raises(FrozenInstanceError):
        first.max_type_nodes = 2  # type: ignore[misc]


def test_recursive_struct_and_array_references_are_valid_and_walk_is_finite() -> None:
    string_ref = "type:example.text.v1"
    node_ref = "type:example.node.v1"
    children_ref = "type:example.node_children.v1"
    graph = ComponentTypeGraphSpec((
        ComponentTypeSpec(
            type_ref=node_ref,
            kind=ComponentTypeKind.STRUCT,
            description="A recursive tree node.",
            fields=(
                ComponentTypeFieldSpec("name", string_ref),
                ComponentTypeFieldSpec("children", children_ref),
            ),
        ),
        ComponentTypeSpec(
            type_ref=children_ref,
            kind=ComponentTypeKind.ARRAY,
            description="Child nodes.",
            item_type_ref=node_ref,
        ),
        _scalar("text", ComponentScalarType.STRING),
    ))

    assert set(graph.walk(node_ref)) == {node_ref, children_ref, string_ref}
    graph.validate_value(
        node_ref,
        {"name": "root", "children": [
            {"name": "leaf", "children": []},
        ]},
    )
    with pytest.raises(ComponentTypeValidationError, match="required field"):
        graph.validate_value(node_ref, {"name": "root", "children": [{}]})


def test_tuple_map_and_struct_additional_value_types_are_checked() -> None:
    string_ref = "type:example.text.v1"
    integer_ref = "type:example.number.v1"
    tuple_ref = "type:example.pair.v1"
    map_ref = "type:example.labels.v1"
    record_ref = "type:example.record.v1"
    strict_record_ref = "type:example.strict_record.v1"
    graph = ComponentTypeGraphSpec((
        _scalar("text", ComponentScalarType.STRING),
        _scalar("number", ComponentScalarType.INTEGER),
        ComponentTypeSpec(
            type_ref=tuple_ref,
            kind=ComponentTypeKind.TUPLE,
            description="A text/count pair.",
            member_type_refs=(string_ref, integer_ref),
        ),
        ComponentTypeSpec(
            type_ref="type:example.repeated_pair.v1",
            kind=ComponentTypeKind.TUPLE,
            description="A pair with a repeated item type.",
            member_type_refs=(string_ref, string_ref),
        ),
        ComponentTypeSpec(
            type_ref=map_ref,
            kind=ComponentTypeKind.MAP,
            description="String-keyed integer values.",
            key_type_ref=string_ref,
            value_type_ref=integer_ref,
        ),
        ComponentTypeSpec(
            type_ref=record_ref,
            kind=ComponentTypeKind.STRUCT,
            description="A record with additional numeric attributes.",
            fields=(ComponentTypeFieldSpec("name", string_ref),),
            additional_type_ref=integer_ref,
        ),
        ComponentTypeSpec(
            type_ref=strict_record_ref,
            kind=ComponentTypeKind.STRUCT,
            description="A record that rejects undeclared fields.",
            fields=(ComponentTypeFieldSpec("name", string_ref),),
        ),
    ))

    graph.validate_value(tuple_ref, ("sample", 3))
    graph.validate_value(
        "type:example.repeated_pair.v1",
        ("left", "right"),
    )
    graph.validate_value(map_ref, {"first": 1, "second": 2})
    graph.validate_value(record_ref, {"name": "sample", "revision": 4})
    with pytest.raises(ComponentTypeValidationError, match="tuple items"):
        graph.validate_value(tuple_ref, ("sample",))
    with pytest.raises(ComponentTypeValidationError, match="integer"):
        graph.validate_value(
            record_ref,
            {"name": "sample", "revision": "wrong"},
        )
    with pytest.raises(ComponentTypeValidationError, match="unexpected field"):
        graph.validate_value(
            strict_record_ref,
            {"name": "sample", "revision": 4},
        )


def test_union_tries_alternatives_iteratively_and_supports_nested_unions() -> None:
    string_ref = "type:example.text.v1"
    integer_ref = "type:example.number.v1"
    inner_ref = "type:example.text_or_number.v1"
    outer_ref = "type:example.optional_text_or_number.v1"
    graph = ComponentTypeGraphSpec((
        _scalar("text", ComponentScalarType.STRING),
        _scalar("number", ComponentScalarType.INTEGER),
        ComponentTypeSpec(
            type_ref=inner_ref,
            kind=ComponentTypeKind.UNION,
            description="A string or integer.",
            member_type_refs=(string_ref, integer_ref),
        ),
        ComponentTypeSpec(
            type_ref=outer_ref,
            kind=ComponentTypeKind.UNION,
            description="A nested union with null.",
            member_type_refs=(
                inner_ref,
                "type:example.null.v1",
            ),
        ),
        _scalar("null", ComponentScalarType.NULL),
    ))

    graph.validate_value(outer_ref, "text")
    graph.validate_value(outer_ref, 7)
    graph.validate_value(outer_ref, None)
    with pytest.raises(ComponentTypeValidationError, match="does not satisfy"):
        graph.validate_value(outer_ref, [])


def test_enum_values_must_be_canonical_and_match_the_declared_scalar_type() -> None:
    enum_ref = "type:example.status.v1"
    graph = ComponentTypeGraphSpec((
        ComponentTypeSpec(
            type_ref=enum_ref,
            kind=ComponentTypeKind.ENUM,
            description="A finite status.",
            enum_values=('"ready"', '"waiting"'),
        ),
    ))

    graph.validate_value(enum_ref, "ready")
    with pytest.raises(ComponentTypeValidationError, match="enum value"):
        graph.validate_value(enum_ref, "unknown")
    with pytest.raises(ComponentTypeValidationError, match="canonical JSON"):
        ComponentTypeSpec(
            type_ref="type:example.invalid_enum.v1",
            kind=ComponentTypeKind.ENUM,
            description="Non-canonical value.",
            enum_values=('"ready" ',),
        )
    with pytest.raises(ComponentTypeValidationError, match="consistent scalar"):
        ComponentTypeSpec(
            type_ref="type:example.mixed_enum.v1",
            kind=ComponentTypeKind.ENUM,
            description="Mixed scalar types.",
            enum_values=('"ready"', "1"),
        )


def test_graph_rejects_missing_duplicate_and_incompatible_references() -> None:
    with pytest.raises(ComponentTypeValidationError, match="unknown type"):
        ComponentTypeGraphSpec((
            ComponentTypeSpec(
                type_ref="type:example.items.v1",
                kind=ComponentTypeKind.ARRAY,
                description="Missing item definition.",
                item_type_ref="type:example.missing.v1",
            ),
        ))
    text = _scalar("text", ComponentScalarType.STRING)
    with pytest.raises(ComponentTypeValidationError, match="duplicate type"):
        ComponentTypeGraphSpec((text, text))
    with pytest.raises(ComponentTypeValidationError, match="map key types"):
        ComponentTypeGraphSpec((
            _scalar("number", ComponentScalarType.INTEGER),
            ComponentTypeSpec(
                type_ref="type:example.invalid_map.v1",
                kind=ComponentTypeKind.MAP,
                description="Map with non-string keys.",
                key_type_ref="type:example.number.v1",
                value_type_ref="type:example.number.v1",
            ),
        ))


def test_graph_rejects_unsupported_shapes_and_invalid_limits() -> None:
    with pytest.raises(ComponentTypeValidationError, match="at least two"):
        ComponentTypeSpec(
            type_ref="type:example.invalid_union.v1",
            kind=ComponentTypeKind.UNION,
            description="A union with one member.",
            member_type_refs=("type:example.text.v1",),
        )
    with pytest.raises(ComponentTypeValidationError, match="must be a tuple"):
        ComponentTypeGraphSpec(
            types=[
                _scalar("text", ComponentScalarType.STRING)  # type: ignore[arg-type]
            ]
        )
    with pytest.raises(ComponentTypeValidationError, match="max_value_depth"):
        ComponentTypeGraphSpec(
            (_scalar("text", ComponentScalarType.STRING),),
            max_value_depth=257,
        )


def test_value_validation_enforces_total_scheduled_node_budget() -> None:
    array_ref = "type:example.numbers.v1"
    graph = ComponentTypeGraphSpec(
        (
            _scalar("number", ComponentScalarType.INTEGER),
            ComponentTypeSpec(
                type_ref=array_ref,
                kind=ComponentTypeKind.ARRAY,
                description="A bounded list of integers.",
                item_type_ref="type:example.number.v1",
            ),
        ),
        max_value_nodes=2,
    )
    with pytest.raises(ComponentTypeValidationError, match="max_value_nodes"):
        graph.validate_value(array_ref, [1, 2])


def test_value_validation_rejects_cycles_and_enforces_depth_budget() -> None:
    node_ref = "type:example.node.v1"
    children_ref = "type:example.node_children.v1"
    graph = ComponentTypeGraphSpec(
        (
            ComponentTypeSpec(
                type_ref=node_ref,
                kind=ComponentTypeKind.STRUCT,
                description="A recursive node.",
                fields=(ComponentTypeFieldSpec("children", children_ref),),
            ),
            ComponentTypeSpec(
                type_ref=children_ref,
                kind=ComponentTypeKind.ARRAY,
                description="Recursive child nodes.",
                item_type_ref=node_ref,
            ),
        ),
        max_value_depth=4,
    )
    cyclic: dict[str, object] = {}
    cyclic["children"] = [cyclic]
    with pytest.raises(ComponentTypeValidationError, match="cyclic value"):
        graph.validate_value(node_ref, cyclic)

    deep_value: dict[str, object] = {"children": []}
    for _ in range(4):
        deep_value = {"children": [deep_value]}
    with pytest.raises(ComponentTypeValidationError, match="max_value_depth"):
        graph.validate_value(node_ref, deep_value)


def test_graph_can_validate_property_type_references_from_a_component_model() -> None:
    text_ref = "type:example.text.v1"
    graph = ComponentTypeGraphSpec(
        (_scalar("text", ComponentScalarType.STRING),),
        graph_ref="type-graph:example.typed-component.v1",
    )
    model = ComponentModelSpec(
        model_ref="model:example.typed-component",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="A model bound to a concrete type graph.",
        type_graph_ref="type-graph:example.typed-component.v1",
        properties=(
            ComponentPropertySpec(
                name="label",
                type_ref=text_ref,
                description="A typed label.",
                scope=ComponentPropertyScope.INSTANCE,
            ),
        ),
    )

    graph.validate_model(model)
    with pytest.raises(ComponentTypeValidationError, match="unknown type"):
        missing_graph = ComponentTypeGraphSpec(
            (),
            graph_ref="type-graph:example.typed-component.v1",
        )
        missing_graph.validate_model(model)


def test_field_and_scalar_specifications_reject_invalid_constraints() -> None:
    with pytest.raises(ComponentTypeValidationError, match="finite max_length"):
        ComponentTypeSpec(
            type_ref="type:example.unbounded_text.v1",
            kind=ComponentTypeKind.SCALAR,
            scalar_type=ComponentScalarType.STRING,
            description="A string type without a length cap.",
        )
    with pytest.raises(ComponentTypeValidationError, match="max_length"):
        _scalar(
            "oversized_text",
            ComponentScalarType.STRING,
            max_length=1_048_577,
        )
    with pytest.raises(ComponentTypeValidationError, match="unique"):
        ComponentTypeSpec(
            type_ref="type:example.invalid_struct.v1",
            kind=ComponentTypeKind.STRUCT,
            description="Duplicate field names.",
            fields=(
                ComponentTypeFieldSpec("name", "type:example.text.v1"),
                ComponentTypeFieldSpec("name", "type:example.text.v1"),
            ),
        )
    with pytest.raises(ComponentTypeValidationError, match="minimum"):
        _scalar(
            "invalid_range",
            ComponentScalarType.INTEGER,
            minimum=4,
            maximum=2,
        )


def test_graph_binding_validates_property_and_io_contract_types() -> None:
    text_ref = "type:example.text.v1"
    integer_ref = "type:example.number.v1"
    graph = ComponentTypeGraphSpec(
        (
            _scalar("text", ComponentScalarType.STRING),
            _scalar("number", ComponentScalarType.INTEGER),
        ),
        graph_ref="type-graph:example.exchange.v1",
    )
    model = ComponentModelSpec(
        model_ref="model:example.exchange",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Typed properties and cellular I/O contracts.",
        type_graph_ref="type-graph:example.exchange.v1",
        properties=(
            ComponentPropertySpec(
                name="label",
                type_ref=text_ref,
                description="Public label.",
                scope=ComponentPropertyScope.INSTANCE,
            ),
        ),
        input_contracts=(
            ComponentIOContractSpec("contract:example.request.v1", integer_ref),
        ),
        output_contracts=(
            ComponentIOContractSpec("contract:example.response.v1", text_ref),
        ),
    )
    graph.validate_model(model)

    mismatch = ComponentTypeGraphSpec(
        graph.types,
        graph_ref="type-graph:example.other.v1",
    )
    with pytest.raises(ComponentTypeValidationError, match="does not match"):
        mismatch.validate_model(model)

    missing_contract_type = ComponentModelSpec(
        model_ref="model:example.missing-contract-type",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="A contract referring to a missing graph node.",
        type_graph_ref="type-graph:example.exchange.v1",
        input_contracts=(
            ComponentIOContractSpec(
                "contract:example.missing.v1",
                "type:example.missing.v1",
            ),
        ),
    )
    with pytest.raises(ComponentTypeValidationError, match="unknown type"):
        graph.validate_model(missing_contract_type)


def test_graph_binding_validates_declared_property_defaults() -> None:
    integer_ref = "type:example.count.v1"
    graph = ComponentTypeGraphSpec(
        (_scalar("count", ComponentScalarType.INTEGER, minimum=0),),
        graph_ref="type-graph:example.defaults.v1",
    )
    model = ComponentModelSpec(
        model_ref="model:example.defaults",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="A typed property with an invalid default.",
        type_graph_ref="type-graph:example.defaults.v1",
        properties=(
            ComponentPropertySpec(
                name="count",
                type_ref=integer_ref,
                description="A non-negative count.",
                scope=ComponentPropertyScope.INSTANCE,
                default_json="-1",
                default_origin_ref="model:example.defaults",
            ),
        ),
    )
    with pytest.raises(ComponentTypeValidationError, match="minimum"):
        graph.validate_model(model)


def test_model_validation_checks_inheritance_operands_against_property_types() -> None:
    string = _scalar("inheritance-mode", ComponentScalarType.STRING)
    graph = ComponentTypeGraphSpec(
        (string,),
        graph_ref="type-graph:inheritance.validation.v1",
    )
    invalid_intersection = ComponentPropertySpec(
        name="mode",
        type_ref=string.type_ref,
        description="A finite set of supported mode values.",
        scope=ComponentPropertyScope.INSTANCE,
        inheritance=ComponentPropertyInheritance.INTERSECT,
        inheritance_constraint_json='["valid",1]',
    )
    model = ComponentModelSpec(
        model_ref="model:inheritance.validation",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Invalid typed intersection operand.",
        type_graph_ref=graph.graph_ref,
        properties=(invalid_intersection,),
    )

    with pytest.raises(ComponentTypeValidationError, match="must be string"):
        graph.validate_model(model)

    integer = _scalar(
        "inheritance-count",
        ComponentScalarType.INTEGER,
        minimum=0,
        maximum=8,
    )
    numeric_graph = ComponentTypeGraphSpec(
        (integer,),
        graph_ref="type-graph:inheritance.numeric-validation.v1",
    )
    invalid_minimum = ComponentPropertySpec(
        name="limit",
        type_ref=integer.type_ref,
        description="A numeric inherited ceiling.",
        scope=ComponentPropertyScope.INSTANCE,
        inheritance=ComponentPropertyInheritance.MINIMUM,
        inheritance_constraint_json="9",
        inheritance_unit="items",
    )
    numeric_model = ComponentModelSpec(
        model_ref="model:inheritance.numeric-validation",
        version=1,
        metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
        purpose="Invalid numeric inheritance operand.",
        type_graph_ref=numeric_graph.graph_ref,
        properties=(invalid_minimum,),
    )

    with pytest.raises(ComponentTypeValidationError, match="maximum"):
        numeric_graph.validate_model(numeric_model)
