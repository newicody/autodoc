from __future__ import annotations

from typing import cast

import pytest

from contracts.component_hierarchy import ComponentHierarchyContractError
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
