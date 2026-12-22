from __future__ import annotations

import math

from visualization.cell_lens_layout import cluster_cell_points
from visualization.cell_lens_projection import CellRenderPoint


def _point(
    cell_id: str,
    *,
    component_id: str,
    source_class: str = "process",
    activity_type: str = "process",
    host_ref: str = "host:bareaux",
    activity: dict[str, object] | None = None,
    provenance: dict[str, object] | None = None,
    resource_ref: str = "",
) -> CellRenderPoint:
    return CellRenderPoint(
        cell_id=cell_id,
        source_class=source_class,
        lifecycle_state="observed",
        x=0.0,
        y=0.0,
        z=0.0,
        size=6.0,
        health_score=None,
        status="fresh",
        age=None,
        cost=None,
        component_id=component_id,
        activity_type=activity_type,
        host_ref=host_ref,
        resource_ref=resource_ref,
        activity=activity or {},
        provenance=provenance or {},
    )


def test_unbound_process_cells_share_the_process_collector_zone() -> None:
    points = (
        _point("p1", component_id="process:a", activity={"name": "python", "pid": 101, "cell_lens": {"component_name": "Collecteur de processus Linux"}}),
        _point("p2", component_id="process:b", activity={"name": "python", "pid": 102, "cell_lens": {"component_name": "Collecteur de processus Linux"}}),
        _point("p3", component_id="process:c", activity={"name": "firefox", "pid": 103, "cell_lens": {"component_name": "Collecteur de processus Linux"}}),
    )

    positioned, clusters = cluster_cell_points(points)

    assert len(positioned) == 3
    assert len(clusters) == 1
    assert clusters[0].zone_id == "applications"
    assert clusters[0].zone_label == "Processus et applications"
    assert all(point.component_id == "component:linux-process-collector:bareaux" for point in positioned)
    assert clusters[0].cell_count == 3
    assert {point.cell_id for point in clusters[0].points} == {"p1", "p2", "p3"}
    assert all(point.x != 0.0 or point.y != 0.0 for point in positioned)


def test_explicit_process_component_binding_remains_a_relation_not_ownership() -> None:
    process = _point(
        "p1",
        component_id="process:a",
        activity={"name": "python"},
        provenance={"component_binding": "component:inference"},
    )
    component = _point(
        "c1",
        component_id="component:inference",
        source_class="openvino",
        activity_type="embedding",
    )

    _, clusters = cluster_cell_points((process, component))

    assert len(clusters) == 2
    process_cluster = next(item for item in clusters if item.family == "process")
    inference_cluster = next(item for item in clusters if item.family == "openvino")
    assert process_cluster.cell_count == 1
    assert inference_cluster.cell_count == 1


def test_component_clusters_have_stable_positions() -> None:
    point = _point(
        "c1",
        component_id="component:scheduler",
        source_class="scheduler",
        activity_type="scheduler",
    )
    first, first_clusters = cluster_cell_points((point,))
    second, second_clusters = cluster_cell_points((point,))

    assert (first[0].x, first[0].y) == (second[0].x, second[0].y)
    assert (first_clusters[0].center_x, first_clusters[0].center_y) == (
        second_clusters[0].center_x,
        second_clusters[0].center_y,
    )



def test_component_identity_defines_zone_not_architectural_metadata() -> None:
    point = _point(
        "c1",
        component_id="component:vector-index",
        source_class="service",
        activity_type="service",
        activity={
            "cell_lens": {
                "component_name": "Index vectoriel",
                "zone_id": "research",
                "zone_label": "Recherche",
            }
        },
    )

    _, clusters = cluster_cell_points((point,))

    assert len(clusters) == 1
    assert clusters[0].label == "Index vectoriel"
    assert clusters[0].zone_id == "applications"
    assert clusters[0].zone_label == "Processus et applications"


def test_component_without_display_name_still_has_its_own_zone() -> None:
    point = _point(
        "c1",
        component_id="component:unknown-service",
        source_class="service",
        activity_type="service",
    )

    _, clusters = cluster_cell_points((point,))

    assert clusters[0].zone_id == "applications"
    assert clusters[0].zone_label == "Processus et applications"


def test_component_zone_and_cell_positions_are_stable_when_other_components_arrive() -> None:
    original = _point(
        "c1",
        component_id="component:scheduler",
        source_class="scheduler",
        activity_type="scheduler",
        activity={"cell_lens": {"component_name": "Scheduler", "zone_id": "core", "zone_label": "Noyau"}},
    )
    other = _point(
        "c2",
        component_id="component:lab",
        source_class="lab",
        activity_type="lab",
        activity={"cell_lens": {"component_name": "Laboratoire", "zone_id": "labs", "zone_label": "Laboratoires"}},
    )

    first_points, first_clusters = cluster_cell_points((original,))
    second_points, second_clusters = cluster_cell_points((original, other))
    first = next(item for item in first_clusters if item.zone_id == "scheduler")
    second = next(item for item in second_clusters if item.zone_id == "scheduler")

    assert (first.center_x, first.center_y) == (second.center_x, second.center_y)
    assert (first_points[0].x, first_points[0].y) == (
        next(item for item in second_points if item.cell_id == "c1").x,
        next(item for item in second_points if item.cell_id == "c1").y,
    )



def test_component_role_and_description_are_retained() -> None:
    point = _point(
        "role-cell",
        component_id="component:worker",
        source_class="worker",
        activity_type="worker",
        activity={
            "cell_lens": {
                "component_name": "Worker",
                "role": "specialist",
                "description": "Executes domain tasks",
            }
        },
    )

    _, clusters = cluster_cell_points((point,))

    assert clusters[0].label == "Worker"
    assert clusters[0].role == "specialist"
    assert clusters[0].description == "Executes domain tasks"



def test_components_of_same_family_share_a_functional_zone() -> None:
    scheduler = _point(
        "scheduler-cell",
        component_id="component:scheduler",
        source_class="scheduler",
        activity_type="scheduler",
    )
    dispatcher = _point(
        "dispatcher-cell",
        component_id="component:dispatcher",
        source_class="scheduler-component",
        activity_type="scheduler_component",
    )
    hardware = _point(
        "hardware-cell",
        component_id="component:hardware",
        source_class="hardware",
        activity_type="hardware.cpu",
        resource_ref="resource:bareaux:cpu",
    )

    _, clusters = cluster_cell_points((scheduler, dispatcher, hardware))

    scheduler_cluster = next(item for item in clusters if item.key == "component:scheduler")
    dispatcher_cluster = next(item for item in clusters if item.key == "component:dispatcher")
    hardware_cluster = next(item for item in clusters if item.key == "resource:bareaux:cpu")
    assert scheduler_cluster.zone_id == dispatcher_cluster.zone_id == "scheduler"
    assert scheduler_cluster.zone_label == "Composants du Scheduler"
    assert hardware_cluster.zone_id == "hardware"
    assert math.hypot(
        scheduler_cluster.center_x - dispatcher_cluster.center_x,
        scheduler_cluster.center_y - dispatcher_cluster.center_y,
    ) < math.hypot(
        scheduler_cluster.center_x - hardware_cluster.center_x,
        scheduler_cluster.center_y - hardware_cluster.center_y,
    )

def test_cells_in_one_component_do_not_overlap_as_double_spheres() -> None:
    points = tuple(
        _point(
            f"cell-{index}",
            component_id="component:multi-cell",
            source_class="component",
            activity_type="worker",
        )
        for index in range(5)
    )

    positioned, clusters = cluster_cell_points(points)

    assert len(clusters) == 1
    assert clusters[0].cell_count == 5
    for index, left in enumerate(positioned):
        for right in positioned[index + 1:]:
            assert math.hypot(left.x - right.x, left.y - right.y) >= 0.519

def test_all_observed_cells_are_classified_into_the_three_architecture_groups() -> None:
    process = _point("process-1", component_id="process:42")
    application = _point(
        "app-1", component_id="component:postgres",
        source_class="service", activity_type="service",
    )
    scheduler = _point(
        "scheduler-1", component_id="component:eventbus",
        source_class="component", activity_type="service",
    )
    hardware = _point(
        "hardware-1", component_id="component:linux-hardware-collector:bareaux",
        source_class="hardware", activity_type="hardware.cpu",
        resource_ref="resource:bareaux:cpu",
    )

    _, clusters = cluster_cell_points((process, application, scheduler, hardware))
    groups = {item.key: item.zone_id for item in clusters}

    assert groups["component:linux-process-collector:bareaux"] == "applications"
    assert groups["component:postgres"] == "applications"
    assert groups["component:eventbus"] == "scheduler"
    assert groups["resource:bareaux:cpu"] == "hardware"


def test_component_position_does_not_move_when_another_component_joins_its_group() -> None:
    first = _point(
        "first", component_id="component:postgres",
        source_class="service", activity_type="service",
    )
    second = _point(
        "second", component_id="component:qdrant",
        source_class="service", activity_type="service",
    )

    _, initial = cluster_cell_points((first,))
    _, expanded = cluster_cell_points((first, second))
    initial_first = next(item for item in initial if item.key == "component:postgres")
    expanded_first = next(item for item in expanded if item.key == "component:postgres")

    assert (initial_first.center_x, initial_first.center_y) == (
        expanded_first.center_x, expanded_first.center_y
    )


def test_unified_observation_components_and_their_cells_use_separate_groups() -> None:
    kernel_component = _point(
        "kernel-component",
        component_id="component:kernel-telemetry",
        source_class="component",
        activity_type="component",
        activity={"cell_lens": {"component_name": "KernelTelemetry"}},
    )
    hardware_component = _point(
        "hardware-component",
        component_id="component:linux-hardware-collector",
        source_class="component",
        activity_type="component",
        activity={"cell_lens": {"component_name": "LinuxHardwareCollector"}},
    )
    process = _point(
        "process-event",
        component_id="component:kernel-telemetry",
        source_class="process",
        activity_type="process",
        provenance={"process_ref": "process:linux:42:1234", "publisher_ref": "component:kernel-telemetry"},
    )
    resource = _point(
        "hardware-resource",
        component_id="component:linux-hardware-collector",
        source_class="hardware",
        activity_type="hardware.cpu",
        resource_ref="resource:bareaux:cpu",
        provenance={"resource_ref": "resource:bareaux:cpu", "publisher_ref": "component:linux-hardware-collector"},
    )

    _, clusters = cluster_cell_points(
        (kernel_component, hardware_component, process, resource)
    )
    groups = {item.key: item.zone_id for item in clusters}

    assert groups["component:kernel-telemetry"] == "scheduler"
    assert groups["component:linux-hardware-collector"] == "scheduler"
    assert groups["process:linux:42:1234"] == "applications"
    assert groups["resource:bareaux:cpu"] == "hardware"

def test_kernel_telemetry_is_the_stable_center_of_the_scheduler_constellation() -> None:
    kernel = _point(
        "kernel-cell",
        component_id="component:kernel-telemetry",
        source_class="component",
        activity_type="component",
        activity={"cell_lens": {"component_name": "KernelTelemetry"}},
    )
    dispatcher = _point(
        "dispatcher-cell",
        component_id="component:dispatcher",
        source_class="scheduler-component",
        activity_type="scheduler_component",
    )

    _, clusters = cluster_cell_points((dispatcher, kernel))

    kernel_cluster = next(
        item for item in clusters if item.key == "component:kernel-telemetry"
    )
    dispatcher_cluster = next(
        item for item in clusters if item.key == "component:dispatcher"
    )

    assert (kernel_cluster.center_x, kernel_cluster.center_y) == (-31.0, 11.0)
    assert math.hypot(
        dispatcher_cluster.center_x - kernel_cluster.center_x,
        dispatcher_cluster.center_y - kernel_cluster.center_y,
    ) >= 4.0

