#!/usr/bin/env python3
from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from pathlib import Path
import time
from typing import Any

from context.cell_snapshot_journal_reader import (
    read_cell_snapshot_jsonl,
    tail_cell_snapshot_jsonl,
)
from context.cell_transport_event import (
    CellTransportEvent,
    read_cell_transport_jsonl,
)
from visualization.cell_lens_projection import (
    CellRenderPoint,
    latest_snapshot_by_cell,
    project_cell_snapshots,
)


SOURCE_CLASS_COLORS = {
    "hardware": (0.20, 0.65, 1.0, 1.0),
    "process": (0.85, 0.55, 1.0, 1.0),
}

STATUS_COLORS = {
    "healthy": (0.20, 0.85, 0.35, 1.0),
    "fresh": (0.20, 0.85, 0.35, 1.0),
    "late": (0.95, 0.75, 0.20, 1.0),
    "degraded": (0.95, 0.35, 0.20, 1.0),
    "stale": (0.55, 0.20, 0.85, 1.0),
    "terminal": (0.45, 0.45, 0.45, 1.0),
    "unknown": (0.55, 0.60, 0.65, 1.0),
}


def render_points_to_arrays(
    points: tuple[CellRenderPoint, ...],
) -> tuple[list[tuple[float, float]], list[float], list[tuple[float, float, float, float]]]:
    positions = [(point.x, point.y) for point in points]
    sizes = [point.size for point in points]
    colors = [
        SOURCE_CLASS_COLORS.get(
            point.source_class,
            STATUS_COLORS.get(point.status, STATUS_COLORS["unknown"]),
        )
        for point in points
    ]
    return positions, sizes, colors


def load_initial_points(
    journal: Path, *, limit: int | None = None
) -> tuple[dict[str, Any], int]:
    result = read_cell_snapshot_jsonl(journal, limit=limit)
    latest = latest_snapshot_by_cell(result.snapshots)
    return latest, journal.stat().st_size if journal.exists() else 0


def _transport_geometry(
    events: tuple[CellTransportEvent, ...],
    points: tuple[CellRenderPoint, ...],
) -> tuple[list[tuple[float, float]], list[tuple[float, float, float, float, float]]]:
    positions = {
        point.component_id: (point.x, point.y)
        for point in points
        if point.component_id
    }
    segments: list[tuple[float, float]] = []
    particles: list[tuple[float, float, float, float, float]] = []
    for event in events:
        source = positions.get(event.source)
        if source is None:
            continue
        destination = positions.get(event.destination)
        if destination is None:
            # Broadcasts and not-yet-observed destinations are shown as a
            # source pulse, never as an invented recipient edge.
            particles.append((source[0], source[1], source[0], source[1], event.timestamp_ns))
            continue
        segments.extend((source, destination))
        particles.append((source[0], source[1], destination[0], destination[1], event.timestamp_ns))
    return segments, particles


def _relationship_geometry(
    points: tuple[CellRenderPoint, ...],
) -> list[tuple[float, float]]:
    """Draw only explicit observed references between visible cells."""
    positions: dict[str, tuple[float, float]] = {}
    for point in points:
        position = (point.x, point.y)
        for reference in (
            point.component_id,
            point.cell_id,
            point.process_ref,
            point.resource_ref,
        ):
            if reference:
                positions[reference] = position

    segments: list[tuple[float, float]] = []
    seen: set[tuple[str, str]] = set()
    for point in points:
        source_ref = point.component_id or point.cell_id
        source = positions.get(source_ref)
        if source is None:
            continue
        for interaction in point.interactions:
            target_ref = interaction.get("target")
            if not isinstance(target_ref, str) or target_ref not in positions:
                continue
            if target_ref == source_ref:
                continue
            edge = tuple(sorted((source_ref, target_ref)))
            if edge in seen:
                continue
            seen.add(edge)
            segments.extend((source, positions[target_ref]))
    return segments


def _correlated_state_updates(
    events: tuple[CellTransportEvent, ...],
    points: tuple[CellRenderPoint, ...],
) -> tuple[CellRenderPoint, ...]:
    """Return exact task-correlation matches observed after publication."""
    sent_by_target: dict[tuple[str, str], datetime] = {}
    for event in events:
        if not event.correlation_id:
            continue
        try:
            sent_at = datetime.fromisoformat(event.observed_at.replace("Z", "+00:00"))
        except ValueError:
            continue
        for endpoint in (event.source, event.destination):
            key = (event.correlation_id, endpoint)
            previous = sent_by_target.get(key)
            if previous is None or sent_at > previous:
                sent_by_target[key] = sent_at

    matched: list[CellRenderPoint] = []
    for point in points:
        if not point.task_id or not point.component_id or not point.observed_at:
            continue
        sent_at = sent_by_target.get((point.task_id, point.component_id))
        if sent_at is None:
            continue
        try:
            state_at = datetime.fromisoformat(point.observed_at.replace("Z", "+00:00"))
        except ValueError:
            continue
        # A component may timestamp its own state immediately before publishing
        # the CELL_MESSAGE that the passive bridge timestamps on receipt.
        if (
            state_at.tzinfo is not None
            and sent_at.tzinfo is not None
            and state_at >= sent_at - timedelta(seconds=1)
        ):
            matched.append(point)
    return tuple(matched)

def run_vispy_viewer(
    journal: Path,
    *,
    tail: bool,
    interval_seconds: float,
    limit: int | None,
    transport_journal: Path | None = None,
) -> int:
    try:
        from vispy import app, scene
        import numpy as np
    except ImportError as exc:
        raise SystemExit(
            "VisPy is required for the desktop viewer. Install it in the active environment before running this tool."
        ) from exc

    latest, offset = load_initial_points(journal, limit=limit)
    transport_path = transport_journal or journal.with_name("cell-transport.jsonl")
    transport_read = read_cell_transport_jsonl(transport_path)
    transport_events = list(transport_read.events)
    transport_offset = transport_read.next_offset

    canvas = scene.SceneCanvas(
        keys="interactive", title="MissiPy Cell Lens — cellular transport",
        size=(1200, 900), bgcolor="#101820", show=True,
    )
    view = canvas.central_widget.add_view()
    view.camera = "panzoom"
    # Cell positions are stable normalized coordinates. Explicit framing keeps
    # the initial empty scene and the first arriving cells in the visible area.
    view.camera.set_range(x=(-1.25, 1.25), y=(-1.25, 1.25))
    status = scene.visuals.Text(
        "Cell Lens — attente des cellules…",
        pos=(-1.18, 1.18),
        color=(0.92, 0.96, 1.0, 1.0),
        font_size=12,
        anchor_x="left",
        anchor_y="top",
        parent=view.scene,
    )
    links = scene.visuals.Line(
        pos=np.empty((0, 2), dtype=np.float32),
        connect="segments",
        color=(0.25, 0.65, 0.95, 0.30),
        width=1.5,
        parent=view.scene,
    )
    relations = scene.visuals.Line(
        pos=np.empty((0, 2), dtype=np.float32),
        connect="segments",
        color=(1.0, 0.65, 0.20, 0.45),
        width=1.2,
        parent=view.scene,
    )
    markers = scene.visuals.Markers(parent=view.scene)
    particles = scene.visuals.Markers(parent=view.scene)
    incidence_markers = scene.visuals.Markers(parent=view.scene, symbol="ring")

    def current_points() -> tuple[CellRenderPoint, ...]:
        return project_cell_snapshots(latest.values(), latest_only=False)

    def redraw() -> None:
        points = current_points()
        status.text = (
            f"Cellules visibles : {len(points)}  |  "
            f"Transports mémorisés : {len(transport_events)}\n"
            f"Journal : {journal}  |  "
            + ("En attente de données CELL_MESSAGE…" if not points else "Suivi actif")
        )
        positions, sizes, colors = render_points_to_arrays(points)
        positions_array = np.asarray(positions, dtype=np.float32) if positions else np.empty((0, 2), dtype=np.float32)
        colors_array = np.asarray(colors, dtype=np.float32) if colors else np.empty((0, 4), dtype=np.float32)
        sizes_array = np.asarray(sizes, dtype=np.float32) if sizes else np.empty((0,), dtype=np.float32)
        if positions:
            markers.set_data(
                positions_array,
                face_color=colors_array,
                edge_color=None,
                size=sizes_array,
            )
        else:
            # VisPy's ColorArray cannot reduce an empty per-marker color array.
            # A scalar color is valid for an empty initial population.
            markers.set_data(
                positions_array,
                face_color=STATUS_COLORS["unknown"],
                edge_color=None,
                size=6.0,
            )

        segments, _ = _transport_geometry(tuple(transport_events[-1000:]), points)
        line_positions = np.asarray(segments, dtype=np.float32) if segments else np.empty((0, 2), dtype=np.float32)
        links.set_data(pos=line_positions)
        relation_positions = _relationship_geometry(points)
        relation_array = (
            np.asarray(relation_positions, dtype=np.float32)
            if relation_positions
            else np.empty((0, 2), dtype=np.float32)
        )
        relations.set_data(pos=relation_array)
        canvas.update()

    def poll_tail(event: object | None = None) -> None:
        nonlocal offset, transport_offset
        if not tail:
            return
        cell_result = tail_cell_snapshot_jsonl(journal, offset=offset, max_lines=2048)
        offset = cell_result.next_offset
        for snapshot in cell_result.snapshots:
            latest[snapshot.cell_id] = snapshot

        transport_result = read_cell_transport_jsonl(
            transport_path, offset=transport_offset, max_lines=4096
        )
        transport_offset = transport_result.next_offset
        transport_events.extend(transport_result.events)
        if len(transport_events) > 5000:
            del transport_events[:-5000]
        redraw()

    def animate(event: object | None = None) -> None:
        points = current_points()
        _, paths = _transport_geometry(tuple(transport_events[-1000:]), points)
        now_ns = time.monotonic_ns()
        particle_positions: list[tuple[float, float]] = []
        particle_sizes: list[float] = []
        particle_colors: list[tuple[float, float, float, float]] = []
        duration_ns = 1_000_000_000
        for x1, y1, x2, y2, timestamp_ns in paths:
            elapsed = now_ns - int(timestamp_ns)
            if elapsed < 0 or elapsed > duration_ns:
                continue
            progress = elapsed / duration_ns
            particle_positions.append((x1 + (x2 - x1) * progress, y1 + (y2 - y1) * progress))
            particle_sizes.append(7.0)
            particle_colors.append((0.25, 0.85, 1.0, max(0.15, 1.0 - progress)))
        pos = np.asarray(particle_positions, dtype=np.float32) if particle_positions else np.empty((0, 2), dtype=np.float32)
        cols = np.asarray(particle_colors, dtype=np.float32) if particle_colors else np.empty((0, 4), dtype=np.float32)
        sizes = np.asarray(particle_sizes, dtype=np.float32) if particle_sizes else np.empty((0,), dtype=np.float32)
        if particle_positions:
            particles.set_data(pos, face_color=cols, edge_color=None, size=sizes)
        else:
            particles.set_data(
                pos,
                face_color=(0.25, 0.85, 1.0, 0.0),
                edge_color=None,
                size=7.0,
            )

        correlated = _correlated_state_updates(tuple(transport_events[-1000:]), points)
        incidence_positions = np.asarray(
            [(point.x, point.y) for point in correlated], dtype=np.float32
        ) if correlated else np.empty((0, 2), dtype=np.float32)
        incidence_colors = np.asarray(
            [(1.0, 0.65, 0.15, 0.95)] * len(correlated), dtype=np.float32
        ) if correlated else np.empty((0, 4), dtype=np.float32)
        incidence_sizes = np.asarray(
            [max(12.0, point.size + 5.0) for point in correlated], dtype=np.float32
        ) if correlated else np.empty((0,), dtype=np.float32)
        if correlated:
            incidence_markers.set_data(
                incidence_positions,
                face_color=(0.0, 0.0, 0.0, 0.0),
                edge_color=incidence_colors,
                size=incidence_sizes,
            )
        else:
            incidence_markers.set_data(
                incidence_positions,
                face_color=(0.0, 0.0, 0.0, 0.0),
                edge_color=(1.0, 0.65, 0.15, 0.0),
                size=12.0,
            )
        canvas.update()

    canvas.show()
    redraw()

    tail_timer = app.Timer(interval=interval_seconds, connect=poll_tail, start=True) if tail else None
    animation_timer = app.Timer(interval=1.0 / 30.0, connect=animate, start=True)
    try:
        app.run()
    finally:
        if tail_timer is not None:
            tail_timer.stop()
        animation_timer.stop()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render cellular state and animated EventBus transport in VisPy."
    )
    parser.add_argument("--journal", required=True, help="Input cell snapshot JSONL journal.")
    parser.add_argument("--transport-journal", default=None, help="Optional cellular transport JSONL journal.")
    parser.add_argument("--tail", action="store_true", help="Follow both journals with non-blocking tail reads.")
    parser.add_argument("--interval-seconds", type=float, default=0.25)
    parser.add_argument("--limit", type=int, default=None, help="Optional cell replay limit before tailing.")
    args = parser.parse_args()

    if args.interval_seconds <= 0:
        raise SystemExit("--interval-seconds must be > 0")

    return run_vispy_viewer(
        Path(args.journal),
        tail=args.tail,
        interval_seconds=args.interval_seconds,
        limit=args.limit,
        transport_journal=Path(args.transport_journal) if args.transport_journal else None,
    )


if __name__ == "__main__":
    raise SystemExit(main())
