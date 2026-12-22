from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from contracts.component_hierarchy import (
    ComponentHierarchy,
    ComponentPlacement,
    ComponentResourceBudget,
)

if TYPE_CHECKING:
    from runtime.component import ComponentProxy


class Registry:
    """Unique ComponentProxy registry and its validated component topology.

    Placement metadata belongs to the same canonical registry as the proxies;
    it is not a second runtime registry or an independent lifecycle authority.
    """

    def __init__(self) -> None:
        self._components: dict[str, ComponentProxy] = {}
        self._placements: dict[str, ComponentPlacement] = {}

    def register(
        self,
        name: str,
        proxy: ComponentProxy,
        *,
        parent_component_ref: str | None = None,
        inherited_attributes: tuple[str, ...] = (),
        resource_budget: ComponentResourceBudget | None = None,
    ) -> None:
        placement = ComponentPlacement(
            component_ref=name,
            parent_component_ref=parent_component_ref,
            inherited_attributes=inherited_attributes,
            resource_budget=(
                resource_budget
                if resource_budget is not None
                else ComponentResourceBudget()
            ),
        )
        candidate = {
            **self._placements,
            name: placement,
        }
        # Validate before mutating either view of the canonical registry.
        ComponentHierarchy(tuple(candidate.values()))
        self._components[name] = proxy
        self._placements[name] = placement

    def get(self, name: str) -> ComponentProxy:
        return self._components[name]

    def all(self) -> Mapping[str, ComponentProxy]:
        return self._components.copy()

    @property
    def hierarchy(self) -> ComponentHierarchy:
        """Return the validated topology for the currently registered proxies."""
        return ComponentHierarchy(tuple(self._placements.values()))
