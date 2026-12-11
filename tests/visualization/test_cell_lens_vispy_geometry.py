from __future__ import annotations

import numpy as np
from numpy.typing import NDArray


class _FakeMarkers:
    def __init__(self) -> None:
        self.data: NDArray[np.float32] | None = None
        self.kwargs: dict[str, object] | None = None

    def set_data(self, pos, **kwargs) -> None:
        self.data = np.asarray(pos, dtype=np.float32)
        self.kwargs = kwargs


class _FakeLine:
    def __init__(self) -> None:
        self.data: NDArray[np.float32] | None = None

    def set_data(self, *, pos) -> None:
        self.data = np.asarray(pos, dtype=np.float32)


def test_empty_marker_geometry_is_initialized_with_transparent_sentinel() -> None:
    visual = _FakeMarkers()
    empty = np.zeros((1, 2), dtype=np.float32)
    positions = np.asarray([], dtype=np.float32)

    array = np.asarray(positions, dtype=np.float32)
    if array.size == 0:
        visual.set_data(
            empty,
            face_color=(0.0, 0.0, 0.0, 0.0),
            edge_color=(0.0, 0.0, 0.0, 0.0),
            size=1.0,
            edge_width=0.0,
        )

    assert visual.data is not None
    assert visual.data.shape == (1, 2)
    assert visual.kwargs is not None
    assert visual.kwargs["face_color"] == (0.0, 0.0, 0.0, 0.0)
    assert visual.kwargs["edge_color"] == (0.0, 0.0, 0.0, 0.0)


def test_empty_line_geometry_has_nonempty_bounds_input() -> None:
    visual = _FakeLine()
    empty = np.zeros((2, 2), dtype=np.float32)
    array = np.asarray([], dtype=np.float32)
    if array.size == 0:
        array = empty
    visual.set_data(pos=array)

    assert visual.data is not None
    assert visual.data.shape == (2, 2)
    assert np.isfinite(visual.data).all()


def test_declared_architecture_dependencies_do_not_become_active_tunnels() -> None:
    from tools.visualize_cell_population_vispy import (
        _architecture_relationship_geometry,
    )

    declarations = {
        "component:dispatcher": (1.0, 0.0),
        "component:eventbus": (2.0, 0.0),
        "component:controlproxy-pump": (3.0, 0.0),
    }
    dependencies, handlers, controlproxy = _architecture_relationship_geometry(declarations, ())

    assert dependencies == []
    assert handlers == []
    assert controlproxy == []


def test_passive_observer_is_not_a_transport_recipient() -> None:
    from context.cell_transport_event import CellTransportEvent
    from tools.visualize_cell_population_vispy import (
        _transport_component_positions,
        _transport_geometry,
    )

    event = CellTransportEvent(
        event_id="e1",
        source="component:scheduler",
        destination="observer:cell-lens",
        observed_at="2026-12-03T10:00:00Z",
        timestamp_ns=1,
    )

    positions = _transport_component_positions((event,), ())
    segments, particles = _transport_geometry((event,), ())

    assert "component:scheduler" in positions
    assert "observer:cell-lens" not in positions
    assert segments == []
    assert len(particles) == 1
    assert particles[0][:4] == (
        positions["component:scheduler"][0],
        positions["component:scheduler"][1],
        positions["component:scheduler"][0],
        positions["component:scheduler"][1],
    )


def test_only_explicit_process_component_bindings_are_drawn_as_relations() -> None:
    from tools.visualize_cell_population_vispy import _relationship_geometry
    from visualization.cell_lens_projection import CellRenderPoint

    process = CellRenderPoint(
        cell_id="process:42", component_id="component:process-collector",
        x=0.0, y=0.0,
        interactions=(
            {"kind": "virtual-process-component-binding", "target": "component:inference"},
            {"kind": "host-resource-association", "target": "resource:host:cpu"},
            {"kind": "hardware-source", "target": "hardware-source:procfs"},
            {"kind": "scheduler-dispatch-participant", "target": "component:scheduler"},
        ),
        source_class="process", lifecycle_state="observed",
        z=0.0, size=6.0, health_score=None, status="fresh",
        age=None, cost=None,
    )
    inference = CellRenderPoint(
        cell_id="inference-cell", component_id="component:inference",
        x=2.0, y=0.0, source_class="component",
        lifecycle_state="observed", z=0.0, size=6.0,
        health_score=None, status="fresh", age=None, cost=None,
    )
    points = (process, inference)

    assert _relationship_geometry(points) == []
    assert _relationship_geometry(points, virtual_only=True) == [
        (0.0, 0.0), (2.0, 0.0)
    ]


def test_github_exchange_uses_the_same_observed_transport_geometry() -> None:
    from context.cell_transport_event import CellTransportEvent
    from tools.visualize_cell_population_vispy import _transport_geometry

    event = CellTransportEvent(
        event_id="git-1",
        source="component:git-exchange-server",
        destination="external:github",
        observed_at="2026-12-03T10:00:00Z",
        timestamp_ns=2,
        observation_kind="git_exchange",
    )

    segments, particles = _transport_geometry((event,), ())

    assert len(segments) == 2
    assert len(particles) == 1





def test_cell_message_broadcast_draws_only_to_observed_component_cells() -> None:
    from context.cell_transport_event import CellTransportEvent
    from tools.visualize_cell_population_vispy import _transport_geometry
    from visualization.cell_lens_projection import CellRenderPoint

    scheduler = CellRenderPoint(
        cell_id="scheduler-cell", component_id="component:scheduler",
        x=0.0, y=0.0, interactions=(), source_class="component",
        lifecycle_state="observed", z=0.0, size=6.0,
        health_score=None, status="fresh", age=None, cost=None,
    )
    worker = CellRenderPoint(
        cell_id="worker-cell", component_id="component:worker",
        x=3.0, y=0.0, interactions=(), source_class="component",
        lifecycle_state="observed", z=0.0, size=6.0,
        health_score=None, status="fresh", age=None, cost=None,
    )
    event = CellTransportEvent(
        event_id="broadcast-1",
        source="component:scheduler",
        destination="*",
        observed_at="2026-12-03T10:00:00Z",
        timestamp_ns=3,
    )

    segments, particles = _transport_geometry((event,), (scheduler, worker))

    assert segments == [(0.0, 0.0), (3.0, 0.0)]
    assert len(particles) == 1


def test_observation_components_are_linked_to_their_process_and_resource_cells() -> None:
    from tools.visualize_cell_population_vispy import _relationship_geometry
    from visualization.cell_lens_projection import CellRenderPoint

    kernel = CellRenderPoint(
        cell_id="kernel-component",
        component_id="component:kernel-telemetry",
        x=1.0, y=1.0, z=0.0, size=6.0,
        source_class="component", lifecycle_state="observed",
        health_score=None, status="fresh", age=None, cost=None,
    )
    process = CellRenderPoint(
        cell_id="process-cell",
        component_id="process:linux:42:1234",
        x=2.0, y=2.0, z=0.0, size=6.0,
        interactions=({"kind": "kernel-process-publisher", "target": "component:kernel-telemetry"},),
        source_class="process", lifecycle_state="observed",
        health_score=None, status="fresh", age=None, cost=None,
    )
    hardware = CellRenderPoint(
        cell_id="hardware-component",
        component_id="component:linux-hardware-collector",
        x=4.0, y=1.0, z=0.0, size=6.0,
        source_class="component", lifecycle_state="observed",
        health_score=None, status="fresh", age=None, cost=None,
    )
    resource = CellRenderPoint(
        cell_id="cpu-resource",
        component_id="resource:bareaux:cpu",
        x=5.0, y=2.0, z=0.0, size=6.0,
        interactions=({"kind": "hardware-resource-publisher", "target": "component:linux-hardware-collector"},),
        source_class="hardware", lifecycle_state="observed",
        health_score=None, status="fresh", age=None, cost=None,
    )

    segments = _relationship_geometry((kernel, process, hardware, resource))
    assert segments == [
        (2.0, 2.0), (1.0, 1.0),
        (5.0, 2.0), (4.0, 1.0),
    ]

def test_kernel_and_hardware_collectors_share_scheduler_component_group() -> None:
    from tools.visualize_cell_population_vispy import _SCHEDULER_TRANSPORT_ENDPOINTS

    assert "component:kernel-telemetry" in _SCHEDULER_TRANSPORT_ENDPOINTS
    assert "component:linux-hardware-collector" in _SCHEDULER_TRANSPORT_ENDPOINTS



def test_collector_declarations_belong_to_scheduler_group() -> None:
    from tools.visualize_cell_population_vispy import _declaration_group

    assert _declaration_group({
        "ref": "component:kernel-telemetry",
        "name": "KernelTelemetry",
        "role": "composant MissiPy",
        "kind": "composant déclaré",
    }) == "Composants du Scheduler"
    assert _declaration_group({
        "ref": "component:linux-hardware-collector",
        "name": "LinuxHardwareCollector",
        "role": "composant MissiPy",
        "kind": "composant déclaré",
    }) == "Composants du Scheduler"
    assert _declaration_group({
        "ref": "resource:bareaux:cpu",
        "name": "CPU",
        "role": "ressource physique",
        "kind": "ressource matérielle",
    }) == "Ressources matérielles"

def test_inspection_scrollbar_maps_pointer_to_bounded_offset() -> None:
    from tools.visualize_cell_population_vispy import (
        _inspection_scroll_offset_for_position,
    )

    kwargs = {
        "track_top": 100.0,
        "track_bottom": 300.0,
        "thumb_height": 40.0,
        "maximum": 80,
    }

    assert _inspection_scroll_offset_for_position(120.0, **kwargs) == 0
    assert _inspection_scroll_offset_for_position(280.0, **kwargs) == 80
    assert _inspection_scroll_offset_for_position(200.0, **kwargs) == 40
    assert _inspection_scroll_offset_for_position(500.0, **kwargs) == 80
    assert _inspection_scroll_offset_for_position(100.0, **{**kwargs, "maximum": 0}) == 0


def test_legend_overlay_stays_inside_resized_canvas() -> None:
    from tools.visualize_cell_population_vispy import _legend_overlay_geometry

    for canvas_width, canvas_height in ((1200.0, 900.0), (400.0, 300.0), (260.0, 180.0), (10.0, 12.0)):
        left, top, width, height, visible_lines = _legend_overlay_geometry(
            canvas_width, canvas_height,
        )

        assert left >= 0.0
        assert top >= 0.0
        assert left + width <= canvas_width
        assert top + height <= canvas_height
        assert 0 <= visible_lines <= 8


def test_inspection_overlay_is_clamped_and_text_wrap_tracks_panel_width() -> None:
    from tools.visualize_cell_population_vispy import _inspection_overlay_geometry

    left, top, width, height, wrap_width, visible_lines = (
        _inspection_overlay_geometry(260.0, 180.0)
    )

    assert left >= 0.0
    assert top >= 0.0
    assert left + width <= 260.0
    assert top + height <= 180.0
    assert 18 <= wrap_width <= 52
    assert visible_lines >= 2
    assert visible_lines <= 10


def test_transport_message_label_uses_observed_event_type_and_correlation() -> None:
    from context.cell_transport_event import CellTransportEvent
    from tools.visualize_cell_population_vispy import _transport_message_label

    event = CellTransportEvent(
        event_id="message-1",
        source="component:dispatcher",
        destination="component:kernel-telemetry",
        observed_at="2026-12-11T10:00:00Z",
        timestamp_ns=42,
        correlation_id="correlation-123456789",
        event_type="CELL_MESSAGE",
    )

    assert _transport_message_label(event) == "CELL MESSAGE · correlatio"

def test_kernel_telemetry_exposes_only_its_declared_tracepoint_sources() -> None:
    from tools.visualize_cell_population_vispy import _kernel_source_geometry
    from visualization.cell_lens_projection import CellRenderPoint

    kernel = CellRenderPoint(
        cell_id="cell:kernel-telemetry",
        component_id="component:kernel-telemetry",
        x=4.0,
        y=2.0,
        z=0.0,
        size=6.0,
        source_class="kernel",
        lifecycle_state="observed",
        health_score=None,
        status="fresh",
        age=None,
        cost=None,
        activity_type="kernel.ebpf_gateway",
        activity={"events": ("fork", "exec", "exit")},
    )

    links, satellites = _kernel_source_geometry((kernel,))

    assert len(links) == 6
    assert {item[0] for item in satellites} == {
        "tracepoint:sched:sched_process_fork",
        "tracepoint:sched:sched_process_exec",
        "tracepoint:sched:sched_process_exit",
    }
    assert {item[1] for item in satellites} == {
        "sched_process_fork",
        "sched_process_exec",
        "sched_process_exit",
    }
    assert all((item[2], item[3]) != (kernel.x, kernel.y) for item in satellites)


def test_kernel_source_constellation_is_absent_without_kernel_status_cell() -> None:
    from tools.visualize_cell_population_vispy import _kernel_source_geometry
    from visualization.cell_lens_projection import CellRenderPoint

    unrelated = CellRenderPoint(
        cell_id="worker-cell",
        component_id="component:worker",
        x=0.0,
        y=0.0,
        z=0.0,
        size=6.0,
        source_class="component",
        lifecycle_state="observed",
        health_score=None,
        status="fresh",
        age=None,
        cost=None,
        activity_type="component",
    )

    assert _kernel_source_geometry((unrelated,)) == ([], [])

def test_load_ring_uses_measured_utilization_and_memory_ratio() -> None:
    from tools.visualize_cell_population_vispy import _load_ratio, _load_ring_geometry
    from visualization.cell_lens_projection import CellRenderPoint

    cpu = CellRenderPoint(
        cell_id="cpu-cell", source_class="hardware", lifecycle_state="observed",
        x=1.0, y=2.0, z=0.0, size=6.0, health_score=None,
        status="fresh", age=None, cost=None,
        load={"cpu.utilization": 72.0},
    )
    memory = CellRenderPoint(
        cell_id="memory-cell", source_class="hardware", lifecycle_state="observed",
        x=3.0, y=4.0, z=0.0, size=6.0, health_score=None,
        status="fresh", age=None, cost=None,
        load={
            "memory.used_estimate": {"value": 75},
            "memory.total": {"value": 100},
        },
    )
    unknown = CellRenderPoint(
        cell_id="unknown-cell", source_class="component", lifecycle_state="observed",
        x=5.0, y=6.0, z=0.0, size=6.0, health_score=None,
        status="fresh", age=None, cost=None,
        load={"thread_count": 8},
    )

    assert _load_ratio(cpu) == 0.72
    assert _load_ratio(memory) == 0.75
    assert _load_ratio(unknown) is None
    rings = _load_ring_geometry((cpu, memory, unknown))
    assert len(rings) == 2
    assert rings[0][4] > 0.012
    assert rings[1][4] > rings[0][4]

def test_load_summary_reads_nested_sysfs_metric_values() -> None:
    from tools.visualize_cell_population_vispy import _load_summary
    from visualization.cell_lens_projection import CellRenderPoint

    hardware = CellRenderPoint(
        cell_id="hardware-cell:host:cpu",
        source_class="hardware",
        lifecycle_state="observed",
        x=0.0, y=0.0, z=0.0, size=6.0,
        health_score=None, status="fresh", age=None, cost=None,
        load={
            "cpu.logical_count": {"value": 6, "unit": "count"},
            "cpu.load_1m": {"value": 1.5, "unit": "load"},
            "cpu.frequency_hz": {"value": 3200000000, "unit": "hertz"},
        },
    )

    summary = _load_summary(hardware)
    assert "CPU" in summary[0]
    assert "Charge CPU 1m 1.50/6 cœurs" in summary
    assert "3.20 GHz" in summary

def test_broadcast_message_labels_follow_only_observed_component_pipes() -> None:
    from context.cell_transport_event import CellTransportEvent
    from tools.visualize_cell_population_vispy import (
        _transport_component_positions,
        _transport_label_paths,
    )
    from visualization.cell_lens_projection import CellRenderPoint

    scheduler = CellRenderPoint(
        cell_id="scheduler-cell", component_id="component:scheduler",
        x=0.0, y=0.0, source_class="component",
        lifecycle_state="observed", z=0.0, size=6.0,
        health_score=None, status="fresh", age=None, cost=None,
    )
    worker = CellRenderPoint(
        cell_id="worker-cell", component_id="component:worker",
        x=3.0, y=0.0, source_class="component",
        lifecycle_state="observed", z=0.0, size=6.0,
        health_score=None, status="fresh", age=None, cost=None,
    )
    event = CellTransportEvent(
        event_id="broadcast-label",
        source="component:scheduler",
        destination="*",
        observed_at="2026-12-11T10:00:00Z",
        timestamp_ns=10,
        event_type="CELL_MESSAGE",
    )

    points = (scheduler, worker)
    positions = _transport_component_positions((event,), points)
    paths = _transport_label_paths(event, positions, points)

    assert paths == (
        (positions["component:scheduler"], positions["component:worker"]),
    )

def test_sphere_label_prefers_owning_component_over_cell_activity() -> None:
    from tools.visualize_cell_population_vispy import _component_sphere_label
    from visualization.cell_lens_projection import CellRenderPoint

    point = CellRenderPoint(
        cell_id="kernel-status", component_id="component:kernel-telemetry",
        x=0.0, y=0.0, z=0.0, size=6.0,
        source_class="component", lifecycle_state="observed",
        health_score=None, status="fresh", age=None, cost=None,
        activity={
            "name": "tracepoint sched_process_exec",
            "cell_lens": {"component_name": "KernelTelemetry"},
        },
    )

    assert _component_sphere_label(point) == "KernelTelemetry"

def test_all_component_nodes_share_metallic_sphere_style_and_selection_only_emphasizes() -> None:
    from tools.visualize_cell_population_vispy import _sphere_mesh_entries
    from visualization.cell_lens_projection import CellRenderPoint

    points = (
        CellRenderPoint(
            cell_id="eventbus", component_id="component:eventbus",
            x=1.0, y=2.0, z=0.0, size=6.0,
            source_class="component", lifecycle_state="observed",
            health_score=None, status="fresh", age=None, cost=None,
        ),
        CellRenderPoint(
            cell_id="kernel", component_id="component:kernel-telemetry",
            x=3.0, y=4.0, z=0.0, size=6.0,
            source_class="component", lifecycle_state="observed",
            health_score=None, status="fresh", age=None, cost=None,
        ),
    )

    entries = _sphere_mesh_entries(
        points, selected_cell_id="kernel",
    )

    assert entries[0][3] == 0.235
    assert entries[1][3] == 0.268
    assert entries[0][4] == (0.82, 0.86, 0.90, 1.0)
    assert entries[1][4] == (0.98, 0.99, 1.0, 1.0)


def test_inspection_overlay_remains_inside_very_small_canvas() -> None:
    from tools.visualize_cell_population_vispy import _inspection_overlay_geometry

    left, top, width, height, wrap_width, visible_lines = (
        _inspection_overlay_geometry(10.0, 12.0)
    )

    assert left >= 0.0
    assert top >= 0.0
    assert left + width <= 10.0
    assert top + height <= 12.0
    assert wrap_width >= 12
    assert visible_lines >= 1

def test_declared_and_observed_component_share_one_visual_node() -> None:
    from tools.visualize_cell_population_vispy import _merge_component_declarations
    from visualization.cell_lens_layout import CellCluster

    declarations = (
        {
            "ref": "component:eventbus",
            "name": "EventBus",
            "role": "transport",
            "kind": "composant déclaré",
        },
        {
            "ref": "component:kernel-telemetry",
            "name": "KernelTelemetry",
            "role": "observability",
            "kind": "composant déclaré",
        },
    )
    clusters = (
        CellCluster(
            key="component:eventbus", label="EventBus", family="component",
            zone_id="scheduler", zone_label="Composants du Scheduler",
            center_x=-20.0, center_y=12.0, radius=0.5,
            cell_count=1, degraded_count=0, activity_types=("component",),
            points=(),
        ),
    )
    original = {
        "component:eventbus": (0.0, 40.0),
        "component:kernel-telemetry": (-31.0, 11.0),
    }

    positions, declaration_only = _merge_component_declarations(
        declarations, original, clusters, {"component:eventbus"},
    )

    assert positions["component:eventbus"] == (-20.0, 12.0)
    assert positions["component:kernel-telemetry"] == (-31.0, 11.0)
    assert declaration_only == {"component:kernel-telemetry"}
    assert original["component:eventbus"] == (0.0, 40.0)

def test_component_inventory_distinguishes_declared_instantiated_observed_and_active() -> None:
    from tools.visualize_cell_population_vispy import _component_state_label

    assert _component_state_label(
        "component:declared",
        observed_refs=set(), instantiated_refs=set(), active_refs=set(),
    ) == "DÉCLARÉ"
    assert _component_state_label(
        "component:instantiated",
        observed_refs=set(), instantiated_refs={"component:instantiated"},
        active_refs=set(),
    ) == "INSTANCIÉ"
    assert _component_state_label(
        "component:observed",
        observed_refs={"component:observed"}, instantiated_refs=set(),
        active_refs=set(),
    ) == "OBSERVÉ"
    assert _component_state_label(
        "component:active",
        observed_refs={"component:active"},
        instantiated_refs={"component:active"},
        active_refs={"component:active"},
    ) == "ACTIF"

def test_event_laser_satellites_exist_only_during_the_transient_pulse() -> None:
    from datetime import UTC, datetime, timedelta

    from context.cell_transport_event import CellTransportEvent
    from tools.visualize_cell_population_vispy import _active_transport_events

    now = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
    recent = CellTransportEvent(
        event_id="recent", source="component:eventbus",
        destination="external:worker",
        observed_at=(now - timedelta(seconds=1)).isoformat(),
        timestamp_ns=1,
    )
    expired = CellTransportEvent(
        event_id="expired", source="component:eventbus",
        destination="external:old",
        observed_at=(now - timedelta(seconds=5)).isoformat(),
        timestamp_ns=2,
    )
    future = CellTransportEvent(
        event_id="future", source="component:eventbus",
        destination="external:future",
        observed_at=(now + timedelta(seconds=1)).isoformat(),
        timestamp_ns=3,
    )

    active = _active_transport_events((recent, expired, future), now)

    assert tuple(item.event_id for item in active) == ("recent",)

def test_eventbus_pipes_terminate_at_the_single_declared_component_sphere() -> None:
    from context.cell_transport_event import CellTransportEvent
    from tools.visualize_cell_population_vispy import (
        _transport_component_positions,
        _transport_geometry,
    )

    event = CellTransportEvent(
        event_id="declared-bus-message",
        source="component:eventbus",
        destination="external:worker",
        observed_at="2026-12-11T12:00:00Z",
        timestamp_ns=12,
    )
    declared = {"component:eventbus": (-20.0, 12.0)}

    positions = _transport_component_positions((event,), (), declared)
    segments, _particles = _transport_geometry((event,), (), declared)

    assert positions["component:eventbus"] == (-20.0, 12.0)
    assert segments[0] == (-20.0, 12.0)



def test_message_activity_rings_follow_recent_cell_messages_and_decay() -> None:
    from datetime import UTC, datetime, timedelta

    from context.cell_transport_event import CellTransportEvent
    from tools.visualize_cell_population_vispy import _message_activity_ring_geometry
    from visualization.cell_lens_projection import CellRenderPoint

    now = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
    points = (
        CellRenderPoint(
            cell_id="scheduler-cell", component_id="component:scheduler",
            x=0.0, y=0.0, z=0.0, size=6.0,
            source_class="component", lifecycle_state="observed",
            health_score=None, status="fresh", age=None, cost=None,
        ),
        CellRenderPoint(
            cell_id="worker-cell", component_id="component:worker",
            x=3.0, y=0.0, z=0.0, size=6.0,
            source_class="component", lifecycle_state="observed",
            health_score=None, status="fresh", age=None, cost=None,
        ),
    )
    recent = CellTransportEvent(
        event_id="message-1", source="component:scheduler",
        destination="component:worker",
        observed_at=(now - timedelta(milliseconds=100)).isoformat(),
        timestamp_ns=1,
    )
    second = CellTransportEvent(
        event_id="message-2", source="component:scheduler",
        destination="component:scheduler",
        observed_at=(now - timedelta(milliseconds=200)).isoformat(),
        timestamp_ns=2,
    )
    expired = CellTransportEvent(
        event_id="message-expired", source="component:scheduler",
        destination="external:old",
        observed_at=(now - timedelta(seconds=8)).isoformat(),
        timestamp_ns=3,
    )
    not_a_message = CellTransportEvent(
        event_id="other-event", source="component:scheduler",
        destination="component:worker",
        observed_at=(now - timedelta(milliseconds=50)).isoformat(),
        timestamp_ns=4,
        event_type="COMPONENT_STATUS",
    )

    entries = _message_activity_ring_geometry(
        points, (recent, second, expired, not_a_message), now,
        phase_seconds=0.5,
    )

    assert len(entries) == 2
    scheduler_ring = next(item for item in entries if item[0] == 0.0)
    worker_ring = next(item for item in entries if item[0] == 3.0)
    assert scheduler_ring[4] > worker_ring[4]
    assert scheduler_ring[5][2] == 1.0
    assert all(item[3] > 0.0 for item in entries)


def test_message_activity_rings_can_activate_a_declared_component_without_a_cell() -> None:
    from datetime import UTC, datetime

    from context.cell_transport_event import CellTransportEvent
    from tools.visualize_cell_population_vispy import _message_activity_ring_geometry

    now = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
    event = CellTransportEvent(
        event_id="declared-message",
        source="component:eventbus",
        destination="component:worker",
        observed_at=now.isoformat(),
        timestamp_ns=5,
    )

    entries = _message_activity_ring_geometry(
        (), (event,), now, phase_seconds=1.0,
        declared_positions={"component:eventbus": (-20.0, 12.0)},
    )

    assert len(entries) == 1
    assert entries[0][:2] == (-20.0, 12.0)


def test_python_coroutine_phases_have_distinct_rings_on_the_owner_component() -> None:
    from datetime import UTC, datetime, timedelta

    from tools.visualize_cell_population_vispy import _python_execution_ring_geometry
    from visualization.cell_lens_layout import CellCluster
    from visualization.cell_lens_projection import CellRenderPoint

    now = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
    points = tuple(
        CellRenderPoint(
            cell_id=f"python-{phase}",
            component_id="component:worker",
            x=8.0, y=8.0, z=0.0, size=6.0,
            source_class="python", lifecycle_state="observed",
            health_score=None, status="fresh", age=None, cost=None,
            activity_type="python.execution",
            activity={"event": phase},
            observed_at=(now - timedelta(milliseconds=100)).isoformat(),
        )
        for phase in (
            "coroutine.enter", "coroutine.suspend", "coroutine.resume",
        )
    ) + (
        CellRenderPoint(
            cell_id="old-python-event",
            component_id="component:worker",
            x=8.0, y=8.0, z=0.0, size=6.0,
            source_class="python", lifecycle_state="observed",
            health_score=None, status="fresh", age=None, cost=None,
            activity_type="python.execution",
            activity={"event": "coroutine.suspend"},
            observed_at=(now - timedelta(seconds=8)).isoformat(),
        ),
    )
    clusters = (
        CellCluster(
            key="component:worker", label="Worker", family="component",
            zone_id="scheduler", zone_label="Composants du Scheduler",
            center_x=2.0, center_y=3.0, radius=0.5,
            cell_count=3, degraded_count=0, activity_types=("python.execution",),
            points=(),
        ),
    )

    entries = _python_execution_ring_geometry(
        points, clusters, now, phase_seconds=0.25,
    )

    assert len(entries) == 3
    assert {item[:2] for item in entries} == {(2.0, 3.0)}
    assert len({item[3] for item in entries}) == 3
    assert {item[5][:3] for item in entries} == {
        (0.20, 0.78, 1.0),
        (0.70, 0.48, 1.0),
        (0.88, 0.96, 1.0),
    }
