from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import NoReturn

COMPONENT_MODEL_SCHEMA = "missipy.component.model.v2"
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


__all__ = [
    "COMPONENT_MODEL_SCHEMA",
    "ComponentIOContractSpec",
    "ComponentModelSpec",
    "ComponentModelValidationError",
    "ComponentPropertyInheritance",
    "ComponentPropertyMutability",
    "ComponentPropertyObservation",
    "ComponentPropertyOperation",
    "ComponentPropertyScope",
    "ComponentPropertySpec",
    "ComponentPropertyTransmission",
    "ComponentPropertyVisibility",
]
