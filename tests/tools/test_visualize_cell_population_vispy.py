from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
from datetime import UTC

from context.cell_transport_event import CellTransportEvent
from tools.visualize_cell_population_vispy import (
    _architecture_relationship_geometry,
    _correlated_state_updates,
    _git_exchange_geometry,
    _is_process_record,
    _journal_datetime,
    _memory_observation_lines,
    _process_satellite_geometry,
    _relationship_geometry,
    _transport_component_positions,
    _transport_event_tooltip,
    _transport_geometry,
    render_points_to_arrays,
)
from visualization.cell_lens_layout import cluster_cell_points
from visualization.cell_lens_projection import CellRenderPoint


def test_render_points_to_arrays_is_renderer_neutral_until_vispy_runtime() -> None:
    points = (
        CellRenderPoint(
            cell_id="cell-1",
            source_class="llm.answer",
            lifecycle_state="running",
            x=0.1,
            y=0.2,
            z=0.0,
            size=8.0,
            health_score=1.0,
            status="healthy",
            age=1.0,
            cost=2.0,
        ),
    )

    positions, sizes, colors = render_points_to_arrays(points)

    assert positions == [(0.1, 0.2)]
    assert sizes == [8.0]
    assert colors[0][-1] == 1.0



def test_transport_geometry_only_draws_observed_component_endpoints() -> None:
    points = (
        CellRenderPoint(
            cell_id="cell-a",
            source_class="component",
            lifecycle_state="observed",
            x=0.1,
            y=0.2,
            z=0.0,
            size=6.0,
            health_score=0.0,
            status="fresh",
            age=0.0,
            cost=0.0,
            component_id="component:a",
        ),
        CellRenderPoint(
            cell_id="cell-b",
            source_class="component",
            lifecycle_state="observed",
            x=0.8,
            y=0.9,
            z=0.0,
            size=6.0,
            health_score=0.0,
            status="fresh",
            age=0.0,
            cost=0.0,
            component_id="component:b",
        ),
    )
    event = CellTransportEvent(
        event_id="message-1",
        source="component:a",
        destination="component:b",
        observed_at="2026-12-01T04:00:00Z",
        timestamp_ns=42,
    )
    unknown_destination = CellTransportEvent(
        event_id="message-2",
        source="component:a",
        destination="component:unknown",
        observed_at="2026-12-01T04:00:01Z",
        timestamp_ns=43,
    )

    segments, particles = _transport_geometry((event, unknown_destination), points)

    assert segments == [(0.1, 0.2), (0.8, 0.9)]
    assert len(particles) == 2
    assert particles[1][:4] == (0.1, 0.2, 0.1, 0.2)



def test_correlated_state_update_requires_exact_task_and_destination_match() -> None:
    point = CellRenderPoint(
        cell_id="cell-b",
        source_class="component",
        lifecycle_state="observed",
        x=0.8,
        y=0.9,
        z=0.0,
        size=8.0,
        health_score=None,
        status="fresh",
        age=0.1,
        cost=None,
        component_id="component:b",
        task_id="corr-1",
        observed_at="2026-12-01T04:00:02Z",
    )
    matching = CellTransportEvent(
        event_id="message-1",
        source="component:a",
        destination="component:b",
        observed_at="2026-12-01T04:00:01Z",
        timestamp_ns=42,
        correlation_id="corr-1",
    )
    wrong_correlation = CellTransportEvent(
        event_id="message-2",
        source="component:a",
        destination="component:b",
        observed_at="2026-12-01T04:00:01Z",
        timestamp_ns=43,
        correlation_id="other",
    )

    assert _correlated_state_updates((wrong_correlation,), (point,)) == ()
    assert _correlated_state_updates((matching,), (point,)) == (point,)



def test_relationship_geometry_uses_only_explicit_visible_references() -> None:
    process = CellRenderPoint(
        cell_id="cell-process",
        source_class="process",
        lifecycle_state="observed",
        x=0.1,
        y=0.2,
        z=0.0,
        size=9.0,
        health_score=None,
        status="fresh",
        age=None,
        cost=None,
        component_id="process:bareaux:boot-123:123:9000",
        host_ref="host:bareaux",
        process_ref="process:bareaux:boot-123:123:9000",
        interactions=(
            {"kind": "host-resource-association", "target": "resource:bareaux:cpu"},
            {"kind": "explicit-component-process-binding", "target": "component:openvino"},
            {"kind": "unresolved", "target": "component:not-visible"},
        ),
    )
    hardware = CellRenderPoint(
        cell_id="cell-hardware",
        source_class="hardware",
        lifecycle_state="observed",
        x=0.8,
        y=0.9,
        z=0.0,
        size=10.0,
        health_score=None,
        status="fresh",
        age=None,
        cost=None,
        component_id="resource:bareaux:cpu",
        resource_ref="resource:bareaux:cpu",
    )
    component = CellRenderPoint(
        cell_id="cell-openvino",
        source_class="openvino",
        lifecycle_state="observed",
        x=0.4,
        y=0.6,
        z=0.0,
        size=8.0,
        health_score=None,
        status="fresh",
        age=None,
        cost=None,
        component_id="component:openvino",
    )

    segments = _relationship_geometry((process, hardware, component))

    assert segments == [
        (0.1, 0.2), (0.8, 0.9),
        (0.1, 0.2), (0.4, 0.6),
    ]



def test_correlated_component_state_can_follow_its_own_broadcast_report() -> None:
    point = CellRenderPoint(
        cell_id="cell-inference",
        source_class="openvino",
        lifecycle_state="observed",
        x=0.3,
        y=0.4,
        z=0.0,
        size=8.0,
        health_score=None,
        status="fresh",
        age=None,
        cost=None,
        component_id="inference-adapter",
        task_id="request-42",
        observed_at="2026-12-01T04:00:02Z",
    )
    report = CellTransportEvent(
        event_id="state-report",
        source="inference-adapter",
        destination="*",
        observed_at="2026-12-01T04:00:01Z",
        timestamp_ns=42,
        correlation_id="request-42",
    )

    assert _correlated_state_updates((report,), (point,)) == (point,)



def test_virtual_process_component_links_are_separated_from_observed_relations() -> None:
    process = CellRenderPoint(
        cell_id="cell-process",
        source_class="process",
        lifecycle_state="observed",
        x=0.1, y=0.2, z=0.0, size=9.0,
        health_score=None, status="fresh", age=None, cost=None,
        component_id="process:host:boot:123:9000",
        process_ref="process:host:boot:123:9000",
        interactions=(
            {"kind": "virtual-process-component-binding", "target": "component:alpha"},
        ),
    )
    component = CellRenderPoint(
        cell_id="cell-alpha",
        source_class="component",
        lifecycle_state="observed",
        x=0.8, y=0.9, z=0.0, size=8.0,
        health_score=None, status="fresh", age=None, cost=None,
        component_id="component:alpha",
    )

    assert _relationship_geometry((process, component)) == []
    assert _relationship_geometry((process, component), virtual_only=True) == [
        (0.1, 0.2), (0.8, 0.9),
    ]



def test_process_records_are_excluded_from_the_visual_population() -> None:
    from types import SimpleNamespace

    assert _is_process_record(SimpleNamespace(activity_type="process", source_class="process"))
    assert not _is_process_record(SimpleNamespace(activity_type="scheduler", source_class="scheduler"))


def test_git_issue_cycle_links_to_scheduler_group_and_retains_completed_exchange() -> None:
    events = tuple(
        CellTransportEvent(
            event_id=f"git-{index}",
            source=source,
            destination=destination,
            observed_at=f"2026-12-01T04:00:0{index}Z",
            timestamp_ns=index + 1,
            observation_kind="git_exchange",
            stage=stage,
            repository="newicody/projects",
            issue_number=60,
            cycle_ordinal=1,
            issue_title="Scheduler and component exchanges",
            component_refs=("component:scheduler", "component:openvino"),
        )
        for index, (source, destination, stage) in enumerate((
            ("git-exchange.copilot", "git-exchange.server", "copilot_initial_received"),
            ("git-exchange.server", "scheduler:main", "context_collection_started"),
            ("scheduler:main", "git-exchange.server", "context_collection_completed"),
            ("git-exchange.server", "github:newicody/projects", "server_response_publication_started"),
            ("git-exchange.server", "github:newicody/projects", "server_response_published"),
        ))
    )
    scheduler_position = (1.0, 2.0)
    positions, completed, active, states = _git_exchange_geometry(
        events,
        {
            "component:scheduler": scheduler_position,
            "component:openvino": (2.0, 3.0),
            "git-exchange.server": (3.0, 4.0),
            "git-exchange.copilot": (5.0, 6.0),
            "github:newicody/projects": (7.0, 8.0),
        },
    )

    key = "newicody/projects#60:cycle:1"
    assert states[key] == "completed"
    assert positions[key] == (-3.0, -15.0)
    assert active == []
    assert completed
    assert (scheduler_position, positions[key]) in [
        (completed[index], completed[index + 1])
        for index in range(0, len(completed), 2)
    ]


def test_active_git_issue_cycle_uses_separate_active_links() -> None:
    event = CellTransportEvent(
        event_id="git-active",
        source="git-exchange.server",
        destination="scheduler:main",
        observed_at="2026-12-01T04:00:00Z",
        timestamp_ns=42,
        observation_kind="git_exchange",
        stage="context_collection_started",
        repository="newicody/projects",
        issue_number=61,
        cycle_ordinal=2,
        component_refs=("component:scheduler",),
    )
    _positions, completed, active, states = _git_exchange_geometry(
        (event,),
        {
            "scheduler:main": (1.0, 2.0),
            "git-exchange.server": (3.0, 4.0),
        },
    )

    assert states["newicody/projects#61:cycle:2"] == "running"
    assert completed == []
    assert active



def test_journal_datetime_normalizes_utc_and_rejects_invalid_values() -> None:

    parsed = _journal_datetime("2026-12-01T04:00:00Z")

    assert parsed is not None
    assert parsed.tzinfo == UTC
    assert _journal_datetime("not-a-date") is None



def test_process_satellites_require_explicit_component_binding() -> None:
    component = CellRenderPoint(
        cell_id="cell-component",
        source_class="component",
        lifecycle_state="running",
        x=0.0, y=0.0, z=0.0, size=7.0,
        health_score=None, status="fresh", age=None, cost=None,
        component_id="component:worker",
    )
    process = CellRenderPoint(
        cell_id="process-bound",
        source_class="process",
        lifecycle_state="observed",
        x=0.0, y=0.0, z=0.0, size=7.0,
        health_score=None, status="fresh", age=None, cost=None,
        component_id="process:host:boot:123:456",
        activity_type="process",
        interactions=(
            {"kind": "virtual-process-component-binding", "target": "component:worker"},
        ),
    )
    unrelated = CellRenderPoint(
        cell_id="process-unbound",
        source_class="process",
        lifecycle_state="observed",
        x=0.0, y=0.0, z=0.0, size=7.0,
        health_score=None, status="fresh", age=None, cost=None,
        component_id="process:host:boot:124:789",
        activity_type="process",
    )
    _, clusters = cluster_cell_points((component,))

    links, satellites = _process_satellite_geometry((process, unrelated), clusters)

    assert len(links) == 2
    assert len(satellites) == 1



def test_handler_transport_participants_keep_typed_identity() -> None:
    event = CellTransportEvent(
        event_id="handler-message",
        source="handler:github-research-love-prepare-first-visit-v1",
        destination="scheduler:main",
        observed_at="2026-12-02T04:00:00Z",
        timestamp_ns=42,
    )

    positions = _transport_component_positions((event,), ())

    assert "handler:github-research-love-prepare-first-visit-v1" in positions
    assert "scheduler:main" in positions



def test_kernel_declarations_do_not_create_observed_relationships() -> None:
    declarations = {
        "scheduler:main": (0.0, 0.0),
        "component:dispatcher": (1.0, 0.0),
        "component:eventbus": (1.0, 1.0),
        "component:priority-queue": (1.0, 2.0),
        "component:registry": (1.0, 3.0),
        "component:context-engine": (1.0, 4.0),
        "component:policy-engine": (1.0, 5.0),
        "component:telemetry": (1.0, 6.0),
        "component:hardware-collector": (1.0, 7.0),
        "handler:dispatcher:context_request": (2.0, 0.0),
        "handler:dispatcher:scheduler_route_request": (2.0, 1.0),
    }

    dependencies, handlers, controlproxy = _architecture_relationship_geometry(
        declarations,
        (),
    )

    assert dependencies == []
    assert handlers == []
    assert controlproxy == []



def test_memory_scope_profile_and_qdrant_transport_are_visible_without_content(
) -> None:
    for scope, label in (
        ("personal", "PERSONNEL"),
        ("project", "PROJET"),
        ("shared", "PARTAGÉ"),
    ):
        lines = _memory_observation_lines(
            {
                "memory_space_ref": f"specialist-memory-space:{scope}-example",
                "memory_scope": scope,
                "profile_ref": "specialist-e5-profile:sdf-methods",
                "specialist_ref": "specialist:sdf",
                "memory_type": "methods",
                "embedding_space_ref": "embedding-space:e5-small-v1",
                "query_ref": "qdrant-query:example",
            }
        )
        assert any(label in line for line in lines)
        assert any("specialist-e5-profile:sdf-methods" in line for line in lines)
        assert any("embedding-space:e5-small-v1" in line for line in lines)
        assert any("qdrant-query:example" in line for line in lines)

    event = CellTransportEvent(
        event_id="qdrant-memory-request",
        source="component:specialist:sdf",
        destination="component:qdrant-specialist-memory",
        observed_at="2026-12-20T00:00:00Z",
        timestamp_ns=42,
        data_handle_ids=("block:vector",),
        data_handle_count=1,
        data_bytes=1536,
        data_handle_content_schemas=("missipy.specialist_memory.vector_f32.v1",),
        data_handle_zones=("specialist-memory-vector",),
        data_handle_storages=("memfd",),
        data_operation="qdrant.specialist_memory.recall",
        query_ref="qdrant-query:example",
        memory_space_ref="specialist-memory-space:personal-example",
        memory_scope="personal",
        profile_ref="specialist-e5-profile:sdf-methods",
        specialist_ref="specialist:sdf",
        memory_type="methods",
        embedding_space_ref="embedding-space:e5-small-v1",
    )
    tooltip = _transport_event_tooltip(event)
    assert "memfd" in tooltip
    assert "specialist-memory-vector" in tooltip
    assert "qdrant.specialist_memory.recall" in tooltip
    assert "ESPACE MÉMOIRE · PERSONNEL" in tooltip
    assert "PROFIL E5 · specialist-e5-profile:sdf-methods · methods" in tooltip
    assert "REQUÊTE · qdrant-query:example" in tooltip
    assert "embedding-space:e5-small-v1" in tooltip
    assert "payload" not in tooltip.lower()
