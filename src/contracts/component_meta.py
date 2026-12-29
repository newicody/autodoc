from __future__ import annotations

import hashlib
import json
import keyword
import re
from abc import ABCMeta
from dataclasses import dataclass, replace
from typing import cast

from .component_model import (
    ComponentComputedPropertyDescriptor,
    ComponentModelSpec,
    ComponentPropertyDescriptor,
    ComponentPropertyScope,
    ComponentPropertySpec,
    resolve_component_model_properties,
)
from .component_types import ComponentTypeGraphSpec

_REFERENCE_PATTERN = re.compile(r"^[a-z](?:[a-z0-9_.:-]*[a-z0-9])?$")


@dataclass(frozen=True, slots=True)
class ComponentMetaclassSpec:
    """Immutable, versioned identity for one generated Component metaclass."""

    metaclass_ref: str
    version: int
    parent_metaclass_ref: str
    purpose: str

    def __post_init__(self) -> None:
        for field_name, value in (
            ("metaclass_ref", self.metaclass_ref),
            ("parent_metaclass_ref", self.parent_metaclass_ref),
        ):
            if (
                not isinstance(value, str)
                or _REFERENCE_PATTERN.fullmatch(value) is None
            ):
                raise ValueError(f"{field_name} must be a normalized reference")
        if (
            isinstance(self.version, bool)
            or not isinstance(self.version, int)
            or self.version < 1
        ):
            raise ValueError("version must be a positive integer")
        if not isinstance(self.purpose, str) or not self.purpose.strip():
            raise ValueError("purpose must be a non-empty string")

    @property
    def digest(self) -> str:
        """Return a stable digest of the complete metaclass definition identity."""
        payload = json.dumps(
            {
                "metaclass_ref": self.metaclass_ref,
                "version": self.version,
                "parent_metaclass_ref": self.parent_metaclass_ref,
                "purpose": self.purpose,
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return f"sha256:{hashlib.sha256(payload).hexdigest()}"


COMPONENT_META_ROOT_SPEC = ComponentMetaclassSpec(
    metaclass_ref="missipy.component.meta",
    version=1,
    parent_metaclass_ref="python.abcmeta",
    purpose="Universal metaclass for Component classes.",
)


class ComponentMetaFactoryMeta(type):
    """Bootstrap metaclass that creates only explicit Component metaclass descendants.

    This factory performs bounded class-definition work. It does not own
    component instances, execute application code, or run search loops.
    """

    def __new__(
        mcls,
        name: str,
        bases: tuple[type, ...],
        namespace: dict[str, object],
        **kwargs: object,
    ) -> ComponentMetaFactoryMeta:
        if kwargs:
            unexpected = ", ".join(sorted(kwargs))
            raise TypeError(f"unsupported metaclass factory options: {unexpected}")

        specification = namespace.get("__component_metaclass_spec__")
        if not isinstance(specification, ComponentMetaclassSpec):
            raise TypeError(
                "generated Component metaclasses require an immutable "
                "ComponentMetaclassSpec"
            )

        if name == "ComponentMeta":
            if bases != (ABCMeta,):
                raise TypeError("ComponentMeta must have ABCMeta as its only base")
            if specification != COMPONENT_META_ROOT_SPEC:
                raise TypeError("ComponentMeta must use COMPONENT_META_ROOT_SPEC")
        else:
            if len(bases) != 1:
                raise TypeError(
                    "Component metaclass derivation requires exactly one parent"
                )
            parent = bases[0]
            if not isinstance(parent, mcls) or not issubclass(parent, ABCMeta):
                raise TypeError(
                    "a generated Component metaclass must derive from ComponentMeta"
                )
            parent_specification = getattr(
                parent,
                "__component_metaclass_spec__",
                None,
            )
            if not isinstance(parent_specification, ComponentMetaclassSpec):
                raise TypeError("parent metaclass has no valid immutable specification")
            if specification.parent_metaclass_ref != parent_specification.metaclass_ref:
                raise TypeError(
                    "metaclass specification parent does not match the actual parent"
                )

        return super().__new__(mcls, name, bases, namespace)


class ComponentMeta(ABCMeta, metaclass=ComponentMetaFactoryMeta):
    """ABC-compatible root metaclass for all Component classes."""

    __component_metaclass_spec__ = COMPONENT_META_ROOT_SPEC

    def __new__(
        mcls,
        name: str,
        bases: tuple[type, ...],
        namespace: dict[str, object],
        **kwargs: object,
    ) -> ComponentMeta:
        """Validate an optional immutable model declaration during class creation."""
        model_spec = namespace.get("__component_model_spec__")
        parent_candidates = tuple(
            (base, getattr(base, "__component_model_spec__", None))
            for base in bases
            if isinstance(
                getattr(base, "__component_model_spec__", None),
                ComponentModelSpec,
            )
        )
        if model_spec is None and parent_candidates:
            raise TypeError(
                "a class derived from a modelled Component base must declare "
                "__component_model_spec__ with an explicit parent model link"
            )
        if model_spec is not None:
            if not isinstance(model_spec, ComponentModelSpec):
                raise TypeError(
                    "__component_model_spec__ must be ComponentModelSpec or None"
                )
            metaclass_spec = mcls.__component_metaclass_spec__
            if model_spec.metaclass_ref != metaclass_spec.metaclass_ref:
                raise TypeError(
                    "component model metaclass_ref must match the creating metaclass"
                )
            if len(parent_candidates) > 1:
                raise TypeError(
                    "component model inheritance supports exactly one "
                    "modelled direct base"
                )

            parent_model: ComponentModelSpec | None = None
            parent_class: type | None = None
            declared_parent_model = namespace.get("__component_model_parent_spec__")
            if declared_parent_model is not None and not isinstance(
                declared_parent_model,
                ComponentModelSpec,
            ):
                raise TypeError(
                    "__component_model_parent_spec__ must be "
                    "ComponentModelSpec or None"
                )
            if model_spec.parent_model_ref is None:
                if parent_candidates or declared_parent_model is not None:
                    raise TypeError(
                        "an explicit model parent requires parent_model_ref and "
                        "parent_model_version"
                    )
            else:
                matches = tuple(
                    (base, candidate)
                    for base, candidate in parent_candidates
                    if candidate.model_ref == model_spec.parent_model_ref
                    and candidate.version == model_spec.parent_model_version
                )
                if len(matches) > 1:
                    raise TypeError(
                        "declared parent model must match exactly one "
                        "direct Component base"
                    )
                if matches:
                    parent_class, parent_model = matches[0]
                elif isinstance(declared_parent_model, ComponentModelSpec):
                    if (
                        declared_parent_model.model_ref != model_spec.parent_model_ref
                        or declared_parent_model.version
                        != model_spec.parent_model_version
                    ):
                        raise TypeError(
                            "explicit model parent must match the declared "
                            "parent_model_ref and parent_model_version"
                        )
                    parent_model = declared_parent_model
                else:
                    raise TypeError(
                        "declared parent model must match one direct Component base "
                        "or be supplied explicitly through "
                        "__component_model_parent_spec__"
                    )
                if (
                    isinstance(declared_parent_model, ComponentModelSpec)
                    and (
                        declared_parent_model.model_ref != parent_model.model_ref
                        or declared_parent_model.version != parent_model.version
                    )
                ):
                    raise TypeError(
                        "explicit model parent conflicts with the direct "
                        "Component base model"
                    )
                if parent_class is not None:
                    parent_properties = getattr(
                        parent_class,
                        "__resolved_component_properties__",
                        parent_model.properties,
                    )
                    parent_model = replace(
                        parent_model,
                        properties=tuple(parent_properties),
                    )

            declared_type_graph = namespace.get("__component_type_graph__")
            if declared_type_graph is not None and not isinstance(
                declared_type_graph,
                ComponentTypeGraphSpec,
            ):
                raise TypeError(
                    "__component_type_graph__ must be a ComponentTypeGraphSpec"
                )
            type_graph: ComponentTypeGraphSpec | None = (
                declared_type_graph
                if isinstance(declared_type_graph, ComponentTypeGraphSpec)
                else None
            )
            if type_graph is None and parent_class is not None:
                parent_type_graph = getattr(
                    parent_class,
                    "__component_type_graph__",
                    None,
                )
                if (
                    isinstance(parent_type_graph, ComponentTypeGraphSpec)
                    and parent_type_graph.graph_ref == model_spec.type_graph_ref
                ):
                    type_graph = parent_type_graph
            try:
                resolved_properties = resolve_component_model_properties(
                    model_spec,
                    parent_model,
                    type_graph=type_graph,
                )
            except (TypeError, ValueError) as exc:
                raise TypeError(
                    f"component model inheritance is invalid: {exc}"
                ) from exc
            if "__resolved_component_properties__" in namespace:
                raise TypeError(
                    "__resolved_component_properties__ is reserved for ComponentMeta"
                )
            namespace["__resolved_component_properties__"] = resolved_properties
            if (
                type_graph is not None
                and type_graph.graph_ref != model_spec.type_graph_ref
            ):
                raise TypeError(
                    "__component_type_graph__ must match model type_graph_ref"
                )
            if resolved_properties:
                if not isinstance(type_graph, ComponentTypeGraphSpec):
                    raise TypeError(
                        "modelled Component properties require an explicit "
                        "__component_type_graph__ binding"
                    )
                mcls._install_property_descriptors(
                    namespace,
                    bases,
                    resolved_properties,
                    type_graph,
                    frozenset(item.name for item in model_spec.properties),
                )
            if type_graph is not None:
                namespace["__component_type_graph__"] = type_graph
        return super().__new__(mcls, name, bases, namespace, **kwargs)


    @staticmethod
    def _install_property_descriptors(
        namespace: dict[str, object],
        bases: tuple[type, ...],
        properties: tuple[ComponentPropertySpec, ...],
        type_graph: ComponentTypeGraphSpec,
        declared_property_names: frozenset[str],
    ) -> None:
        """Install typed descriptors for properties resolved by the model."""

        def inherited_attribute(name: str) -> object | None:
            for base in bases:
                for ancestor in base.__mro__:
                    if name in ancestor.__dict__:
                        return ancestor.__dict__[name]
            return None

        def is_generated_property(value: object, canonical_name: str) -> bool:
            return isinstance(
                value,
                (ComponentPropertyDescriptor, ComponentComputedPropertyDescriptor),
            ) and value.specification.name == canonical_name

        for property_spec in properties:
            name = property_spec.name
            declared = name in declared_property_names
            has_existing = name in namespace
            existing = namespace.get(name)
            inherited = inherited_attribute(name)

            if property_spec.scope is ComponentPropertyScope.COMPUTED:
                if has_existing:
                    if not callable(getattr(existing, "__get__", None)):
                        raise TypeError(
                            f"computed component property {name!r} "
                            "must use a descriptor"
                        )
                    namespace[name] = ComponentComputedPropertyDescriptor(
                        property_spec,
                        type_graph,
                        existing,
                    )
                elif inherited is None:
                    raise TypeError(
                        f"computed component property {name!r} requires an "
                        "explicit Python descriptor on the class or a base"
                    )
                elif is_generated_property(inherited, name):
                    if declared:
                        namespace[name] = ComponentComputedPropertyDescriptor(
                            property_spec,
                            type_graph,
                            inherited,
                            bind_descriptor=False,
                        )
                elif callable(getattr(inherited, "__get__", None)):
                    namespace[name] = ComponentComputedPropertyDescriptor(
                        property_spec,
                        type_graph,
                        inherited,
                        bind_descriptor=False,
                    )
                else:
                    raise TypeError(
                        f"computed component property {name!r} "
                        "has no readable descriptor"
                    )
            elif declared:
                if has_existing:
                    raise TypeError(
                        f"component property {name!r} conflicts with a class attribute"
                    )
                if inherited is not None and not is_generated_property(inherited, name):
                    raise TypeError(
                        f"component property {name!r} "
                        "conflicts with an inherited attribute"
                    )
                namespace[name] = ComponentPropertyDescriptor(
                    property_spec,
                    type_graph,
                )
            elif has_existing:
                raise TypeError(
                    f"inherited component property {name!r} "
                    "conflicts with a class attribute"
                )
            elif inherited is None:
                namespace[name] = ComponentPropertyDescriptor(
                    property_spec,
                    type_graph,
                )
            elif not is_generated_property(inherited, name):
                raise TypeError(
                    f"inherited attribute {name!r} conflicts with "
                    "a generated component property"
                )

            for alias in property_spec.aliases:
                alias_inherited = inherited_attribute(alias)
                if alias in namespace:
                    raise TypeError(
                        f"component property alias {alias!r} "
                        "conflicts with a class attribute"
                    )
                if alias_inherited is not None:
                    if not is_generated_property(alias_inherited, name):
                        raise TypeError(
                            f"component property alias {alias!r} "
                            "conflicts with an inherited attribute"
                        )
                    if not declared:
                        continue
                if property_spec.scope is ComponentPropertyScope.COMPUTED:
                    namespace[alias] = ComponentComputedPropertyDescriptor(
                        property_spec,
                        type_graph,
                        descriptor=None,
                        access_name=alias,
                        alias_of=name,
                    )
                else:
                    namespace[alias] = ComponentPropertyDescriptor(
                        property_spec,
                        type_graph,
                        access_name=alias,
                    )

    @classmethod
    def derive(
        cls,
        *,
        name: str,
        specification: ComponentMetaclassSpec,
    ) -> type[ComponentMeta]:
        """Derive one explicit child metaclass from an immutable specification.

        Calling derive() on a generated metaclass derives its child, allowing a
        finite recursive metaclass hierarchy without arbitrary code execution.
        """
        if (
            not isinstance(name, str)
            or not name.isidentifier()
            or keyword.iskeyword(name)
        ):
            raise ValueError(
                "generated metaclass name must be a valid Python identifier"
            )
        if not isinstance(specification, ComponentMetaclassSpec):
            raise TypeError("specification must be ComponentMetaclassSpec")
        parent_specification = cls.__component_metaclass_spec__
        if specification.parent_metaclass_ref != parent_specification.metaclass_ref:
            raise ValueError(
                "specification parent must reference the metaclass being extended"
            )
        namespace: dict[str, object] = {
            "__module__": cls.__module__,
            "__doc__": f"Generated metaclass for {specification.metaclass_ref}.",
            "__component_metaclass_spec__": specification,
        }
        generated = type(cls)(name, (cls,), namespace)
        return cast(type[ComponentMeta], generated)


__all__ = [
    "COMPONENT_META_ROOT_SPEC",
    "ComponentMeta",
    "ComponentMetaFactoryMeta",
    "ComponentMetaclassSpec",
]
