from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

COMPONENT_PLACEMENT_SCHEMA = "missipy.component.placement.v1"
COMPONENT_HIERARCHY_SCHEMA = "missipy.component.hierarchy.v1"

_ALLOWED_INHERITED_ATTRIBUTES = frozenset({
    "project_ref",
    "laboratory_ref",
    "correlation_ref",
    "priority",
    "policy_refs",
})
_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\\s]+$")


class ComponentHierarchyContractError(ValueError):
    """Invalid component placement or component hierarchy."""


def _require_component_ref(name: str, value: object) -> None:
    if (
        not isinstance(value, str)
        or not _TYPED_REF_RE.fullmatch(value)
        or not value.startswith("component:")
    ):
        raise ComponentHierarchyContractError(
            f"{name} must be a typed component reference"
        )


@dataclass(frozen=True, slots=True)
class ComponentPlacement:
    """One component's unique position and explicit inherited context keys.

    Resource enforcement remains attached to the component. This contract
    describes topology only; it does not create cgroups or schedule work.
    """

    component_ref: str
    parent_component_ref: str | None = None
    inherited_attributes: tuple[str, ...] = ()
    schema: str = COMPONENT_PLACEMENT_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != COMPONENT_PLACEMENT_SCHEMA:
            raise ComponentHierarchyContractError(
                "unsupported component placement schema"
            )
        _require_component_ref("component_ref", self.component_ref)
        if self.parent_component_ref is not None:
            _require_component_ref(
                "parent_component_ref", self.parent_component_ref
            )
            if self.parent_component_ref == self.component_ref:
                raise ComponentHierarchyContractError(
                    "a component cannot be its own parent"
                )
        attributes = tuple(self.inherited_attributes)
        if any(
            not isinstance(item, str) or item not in _ALLOWED_INHERITED_ATTRIBUTES
            for item in attributes
        ):
            raise ComponentHierarchyContractError(
                "inherited_attributes contains an unsupported attribute"
            )
        if len(attributes) != len(set(attributes)):
            raise ComponentHierarchyContractError(
                "inherited_attributes must be unique"
            )
        object.__setattr__(self, "inherited_attributes", attributes)

    def to_mapping(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "component_ref": self.component_ref,
            "parent_component_ref": self.parent_component_ref,
            "inherited_attributes": list(self.inherited_attributes),
        }

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> ComponentPlacement:
        if not isinstance(value, Mapping):
            raise ComponentHierarchyContractError(
                "component placement must be a mapping"
            )
        return cls(
            component_ref=value["component_ref"],
            parent_component_ref=value.get("parent_component_ref"),
            inherited_attributes=tuple(value.get("inherited_attributes", ())),
            schema=value.get("schema", COMPONENT_PLACEMENT_SCHEMA),
        )


@dataclass(frozen=True, slots=True)
class ComponentHierarchy:
    """Validated forest of component placements with at most one parent each."""

    placements: tuple[ComponentPlacement, ...]
    schema: str = COMPONENT_HIERARCHY_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != COMPONENT_HIERARCHY_SCHEMA:
            raise ComponentHierarchyContractError(
                "unsupported component hierarchy schema"
            )
        placements = tuple(self.placements)
        if not placements:
            raise ComponentHierarchyContractError("placements must not be empty")
        if not all(isinstance(item, ComponentPlacement) for item in placements):
            raise ComponentHierarchyContractError(
                "placements must contain ComponentPlacement values"
            )
        refs = tuple(item.component_ref for item in placements)
        if len(refs) != len(set(refs)):
            raise ComponentHierarchyContractError(
                "component references must be unique"
            )
        by_ref = {item.component_ref: item for item in placements}
        for item in placements:
            parent = item.parent_component_ref
            if parent is not None and parent not in by_ref:
                raise ComponentHierarchyContractError(
                    f"parent component is not declared: {parent}"
                )

        # A parent pointer per node makes multiple-parent states unrepresentable.
        # Walk every chain to reject cycles, including disconnected subtrees.
        for start_ref in refs:
            visited: set[str] = set()
            current_ref: str | None = start_ref
            while current_ref is not None:
                if current_ref in visited:
                    raise ComponentHierarchyContractError(
                        f"component hierarchy contains a cycle at {current_ref}"
                    )
                visited.add(current_ref)
                current_ref = by_ref[current_ref].parent_component_ref

        object.__setattr__(self, "placements", placements)

    def placement_for(self, component_ref: str) -> ComponentPlacement:
        _require_component_ref("component_ref", component_ref)
        for placement in self.placements:
            if placement.component_ref == component_ref:
                return placement
        raise KeyError(component_ref)

    def children_of(self, component_ref: str) -> tuple[ComponentPlacement, ...]:
        self.placement_for(component_ref)
        return tuple(
            item for item in self.placements
            if item.parent_component_ref == component_ref
        )

    def ancestors_of(self, component_ref: str) -> tuple[ComponentPlacement, ...]:
        current = self.placement_for(component_ref)
        ancestors: list[ComponentPlacement] = []
        while current.parent_component_ref is not None:
            current = self.placement_for(current.parent_component_ref)
            ancestors.append(current)
        return tuple(ancestors)

    def roots(self) -> tuple[ComponentPlacement, ...]:
        return tuple(
            item for item in self.placements
            if item.parent_component_ref is None
        )

    def to_mapping(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "placements": [item.to_mapping() for item in self.placements],
        }

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> ComponentHierarchy:
        if not isinstance(value, Mapping):
            raise ComponentHierarchyContractError(
                "component hierarchy must be a mapping"
            )
        return cls(
            placements=tuple(
                ComponentPlacement.from_mapping(item)
                for item in value["placements"]
            ),
            schema=value.get("schema", COMPONENT_HIERARCHY_SCHEMA),
        )


__all__ = (
    "COMPONENT_HIERARCHY_SCHEMA",
    "COMPONENT_PLACEMENT_SCHEMA",
    "ComponentHierarchy",
    "ComponentHierarchyContractError",
    "ComponentPlacement",
)
