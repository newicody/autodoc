from __future__ import annotations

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
        activity=activity or {},
        provenance=provenance or {},
    )


def test_each_unbound_process_has_its_own_component_zone() -> None:
    points = (
        _point("p1", component_id="process:a", activity={"name": "python"}),
        _point("p2", component_id="process:b", activity={"name": "python"}),
        _point("p3", component_id="process:c", activity={"name": "firefox"}),
    )

    positioned, clusters = cluster_cell_points(points)

    assert len(positioned) == 3
    assert {cluster.cell_count for cluster in clusters} == {1}
    assert len({cluster.zone_id for cluster in clusters}) == 3
    assert {cluster.family for cluster in clusters} == {"process"}
    assert all(cluster.center_x != 0.0 or cluster.center_y != 0.0 for cluster in clusters)


def test_explicit_process_component_binding_joins_component_cluster() -> None:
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

    assert len(clusters) == 1
    assert clusters[0].label == "Inference"
    assert clusters[0].cell_count == 2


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
    assert clusters[0].zone_id == "component:vector-index"
    assert clusters[0].zone_label == "Index vectoriel"


def test_component_without_display_name_still_has_its_own_zone() -> None:
    point = _point(
        "c1",
        component_id="component:unknown-service",
        source_class="service",
        activity_type="service",
    )

    _, clusters = cluster_cell_points((point,))

    assert clusters[0].zone_id == "component:unknown-service"
    assert clusters[0].zone_label == "Unknown service"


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
    first = next(item for item in first_clusters if item.zone_id == "component:scheduler")
    second = next(item for item in second_clusters if item.zone_id == "component:scheduler")

    assert (first.center_x, first.center_y) == (second.center_x, second.center_y)
    assert (first_points[0].x, first_points[0].y) == (
        next(item for item in second_points if item.cell_id == "c1").x,
        next(item for item in second_points if item.cell_id == "c1").y,
    )
