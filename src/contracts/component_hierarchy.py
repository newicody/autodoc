from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

COMPONENT_PLACEMENT_SCHEMA = "missipy.component.placement.v1"
COMPONENT_HIERARCHY_SCHEMA = "missipy.component.hierarchy.v1"
COMPONENT_RESOURCE_BUDGET_SCHEMA = "missipy.component.resource_budget.v1"

_ALLOWED_INHERITED_ATTRIBUTES = frozenset({
    "project_ref",
    "laboratory_ref",
    "correlation_ref",
    "priority",
    "policy_refs",
})
_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s]+$")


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
class ComponentResourceBudget:
    """Relative resource shares inherited from the placement's parent.

    Each share is in (0, 1]. Effective shares multiply along the ancestry
    from the MissiPy root. This contract does not prove OS enforcement.
    """

    cpu_share: float = 1.0
    memory_share: float = 1.0
    io_share: float = 1.0
    pids_share: float = 1.0
    schema: str = COMPONENT_RESOURCE_BUDGET_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != COMPONENT_RESOURCE_BUDGET_SCHEMA:
            raise ComponentHierarchyContractError(
                "unsupported component resource budget schema"
            )
        for field_name in ("cpu_share", "memory_share", "io_share", "pids_share"):
            value = getattr(self, field_name)
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(float(value))
                or not 0.0 < float(value) <= 1.0
            ):
                raise ComponentHierarchyContractError(
                    f"{field_name} must be a finite share in (0, 1]"
                )
            object.__setattr__(self, field_name, float(value))

    def to_mapping(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "cpu_share": self.cpu_share,
            "memory_share": self.memory_share,
            "io_share": self.io_share,
            "pids_share": self.pids_share,
        }

    @classmethod
    def from_mapping(
        cls, value: Mapping[str, Any]
    ) -> ComponentResourceBudget:
        if not isinstance(value, Mapping):
            raise ComponentHierarchyContractError(
                "component resource budget must be a mapping"
            )
        return cls(
            cpu_share=value.get("cpu_share", 1.0),
            memory_share=value.get("memory_share", 1.0),
            io_share=value.get("io_share", 1.0),
            pids_share=value.get("pids_share", 1.0),
            schema=value.get("schema", COMPONENT_RESOURCE_BUDGET_SCHEMA),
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
    resource_budget: ComponentResourceBudget = ComponentResourceBudget()

    def __post_init__(self) -> None:
        if self.schema != COMPONENT_PLACEMENT_SCHEMA:
            raise ComponentHierarchyContractError(
                "unsupported component placement schema"
            )
        if not isinstance(self.resource_budget, ComponentResourceBudget):
            raise ComponentHierarchyContractError(
                "resource_budget must be a ComponentResourceBudget"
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
            "resource_budget": self.resource_budget.to_mapping(),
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
            resource_budget=ComponentResourceBudget.from_mapping(
                value.get("resource_budget", {})
            ),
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

    def effective_resource_budget_for(
        self, component_ref: str
    ) -> ComponentResourceBudget:
        """Multiply relative shares from the MissiPy root to one component."""
        placement = self.placement_for(component_ref)
        chain = (*reversed(self.ancestors_of(component_ref)), placement)
        effective = {
            "cpu_share": 1.0,
            "memory_share": 1.0,
            "io_share": 1.0,
            "pids_share": 1.0,
        }
        for item in chain:
            budget = item.resource_budget
            effective["cpu_share"] *= budget.cpu_share
            effective["memory_share"] *= budget.memory_share
            effective["io_share"] *= budget.io_share
            effective["pids_share"] *= budget.pids_share
        return ComponentResourceBudget(
            cpu_share=effective["cpu_share"],
            memory_share=effective["memory_share"],
            io_share=effective["io_share"],
            pids_share=effective["pids_share"],
        )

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
    "COMPONENT_RESOURCE_BUDGET_SCHEMA",
    "ComponentHierarchy",
    "ComponentHierarchyContractError",
    "ComponentPlacement",
    "ComponentResourceBudget",
)
