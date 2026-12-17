from __future__ import annotations

from typing import cast

import pytest

from contracts.component_hierarchy import (
    ComponentHierarchyContractError,
    ComponentResourceBudget,
)
from kernel.registry import Registry
from runtime.component import ComponentProxy


def _proxy(name: str) -> ComponentProxy:
    return cast(ComponentProxy, type("ProxyStub", (), {"name": name})())


def test_registry_keeps_component_topology_with_its_proxy_entries() -> None:
    registry = Registry()
    root = _proxy("component:git-exchange")
    child = _proxy("component:local-process")

    registry.register(root.name, root)
    registry.register(
        child.name,
        child,
        parent_component_ref=root.name,
        inherited_attributes=("project_ref", "correlation_ref", "priority"),
    )

    assert registry.get(root.name) is root
    assert registry.get(child.name) is child
    assert registry.hierarchy.placement_for(
        child.name
    ).parent_component_ref == root.name
    assert registry.hierarchy.placement_for(
        child.name
    ).inherited_attributes == ("project_ref", "correlation_ref", "priority")


def test_registry_rejects_unknown_parent_without_partial_registration() -> None:
    registry = Registry()
    child = _proxy("component:local-process")

    with pytest.raises(ComponentHierarchyContractError, match="not declared"):
        registry.register(
            child.name,
            child,
            parent_component_ref="component:missing",
        )

    assert registry.all() == {}


def test_registry_rejects_cycle_when_replacing_a_placement() -> None:
    registry = Registry()
    root = _proxy("component:root")
    child = _proxy("component:child")
    registry.register(root.name, root)
    registry.register(child.name, child, parent_component_ref=root.name)

    with pytest.raises(ComponentHierarchyContractError, match="cycle"):
        registry.register(root.name, root, parent_component_ref=child.name)

    assert registry.hierarchy.roots()[0].component_ref == root.name
    assert registry.get(root.name) is root


def test_registry_exposes_effective_inherited_resource_budget() -> None:
    registry = Registry()
    parent = _proxy("component:research-lab")
    child = _proxy("component:local-process")
    registry.register(
        parent.name,
        parent,
        resource_budget=ComponentResourceBudget(cpu_share=0.5),
    )
    registry.register(
        child.name,
        child,
        parent_component_ref=parent.name,
        resource_budget=ComponentResourceBudget(cpu_share=0.1),
    )

    effective = registry.hierarchy.effective_resource_budget_for(child.name)
    assert effective.cpu_share == pytest.approx(0.05)
    assert effective.memory_share == 1.0
    assert effective.io_share == 1.0
    assert effective.pids_share == 1.0
