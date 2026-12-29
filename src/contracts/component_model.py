from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Any, NoReturn

if TYPE_CHECKING:
    from .component_types import ComponentTypeGraphSpec

COMPONENT_MODEL_SCHEMA = "missipy.component.model.v3"
_REFERENCE_PATTERN = re.compile(r"^[a-z](?:[a-z0-9_.:-]*[a-z0-9])?$")
_PROPERTY_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")
_TYPE_REFERENCE_PATTERN = re.compile(
    r"^type:[a-z][a-z0-9_.:-]*\.v[1-9][0-9]*$"
)
_TYPE_GRAPH_REFERENCE_PATTERN = re.compile(
    r"^type-graph:[a-z](?:[a-z0-9_.:-]*[a-z0-9])?\.v[1-9][0-9]*$"
)


class ComponentModelValidationError(ValueError):
    """Raised when an immutable Component model declaration is inconsistent."""


class ComponentPropertyScope(StrEnum):
    MODEL = "model"
    SPECIALIZATION = "specialization"
    INSTANCE = "instance"
    DEPLOYMENT = "deployment"
    RUNTIME = "runtime"
    COMPUTED = "computed"
    PLACEMENT = "placement"


class ComponentPropertyMutability(StrEnum):
    IMMUTABLE = "immutable"
    CONFIGURATION = "configuration"
    RUNTIME = "runtime"


class ComponentPropertyVisibility(StrEnum):
    PUBLIC = "public"
    INTERNAL = "internal"
    SENSITIVE = "sensitive"
    SECRET = "secret"


class ComponentPropertyOperation(StrEnum):
    READ = "read"
    WRITE = "write"
    DELETE = "delete"


class ComponentPropertyInheritance(StrEnum):
    NEVER = "never"
    DEFAULT = "default"
    OVERRIDE = "override"
    INTERSECT = "intersect"
    MULTIPLY = "multiply"
    MINIMUM = "minimum"


class ComponentPropertyTransmission(StrEnum):
    LOCAL_ONLY = "local_only"
    EVENT_METADATA = "event_metadata"
    DATA_HANDLE = "data_handle"
    EXPLICIT_REFERENCE = "explicit_reference"


class ComponentPropertyObservation(StrEnum):
    """Permitted detail for passive property-change observations."""

    NONE = "none"
    CHANGE_METADATA = "change_metadata"
    CHANGE_VALUE = "change_value"


def _reject_json_constant(value: str) -> NoReturn:
    raise ValueError(f"non-standard JSON constant is forbidden: {value}")


def _require_reference(
    field_name: str,
    value: object,
    *,
    prefix: str | None = None,
) -> str:
    if not isinstance(value, str) or _REFERENCE_PATTERN.fullmatch(value) is None:
        raise ComponentModelValidationError(
            f"{field_name} must be a normalized reference"
        )
    if prefix is not None and not value.startswith(prefix):
        raise ComponentModelValidationError(
            f"{field_name} must use the {prefix!r} prefix"
        )
    return value


def _require_reference_tuple(
    field_name: str,
    values: object,
    *,
    prefix: str,
) -> tuple[str, ...]:
    if not isinstance(values, tuple):
        raise ComponentModelValidationError(f"{field_name} must be a tuple")
    normalized = tuple(
        _require_reference(f"{field_name}[{index}]", value, prefix=prefix)
        for index, value in enumerate(values)
    )
    if len(set(normalized)) != len(normalized):
        raise ComponentModelValidationError(f"{field_name} must not contain duplicates")
    return normalized


@dataclass(frozen=True, slots=True)
class ComponentPropertySpec:
    """Immutable declaration of one typed property on a Component model.

    Instance, deployment and runtime values are not stored here. A default is
    represented by canonical JSON so even object/array defaults remain
    immutable as part of the specification.
    """

    name: str
    type_ref: str
    description: str
    scope: ComponentPropertyScope
    mutability: ComponentPropertyMutability = ComponentPropertyMutability.IMMUTABLE
    visibility: ComponentPropertyVisibility = ComponentPropertyVisibility.INTERNAL
    default_json: str | None = None
    default_origin_ref: str | None = None
    inheritance: ComponentPropertyInheritance = ComponentPropertyInheritance.NEVER
    operations: frozenset[ComponentPropertyOperation] = frozenset({
        ComponentPropertyOperation.READ,
    })
    transmission: ComponentPropertyTransmission = (
        ComponentPropertyTransmission.LOCAL_ONLY
    )
    observation: ComponentPropertyObservation = ComponentPropertyObservation.NONE
    aliases: tuple[str, ...] = ()
    validator_refs: tuple[str, ...] = ()
    provenance_refs: tuple[str, ...] = ()
    inheritance_constraint_json: str | None = None
    inheritance_unit: str | None = None

    def __post_init__(self) -> None:
        if (
            not isinstance(self.name, str)
            or _PROPERTY_NAME_PATTERN.fullmatch(self.name) is None
        ):
            raise ComponentModelValidationError(
                "property name must be a normalized Python-style identifier"
            )
        if (
            not isinstance(self.type_ref, str)
            or _TYPE_REFERENCE_PATTERN.fullmatch(self.type_ref) is None
        ):
            raise ComponentModelValidationError(
                "type_ref must be a versioned type: reference"
            )
        if not isinstance(self.description, str) or not self.description.strip():
            raise ComponentModelValidationError(
                "property description must be non-empty"
            )
        enum_fields = (
            ("scope", self.scope, ComponentPropertyScope),
            ("mutability", self.mutability, ComponentPropertyMutability),
            ("visibility", self.visibility, ComponentPropertyVisibility),
            ("inheritance", self.inheritance, ComponentPropertyInheritance),
            ("transmission", self.transmission, ComponentPropertyTransmission),
            ("observation", self.observation, ComponentPropertyObservation),
        )
        for field_name, value, expected_type in enum_fields:
            if not isinstance(value, expected_type):
                raise ComponentModelValidationError(
                    f"{field_name} must be {expected_type.__name__}"
                )
        if self.inheritance in {
            ComponentPropertyInheritance.INTERSECT,
            ComponentPropertyInheritance.MULTIPLY,
            ComponentPropertyInheritance.MINIMUM,
        }:
            if (
                not isinstance(self.inheritance_constraint_json, str)
                or len(self.inheritance_constraint_json) > 65536
            ):
                raise ComponentModelValidationError(
                    "restrictive inheritance policies require a bounded "
                    "inheritance_constraint_json"
                )
            try:
                constraint = json.loads(self.inheritance_constraint_json)
                canonical_constraint = json.dumps(
                    constraint,
                    ensure_ascii=False,
                    allow_nan=False,
                    sort_keys=True,
                    separators=(",", ":"),
                )
            except (TypeError, ValueError, json.JSONDecodeError) as exc:
                raise ComponentModelValidationError(
                    "inheritance_constraint_json must contain canonical finite JSON"
                ) from exc
            if canonical_constraint != self.inheritance_constraint_json:
                raise ComponentModelValidationError(
                    "inheritance_constraint_json must use canonical JSON encoding"
                )
            if self.inheritance is ComponentPropertyInheritance.INTERSECT:
                if (
                    not isinstance(constraint, list)
                    or not constraint
                    or self.inheritance_unit is not None
                ):
                    raise ComponentModelValidationError(
                        "intersect inheritance requires a non-empty JSON array "
                        "and no unit"
                    )
                encoded = [
                    json.dumps(
                        item,
                        ensure_ascii=False,
                        allow_nan=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    )
                    for item in constraint
                ]
                if len(encoded) != len(set(encoded)):
                    raise ComponentModelValidationError(
                        "intersect inheritance values must be unique"
                    )
            else:
                if (
                    isinstance(constraint, bool)
                    or not isinstance(constraint, (int, float))
                    or (isinstance(constraint, float) and not math.isfinite(constraint))
                ):
                    raise ComponentModelValidationError(
                        "multiply and minimum inheritance require "
                        "a finite numeric operand"
                    )
                if (
                    self.inheritance is ComponentPropertyInheritance.MULTIPLY
                    and constraint <= 0
                ) or (
                    self.inheritance is ComponentPropertyInheritance.MINIMUM
                    and constraint < 0
                ):
                    raise ComponentModelValidationError(
                        "multiply factors must be positive and minimum bounds "
                        "non-negative"
                    )
                if (
                    not isinstance(self.inheritance_unit, str)
                    or not self.inheritance_unit.strip()
                    or len(self.inheritance_unit) > 128
                ):
                    raise ComponentModelValidationError(
                        "multiply and minimum inheritance require a non-empty unit"
                    )
        elif (
            self.inheritance_constraint_json is not None
            or self.inheritance_unit is not None
        ):
            raise ComponentModelValidationError(
                "inheritance constraints are valid only for intersect, "
                "multiply or minimum"
            )
        if not isinstance(self.operations, frozenset) or any(
            not isinstance(item, ComponentPropertyOperation)
            for item in self.operations
        ):
            raise ComponentModelValidationError(
                "operations must be a frozenset of ComponentPropertyOperation"
            )
        if not self.operations:
            raise ComponentModelValidationError(
                "a declared property must expose at least one access operation"
            )
        if not isinstance(self.aliases, tuple):
            raise ComponentModelValidationError("aliases must be a tuple")
        if any(
            not isinstance(alias, str)
            or _PROPERTY_NAME_PATTERN.fullmatch(alias) is None
            for alias in self.aliases
        ):
            raise ComponentModelValidationError(
                "property aliases must be normalized identifiers"
            )
        if self.name in self.aliases or len(set(self.aliases)) != len(self.aliases):
            raise ComponentModelValidationError(
                "property aliases must be unique and differ from the canonical name"
            )
        _require_reference_tuple(
            "validator_refs",
            self.validator_refs,
            prefix="validator:",
        )
        if not isinstance(self.provenance_refs, tuple):
            raise ComponentModelValidationError("provenance_refs must be a tuple")
        for index, reference in enumerate(self.provenance_refs):
            _require_reference(f"provenance_refs[{index}]", reference)
        if len(set(self.provenance_refs)) != len(self.provenance_refs):
            raise ComponentModelValidationError(
                "provenance_refs must not contain duplicates"
            )

        if self.scope in {
            ComponentPropertyScope.MODEL,
            ComponentPropertyScope.SPECIALIZATION,
            ComponentPropertyScope.COMPUTED,
        } and self.mutability is not ComponentPropertyMutability.IMMUTABLE:
            raise ComponentModelValidationError(
                f"{self.scope.value} properties must be immutable"
            )
        if self.scope in {
            ComponentPropertyScope.RUNTIME,
            ComponentPropertyScope.PLACEMENT,
        } and self.mutability is not ComponentPropertyMutability.RUNTIME:
            raise ComponentModelValidationError(
                f"{self.scope.value} properties must use runtime mutability"
            )
        if (
            self.mutability is ComponentPropertyMutability.RUNTIME
            and self.scope
            not in {
                ComponentPropertyScope.RUNTIME,
                ComponentPropertyScope.PLACEMENT,
            }
        ):
            raise ComponentModelValidationError(
                "runtime mutability is valid only for runtime or placement properties"
            )
        if (
            self.mutability is ComponentPropertyMutability.IMMUTABLE
            and self.operations.intersection({
                ComponentPropertyOperation.WRITE,
                ComponentPropertyOperation.DELETE,
            })
        ):
            raise ComponentModelValidationError(
                "immutable properties cannot declare write or delete access"
            )
        if self.inheritance in {
            ComponentPropertyInheritance.INTERSECT,
            ComponentPropertyInheritance.MULTIPLY,
            ComponentPropertyInheritance.MINIMUM,
        } and self.scope not in {
            ComponentPropertyScope.MODEL,
            ComponentPropertyScope.SPECIALIZATION,
            ComponentPropertyScope.INSTANCE,
        }:
            raise ComponentModelValidationError(
                "restrictive inheritance policies require a model, "
                "specialization or instance property"
            )
        if self.scope in {
            ComponentPropertyScope.DEPLOYMENT,
            ComponentPropertyScope.RUNTIME,
            ComponentPropertyScope.COMPUTED,
            ComponentPropertyScope.PLACEMENT,
        } and self.inheritance is not ComponentPropertyInheritance.NEVER:
            raise ComponentModelValidationError(
                f"{self.scope.value} properties cannot be inherited"
            )
        if self.scope is ComponentPropertyScope.COMPUTED:
            if self.default_json is not None:
                raise ComponentModelValidationError(
                    "computed properties cannot declare inline defaults"
                )
            if ComponentPropertyOperation.READ not in self.operations:
                raise ComponentModelValidationError(
                    "computed properties must declare read access"
                )
        if self.visibility is ComponentPropertyVisibility.SECRET:
            if self.observation is not ComponentPropertyObservation.NONE:
                raise ComponentModelValidationError(
                    "secret properties cannot emit change observations"
                )
            if self.default_json is not None:
                raise ComponentModelValidationError(
                    "secret properties cannot declare an inline default"
                )
            if self.transmission is not ComponentPropertyTransmission.LOCAL_ONLY:
                raise ComponentModelValidationError(
                    "secret properties must remain local"
                )
            if self.inheritance is not ComponentPropertyInheritance.NEVER:
                raise ComponentModelValidationError(
                    "secret properties cannot be inherited"
                )
        if (
            self.visibility is ComponentPropertyVisibility.SENSITIVE
            and self.observation is ComponentPropertyObservation.CHANGE_VALUE
        ):
            raise ComponentModelValidationError(
                "sensitive properties can emit metadata observations only"
            )
        if self.observation is ComponentPropertyObservation.CHANGE_VALUE:
            if self.visibility is not ComponentPropertyVisibility.PUBLIC:
                raise ComponentModelValidationError(
                    "value observations require public property visibility"
                )
            if self.transmission is not ComponentPropertyTransmission.EVENT_METADATA:
                raise ComponentModelValidationError(
                    "value observations require event_metadata transmission"
                )
        if (
            self.observation is not ComponentPropertyObservation.NONE
            and self.scope is not ComponentPropertyScope.COMPUTED
            and self.mutability is ComponentPropertyMutability.IMMUTABLE
        ):
            raise ComponentModelValidationError(
                "observed properties must be mutable or computed"
            )
        if (
            self.observation is not ComponentPropertyObservation.NONE
            and self.scope is not ComponentPropertyScope.COMPUTED
            and not self.operations.intersection({
                ComponentPropertyOperation.WRITE,
                ComponentPropertyOperation.DELETE,
            })
        ):
            raise ComponentModelValidationError(
                "observed mutable properties must declare write or delete"
            )
        if self.default_json is None:
            if self.default_origin_ref is not None:
                raise ComponentModelValidationError(
                    "default_origin_ref requires a declared default_json"
                )
        else:
            if not isinstance(self.default_json, str):
                raise ComponentModelValidationError(
                    "default_json must be a string or None"
                )
            _require_reference("default_origin_ref", self.default_origin_ref)
            try:
                decoded = json.loads(
                    self.default_json,
                    parse_constant=_reject_json_constant,
                )
                canonical = json.dumps(
                    decoded,
                    ensure_ascii=False,
                    allow_nan=False,
                    sort_keys=True,
                    separators=(",", ":"),
                )
            except (TypeError, ValueError, json.JSONDecodeError) as exc:
                raise ComponentModelValidationError(
                    f"default_json is not valid canonical JSON: {exc}"
                ) from exc
            if canonical != self.default_json:
                raise ComponentModelValidationError(
                    "default_json must use canonical JSON encoding"
                )

    def to_mapping(self) -> dict[str, object]:
        return {
            "name": self.name,
            "type_ref": self.type_ref,
            "description": self.description,
            "scope": self.scope.value,
            "mutability": self.mutability.value,
            "visibility": self.visibility.value,
            "default_json": self.default_json,
            "default_origin_ref": self.default_origin_ref,
            "inheritance": self.inheritance.value,
            "operations": sorted(item.value for item in self.operations),
            "transmission": self.transmission.value,
            "observation": self.observation.value,
            "inheritance_constraint_json": self.inheritance_constraint_json,
            "inheritance_unit": self.inheritance_unit,
            "aliases": sorted(self.aliases),
            "validator_refs": sorted(self.validator_refs),
            "provenance_refs": sorted(self.provenance_refs),
        }


@dataclass(frozen=True, slots=True)
class ComponentIOContractSpec:
    """Typed input or output contract bound to one node in a type graph."""

    contract_ref: str
    type_ref: str

    def __post_init__(self) -> None:
        _require_reference("contract_ref", self.contract_ref, prefix="contract:")
        if (
            not isinstance(self.type_ref, str)
            or _TYPE_REFERENCE_PATTERN.fullmatch(self.type_ref) is None
        ):
            raise ComponentModelValidationError(
                "contract type_ref must be a versioned type: reference"
            )

    def to_mapping(self) -> dict[str, str]:
        return {
            "contract_ref": self.contract_ref,
            "type_ref": self.type_ref,
        }


@dataclass(frozen=True, slots=True)
class ComponentModelSpec:
    """Immutable root definition for one concrete or specialized Component model."""

    model_ref: str
    version: int
    metaclass_ref: str
    purpose: str
    type_graph_ref: str | None = None
    properties: tuple[ComponentPropertySpec, ...] = ()
    capability_refs: tuple[str, ...] = ()
    input_contracts: tuple[ComponentIOContractSpec, ...] = ()
    output_contracts: tuple[ComponentIOContractSpec, ...] = ()
    communication_profile_refs: tuple[str, ...] = ()
    lifecycle_profile_ref: str | None = None
    observability_profile_ref: str | None = None
    resource_profile_ref: str | None = None
    security_profile_ref: str | None = None
    provenance_refs: tuple[str, ...] = ()
    parent_model_ref: str | None = None
    parent_model_version: int | None = None

    def __post_init__(self) -> None:
        _require_reference("model_ref", self.model_ref, prefix="model:")
        _require_reference("metaclass_ref", self.metaclass_ref)
        if (
            isinstance(self.version, bool)
            or not isinstance(self.version, int)
            or self.version < 1
        ):
            raise ComponentModelValidationError(
                "model version must be a positive integer"
            )
        if not isinstance(self.purpose, str) or not self.purpose.strip():
            raise ComponentModelValidationError("model purpose must be non-empty")
        if (self.parent_model_ref is None) != (self.parent_model_version is None):
            raise ComponentModelValidationError(
                "parent_model_ref and parent_model_version must be declared together"
            )
        if self.parent_model_ref is not None:
            _require_reference(
                "parent_model_ref", self.parent_model_ref, prefix="model:"
            )
            if (
                isinstance(self.parent_model_version, bool)
                or not isinstance(self.parent_model_version, int)
                or self.parent_model_version < 1
            ):
                raise ComponentModelValidationError(
                    "parent_model_version must be a positive integer"
                )
            if (
                self.parent_model_ref == self.model_ref
                and self.parent_model_version == self.version
            ):
                raise ComponentModelValidationError(
                    "a component model cannot be its own parent"
                )
        if self.type_graph_ref is not None and (
            not isinstance(self.type_graph_ref, str)
            or _TYPE_GRAPH_REFERENCE_PATTERN.fullmatch(self.type_graph_ref) is None
        ):
            raise ComponentModelValidationError(
                "type_graph_ref must be a versioned type-graph: reference"
            )
        if not isinstance(self.properties, tuple) or any(
            not isinstance(item, ComponentPropertySpec) for item in self.properties
        ):
            raise ComponentModelValidationError(
                "properties must be a tuple of ComponentPropertySpec"
            )
        names: set[str] = set()
        aliases: set[str] = set()
        for item in self.properties:
            if item.name in names:
                raise ComponentModelValidationError(
                    f"duplicate property name: {item.name}"
                )
            names.add(item.name)
            overlap = aliases.intersection(item.aliases)
            if overlap:
                raise ComponentModelValidationError(
                    "duplicate property aliases: " + ", ".join(sorted(overlap))
                )
            if names.intersection(item.aliases):
                raise ComponentModelValidationError(
                    f"property alias collides with a canonical name: {item.name}"
                )
            aliases.update(item.aliases)
        if aliases.intersection(names):
            raise ComponentModelValidationError(
                "property aliases collide with canonical property names"
            )
        _require_reference_tuple(
            "capability_refs",
            self.capability_refs,
            prefix="capability:",
        )
        for field_name, contracts in (
            ("input_contracts", self.input_contracts),
            ("output_contracts", self.output_contracts),
        ):
            if not isinstance(contracts, tuple) or any(
                not isinstance(item, ComponentIOContractSpec) for item in contracts
            ):
                raise ComponentModelValidationError(
                    f"{field_name} must be a tuple of ComponentIOContractSpec"
                )
            contract_refs = tuple(item.contract_ref for item in contracts)
            if len(set(contract_refs)) != len(contract_refs):
                raise ComponentModelValidationError(
                    f"{field_name} must not contain duplicate contract references"
                )
        if (self.properties or self.input_contracts or self.output_contracts) and (
            self.type_graph_ref is None
        ):
            raise ComponentModelValidationError(
                "typed properties and I/O contracts require type_graph_ref"
            )
        if any(
            item.observation is not ComponentPropertyObservation.NONE
            for item in self.properties
        ) and self.observability_profile_ref is None:
            raise ComponentModelValidationError(
                "observed properties require an observability_profile_ref"
            )
        _require_reference_tuple(
            "communication_profile_refs",
            self.communication_profile_refs,
            prefix="communication:",
        )
        optional_profiles = (
            ("lifecycle_profile_ref", self.lifecycle_profile_ref, "lifecycle:"),
            (
                "observability_profile_ref",
                self.observability_profile_ref,
                "observability:",
            ),
            ("resource_profile_ref", self.resource_profile_ref, "resource:"),
            ("security_profile_ref", self.security_profile_ref, "security:"),
        )
        for field_name, value, prefix in optional_profiles:
            if value is not None:
                _require_reference(field_name, value, prefix=prefix)
        if not isinstance(self.provenance_refs, tuple):
            raise ComponentModelValidationError("provenance_refs must be a tuple")
        for index, reference in enumerate(self.provenance_refs):
            _require_reference(f"provenance_refs[{index}]", reference)
        if len(set(self.provenance_refs)) != len(self.provenance_refs):
            raise ComponentModelValidationError(
                "model provenance references must not contain duplicates"
            )

    def to_mapping(self) -> dict[str, object]:
        """Return a deterministic JSON-compatible declaration without runtime state."""
        return {
            "schema": COMPONENT_MODEL_SCHEMA,
            "model_ref": self.model_ref,
            "version": self.version,
            "metaclass_ref": self.metaclass_ref,
            "purpose": self.purpose,
            "parent_model_ref": self.parent_model_ref,
            "parent_model_version": self.parent_model_version,
            "type_graph_ref": self.type_graph_ref,
            "properties": [
                item.to_mapping()
                for item in sorted(self.properties, key=lambda value: value.name)
            ],
            "capability_refs": sorted(self.capability_refs),
            "input_contracts": [
                item.to_mapping()
                for item in sorted(self.input_contracts, key=lambda value: value.contract_ref)
            ],
            "output_contracts": [
                item.to_mapping()
                for item in sorted(self.output_contracts, key=lambda value: value.contract_ref)
            ],
            "communication_profile_refs": sorted(self.communication_profile_refs),
            "lifecycle_profile_ref": self.lifecycle_profile_ref,
            "observability_profile_ref": self.observability_profile_ref,
            "resource_profile_ref": self.resource_profile_ref,
            "security_profile_ref": self.security_profile_ref,
            "provenance_refs": sorted(self.provenance_refs),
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


class ComponentPropertyDescriptor:
    """Typed descriptor storing a property value in its owning instance only."""

    _STORAGE_KEY = "__component_property_values__"

    def __init__(
        self,
        specification: ComponentPropertySpec,
        type_graph: ComponentTypeGraphSpec,
        *,
        access_name: str | None = None,
    ) -> None:
        if not isinstance(specification, ComponentPropertySpec):
            raise TypeError("specification must be ComponentPropertySpec")
        if type_graph.graph_ref is None:
            raise ComponentModelValidationError(
                "generated property descriptors require a named type graph"
            )
        type_graph.get(specification.type_ref)
        self.specification = specification
        self.type_graph = type_graph
        self.name = access_name or specification.name
        self._storage_name = specification.name

        if specification.default_json is not None:
            type_graph.validate_value(
                specification.type_ref,
                json.loads(specification.default_json),
            )

    def __set_name__(self, owner: type[Any], name: str) -> None:
        if name != self.name:
            raise ComponentModelValidationError(
                "generated property descriptor name does not match its declaration"
            )

    def __get__(
        self,
        instance: object | None,
        owner: type[Any] | None = None,
    ) -> object:
        if instance is None:
            return self.specification
        if ComponentPropertyOperation.READ not in self.specification.operations:
            raise AttributeError(f"property {self.name!r} is not readable")
        values = self._values(instance, create=False)
        if values is not None and self._storage_name in values:
            return copy.deepcopy(values[self._storage_name])
        if self.specification.default_json is not None:
            return copy.deepcopy(json.loads(self.specification.default_json))
        raise AttributeError(f"property {self.name!r} has no instance value")

    def __set__(self, instance: object, value: object) -> None:
        specification = self.specification
        values = self._values(instance, create=False)
        initialized = values is not None and self._storage_name in values
        has_default = specification.default_json is not None

        if ComponentPropertyOperation.WRITE not in specification.operations:
            initialization_only = (
                specification.mutability is ComponentPropertyMutability.IMMUTABLE
                and specification.scope in {
                    ComponentPropertyScope.INSTANCE,
                    ComponentPropertyScope.DEPLOYMENT,
                }
                and not initialized
                and not has_default
            )
            if not initialization_only:
                raise AttributeError(f"property {self.name!r} is not writable")

        self.type_graph.validate_value(specification.type_ref, value)
        stored = self._values(instance, create=True)
        if stored is None:
            raise TypeError("component instance must expose an instance dictionary")
        stored[self._storage_name] = copy.deepcopy(value)

    def __delete__(self, instance: object) -> None:
        specification = self.specification
        if ComponentPropertyOperation.DELETE not in specification.operations:
            raise AttributeError(f"property {self.name!r} cannot be deleted")
        values = self._values(instance, create=False)
        if values is not None:
            values.pop(self._storage_name, None)

    @classmethod
    def _values(
        cls,
        instance: object,
        *,
        create: bool,
    ) -> dict[str, object] | None:
        try:
            instance_dict = object.__getattribute__(instance, "__dict__")
        except AttributeError as exc:
            raise TypeError(
                "generated component properties require instance dictionary storage"
            ) from exc
        if not isinstance(instance_dict, dict):
            raise TypeError("component instance __dict__ must be a dictionary")
        values = instance_dict.get(cls._STORAGE_KEY)
        if values is None:
            if not create:
                return None
            values = {}
            instance_dict[cls._STORAGE_KEY] = values
        if not isinstance(values, dict):
            raise TypeError("component property storage is corrupted")
        return values


class ComponentComputedPropertyDescriptor:
    """Typed read-only wrapper around an explicitly declared Python descriptor."""

    def __init__(
        self,
        specification: ComponentPropertySpec,
        type_graph: ComponentTypeGraphSpec,
        descriptor: object | None,
        *,
        access_name: str | None = None,
        alias_of: str | None = None,
        bind_descriptor: bool = True,
    ) -> None:
        getter = getattr(descriptor, "__get__", None)
        if alias_of is None and not callable(getter):
            raise TypeError("computed component property requires a descriptor")
        self.specification = specification
        self.type_graph = type_graph
        self.descriptor = descriptor
        self.name = access_name or specification.name
        self._getter = getter
        self._alias_of = alias_of
        self._bind_descriptor = bind_descriptor

    def __set_name__(self, owner: type[Any], name: str) -> None:
        if name != self.name:
            raise ComponentModelValidationError(
                "computed property descriptor name does not match its declaration"
            )
        if self._alias_of is None and self._bind_descriptor:
            set_name = getattr(self.descriptor, "__set_name__", None)
            if callable(set_name):
                set_name(owner, name)

    def __get__(
        self,
        instance: object | None,
        owner: type[Any] | None = None,
    ) -> object:
        if instance is None:
            return self.specification
        if ComponentPropertyOperation.READ not in self.specification.operations:
            raise AttributeError(f"computed property {self.name!r} is not readable")
        if self._alias_of is not None:
            return getattr(instance, self._alias_of)
        value = self._getter(instance, owner or type(instance))
        self.type_graph.validate_value(self.specification.type_ref, value)
        return value

    def __set__(self, instance: object, value: object) -> None:
        raise AttributeError(f"computed property {self.name!r} is read-only")

    def __delete__(self, instance: object) -> None:
        raise AttributeError(f"computed property {self.name!r} cannot be deleted")


def _require_inheritance_override(
    parent: ComponentPropertySpec,
    child: ComponentPropertySpec,
) -> None:
    if parent.type_ref != child.type_ref or parent.scope is not child.scope:
        raise ComponentModelValidationError(
            f"inherited property {parent.name!r} cannot change type or scope"
        )
    visibility_order = {
        ComponentPropertyVisibility.PUBLIC: 0,
        ComponentPropertyVisibility.INTERNAL: 1,
        ComponentPropertyVisibility.SENSITIVE: 2,
        ComponentPropertyVisibility.SECRET: 3,
    }
    observation_order = {
        ComponentPropertyObservation.NONE: 0,
        ComponentPropertyObservation.CHANGE_METADATA: 1,
        ComponentPropertyObservation.CHANGE_VALUE: 2,
    }
    if visibility_order[child.visibility] < visibility_order[parent.visibility]:
        raise ComponentModelValidationError(
            "inherited property cannot reduce visibility restrictions"
        )
    if not child.operations.issubset(parent.operations):
        raise ComponentModelValidationError(
            "inherited property cannot expand access operations"
        )
    if observation_order[child.observation] > observation_order[parent.observation]:
        raise ComponentModelValidationError(
            "inherited property cannot increase observation detail"
        )
    if child.transmission not in {
        parent.transmission,
        ComponentPropertyTransmission.LOCAL_ONLY,
    }:
        raise ComponentModelValidationError(
            "inherited property cannot broaden transmission"
        )
    if (
        parent.mutability is ComponentPropertyMutability.IMMUTABLE
        and child.mutability is not ComponentPropertyMutability.IMMUTABLE
    ):
        raise ComponentModelValidationError("inherited property cannot become mutable")


def resolve_component_model_properties(
    model: ComponentModelSpec,
    parent: ComponentModelSpec | None = None,
    *,
    type_graph: ComponentTypeGraphSpec | None = None,
) -> tuple[ComponentPropertySpec, ...]:
    """Resolve one explicit model-parent link into a deterministic property set."""
    if not isinstance(model, ComponentModelSpec):
        raise TypeError("model must be ComponentModelSpec")
    if parent is None:
        if model.parent_model_ref is not None:
            raise ComponentModelValidationError(
                "the declared parent model must be supplied explicitly"
            )
        if type_graph is not None:
            from .component_types import ComponentTypeGraphSpec

            if not isinstance(type_graph, ComponentTypeGraphSpec):
                raise TypeError("type_graph must be ComponentTypeGraphSpec or None")
            type_graph.validate_model(model)
        return tuple(sorted(model.properties, key=lambda item: item.name))
    if not isinstance(parent, ComponentModelSpec):
        raise TypeError("parent must be ComponentModelSpec or None")
    if (
        model.parent_model_ref != parent.model_ref
        or model.parent_model_version != parent.version
    ):
        raise ComponentModelValidationError(
            "supplied parent model does not match the declared parent "
            "reference and version"
        )

    inheritable = tuple(
        item for item in parent.properties
        if item.inheritance is not ComponentPropertyInheritance.NEVER
    )
    if inheritable and model.type_graph_ref != parent.type_graph_ref:
        raise ComponentModelValidationError(
            "inherited properties require the same versioned type graph"
        )

    if type_graph is not None:
        from .component_types import ComponentTypeGraphSpec
        if not isinstance(type_graph, ComponentTypeGraphSpec):
            raise TypeError("type_graph must be ComponentTypeGraphSpec or None")
        if (
            type_graph.graph_ref is None
            or type_graph.graph_ref != model.type_graph_ref
            or (inheritable and type_graph.graph_ref != parent.type_graph_ref)
        ):
            raise ComponentModelValidationError(
                "inheritance type graph must match the model and inherited parent graph"
            )
        type_graph.validate_model(model)
        if inheritable:
            type_graph.validate_model(parent)

    parent_by_name = {item.name: item for item in parent.properties}
    child_by_name = {item.name: item for item in model.properties}
    resolved = dict(child_by_name)

    for name, parent_property in parent_by_name.items():
        policy = parent_property.inheritance
        if policy is ComponentPropertyInheritance.NEVER:
            continue
        child_property = child_by_name.get(name)
        if child_property is None:
            resolved[name] = parent_property
            continue

        _require_inheritance_override(parent_property, child_property)
        aliases = tuple(sorted(
            set(parent_property.aliases) | set(child_property.aliases)
        ))
        validators = tuple(sorted(
            set(parent_property.validator_refs) | set(child_property.validator_refs)
        ))
        provenance = tuple(sorted(
            set(parent_property.provenance_refs) | set(child_property.provenance_refs)
        ))

        if policy is ComponentPropertyInheritance.DEFAULT:
            if parent_property.inheritance_constraint_json is not None:
                raise ComponentModelValidationError(
                    "default inheritance cannot carry a constraint operand"
                )
            resolved[name] = replace(
                child_property,
                default_json=(
                    child_property.default_json
                    if child_property.default_json is not None
                    else parent_property.default_json
                ),
                default_origin_ref=(
                    child_property.default_origin_ref
                    if child_property.default_json is not None
                    else parent_property.default_origin_ref
                ),
                aliases=aliases,
                validator_refs=validators,
                provenance_refs=provenance,
            )
            continue

        if policy is ComponentPropertyInheritance.OVERRIDE:
            if (
                parent_property.inheritance_constraint_json is not None
                and (
                    child_property.inheritance_constraint_json
                    != parent_property.inheritance_constraint_json
                    or child_property.inheritance_unit
                    != parent_property.inheritance_unit
                )
            ):
                raise ComponentModelValidationError(
                    "override inheritance cannot remove or change parent constraints"
                )
            resolved[name] = replace(
                child_property,
                aliases=aliases,
                validator_refs=validators,
                provenance_refs=provenance,
            )
            continue

        if child_property.inheritance is not policy:
            raise ComponentModelValidationError(
                f"{policy.value} inheritance must be declared by both parent and child"
            )
        if (
            parent_property.inheritance_constraint_json is None
            or child_property.inheritance_constraint_json is None
        ):
            raise ComponentModelValidationError(
                f"{policy.value} inheritance requires both constraint operands"
            )
        if type_graph is None:
            raise ComponentModelValidationError(
                f"{policy.value} inheritance requires the bound ComponentTypeGraphSpec"
            )

        from .component_types import ComponentScalarType, ComponentTypeKind

        inherited_default = (
            child_property.default_json
            if child_property.default_json is not None
            else parent_property.default_json
        )
        inherited_origin = (
            child_property.default_origin_ref
            if child_property.default_json is not None
            else parent_property.default_origin_ref
        )
        operations = parent_property.operations.intersection(child_property.operations)
        if not operations:
            raise ComponentModelValidationError(
                f"{policy.value} inheritance removes every access operation"
            )

        observation_order = {
            ComponentPropertyObservation.NONE: 0,
            ComponentPropertyObservation.CHANGE_METADATA: 1,
            ComponentPropertyObservation.CHANGE_VALUE: 2,
        }
        observation = min(
            (parent_property.observation, child_property.observation),
            key=observation_order.__getitem__,
        )
        visibility_order = {
            ComponentPropertyVisibility.PUBLIC: 0,
            ComponentPropertyVisibility.INTERNAL: 1,
            ComponentPropertyVisibility.SENSITIVE: 2,
            ComponentPropertyVisibility.SECRET: 3,
        }
        visibility = max(
            (parent_property.visibility, child_property.visibility),
            key=visibility_order.__getitem__,
        )
        mutability = (
            ComponentPropertyMutability.IMMUTABLE
            if ComponentPropertyMutability.IMMUTABLE in {
                parent_property.mutability,
                child_property.mutability,
            }
            else ComponentPropertyMutability.CONFIGURATION
        )
        transmission = (
            parent_property.transmission
            if parent_property.transmission is child_property.transmission
            else ComponentPropertyTransmission.LOCAL_ONLY
        )

        parent_constraint = json.loads(parent_property.inheritance_constraint_json)
        child_constraint = json.loads(child_property.inheritance_constraint_json)
        type_spec = type_graph.get(parent_property.type_ref)

        if policy is ComponentPropertyInheritance.INTERSECT:
            if (
                not isinstance(parent_constraint, list)
                or not isinstance(child_constraint, list)
            ):
                raise ComponentModelValidationError(
                    "intersect inheritance requires finite value lists "
                    "and a non-union property type"
                )
            parent_values = {
                json.dumps(
                    value,
                    ensure_ascii=False,
                    allow_nan=False,
                    sort_keys=True,
                    separators=(",", ":"),
                )
                for value in parent_constraint
            }
            child_values = {
                json.dumps(
                    value,
                    ensure_ascii=False,
                    allow_nan=False,
                    sort_keys=True,
                    separators=(",", ":"),
                )
                for value in child_constraint
            }
            intersection = sorted(parent_values & child_values)
            if not intersection:
                raise ComponentModelValidationError(
                    "intersect inheritance produced an empty allowed-value set"
                )
            for encoded in parent_values | child_values:
                type_graph.validate_value(parent_property.type_ref, json.loads(encoded))
            if inherited_default is not None and inherited_default not in intersection:
                raise ComponentModelValidationError(
                    "inherited default is outside the intersected allowed-value set"
                )
            constraint_json = "[" + ",".join(intersection) + "]"
            unit = None
        else:
            type_graph.validate_value(
                parent_property.type_ref,
                parent_constraint,
            )
            type_graph.validate_value(
                child_property.type_ref,
                child_constraint,
            )
            if (
                type_spec.kind is not ComponentTypeKind.SCALAR
                or type_spec.scalar_type not in {
                    ComponentScalarType.INTEGER,
                    ComponentScalarType.NUMBER,
                }
            ):
                raise ComponentModelValidationError(
                    f"{policy.value} inheritance requires an integer or "
                    "number scalar type"
                )
            if parent_property.inheritance_unit != child_property.inheritance_unit:
                raise ComponentModelValidationError(
                    f"{policy.value} inheritance requires identical units"
                )
            if policy is ComponentPropertyInheritance.MULTIPLY:
                operand = parent_constraint * child_constraint
                if isinstance(operand, float) and not math.isfinite(operand):
                    raise ComponentModelValidationError(
                        "multiply inheritance produced a non-finite result"
                    )
                if operand <= 0:
                    raise ComponentModelValidationError(
                        "multiply inheritance produced a non-positive factor"
                    )
            else:
                operand = min(parent_constraint, child_constraint)
                if inherited_default is not None:
                    decoded_default = json.loads(inherited_default)
                    type_graph.validate_value(
                        parent_property.type_ref,
                        decoded_default,
                    )
                    if decoded_default > operand:
                        raise ComponentModelValidationError(
                            "inherited default exceeds the effective minimum bound"
                        )
            type_graph.validate_value(parent_property.type_ref, operand)
            constraint_json = json.dumps(
                operand,
                ensure_ascii=False,
                allow_nan=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            unit = parent_property.inheritance_unit

        if inherited_default is not None:
            type_graph.validate_value(
                child_property.type_ref,
                json.loads(inherited_default),
            )
        resolved[name] = replace(
            child_property,
            mutability=mutability,
            visibility=visibility,
            default_json=inherited_default,
            default_origin_ref=inherited_origin,
            operations=frozenset(operations),
            transmission=transmission,
            observation=observation,
            inheritance_constraint_json=constraint_json,
            inheritance_unit=unit,
            aliases=aliases,
            validator_refs=validators,
            provenance_refs=provenance,
        )

    resolved_properties = tuple(sorted(resolved.values(), key=lambda item: item.name))
    if (
        any(
            item.observation is not ComponentPropertyObservation.NONE
            for item in resolved_properties
        )
        and model.observability_profile_ref is None
    ):
        raise ComponentModelValidationError(
            "effective observed properties require an observability_profile_ref "
            "on the child model"
        )
    canonical_names = {item.name for item in resolved_properties}
    resolved_aliases: set[str] = set()
    for property_spec in resolved_properties:
        if property_spec.name in resolved_aliases:
            raise ComponentModelValidationError(
                "resolved property aliases collide with canonical property names"
            )
        if canonical_names.intersection(property_spec.aliases):
            raise ComponentModelValidationError(
                "resolved property aliases collide with canonical property names"
            )
        overlap = resolved_aliases.intersection(property_spec.aliases)
        if overlap:
            raise ComponentModelValidationError(
                "resolved property aliases are duplicated: "
                + ", ".join(sorted(overlap))
            )
        resolved_aliases.update(property_spec.aliases)

    if type_graph is not None:
        for property_spec in resolved_properties:
            type_graph.get(property_spec.type_ref)
            if property_spec.default_json is not None:
                type_graph.validate_value(
                    property_spec.type_ref,
                    json.loads(property_spec.default_json),
                )
    return resolved_properties


__all__ = [
    "COMPONENT_MODEL_SCHEMA",
    "ComponentComputedPropertyDescriptor",
    "ComponentIOContractSpec",
    "ComponentModelSpec",
    "ComponentModelValidationError",
    "ComponentPropertyDescriptor",
    "ComponentPropertyInheritance",
    "ComponentPropertyMutability",
    "ComponentPropertyObservation",
    "ComponentPropertyOperation",
    "ComponentPropertyScope",
    "ComponentPropertySpec",
    "ComponentPropertyTransmission",
    "ComponentPropertyVisibility",
    "resolve_component_model_properties",
]
