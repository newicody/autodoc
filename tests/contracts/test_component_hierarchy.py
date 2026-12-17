from __future__ import annotations

import pytest

from contracts.component_hierarchy import (
    ComponentHierarchy,
    ComponentHierarchyContractError,
    ComponentPlacement,
    ComponentResourceBudget,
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


def test_component_resource_budget_multiplies_parent_and_child_shares() -> None:
    hierarchy = ComponentHierarchy((
        _placement(
            "component:missipy-parent",
            resource_budget=ComponentResourceBudget(
                cpu_share=0.5,
                memory_share=0.5,
                io_share=0.5,
                pids_share=0.5,
            ),
        ),
        _placement(
            "component:local-process",
            parent_component_ref="component:missipy-parent",
            resource_budget=ComponentResourceBudget(
                cpu_share=0.1,
                memory_share=0.2,
                io_share=0.25,
                pids_share=0.5,
            ),
        ),
    ))

    effective = hierarchy.effective_resource_budget_for(
        "component:local-process"
    )
    assert effective.cpu_share == pytest.approx(0.05)
    assert effective.memory_share == pytest.approx(0.1)
    assert effective.io_share == pytest.approx(0.125)
    assert effective.pids_share == pytest.approx(0.25)


def test_component_resource_budget_defaults_to_full_inherited_share() -> None:
    hierarchy = ComponentHierarchy((
        _placement("component:root"),
        _placement("component:child", parent_component_ref="component:root"),
    ))

    assert hierarchy.effective_resource_budget_for(
        "component:child"
    ) == ComponentResourceBudget()


@pytest.mark.parametrize(
    "budget",
    [
        {"cpu_share": 0.0},
        {"memory_share": -0.1},
        {"io_share": 1.01},
        {"pids_share": float("nan")},
        {"cpu_share": float("inf")},
        {"memory_share": True},
    ],
)
def test_component_resource_budget_rejects_invalid_shares(
    budget: dict[str, object],
) -> None:
    with pytest.raises(ComponentHierarchyContractError, match="finite share"):
        ComponentResourceBudget.from_mapping(budget)


def test_component_resource_budget_round_trips_with_component_placement() -> None:
    placement = _placement(
        "component:resource-bound",
        resource_budget=ComponentResourceBudget(
            cpu_share=0.5,
            memory_share=0.25,
            io_share=0.75,
            pids_share=0.4,
        ),
    )

    assert ComponentPlacement.from_mapping(placement.to_mapping()) == placement
