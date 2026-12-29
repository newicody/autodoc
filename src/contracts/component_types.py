from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from enum import StrEnum

from .component_model import (
    ComponentModelSpec,
    ComponentPropertyInheritance,
)

COMPONENT_TYPE_GRAPH_SCHEMA = "missipy.component.type_graph.v2"
_TYPE_REFERENCE_PATTERN = re.compile(
    r"^type:[a-z][a-z0-9_.:-]*\.v[1-9][0-9]*$"
)
_TYPE_GRAPH_REFERENCE_PATTERN = re.compile(
    r"^type-graph:[a-z](?:[a-z0-9_.:-]*[a-z0-9])?\.v[1-9][0-9]*$"
)
_MAX_TYPE_NODES = 4096
_MAX_VALUE_NODES = 65536
_MAX_VALUE_DEPTH = 256
_MAX_TYPE_EDGES = 65536
_MAX_ENUM_VALUES = 256
_MAX_ENUM_VALUE_LENGTH = 256
_MAX_TOTAL_ENUM_VALUES = 16384
_MAX_TOTAL_ENUM_LENGTH = 4_194_304
_MAX_NUMERIC_BITS = 4096
_MAX_DECLARED_STRING_LENGTH = 1_048_576

_ValueTask = tuple[str, object, str, int, frozenset[int]]


class ComponentTypeValidationError(ValueError):
    """Raised when a type graph or a value does not satisfy its declaration."""


class ComponentTypeKind(StrEnum):
    SCALAR = "scalar"
    ENUM = "enum"
    ARRAY = "array"
    TUPLE = "tuple"
    MAP = "map"
    STRUCT = "struct"
    UNION = "union"


class ComponentScalarType(StrEnum):
    STRING = "string"
    INTEGER = "integer"
    NUMBER = "number"
    BOOLEAN = "boolean"
    NULL = "null"


def _require_type_reference(field_name: str, value: object) -> str:
    if (
        not isinstance(value, str)
        or len(value) > 256
        or _TYPE_REFERENCE_PATTERN.fullmatch(value) is None
    ):
        raise ComponentTypeValidationError(
            f"{field_name} must be a versioned type: reference"
        )
    return value


def _canonical_json(value: object, *, field_name: str) -> str:
    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )
    except (TypeError, ValueError) as exc:
        raise ComponentTypeValidationError(
            f"{field_name} must contain a finite JSON value"
        ) from exc


@dataclass(frozen=True, slots=True)
class ComponentTypeFieldSpec:
    """One named field in an immutable structured type definition."""

    name: str
    type_ref: str
    required: bool = True

    def __post_init__(self) -> None:
        if (
            not isinstance(self.name, str)
            or len(self.name) > 128
            or re.fullmatch(r"[a-z][a-z0-9_]*", self.name) is None
        ):
            raise ComponentTypeValidationError(
                "structured type field names must be normalized identifiers"
            )
        _require_type_reference("field type_ref", self.type_ref)
        if not isinstance(self.required, bool):
            raise ComponentTypeValidationError("field required must be boolean")

    def to_mapping(self) -> dict[str, object]:
        return {
            "name": self.name,
            "type_ref": self.type_ref,
            "required": self.required,
        }


@dataclass(frozen=True, slots=True)
class ComponentTypeSpec:
    """Immutable versioned node in a component type graph.

    References are names, not nested Python objects. This permits finite
    recursive definitions while keeping construction and traversal bounded.
    """

    type_ref: str
    kind: ComponentTypeKind
    description: str
    scalar_type: ComponentScalarType | None = None
    item_type_ref: str | None = None
    member_type_refs: tuple[str, ...] = ()
    key_type_ref: str | None = None
    value_type_ref: str | None = None
    fields: tuple[ComponentTypeFieldSpec, ...] = ()
    additional_type_ref: str | None = None
    enum_values: tuple[str, ...] = ()
    minimum: int | float | None = None
    maximum: int | float | None = None
    min_length: int | None = None
    max_length: int | None = None

    def __post_init__(self) -> None:
        _require_type_reference("type_ref", self.type_ref)
        if not isinstance(self.kind, ComponentTypeKind):
            raise ComponentTypeValidationError("kind must be ComponentTypeKind")
        if (
            not isinstance(self.description, str)
            or not self.description.strip()
            or len(self.description) > 2048
        ):
            raise ComponentTypeValidationError("type description must be non-empty")

        reference_fields = (
            ("item_type_ref", self.item_type_ref),
            ("key_type_ref", self.key_type_ref),
            ("value_type_ref", self.value_type_ref),
            ("additional_type_ref", self.additional_type_ref),
        )
        for field_name, reference in reference_fields:
            if reference is not None:
                _require_type_reference(field_name, reference)

        if not isinstance(self.member_type_refs, tuple):
            raise ComponentTypeValidationError("member_type_refs must be a tuple")
        for index, reference in enumerate(self.member_type_refs):
            _require_type_reference(f"member_type_refs[{index}]", reference)
        if (
            self.kind is ComponentTypeKind.UNION
            and len(set(self.member_type_refs)) != len(self.member_type_refs)
        ):
            raise ComponentTypeValidationError(
                "union member_type_refs must not contain duplicates"
            )

        if not isinstance(self.fields, tuple) or any(
            not isinstance(item, ComponentTypeFieldSpec) for item in self.fields
        ):
            raise ComponentTypeValidationError(
                "fields must be a tuple of ComponentTypeFieldSpec"
            )
        field_names = tuple(item.name for item in self.fields)
        if len(self.fields) > _MAX_TYPE_NODES:
            raise ComponentTypeValidationError(
                "structured type exceeds max field count"
            )
        if len(self.member_type_refs) > _MAX_TYPE_NODES:
            raise ComponentTypeValidationError(
                "type definition exceeds max member count"
            )
        if len(set(field_names)) != len(field_names):
            raise ComponentTypeValidationError(
                "structured type field names must be unique"
            )

        if not isinstance(self.enum_values, tuple):
            raise ComponentTypeValidationError("enum_values must be a tuple")
        if len(self.enum_values) > _MAX_ENUM_VALUES:
            raise ComponentTypeValidationError("enum exceeds max enum values")
        if any(
            not isinstance(item, str) or len(item) > _MAX_ENUM_VALUE_LENGTH
            for item in self.enum_values
        ):
            raise ComponentTypeValidationError(
                "enum_values must contain canonical JSON strings"
            )
        if len(set(self.enum_values)) != len(self.enum_values):
            raise ComponentTypeValidationError("enum_values must be unique")

        for index, encoded in enumerate(self.enum_values):
            try:
                decoded = json.loads(encoded)
            except (TypeError, ValueError, json.JSONDecodeError) as exc:
                raise ComponentTypeValidationError(
                    f"enum_values[{index}] is not valid JSON"
                ) from exc
            if isinstance(decoded, (dict, list)):
                raise ComponentTypeValidationError(
                    "enum values must be JSON scalar values"
                )
            if _canonical_json(decoded, field_name="enum value") != encoded:
                raise ComponentTypeValidationError(
                    "enum values must use canonical JSON encoding"
                )
        if self.enum_values:
            decoded_values = [json.loads(item) for item in self.enum_values]
            value_kinds = {type(item) for item in decoded_values}
            if len(value_kinds) != 1:
                raise ComponentTypeValidationError(
                    "enum values must have one consistent scalar type"
                )

        self._validate_constraints()
        self._validate_kind_shape()

    def _validate_constraints(self) -> None:
        for field_name, value in (
            ("minimum", self.minimum),
            ("maximum", self.maximum),
        ):
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or (isinstance(value, float) and not math.isfinite(value))
                or (isinstance(value, int) and value.bit_length() > _MAX_NUMERIC_BITS)
            ):
                raise ComponentTypeValidationError(
                    f"{field_name} must be a finite number"
                )
        if (
            self.minimum is not None
            and self.maximum is not None
            and self.minimum > self.maximum
        ):
            raise ComponentTypeValidationError(
                "minimum must not exceed maximum"
            )
        for field_name, value in (
            ("min_length", self.min_length),
            ("max_length", self.max_length),
        ):
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, int)
                or value < 0
                or value > _MAX_DECLARED_STRING_LENGTH
            ):
                raise ComponentTypeValidationError(
                    f"{field_name} must be a non-negative integer"
                )
        if (
            self.min_length is not None
            and self.max_length is not None
            and self.min_length > self.max_length
        ):
            raise ComponentTypeValidationError(
                "min_length must not exceed max_length"
            )

    def _validate_kind_shape(self) -> None:
        has_scalar = self.scalar_type is not None
        if has_scalar and not isinstance(self.scalar_type, ComponentScalarType):
            raise ComponentTypeValidationError(
                "scalar_type must be ComponentScalarType"
            )

        numeric = self.minimum is not None or self.maximum is not None
        sized = self.min_length is not None or self.max_length is not None

        if self.kind is ComponentTypeKind.SCALAR:
            if not has_scalar:
                raise ComponentTypeValidationError(
                    "scalar types require scalar_type"
                )
            if (
                self.item_type_ref is not None
                or self.member_type_refs
                or self.key_type_ref is not None
                or self.value_type_ref is not None
                or self.fields
                or self.additional_type_ref is not None
                or self.enum_values
            ):
                raise ComponentTypeValidationError(
                    "scalar types cannot declare compound type members"
                )
            if numeric and self.scalar_type not in {
                ComponentScalarType.INTEGER,
                ComponentScalarType.NUMBER,
            }:
                raise ComponentTypeValidationError(
                    "numeric bounds apply only to integer or number types"
                )
            if sized and self.scalar_type is not ComponentScalarType.STRING:
                raise ComponentTypeValidationError(
                    "length constraints apply only to string types"
                )
            if (
                self.scalar_type is ComponentScalarType.STRING
                and self.max_length is None
            ):
                raise ComponentTypeValidationError(
                    "string types must declare a finite max_length"
                )
            return

        if has_scalar or numeric or sized:
            raise ComponentTypeValidationError(
                "scalar constraints are valid only on scalar types"
            )

        if self.kind is ComponentTypeKind.ENUM:
            if not self.enum_values:
                raise ComponentTypeValidationError(
                    "enum types require at least one enum value"
                )
            self._require_no_compound_members()
            return

        if self.enum_values:
            raise ComponentTypeValidationError(
                "enum_values are valid only on enum types"
            )

        if self.kind is ComponentTypeKind.ARRAY:
            if self.item_type_ref is None:
                raise ComponentTypeValidationError(
                    "array types require item_type_ref"
                )
            self._require_no_other_members(allow_item=True)
            return

        if self.kind is ComponentTypeKind.TUPLE:
            self._require_no_other_members(allow_members=True)
            return

        if self.kind is ComponentTypeKind.MAP:
            if self.key_type_ref is None or self.value_type_ref is None:
                raise ComponentTypeValidationError(
                    "map types require key_type_ref and value_type_ref"
                )
            self._require_no_other_members(allow_map=True)
            return

        if self.kind is ComponentTypeKind.STRUCT:
            if not self.fields:
                raise ComponentTypeValidationError(
                    "structured types require at least one field"
                )
            self._require_no_other_members(allow_struct=True)
            return

        if self.kind is ComponentTypeKind.UNION:
            if len(self.member_type_refs) < 2:
                raise ComponentTypeValidationError(
                    "union types require at least two distinct members"
                )
            self._require_no_other_members(allow_members=True)
            return

        raise ComponentTypeValidationError("unsupported component type kind")

    def _require_no_compound_members(self) -> None:
        if (
            self.item_type_ref is not None
            or self.member_type_refs
            or self.key_type_ref is not None
            or self.value_type_ref is not None
            or self.fields
            or self.additional_type_ref is not None
        ):
            raise ComponentTypeValidationError(
                "enum types cannot declare compound type members"
            )

    def _require_no_other_members(
        self,
        *,
        allow_item: bool = False,
        allow_members: bool = False,
        allow_map: bool = False,
        allow_struct: bool = False,
    ) -> None:
        if not allow_item and self.item_type_ref is not None:
            raise ComponentTypeValidationError(
                "this type kind cannot declare item_type_ref"
            )
        if not allow_members and self.member_type_refs:
            raise ComponentTypeValidationError(
                "this type kind cannot declare member_type_refs"
            )
        if not allow_map and (
            self.key_type_ref is not None or self.value_type_ref is not None
        ):
            raise ComponentTypeValidationError(
                "this type kind cannot declare map references"
            )
        if not allow_struct and (
            self.fields or self.additional_type_ref is not None
        ):
            raise ComponentTypeValidationError(
                "this type kind cannot declare structured fields"
            )

    def references(self) -> tuple[str, ...]:
        """Return outgoing type references in deterministic declaration order."""
        references: list[str] = []
        if self.item_type_ref is not None:
            references.append(self.item_type_ref)
        references.extend(self.member_type_refs)
        if self.key_type_ref is not None:
            references.append(self.key_type_ref)
        if self.value_type_ref is not None:
            references.append(self.value_type_ref)
        references.extend(
            item.type_ref for item in sorted(self.fields, key=lambda value: value.name)
        )
        if self.additional_type_ref is not None:
            references.append(self.additional_type_ref)
        return tuple(references)

    def to_mapping(self) -> dict[str, object]:
        return {
            "type_ref": self.type_ref,
            "kind": self.kind.value,
            "description": self.description,
            "scalar_type": (
                self.scalar_type.value if self.scalar_type is not None else None
            ),
            "item_type_ref": self.item_type_ref,
            "member_type_refs": list(self.member_type_refs),
            "key_type_ref": self.key_type_ref,
            "value_type_ref": self.value_type_ref,
            "fields": [
                item.to_mapping()
                for item in sorted(self.fields, key=lambda value: value.name)
            ],
            "additional_type_ref": self.additional_type_ref,
            "enum_values": sorted(self.enum_values),
            "minimum": self.minimum,
            "maximum": self.maximum,
            "min_length": self.min_length,
            "max_length": self.max_length,
        }


@dataclass(frozen=True, slots=True)
class ComponentTypeGraphSpec:
    """Finite immutable graph of named, versioned component value types.

    Recursive references are legal. The graph itself is validated iteratively;
    values are checked with a separate bounded worklist.
    """

    types: tuple[ComponentTypeSpec, ...]
    max_type_nodes: int = 4096
    max_value_nodes: int = 16384
    max_value_depth: int = 128
    graph_ref: str | None = None

    def __post_init__(self) -> None:
        if self.graph_ref is not None and (
            not isinstance(self.graph_ref, str)
            or _TYPE_GRAPH_REFERENCE_PATTERN.fullmatch(self.graph_ref) is None
        ):
            raise ComponentTypeValidationError(
                "graph_ref must be a versioned type-graph: reference"
            )
        if not isinstance(self.types, tuple) or any(
            not isinstance(item, ComponentTypeSpec) for item in self.types
        ):
            raise ComponentTypeValidationError(
                "types must be a tuple of ComponentTypeSpec"
            )
        limits = (
            ("max_type_nodes", self.max_type_nodes, _MAX_TYPE_NODES),
            ("max_value_nodes", self.max_value_nodes, _MAX_VALUE_NODES),
            ("max_value_depth", self.max_value_depth, _MAX_VALUE_DEPTH),
        )
        for field_name, value, hard_limit in limits:
            if (
                isinstance(value, bool)
                or not isinstance(value, int)
                or value < 1
                or value > hard_limit
            ):
                raise ComponentTypeValidationError(
                    f"{field_name} must be between 1 and {hard_limit}"
                )
        if len(self.types) > self.max_type_nodes:
            raise ComponentTypeValidationError(
                "type graph exceeds max_type_nodes"
            )

        by_ref: dict[str, ComponentTypeSpec] = {}
        for item in self.types:
            if item.type_ref in by_ref:
                raise ComponentTypeValidationError(
                    f"duplicate type definition: {item.type_ref}"
                )
            by_ref[item.type_ref] = item

        edge_count = 0
        enum_value_count = 0
        enum_value_length = 0
        for item in self.types:
            enum_value_count += len(item.enum_values)
            enum_value_length += sum(len(value) for value in item.enum_values)
            if (
                enum_value_count > _MAX_TOTAL_ENUM_VALUES
                or enum_value_length > _MAX_TOTAL_ENUM_LENGTH
            ):
                raise ComponentTypeValidationError(
                    "type graph exceeds total enum value limits"
                )
            references = item.references()
            edge_count += len(references)
            if edge_count > _MAX_TYPE_EDGES:
                raise ComponentTypeValidationError(
                    "type graph exceeds max type edges"
                )
            for reference in references:
                if reference not in by_ref:
                    raise ComponentTypeValidationError(
                        f"{item.type_ref} references unknown type {reference}"
                    )
            if item.kind is ComponentTypeKind.MAP:
                key_type_ref = item.key_type_ref
                if key_type_ref is None:
                    raise ComponentTypeValidationError(
                        "map definition is missing key_type_ref"
                    )
                key_type = by_ref[key_type_ref]
                if (
                    key_type.kind is not ComponentTypeKind.SCALAR
                    or key_type.scalar_type is not ComponentScalarType.STRING
                ):
                    raise ComponentTypeValidationError(
                        "map key types must resolve to scalar string types"
                    )

    def get(self, type_ref: str) -> ComponentTypeSpec:
        """Resolve one exact versioned reference without creating runtime state."""
        _require_type_reference("type_ref", type_ref)
        for item in self.types:
            if item.type_ref == type_ref:
                return item
        raise ComponentTypeValidationError(f"unknown type reference: {type_ref}")

    def walk(self, type_ref: str) -> tuple[str, ...]:
        """Return the reachable graph nodes once, using deterministic iteration."""
        root = self.get(type_ref)
        by_ref = {item.type_ref: item for item in self.types}
        visited: set[str] = set()
        pending = [root.type_ref]
        ordered: list[str] = []
        while pending:
            current_ref = pending.pop()
            if current_ref in visited:
                continue
            visited.add(current_ref)
            if len(visited) > self.max_type_nodes:
                raise ComponentTypeValidationError(
                    "type graph traversal exceeds max_type_nodes"
                )
            ordered.append(current_ref)
            children = by_ref[current_ref].references()
            pending.extend(reversed(children))
        return tuple(ordered)

    def validate_model(self, model: ComponentModelSpec) -> None:
        """Ensure every property in one model resolves in this type graph."""
        if not isinstance(model, ComponentModelSpec):
            raise ComponentTypeValidationError(
                "model must be ComponentModelSpec"
            )
        if model.type_graph_ref is None:
            raise ComponentTypeValidationError(
                "model must declare type_graph_ref before graph validation"
            )
        if self.graph_ref is None:
            raise ComponentTypeValidationError(
                "type graph must declare graph_ref before model validation"
            )
        if model.type_graph_ref != self.graph_ref:
            raise ComponentTypeValidationError(
                "model type_graph_ref does not match this graph"
            )
        references = [item.type_ref for item in model.properties]
        references.extend(item.type_ref for item in model.input_contracts)
        references.extend(item.type_ref for item in model.output_contracts)
        for type_ref in references:
            self.get(type_ref)
        for property_spec in model.properties:
            if property_spec.default_json is not None:
                self.validate_value(
                    property_spec.type_ref,
                    json.loads(property_spec.default_json),
                )
            if property_spec.inheritance_constraint_json is None:
                continue
            constraint = json.loads(property_spec.inheritance_constraint_json)
            type_spec = self.get(property_spec.type_ref)
            if property_spec.inheritance is ComponentPropertyInheritance.INTERSECT:
                for allowed_value in constraint:
                    self.validate_value(property_spec.type_ref, allowed_value)
            elif property_spec.inheritance in {
                ComponentPropertyInheritance.MULTIPLY,
                ComponentPropertyInheritance.MINIMUM,
            }:
                if (
                    type_spec.kind is not ComponentTypeKind.SCALAR
                    or type_spec.scalar_type not in {
                        ComponentScalarType.INTEGER,
                        ComponentScalarType.NUMBER,
                    }
                ):
                    raise ComponentTypeValidationError(
                        "multiply and minimum inheritance require "
                        "numeric scalar properties"
                    )
                self.validate_value(property_spec.type_ref, constraint)

    def validate_value(self, type_ref: str, value: object) -> None:
        """Validate a JSON-compatible value with a bounded iterative worklist."""
        self.get(type_ref)
        by_ref = {item.type_ref: item for item in self.types}
        states: list[list[_ValueTask]] = [[
            (type_ref, value, "$", 0, frozenset())
        ]]
        scheduled = 1
        last_error = "no union alternative matched"

        while states:
            pending = states.pop()
            branch_valid = True
            while pending:
                current_ref, current_value, path, depth, ancestors = pending.pop()
                if depth > self.max_value_depth:
                    last_error = f"value at {path} exceeds max_value_depth"
                    branch_valid = False
                    break
                spec = by_ref[current_ref]
                try:
                    if spec.kind is ComponentTypeKind.UNION:
                        additional = len(spec.member_type_refs) * (len(pending) + 1)
                        if scheduled + additional > self.max_value_nodes:
                            raise ComponentTypeValidationError(
                                "value validation exceeds max_value_nodes"
                            )
                        scheduled += additional
                        for member_ref in reversed(spec.member_type_refs):
                            alternative = list(pending)
                            alternative.append((
                                member_ref,
                                current_value,
                                path,
                                depth,
                                ancestors,
                            ))
                            states.append(alternative)
                        branch_valid = False
                        break

                    children = self._value_children(
                        spec,
                        current_value,
                        path,
                        depth,
                        ancestors,
                        max_children=self.max_value_nodes - scheduled,
                    )
                    if scheduled + len(children) > self.max_value_nodes:
                        raise ComponentTypeValidationError(
                            "value validation exceeds max_value_nodes"
                        )
                    scheduled += len(children)
                    pending.extend(reversed(children))
                except ComponentTypeValidationError as exc:
                    last_error = str(exc)
                    branch_valid = False
                    break
            if branch_valid and not pending:
                return

        raise ComponentTypeValidationError(
            f"value does not satisfy {type_ref}: {last_error}"
        )

    @staticmethod
    def _value_children(
        spec: ComponentTypeSpec,
        value: object,
        path: str,
        depth: int,
        ancestors: frozenset[int],
        *,
        max_children: int,
    ) -> list[_ValueTask]:
        children: list[_ValueTask] = []
        if spec.kind is ComponentTypeKind.SCALAR:
            ComponentTypeGraphSpec._validate_scalar(spec, value, path)
            return children

        if spec.kind is ComponentTypeKind.ENUM:
            try:
                encoded = _canonical_json(value, field_name=f"value at {path}")
            except ComponentTypeValidationError:
                encoded = ""
            if encoded not in spec.enum_values:
                raise ComponentTypeValidationError(
                    f"value at {path} is not an allowed enum value"
                )
            return children

        if spec.kind in {ComponentTypeKind.ARRAY, ComponentTypeKind.TUPLE}:
            if type(value) not in (list, tuple):
                raise ComponentTypeValidationError(
                    f"value at {path} must be an array or tuple"
                )
            identity = id(value)
            if identity in ancestors:
                raise ComponentTypeValidationError(
                    f"cyclic value encountered at {path}"
                )
            next_ancestors = ancestors | {identity}
            if len(value) > max_children:
                raise ComponentTypeValidationError(
                    f"value at {path} exceeds max_value_nodes"
                )
            if spec.kind is ComponentTypeKind.ARRAY:
                item_ref = spec.item_type_ref
                if item_ref is None:
                    raise ComponentTypeValidationError(
                        "array definition has no item_type_ref"
                    )
                references = (item_ref,) * len(value)
            else:
                if len(value) != len(spec.member_type_refs):
                    raise ComponentTypeValidationError(
                        f"value at {path} must contain "
                        f"{len(spec.member_type_refs)} tuple items"
                    )
                references = spec.member_type_refs
            for index, (reference, item) in enumerate(zip(
                references,
                value,
                strict=True,
            )):
                children.append((
                    reference,
                    item,
                    f"{path}[{index}]",
                    depth + 1,
                    next_ancestors,
                ))
            return children

        if spec.kind is ComponentTypeKind.MAP:
            if type(value) is not dict:
                raise ComponentTypeValidationError(
                    f"value at {path} must be a JSON object mapping"
                )
            identity = id(value)
            if identity in ancestors:
                raise ComponentTypeValidationError(
                    f"cyclic value encountered at {path}"
                )
            if len(value) * 2 > max_children:
                raise ComponentTypeValidationError(
                    f"value at {path} exceeds max_value_nodes"
                )
            key_type_ref = spec.key_type_ref
            value_type_ref = spec.value_type_ref
            if key_type_ref is None or value_type_ref is None:
                raise ComponentTypeValidationError("map definition is incomplete")
            if any(type(key) is not str for key in value):
                raise ComponentTypeValidationError(
                    f"map keys at {path} must be strings"
                )
            next_ancestors = ancestors | {identity}
            for key, item in sorted(value.items()):
                children.append((
                    key_type_ref,
                    key,
                    f"{path}.<key>",
                    depth + 1,
                    next_ancestors,
                ))
                children.append((
                    value_type_ref,
                    item,
                    f"{path}[{key!r}]",
                    depth + 1,
                    next_ancestors,
                ))
            return children

        if spec.kind is ComponentTypeKind.STRUCT:
            if type(value) is not dict:
                raise ComponentTypeValidationError(
                    f"value at {path} must be a JSON object mapping"
                )
            identity = id(value)
            if identity in ancestors:
                raise ComponentTypeValidationError(
                    f"cyclic value encountered at {path}"
                )
            if any(type(key) is not str for key in value):
                raise ComponentTypeValidationError(
                    f"structured value at {path} must use string keys"
                )
            if len(value) > max_children:
                raise ComponentTypeValidationError(
                    f"value at {path} exceeds max_value_nodes"
                )
            next_ancestors = ancestors | {identity}
            declared = {item.name: item for item in spec.fields}
            for field_spec in sorted(spec.fields, key=lambda item: item.name):
                if field_spec.name not in value:
                    if field_spec.required:
                        raise ComponentTypeValidationError(
                            f"required field {field_spec.name!r} is missing at {path}"
                        )
                    continue
                children.append((
                    field_spec.type_ref,
                    value[field_spec.name],
                    f"{path}.{field_spec.name}",
                    depth + 1,
                    next_ancestors,
                ))
            for key, item in sorted(value.items()):
                if key in declared:
                    continue
                if spec.additional_type_ref is None:
                    raise ComponentTypeValidationError(
                        f"unexpected field {key!r} at {path}"
                    )
                children.append((
                    spec.additional_type_ref,
                    item,
                    f"{path}.{key}",
                    depth + 1,
                    next_ancestors,
                ))
            return children

        raise ComponentTypeValidationError(
            f"unsupported type kind at {path}: {spec.kind.value}"
        )

    @staticmethod
    def _validate_scalar(
        spec: ComponentTypeSpec,
        value: object,
        path: str,
    ) -> None:
        scalar_type = spec.scalar_type
        if scalar_type is None:
            raise ComponentTypeValidationError(
                f"scalar definition is incomplete at {path}"
            )
        valid = (
            (scalar_type is ComponentScalarType.STRING and type(value) is str)
            or (
                scalar_type is ComponentScalarType.INTEGER
                and type(value) is int
            )
            or (
                scalar_type is ComponentScalarType.NUMBER
                and type(value) in (int, float)
                and (type(value) is not float or math.isfinite(value))
            )
            or (scalar_type is ComponentScalarType.BOOLEAN and type(value) is bool)
            or (scalar_type is ComponentScalarType.NULL and value is None)
        )
        if not valid:
            raise ComponentTypeValidationError(
                f"value at {path} must be {scalar_type.value}"
            )
        if type(value) is int and value.bit_length() > _MAX_NUMERIC_BITS:
            raise ComponentTypeValidationError(
                f"integer value at {path} exceeds numeric representation limit"
            )
        if scalar_type in {
            ComponentScalarType.INTEGER,
            ComponentScalarType.NUMBER,
        }:
            if type(value) not in (int, float):
                raise ComponentTypeValidationError(
                    f"value at {path} must be {scalar_type.value}"
                )
            if spec.minimum is not None and value < spec.minimum:
                raise ComponentTypeValidationError(
                    f"value at {path} is below minimum {spec.minimum}"
                )
            if spec.maximum is not None and value > spec.maximum:
                raise ComponentTypeValidationError(
                    f"value at {path} exceeds maximum {spec.maximum}"
                )
        if scalar_type is ComponentScalarType.STRING:
            if type(value) is not str:
                raise ComponentTypeValidationError(
                    f"value at {path} must be string"
                )
            if spec.min_length is not None and len(value) < spec.min_length:
                raise ComponentTypeValidationError(
                    f"value at {path} is shorter than min_length"
                )
            if spec.max_length is not None and len(value) > spec.max_length:
                raise ComponentTypeValidationError(
                    f"value at {path} exceeds max_length"
                )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": COMPONENT_TYPE_GRAPH_SCHEMA,
            "graph_ref": self.graph_ref,
            "types": [
                item.to_mapping()
                for item in sorted(self.types, key=lambda value: value.type_ref)
            ],
            "max_type_nodes": self.max_type_nodes,
            "max_value_nodes": self.max_value_nodes,
            "max_value_depth": self.max_value_depth,
        }

    @property
    def digest(self) -> str:
        payload = json.dumps(
            self.to_mapping(),
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return f"sha256:{hashlib.sha256(payload).hexdigest()}"


__all__ = [
    "COMPONENT_TYPE_GRAPH_SCHEMA",
    "ComponentScalarType",
    "ComponentTypeFieldSpec",
    "ComponentTypeGraphSpec",
    "ComponentTypeKind",
    "ComponentTypeSpec",
    "ComponentTypeValidationError",
]
