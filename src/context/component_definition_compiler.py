"""Compile declarative component type graphs and models from components.ini.

The compiler translates ConfigObj mappings into the existing immutable contracts.
It does not import component implementations, create classes or instances, or
grant runtime capabilities.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TypeVar

from contracts.component_model import (
    ComponentIOContractSpec,
    ComponentModelSpec,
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
    ComponentTypeFieldSpec,
    ComponentTypeGraphSpec,
    ComponentTypeKind,
    ComponentTypeSpec,
)

_Enum = TypeVar("_Enum", bound=StrEnum)


class ComponentDefinitionCompilationError(ValueError):
    """A components.ini type graph or model declaration is invalid."""


@dataclass(frozen=True, slots=True)
class CompiledComponentDefinitions:
    """Immutable, canonical lookup tables for compiled component declarations."""

    type_graphs: Mapping[str, ComponentTypeGraphSpec]
    models: Mapping[str, ComponentModelSpec]


def _mapping(value: object, field: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ComponentDefinitionCompilationError(
            f"{field} must be a ConfigObj section"
        )
    if any(not isinstance(key, str) for key in value):
        raise ComponentDefinitionCompilationError(
            f"{field} contains a non-string declaration key"
        )
    return value


def _text(
    declaration: Mapping[str, object],
    key: str,
    field: str,
    *,
    default: str | None = None,
) -> str:
    value = declaration.get(key, default)
    if not isinstance(value, str) or not value.strip():
        raise ComponentDefinitionCompilationError(
            f"{field}.{key} must be a non-empty string"
        )
    return value.strip()


def _optional_text(
    declaration: Mapping[str, object],
    key: str,
    field: str,
) -> str | None:
    value = declaration.get(key)
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ComponentDefinitionCompilationError(
            f"{field}.{key} must be a string when declared"
        )
    normalized = value.strip()
    return normalized or None


def _sequence(
    declaration: Mapping[str, object],
    key: str,
    field: str,
    *,
    default: tuple[str, ...] = (),
) -> tuple[str, ...]:
    value = declaration.get(key)
    if value is None or value == "":
        return default
    if isinstance(value, str):
        values = tuple(item.strip() for item in value.split(","))
    elif isinstance(value, (list, tuple)):
        if any(not isinstance(item, str) for item in value):
            raise ComponentDefinitionCompilationError(
                f"{field}.{key} must contain only strings"
            )
        values = tuple(item.strip() for item in value)
    else:
        raise ComponentDefinitionCompilationError(
            f"{field}.{key} must be a string list"
        )
    if any(not item for item in values):
        raise ComponentDefinitionCompilationError(
            f"{field}.{key} must not contain empty items"
        )
    return values


def _boolean(
    declaration: Mapping[str, object],
    key: str,
    field: str,
    *,
    default: bool,
) -> bool:
    value = declaration.get(key, default)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in {"true", "yes", "1"}:
            return True
        if normalized in {"false", "no", "0"}:
            return False
    raise ComponentDefinitionCompilationError(
        f"{field}.{key} must be a boolean"
    )


def _integer(
    declaration: Mapping[str, object],
    key: str,
    field: str,
    *,
    default: int | None = None,
) -> int | None:
    value = declaration.get(key, default)
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ComponentDefinitionCompilationError(
            f"{field}.{key} must be an integer"
        )
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value.strip(), 10)
        except ValueError:
            pass
    raise ComponentDefinitionCompilationError(
        f"{field}.{key} must be an integer"
    )


def _number(
    declaration: Mapping[str, object],
    key: str,
    field: str,
) -> int | float | None:
    value = declaration.get(key)
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ComponentDefinitionCompilationError(
            f"{field}.{key} must be a finite number"
        )
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        try:
            parsed = float(value.strip())
        except ValueError:
            raise ComponentDefinitionCompilationError(
                f"{field}.{key} must be a finite number"
            ) from None
        if parsed.is_integer():
            return int(parsed)
        return parsed
    raise ComponentDefinitionCompilationError(
        f"{field}.{key} must be a finite number"
    )


def _enum(enum_type: type[_Enum], value: str, field: str) -> _Enum:
    try:
        return enum_type(value)
    except ValueError as exc:
        allowed = ", ".join(item.value for item in enum_type)
        raise ComponentDefinitionCompilationError(
            f"{field} has unsupported value {value!r}; expected one of {allowed}"
        ) from exc


def _canonical_enum_values(
    declaration: Mapping[str, object],
    field: str,
) -> tuple[str, ...]:
    encoded_values = declaration.get("enum_values_json")
    if encoded_values is not None:
        if isinstance(encoded_values, str):
            raw_values = (encoded_values,)
        elif isinstance(encoded_values, (list, tuple)) and all(
            isinstance(item, str) for item in encoded_values
        ):
            raw_values = tuple(encoded_values)
        else:
            raise ComponentDefinitionCompilationError(
                f"{field}.enum_values_json must be a list of JSON scalar values"
            )
        canonical_values: list[str] = []
        for index, raw in enumerate(raw_values):
            try:
                value = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ComponentDefinitionCompilationError(
                    f"{field}.enum_values_json[{index}] is not valid JSON"
                ) from exc
            if isinstance(value, (dict, list)):
                raise ComponentDefinitionCompilationError(
                    f"{field}.enum_values_json values must be JSON scalars"
                )
            canonical_values.append(json.dumps(
                value,
                ensure_ascii=False,
                allow_nan=False,
                sort_keys=True,
                separators=(",", ":"),
            ))
        return tuple(canonical_values)

    values = _sequence(declaration, "enum_values", field)
    return tuple(json.dumps(
        item,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ) for item in values)


def _compile_type(
    type_id: str,
    declaration: Mapping[str, object],
    field: str,
) -> ComponentTypeSpec:
    kind = _enum(
        ComponentTypeKind,
        _text(declaration, "kind", field),
        f"{field}.kind",
    )
    scalar_value = _optional_text(declaration, "scalar_type", field)
    scalar_type = (
        _enum(ComponentScalarType, scalar_value, f"{field}.scalar_type")
        if scalar_value is not None
        else None
    )
    fields_section = declaration.get("fields", {})
    fields_mapping = _mapping(fields_section, f"{field}.fields")
    fields = tuple(
        ComponentTypeFieldSpec(
            name=name,
            type_ref=_text(
                _mapping(value, f"{field}.fields.{name}"),
                "type_ref",
                f"{field}.fields.{name}",
            ),
            required=_boolean(
                _mapping(value, f"{field}.fields.{name}"),
                "required",
                f"{field}.fields.{name}",
                default=True,
            ),
        )
        for name, value in fields_mapping.items()
    )
    try:
        return ComponentTypeSpec(
            type_ref=_text(declaration, "type_ref", field),
            kind=kind,
            description=_text(declaration, "description", field),
            scalar_type=scalar_type,
            item_type_ref=_optional_text(declaration, "item_type_ref", field),
            member_type_refs=_sequence(
                declaration, "member_type_refs", field
            ),
            key_type_ref=_optional_text(declaration, "key_type_ref", field),
            value_type_ref=_optional_text(declaration, "value_type_ref", field),
            fields=fields,
            additional_type_ref=_optional_text(
                declaration, "additional_type_ref", field
            ),
            enum_values=_canonical_enum_values(declaration, field),
            minimum=_number(declaration, "minimum", field),
            maximum=_number(declaration, "maximum", field),
            min_length=_integer(declaration, "min_length", field),
            max_length=_integer(declaration, "max_length", field),
        )
    except (TypeError, ValueError) as exc:
        if isinstance(exc, ComponentDefinitionCompilationError):
            raise
        raise ComponentDefinitionCompilationError(
            f"{field} is invalid: {exc}"
        ) from exc


def _compile_type_graphs(
    configuration: Mapping[str, object],
) -> dict[str, ComponentTypeGraphSpec]:
    section = _mapping(
        configuration.get("component_type_graphs"),
        "components.ini [component_type_graphs]",
    )
    if not section:
        raise ComponentDefinitionCompilationError(
            "components.ini [component_type_graphs] must not be empty"
        )
    compiled: dict[str, ComponentTypeGraphSpec] = {}
    for graph_id, raw_graph in section.items():
        field = f"component_type_graphs.{graph_id}"
        declaration = _mapping(raw_graph, field)
        raw_types = _mapping(declaration.get("types"), f"{field}.types")
        if not raw_types:
            raise ComponentDefinitionCompilationError(
                f"{field}.types must not be empty"
            )
        types = tuple(
            _compile_type(
                type_id,
                _mapping(raw_type, f"{field}.types.{type_id}"),
                f"{field}.types.{type_id}",
            )
            for type_id, raw_type in raw_types.items()
        )
        max_type_nodes = _integer(
            declaration, "max_type_nodes", field, default=4096
        )
        max_value_nodes = _integer(
            declaration, "max_value_nodes", field, default=16384
        )
        max_value_depth = _integer(
            declaration, "max_value_depth", field, default=128
        )
        try:
            graph = ComponentTypeGraphSpec(
                graph_ref=_text(declaration, "graph_ref", field),
                types=types,
                max_type_nodes=(
                    4096 if max_type_nodes is None else max_type_nodes
                ),
                max_value_nodes=(
                    16384 if max_value_nodes is None else max_value_nodes
                ),
                max_value_depth=(
                    128 if max_value_depth is None else max_value_depth
                ),
            )
        except (TypeError, ValueError) as exc:
            raise ComponentDefinitionCompilationError(
                f"{field} is invalid: {exc}"
            ) from exc
        if graph.graph_ref in compiled:
            raise ComponentDefinitionCompilationError(
                f"duplicate type graph reference: {graph.graph_ref}"
            )
        compiled[graph.graph_ref] = graph
    return compiled


def _compile_property(
    property_name: str,
    raw_property: object,
    field: str,
) -> ComponentPropertySpec:
    declaration = _mapping(raw_property, field)
    try:
        return ComponentPropertySpec(
            name=property_name,
            type_ref=_text(declaration, "type_ref", field),
            description=_text(declaration, "description", field),
            scope=_enum(
                ComponentPropertyScope,
                _text(declaration, "scope", field),
                f"{field}.scope",
            ),
            mutability=_enum(
                ComponentPropertyMutability,
                _text(declaration, "mutability", field, default="immutable"),
                f"{field}.mutability",
            ),
            visibility=_enum(
                ComponentPropertyVisibility,
                _text(declaration, "visibility", field, default="internal"),
                f"{field}.visibility",
            ),
            default_json=_optional_text(declaration, "default_json", field),
            default_origin_ref=_optional_text(
                declaration, "default_origin_ref", field
            ),
            inheritance=_enum(
                ComponentPropertyInheritance,
                _text(declaration, "inheritance", field, default="never"),
                f"{field}.inheritance",
            ),
            operations=frozenset(
                _enum(ComponentPropertyOperation, item, f"{field}.operations")
                for item in _sequence(
                    declaration, "operations", field, default=("read",)
                )
            ),
            transmission=_enum(
                ComponentPropertyTransmission,
                _text(declaration, "transmission", field, default="local_only"),
                f"{field}.transmission",
            ),
            observation=_enum(
                ComponentPropertyObservation,
                _text(declaration, "observation", field, default="none"),
                f"{field}.observation",
            ),
            aliases=_sequence(declaration, "aliases", field),
            validator_refs=_sequence(declaration, "validator_refs", field),
            provenance_refs=_sequence(declaration, "provenance_refs", field),
            inheritance_constraint_json=_optional_text(
                declaration, "inheritance_constraint_json", field
            ),
            inheritance_unit=_optional_text(
                declaration, "inheritance_unit", field
            ),
        )
    except (TypeError, ValueError) as exc:
        if isinstance(exc, ComponentDefinitionCompilationError):
            raise
        raise ComponentDefinitionCompilationError(
            f"{field} is invalid: {exc}"
        ) from exc


def _compile_contracts(
    raw_contracts: object,
    field: str,
) -> tuple[ComponentIOContractSpec, ...]:
    section = _mapping(raw_contracts if raw_contracts is not None else {}, field)
    contracts: list[ComponentIOContractSpec] = []
    for contract_id, raw_contract in section.items():
        declaration = _mapping(raw_contract, f"{field}.{contract_id}")
        try:
            contracts.append(ComponentIOContractSpec(
                contract_ref=_text(
                    declaration, "contract_ref", f"{field}.{contract_id}"
                ),
                type_ref=_text(
                    declaration, "type_ref", f"{field}.{contract_id}"
                ),
            ))
        except (TypeError, ValueError) as exc:
            raise ComponentDefinitionCompilationError(
                f"{field}.{contract_id} is invalid: {exc}"
            ) from exc
    return tuple(contracts)


def _compile_model(
    model_id: str,
    raw_model: object,
) -> ComponentModelSpec:
    field = f"component_models.{model_id}"
    declaration = _mapping(raw_model, field)
    raw_properties = _mapping(
        declaration.get("properties", {}),
        f"{field}.properties",
    )
    properties = tuple(
        _compile_property(
            property_name,
            raw_property,
            f"{field}.properties.{property_name}",
        )
        for property_name, raw_property in raw_properties.items()
    )
    parent_version = _integer(
        declaration, "parent_model_version", field
    )
    try:
        return ComponentModelSpec(
            model_ref=_text(declaration, "model_ref", field),
            version=_integer(declaration, "version", field) or 0,
            metaclass_ref=_text(declaration, "metaclass_ref", field),
            purpose=_text(declaration, "purpose", field),
            type_graph_ref=_optional_text(declaration, "type_graph_ref", field),
            properties=properties,
            capability_refs=_sequence(declaration, "capability_refs", field),
            input_contracts=_compile_contracts(
                declaration.get("input_contracts"),
                f"{field}.input_contracts",
            ),
            output_contracts=_compile_contracts(
                declaration.get("output_contracts"),
                f"{field}.output_contracts",
            ),
            communication_profile_refs=_sequence(
                declaration, "communication_profile_refs", field
            ),
            lifecycle_profile_ref=_optional_text(
                declaration, "lifecycle_profile_ref", field
            ),
            observability_profile_ref=_optional_text(
                declaration, "observability_profile_ref", field
            ),
            resource_profile_ref=_optional_text(
                declaration, "resource_profile_ref", field
            ),
            security_profile_ref=_optional_text(
                declaration, "security_profile_ref", field
            ),
            provenance_refs=_sequence(declaration, "provenance_refs", field),
            parent_model_ref=_optional_text(
                declaration, "parent_model_ref", field
            ),
            parent_model_version=parent_version,
        )
    except (TypeError, ValueError) as exc:
        if isinstance(exc, ComponentDefinitionCompilationError):
            raise
        raise ComponentDefinitionCompilationError(
            f"{field} is invalid: {exc}"
        ) from exc


def _validate_model_lineage(
    models: Mapping[str, ComponentModelSpec],
) -> None:
    for model in models.values():
        parent_ref = model.parent_model_ref
        if parent_ref is None:
            continue
        parent = models.get(parent_ref)
        if parent is None or parent.version != model.parent_model_version:
            raise ComponentDefinitionCompilationError(
                f"{model.model_ref} references an unavailable parent model "
                f"{parent_ref}@{model.parent_model_version}"
            )

    for model in models.values():
        visited: set[str] = set()
        current = model
        while current.parent_model_ref is not None:
            if current.model_ref in visited:
                raise ComponentDefinitionCompilationError(
                    f"component model inheritance cycle detected at {current.model_ref}"
                )
            visited.add(current.model_ref)
            parent = models.get(current.parent_model_ref)
            if parent is None:
                break
            current = parent


def compile_component_definitions(
    configuration: Mapping[str, object],
) -> CompiledComponentDefinitions:
    """Compile [component_type_graphs] and [component_models] from components.ini.

    Declarations are resolved by exact versioned references. Unknown references,
    duplicate identities, invalid contracts, and model inheritance cycles fail
    configuration loading rather than being silently ignored.
    """
    if not isinstance(configuration, Mapping):
        raise ComponentDefinitionCompilationError(
            "components configuration must be a mapping"
        )
    graphs = _compile_type_graphs(configuration)

    models_section = _mapping(
        configuration.get("component_models"),
        "components.ini [component_models]",
    )
    if not models_section:
        raise ComponentDefinitionCompilationError(
            "components.ini [component_models] must not be empty"
        )
    models: dict[str, ComponentModelSpec] = {}
    for model_id, raw_model in models_section.items():
        model = _compile_model(model_id, raw_model)
        if model.model_ref in models:
            raise ComponentDefinitionCompilationError(
                f"duplicate component model reference: {model.model_ref}"
            )
        models[model.model_ref] = model

    _validate_model_lineage(models)
    for model in models.values():
        if model.type_graph_ref is not None:
            graph = next(
                (
                    candidate
                    for candidate in graphs.values()
                    if candidate.graph_ref == model.type_graph_ref
                ),
                None,
            )
            if graph is None:
                raise ComponentDefinitionCompilationError(
                    f"{model.model_ref} references unknown type graph "
                    f"{model.type_graph_ref}"
                )
            try:
                graph.validate_model(model)
                if model.parent_model_ref is not None:
                    parent = models[model.parent_model_ref]
                    resolve_component_model_properties(
                        model,
                        parent,
                        type_graph=graph,
                    )
            except (TypeError, ValueError) as exc:
                raise ComponentDefinitionCompilationError(
                    f"{model.model_ref} is incompatible with {model.type_graph_ref}: {exc}"
                ) from exc

    return CompiledComponentDefinitions(
        type_graphs=MappingProxyType(dict(sorted(graphs.items()))),
        models=MappingProxyType(dict(sorted(models.items()))),
    )


__all__ = [
    "CompiledComponentDefinitions",
    "ComponentDefinitionCompilationError",
    "compile_component_definitions",
]
