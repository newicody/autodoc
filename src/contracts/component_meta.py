from __future__ import annotations

import hashlib
import json
import keyword
import re
from abc import ABCMeta
from dataclasses import dataclass
from typing import cast

from .component_model import (
    ComponentModelSpec,
    resolve_component_model_properties,
)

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

            parent_candidates = tuple(
                (base, getattr(base, "__component_model_spec__", None))
                for base in bases
                if isinstance(
                    getattr(base, "__component_model_spec__", None),
                    ComponentModelSpec,
                )
            )
            parent_model: ComponentModelSpec | None = None
            parent_class: type | None = None
            if model_spec.parent_model_ref is None and parent_candidates:
                raise TypeError(
                    "a model derived from a modelled Component base must declare "
                    "parent_model_ref and parent_model_version"
                )
            if model_spec.parent_model_ref is not None:
                matches = tuple(
                    (base, candidate)
                    for base, candidate in parent_candidates
                    if candidate.model_ref == model_spec.parent_model_ref
                    and candidate.version == model_spec.parent_model_version
                )
                if len(matches) != 1:
                    raise TypeError(
                        "declared parent model must match exactly one "
                        "direct Component base"
                    )
                parent_class, parent_model = matches[0]

            type_graph = namespace.get("__component_type_graph__")
            if type_graph is None and parent_class is not None:
                type_graph = getattr(parent_class, "__component_type_graph__", None)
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
            if type_graph is not None:
                namespace["__component_type_graph__"] = type_graph
        return super().__new__(mcls, name, bases, namespace, **kwargs)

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
