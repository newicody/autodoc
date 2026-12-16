from __future__ import annotations

import pytest

from contracts.component_hierarchy import (
    ComponentHierarchy,
    ComponentHierarchyContractError,
    ComponentPlacement,
)


def _placement(component_ref: str, **overrides) -> ComponentPlacement:
    values = {"component_ref": component_ref}
    values.update(overrides)
    return ComponentPlacement(**values)


def test_component_hierarchy_models_parent_child_and_explicit_inheritance() -> None:
    hierarchy = ComponentHierarchy((
        _placement("component:git-exchange"),
        _placement(
            "component:local-process",
            parent_component_ref="component:git-exchange",
            inherited_attributes=("project_ref", "correlation_ref", "priority"),
        ),
        _placement(
            "component:git-artifact-watcher",
            parent_component_ref="component:git-exchange",
            inherited_attributes=("project_ref",),
        ),
    ))

    assert [item.component_ref for item in hierarchy.roots()] == [
        "component:git-exchange"
    ]
    assert [item.component_ref for item in hierarchy.children_of(
        "component:git-exchange"
    )] == [
        "component:local-process",
        "component:git-artifact-watcher",
    ]
    assert [item.component_ref for item in hierarchy.ancestors_of(
        "component:local-process"
    )] == ["component:git-exchange"]
    assert hierarchy.placement_for(
        "component:local-process"
    ).inherited_attributes == ("project_ref", "correlation_ref", "priority")


def test_component_hierarchy_round_trips_mapping() -> None:
    hierarchy = ComponentHierarchy((
        _placement("component:root"),
        _placement(
            "component:child",
            parent_component_ref="component:root",
            inherited_attributes=("laboratory_ref", "policy_refs"),
        ),
    ))

    assert ComponentHierarchy.from_mapping(
        hierarchy.to_mapping()
    ) == hierarchy


def test_component_placement_rejects_untyped_component_reference() -> None:
    with pytest.raises(ComponentHierarchyContractError, match="typed component"):
        _placement("git-exchange")


def test_component_placement_rejects_self_parent() -> None:
    with pytest.raises(ComponentHierarchyContractError, match="own parent"):
        _placement(
            "component:loop",
            parent_component_ref="component:loop",
        )


def test_component_hierarchy_rejects_duplicate_component_placements() -> None:
    with pytest.raises(ComponentHierarchyContractError, match="must be unique"):
        ComponentHierarchy((
            _placement("component:duplicate"),
            _placement("component:duplicate"),
        ))


def test_component_hierarchy_rejects_missing_parent() -> None:
    with pytest.raises(ComponentHierarchyContractError, match="not declared"):
        ComponentHierarchy((
            _placement(
                "component:child",
                parent_component_ref="component:missing",
            ),
        ))


def test_component_hierarchy_rejects_cycles() -> None:
    with pytest.raises(ComponentHierarchyContractError, match="cycle"):
        ComponentHierarchy((
            _placement(
                "component:first",
                parent_component_ref="component:second",
            ),
            _placement(
                "component:second",
                parent_component_ref="component:first",
            ),
        ))


def test_component_hierarchy_rejects_longer_disconnected_cycle() -> None:
    with pytest.raises(ComponentHierarchyContractError, match="cycle"):
        ComponentHierarchy((
            _placement("component:root"),
            _placement(
                "component:a",
                parent_component_ref="component:b",
            ),
            _placement(
                "component:b",
                parent_component_ref="component:c",
            ),
            _placement(
                "component:c",
                parent_component_ref="component:a",
            ),
        ))


def test_component_placement_rejects_implicit_or_unknown_inheritance() -> None:
    with pytest.raises(ComponentHierarchyContractError, match="unsupported"):
        _placement(
            "component:child",
            inherited_attributes=("environment",),
        )


def test_component_placement_rejects_duplicate_inherited_attributes() -> None:
    with pytest.raises(ComponentHierarchyContractError, match="must be unique"):
        _placement(
            "component:child",
            inherited_attributes=("project_ref", "project_ref"),
        )


def test_component_hierarchy_does_not_invent_task_or_process_placements() -> None:
    hierarchy = ComponentHierarchy((
        _placement("component:git-exchange"),
        _placement(
            "component:local-process",
            parent_component_ref="component:git-exchange",
        ),
    ))

    assert {item.component_ref for item in hierarchy.placements} == {
        "component:git-exchange",
        "component:local-process",
    }
