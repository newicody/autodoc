from __future__ import annotations

import argparse
import hashlib
import math
import os
import textwrap
import time
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from context.cell_snapshot_journal_reader import (
    read_cell_snapshot_jsonl_recent,
    tail_cell_snapshot_jsonl,
)
from context.cell_transport_event import (
    CellTransportEvent,
    read_cell_transport_jsonl,
    read_cell_transport_jsonl_recent,
)
from context.github_research_love_grouped_publication_closure_0287 import (
    GITHUB_RESEARCH_LOVE_FULL_GROUPED_HANDLER_TYPES,
)
from contracts.scheduler import SCHEDULER_RUNTIME_COMPONENT_SPECS
from visualization.cell_lens_layout import CellCluster, cluster_cell_points, unit_hash
from visualization.cell_lens_projection import (
    CellRenderPoint,
    latest_snapshot_by_cell,
    project_cell_snapshots,
)


def _memory_observation_lines(activity: Any) -> tuple[str, ...]:
    """Format public E5 memory identity metadata without exposing content."""
    if not isinstance(activity, dict):
        return ()
    scope = activity.get("memory_scope")
    scope_labels = {
        "personal": "PERSONNEL",
        "project": "PROJET",
        "shared": "PARTAGÉ",
    }
    lines: list[str] = []
    memory_ref = activity.get("memory_space_ref")
    if isinstance(scope, str) and scope in scope_labels:
        identity = memory_ref if isinstance(memory_ref, str) else "référence absente"
        lines.append(f"ESPACE MÉMOIRE · {scope_labels[scope]} · {identity}")
    profile_ref = activity.get("profile_ref")
    memory_type = activity.get("memory_type")
    if isinstance(profile_ref, str) and profile_ref:
        role = (
            memory_type
            if isinstance(memory_type, str) and memory_type
            else "rôle inconnu"
        )
        lines.append(f"PROFIL E5 · {profile_ref} · {role}")
    specialist_ref = activity.get("specialist_ref")
    if isinstance(specialist_ref, str) and specialist_ref:
        lines.append(f"SPÉCIALISTE · {specialist_ref}")
    embedding_space_ref = activity.get("embedding_space_ref")
    if isinstance(embedding_space_ref, str) and embedding_space_ref:
        lines.append(f"ESPACE VECTORIEL · {embedding_space_ref}")
    for key, label in (("project_ref", "PROJET"), ("scientist_ref", "SCIENTIFIQUE")):
        value = activity.get(key)
        if isinstance(value, str) and value:
            lines.append(f"{label} · {value}")
    query_ref = activity.get("query_ref")
    if isinstance(query_ref, str) and query_ref:
        lines.append(f"REQUÊTE · {query_ref}")
    return tuple(lines)


def _transport_event_tooltip(event: CellTransportEvent) -> str:
    """Describe the observed transport edge using handle and safe scope metadata."""
    lines = [
        f"{event.event_type} · {event.source} → {event.destination}",
        f"OBSERVÉ · {event.observed_at}",
    ]
    if event.data_handle_ids:
        for index, handle_id in enumerate(event.data_handle_ids[:3]):
            storage = (
                event.data_handle_storages[index]
                if index < len(event.data_handle_storages) else "stockage inconnu"
            )
            schema = (
                event.data_handle_content_schemas[index]
                if index < len(event.data_handle_content_schemas) else "schéma inconnu"
            )
            zone = (
                event.data_handle_zones[index]
                if index < len(event.data_handle_zones) else "zone inconnue"
            )
            lines.append(
                f"BLOC {index + 1} · {storage} · {schema} · zone {zone} · {handle_id}"
            )
        if len(event.data_handle_ids) > 3:
            lines.append(f"+ {len(event.data_handle_ids) - 3} autre(s) bloc(s)")
        if event.data_bytes is not None:
            lines.append(f"VOLUME RÉFÉRENCÉ · {event.data_bytes} octets")
    if event.data_operation:
        lines.append(f"OPÉRATION · {event.data_operation}")
    memory_lines = _memory_observation_lines({
        "memory_space_ref": event.memory_space_ref,
        "memory_scope": event.memory_scope,
        "profile_ref": event.profile_ref,
        "specialist_ref": event.specialist_ref,
        "memory_type": event.memory_type,
        "embedding_space_ref": event.embedding_space_ref,
        "project_ref": event.project_ref,
        "scientist_ref": event.scientist_ref,
        "query_ref": event.query_ref,
    })
    lines.extend(memory_lines)
    if event.embedding_ref:
        lines.append(f"EMBEDDING · {event.embedding_ref}")
    lines.append(f"CORRÉLATION · {event.correlation_id or 'non renseignée'}")
    return "\n".join(lines)


FAMILY_COLORS = {
    "hardware": (0.25, 0.72, 1.0, 1.0),
    "process": (0.76, 0.55, 1.0, 1.0),
    "openvino": (0.25, 0.88, 0.72, 1.0),
    "component": (0.95, 0.72, 0.34, 1.0),
    "scheduler": (1.0, 0.48, 0.34, 1.0),
    "scheduler-handler": (0.95, 0.40, 0.58, 1.0),
    "persistence": (0.68, 0.78, 0.42, 1.0),
    "qdrant": (0.54, 0.64, 0.94, 1.0),
    "inference": (0.30, 0.82, 0.78, 1.0),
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


def _cell_color(point: CellRenderPoint) -> tuple[float, float, float, float]:
    lifecycle_colors = {
        "created": (0.30, 0.62, 0.95, 1.0),
        "queued": (0.95, 0.72, 0.22, 1.0),
        "running": (0.18, 0.88, 0.38, 1.0),
        "waiting": (0.25, 0.72, 0.90, 1.0),
        "completed": (0.48, 0.58, 0.66, 0.85),
        "failed": (0.95, 0.22, 0.20, 1.0),
        "cancelled": (0.38, 0.42, 0.47, 0.72),
        "dropped": (0.28, 0.30, 0.34, 0.60),
    }
    if point.lifecycle_state in lifecycle_colors:
        return lifecycle_colors[point.lifecycle_state]
    return STATUS_COLORS.get(
        point.status,
        FAMILY_COLORS.get(point.source_class, STATUS_COLORS["unknown"]),
    )


def render_points_to_arrays(
    points: tuple[CellRenderPoint, ...],
) -> tuple[list[tuple[float, float]], list[float], list[tuple[float, float, float, float]]]:
    positions = [(point.x, point.y) for point in points]
    sizes = [point.size for point in points]
    colors = [_cell_color(point) for point in points]
    return positions, sizes, colors


def _is_process_record(record: Any) -> bool:
    return (
        getattr(record, "activity_type", "") == "process"
        or getattr(record, "source_class", "") == "process"
    )


def _declaration_group(item: dict[str, str]) -> str:
    """Place declared runtime components in the Scheduler family."""
    ref = item["ref"]
    component_name = ref.removeprefix("component:")
    if (
        ref == "scheduler:main"
        or ref.startswith("handler:")
        or component_name in {
            "dispatcher", "eventbus", "priority-queue", "registry",
            "context-engine", "policy-engine", "scheduler-telemetry",
            "kernel-telemetry", "linux-hardware-collector",
        }
    ):
        return "Composants du Scheduler"
    if ref.startswith(("resource:", "hardware:")):
        return "Ressources matérielles"
    return "Processus et applications"


def load_initial_points(
    journal: Path, *, limit: int | None = None
) -> tuple[dict[str, Any], int]:
    if limit is not None and limit < 1:
        raise ValueError("limit must be >= 1")
    result = read_cell_snapshot_jsonl_recent(
        journal, limit=limit if limit is not None else 5000
    )
    visible_records = tuple(
        record for record in result.snapshots if not _is_process_record(record)
    )
    if limit is not None:
        visible_records = visible_records[-limit:]
    latest = latest_snapshot_by_cell(visible_records)
    return latest, result.next_offset or 0


def _git_exchange_geometry(events, component_positions):
    # The Git exchange asks the real Scheduler for component context. Bind its
    # established event endpoint to the Scheduler's current visual group.
    component_positions = dict(component_positions)
    scheduler_position = (
        component_positions.get("scheduler:main")
        or component_positions.get("component:scheduler")
    )
    if scheduler_position is not None:
        component_positions["scheduler:main"] = scheduler_position
        component_positions["component:scheduler"] = scheduler_position
    latest = {}
    grouped = {}
    for event in events:
        if event.observation_kind != "git_exchange" or not event.issue_number:
            continue
        key = f"{event.repository}#{event.issue_number}:cycle:{event.cycle_ordinal or 1}"
        grouped.setdefault(key, []).append(event)
        latest[key] = event
    issue_positions = {}
    completed_segments = []
    active_segments = []
    states = {}
    for index, key in enumerate(sorted(grouped)):
        target = (-3.0 + (index % 4) * 2.0, -15.0 - (index // 4) * 2.0)
        issue_positions[key] = target
        stage = latest[key].stage.casefold()
        state = (
            "failed" if "failed" in stage or "error" in stage
            else "completed" if any(word in stage for word in ("published", "completed", "finished", "succeeded"))
            else "running"
        )
        states[key] = state
        for item in grouped[key]:
            endpoints = [
                component_positions.get(item.source),
                component_positions.get(item.destination),
                *(component_positions.get(ref) for ref in item.component_refs),
            ]
            seen_endpoints = set()
            for endpoint in endpoints:
                if endpoint is None or endpoint == target or endpoint in seen_endpoints:
                    continue
                seen_endpoints.add(endpoint)
                (active_segments if state == "running" else completed_segments).extend((endpoint, target))
    return issue_positions, completed_segments, active_segments, states


_SCHEDULER_TRANSPORT_ENDPOINTS = {
    "scheduler:main",
    "component:linux-hardware-collector",
    "handler:dispatcher:context_request",
    "handler:dispatcher:scheduler_route_request",
}
_SCHEDULER_TRANSPORT_ENDPOINTS.update(
    str(spec[0]) for spec in SCHEDULER_RUNTIME_COMPONENT_SPECS
)


def _stable_transport_anchor(component_id: str) -> tuple[float, float]:
    digest = hashlib.sha256(component_id.encode("utf-8")).digest()
    angle = int.from_bytes(digest[:8], "big") / float(2**64 - 1) * math.tau
    radial = math.sqrt(int.from_bytes(digest[8:16], "big") / float(2**64 - 1))
    if component_id.startswith(("resource:", "hardware:")):
        center = (0.0, -32.0)
    elif (
        component_id.startswith(("scheduler:", "handler:"))
        or component_id in _SCHEDULER_TRANSPORT_ENDPOINTS
    ):
        center = (-31.0, 11.0)
    else:
        center = (31.0, 11.0)
    radius = 4.0 + radial * 14.0
    return center[0] + math.cos(angle) * radius, center[1] + math.sin(angle) * radius


def _is_passive_observer_endpoint(reference: str | None) -> bool:
    """Passive observers receive telemetry, not cellular work messages."""
    return bool(reference and reference.startswith("observer:"))


def _transport_component_positions(
    events: tuple[CellTransportEvent, ...],
    points: tuple[CellRenderPoint, ...],
    declared_positions: dict[str, tuple[float, float]] | None = None,
) -> dict[str, tuple[float, float]]:
    grouped: dict[str, list[tuple[float, float]]] = {}
    for point in points:
        if point.component_id:
            grouped.setdefault(point.component_id, []).append((point.x, point.y))
    positions = {
        component: (
            sum(position[0] for position in values) / len(values),
            sum(position[1] for position in values) / len(values),
        )
        for component, values in grouped.items()
    }
    # Declared components without a CellState still have a real architecture
    # node. Route observed EventBus traffic to that node instead of inventing
    # a second endpoint sphere at a hash-derived position.
    for reference, position in (declared_positions or {}).items():
        positions.setdefault(reference, position)
        if reference.startswith("component:"):
            positions.setdefault(reference.removeprefix("component:"), position)
    # Passive observer endpoints (for example observer:cell-lens) are a
    # telemetry destination, not a component inbox or an application node.
    observed_components = set(grouped)
    participants = {
        endpoint
        for event in events
        for endpoint in (event.source, *event.component_refs)
        if endpoint
        and endpoint not in {"*", "all", "broadcast"}
        and not _is_passive_observer_endpoint(endpoint)
    }
    for event in events:
        destination = event.destination
        if (
            destination
            and destination not in {"*", "all", "broadcast"}
            and not _is_passive_observer_endpoint(destination)
            and (
                destination in observed_components
                or destination.startswith(("scheduler:", "handler:", "external:"))
                or destination in event.component_refs
            )
        ):
            participants.add(destination)
    for component in sorted(participants):
        positions.setdefault(component, _stable_transport_anchor(component))
    return positions


def _transport_geometry(
    events: tuple[CellTransportEvent, ...],
    points: tuple[CellRenderPoint, ...],
    declared_positions: dict[str, tuple[float, float]] | None = None,
) -> tuple[list[tuple[float, float]], list[tuple[float, float, float, float, int]]]:
    positions = _transport_component_positions(events, points, declared_positions)
    segments: list[tuple[float, float]] = []
    particles: list[tuple[float, float, float, float, int]] = []
    for event in events:
        if _is_passive_observer_endpoint(event.source):
            continue
        source = positions.get(event.source)
        if source is None:
            continue
        destination = (
            None if _is_passive_observer_endpoint(event.destination)
            else positions.get(event.destination)
        )
        if destination is None:
            if _is_passive_observer_endpoint(event.destination):
                # Observer-only publication is telemetry, not cellular traffic.
                particles.append((source[0], source[1], source[0], source[1], event.timestamp_ns))
                continue
            if event.destination in {"*", "all", "broadcast"}:
                # A real CELL_MESSAGE broadcast is delivered to subscribed
                # component inboxes. Show its observed fan-out only to component
                # cells present in this journal; do not invent hidden recipients.
                recipients = sorted({
                    position for reference, position in positions.items()
                    if reference != event.source
                    and reference in {point.component_id for point in points}
                })
                if not recipients:
                    particles.append((source[0], source[1], source[0], source[1], event.timestamp_ns))
                for target in recipients:
                    if source == target:
                        continue
                    segments.extend((source, target))
                    particles.append((source[0], source[1], target[0], target[1], event.timestamp_ns))
                continue
            # Unknown or missing destination: retain an origin pulse, never
            # manufacture a path to an unobserved endpoint.
            particles.append((source[0], source[1], source[0], source[1], event.timestamp_ns))
            continue
        if source == destination:
            continue
        segments.extend((source, destination))
        particles.append((source[0], source[1], destination[0], destination[1], event.timestamp_ns))
    return segments, particles


def _architecture_relationship_geometry(
    declaration_positions: dict[str, tuple[float, float]],
    points: tuple[CellRenderPoint, ...],
) -> tuple[
    list[tuple[float, float]],
    list[tuple[float, float]],
    list[tuple[float, float]],
]:
    """No synthetic architecture edges: declarations are not observed traffic.

    Static dependency lists and optional ControlProxy composition are kept in
    the declaration/inspection metadata. Only journaled exchanges create paths.
    """
    return [], [], []


def _relationship_geometry(
    points: tuple[CellRenderPoint, ...],
    *,
    virtual_only: bool = False,
) -> list[tuple[float, float]]:
    """Draw explicit visible associations, never provenance or inferred edges."""
    positions: dict[str, tuple[float, float]] = {}
    component_positions: dict[str, list[tuple[float, float]]] = {}
    for point in points:
        position = (point.x, point.y)
        if point.component_id:
            component_positions.setdefault(point.component_id, []).append(position)
            typed_ref = (
                point.component_id
                if point.component_id.startswith("component:")
                else "component:" + point.component_id
            )
            positions[typed_ref] = position
            positions[point.component_id] = position
        for reference in (point.cell_id, point.process_ref, point.resource_ref):
            if reference:
                positions[reference] = position
    for component, values in component_positions.items():
        center = (
            sum(position[0] for position in values) / len(values),
            sum(position[1] for position in values) / len(values),
        )
        positions[component] = center
        if not component.startswith("component:"):
            positions["component:" + component] = center

    accepted_kinds = (
        {"virtual-process-component-binding"}
        if virtual_only
        else {"explicit-component-process-binding", "host-resource-association", "hardware-resource-publisher", "kernel-process-publisher"}
    )
    segments: list[tuple[float, float]] = []
    seen: set[tuple[str, str]] = set()
    for point in points:
        source = (point.x, point.y)
        for interaction in point.interactions:
            if interaction.get("kind") not in accepted_kinds:
                continue
            target_ref = interaction.get("target")
            if not isinstance(target_ref, str) or target_ref not in positions:
                continue
            if target_ref in {point.cell_id, point.component_id}:
                continue
            edge = (point.cell_id, target_ref)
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
            sent_at = datetime.fromisoformat(event.observed_at)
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
            state_at = datetime.fromisoformat(point.observed_at)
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

def _component_state_label(
    reference: str,
    *,
    observed_refs: set[str],
    instantiated_refs: set[str],
    active_refs: set[str],
) -> str:
    """Summarize lifecycle evidence without conflating declarations and instances."""
    aliases = {reference, reference.removeprefix("component:")}
    if aliases & active_refs:
        return "ACTIF"
    if aliases & observed_refs:
        return "OBSERVÉ"
    if aliases & instantiated_refs:
        return "INSTANCIÉ"
    return "DÉCLARÉ"


def _merge_component_declarations(
    declarations: tuple[dict[str, str], ...],
    declaration_positions: dict[str, tuple[float, float]],
    clusters: tuple[CellCluster, ...],
    observed_refs: set[str],
) -> tuple[dict[str, tuple[float, float]], set[str]]:
    """Co-locate observed components with declarations and return declaration-only nodes."""
    positions = dict(declaration_positions)
    cluster_by_ref = {cluster.key: cluster for cluster in clusters}
    for item in declarations:
        reference = item["ref"]
        cluster = cluster_by_ref.get(reference)
        if cluster is None and reference.startswith("component:"):
            cluster = cluster_by_ref.get(reference.removeprefix("component:"))
        if cluster is not None:
            positions[reference] = (cluster.center_x, cluster.center_y)
    declaration_only = {
        item["ref"] for item in declarations
        if item["ref"] not in observed_refs
        and item["ref"].removeprefix("component:") not in observed_refs
    }
    return positions, declaration_only


def _sphere_mesh_entries(
    points: tuple[CellRenderPoint, ...],
    *,
    selected_cell_id: str | None = None,
    selected_component_ids: set[str] | None = None,
) -> list[tuple[float, float, float, float, tuple[float, float, float, float]]]:
    """Build one metallic sphere style; selection changes brightness and scale only."""
    selected_components = selected_component_ids or set()
    entries = []
    for point in points:
        selected = (
            point.cell_id == selected_cell_id
            if selected_cell_id is not None
            else point.component_id in selected_components
        )
        entries.append((
            point.x,
            point.y,
            0.0,
            0.268 if selected else 0.235,
            (0.98, 0.99, 1.0, 1.0) if selected else (0.82, 0.86, 0.90, 1.0),
        ))
    return entries


def _component_sphere_label(point: CellRenderPoint) -> str:
    """Prefer the owning component name over an individual cell activity name."""
    activity = dict(point.activity)
    lens = activity.get("cell_lens", {})
    if not isinstance(lens, dict):
        lens = {}
    explicit = activity.get("component_name") or lens.get("component_name")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()[:30]
    component_id = point.component_id or ""
    canonical_names = {
        "component:eventbus": "EventBus",
        "component:kernel-telemetry": "KernelTelemetry",
        "component:linux-hardware-collector": "LinuxHardwareCollector",
        "component:scheduler": "Scheduler",
    }
    if component_id in canonical_names:
        return canonical_names[component_id]
    if component_id.startswith("component:"):
        name = component_id.removeprefix("component:").replace("-", " ").replace("_", " ")
        return name.title()[:30]
    fallback = activity.get("display_name") or activity.get("name") or component_id or point.cell_id
    return str(fallback)[:30]


def _load_metric(point: CellRenderPoint, name: str) -> float | None:
    raw = point.load.get(name)
    if isinstance(raw, dict):
        raw = raw.get("value")
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    value = float(raw)
    return value if math.isfinite(value) and value >= 0.0 else None


def _load_summary(point: CellRenderPoint) -> tuple[str, ...]:
    """Format the actual metrics published by the hardware/component cells."""
    parts: list[str] = []
    memory_percent = _load_metric(point, "memory.utilization_estimate")
    memory_used = _load_metric(point, "memory.used_estimate")
    memory_total = _load_metric(point, "memory.total")
    if memory_percent is not None:
        parts.append(f"RAM {memory_percent:.1f}%")
    elif memory_used is not None and memory_total is not None and memory_total > 0.0:
        parts.append(f"RAM {memory_used * 100.0 / memory_total:.1f}%")
    elif (rss := _load_metric(point, "memory.rss_bytes")) is not None:
        parts.append(f"RAM {rss / (1024 * 1024):.0f} MiB")

    cpu_percent = _load_metric(point, "cpu.utilization")
    cpu_load = _load_metric(point, "cpu.load_1m")
    logical_cpus = _load_metric(point, "cpu.logical_count")
    if cpu_percent is not None:
        parts.append(f"CPU {cpu_percent:.1f}%")
    elif cpu_load is not None:
        suffix = f"/{logical_cpus:.0f} cœurs" if logical_cpus else ""
        parts.append(f"Charge CPU 1m {cpu_load:.2f}{suffix}")
    elif logical_cpus is not None:
        parts.append(f"CPU {logical_cpus:.0f} cœurs")

    frequency = _load_metric(point, "cpu.frequency_hz")
    if frequency is not None:
        parts.append(f"{frequency / 1_000_000_000:.2f} GHz")
    for key in ("active_jobs", "queue_depth", "thread_count"):
        value = _load_metric(point, key)
        if value is not None:
            parts.append(f"{key} {value:g}")
    for key, raw in point.load.items():
        if key.startswith("temperature.") and isinstance(raw, dict):
            value = raw.get("value")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                temperature_name = key.removeprefix("temperature.")
                parts.append(f"{temperature_name} {float(value):.1f} °C")
    return tuple(parts[:4])


def _load_ratio(point: CellRenderPoint) -> float | None:
    """Return a normalized, explicitly measured load indicator when available."""
    cpu_percent = _load_metric(point, "cpu.utilization")
    if cpu_percent is not None:
        return min(1.0, cpu_percent / 100.0)

    memory_percent = _load_metric(point, "memory.utilization_estimate")
    if memory_percent is not None:
        return min(1.0, memory_percent / 100.0)

    memory_used = _load_metric(point, "memory.used_estimate")
    memory_total = _load_metric(point, "memory.total")
    if memory_used is not None and memory_total is not None and memory_total > 0.0:
        return min(1.0, memory_used / memory_total)

    cpu_load = _load_metric(point, "cpu.load_1m")
    logical_cpus = _load_metric(point, "cpu.logical_count")
    if cpu_load is not None and logical_cpus is not None and logical_cpus > 0.0:
        # This is normalized scheduler load average, not a claim of CPU usage.
        return min(1.0, cpu_load / logical_cpus)
    return None


def _load_ring_geometry(
    points: tuple[CellRenderPoint, ...],
) -> list[
    tuple[
        float, float, float, float, float,
        tuple[float, float, float, float], float,
    ]
]:
    """Encode measured load as a chrome-sphere halo ring's thickness and heat."""
    entries = []
    for point in points:
        ratio = _load_ratio(point)
        if ratio is None:
            continue
        if ratio < 0.65:
            blend = ratio / 0.65
            color = (0.20 + 0.78 * blend, 0.88 - 0.10 * blend, 0.34, 0.96)
        else:
            blend = (ratio - 0.65) / 0.35
            color = (1.0, 0.78 - 0.62 * blend, 0.18, 0.98)
        tube_radius = 0.012 + 0.035 * ratio
        entries.append((point.x, point.y, 0.0, 0.60, tube_radius, color, 0.12))
    return entries


def _message_activity_ring_geometry(
    points: tuple[CellRenderPoint, ...],
    events: tuple[CellTransportEvent, ...],
    cursor_time: datetime,
    *,
    phase_seconds: float,
    declared_positions: dict[str, tuple[float, float]] | None = None,
    lifetime_seconds: float = 2.4,
) -> list[
    tuple[
        float, float, float, float, float,
        tuple[float, float, float, float], float,
    ]
]:
    """Pulse component rings from recent, journaled CELL_MESSAGE traffic only."""
    positions: dict[str, tuple[float, float]] = {}
    grouped: dict[str, list[tuple[float, float]]] = {}
    for point in points:
        if point.component_id.startswith(("component:", "scheduler:", "handler:")):
            grouped.setdefault(point.component_id, []).append((point.x, point.y))
    for reference, values in grouped.items():
        center = (
            sum(value[0] for value in values) / len(values),
            sum(value[1] for value in values) / len(values),
        )
        positions[reference] = center
        positions.setdefault(reference.removeprefix("component:"), center)
        if not reference.startswith("component:"):
            positions.setdefault("component:" + reference, center)
    for reference, position in (declared_positions or {}).items():
        positions.setdefault(reference, position)
        if reference.startswith("component:"):
            positions.setdefault(reference.removeprefix("component:"), position)

    activity: dict[str, float] = {}
    weighted_age: dict[str, float] = {}
    for event in events:
        if event.event_type != "CELL_MESSAGE" or event.observation_kind == "git_exchange":
            continue
        if _is_passive_observer_endpoint(event.source) or _is_passive_observer_endpoint(event.destination):
            continue
        observed_at = _journal_datetime(event.observed_at)
        if observed_at is None:
            continue
        age = (cursor_time - observed_at).total_seconds()
        if age < 0.0 or age > lifetime_seconds:
            continue
        weight = math.exp(-age / max(0.1, lifetime_seconds * 0.5))
        participants = {
            reference for reference in (
                event.source, event.destination, *event.component_refs,
            )
            if reference and reference not in {"*", "all", "broadcast"}
        }
        for reference in participants:
            aliases = (reference, reference.removeprefix("component:"))
            resolved = next((alias for alias in aliases if alias in positions), None)
            if resolved is None:
                continue
            activity[resolved] = activity.get(resolved, 0.0) + weight
            weighted_age[resolved] = weighted_age.get(resolved, 0.0) + age * weight

    entries = []
    for reference, weight in sorted(activity.items()):
        position = positions[reference]
        intensity = min(1.0, weight / 3.0)
        mean_age = weighted_age[reference] / weight
        pulse = math.sin(phase_seconds * 4.0 - mean_age * 2.0)
        radius = 0.64 + 0.075 * pulse
        tube_radius = 0.012 + 0.022 * intensity
        alpha = 0.28 + 0.66 * intensity
        entries.append((
            position[0], position[1], 0.015, radius, tube_radius,
            (0.20, 0.82, 1.0, alpha), 0.20,
        ))
    return entries


def _python_execution_ring_geometry(
    points: tuple[CellRenderPoint, ...],
    clusters: tuple[CellCluster, ...],
    cursor_time: datetime,
    *,
    phase_seconds: float,
    declared_positions: dict[str, tuple[float, float]] | None = None,
    lifetime_seconds: float = 4.0,
) -> list[
    tuple[
        float, float, float, float, float,
        tuple[float, float, float, float], float,
    ]
]:
    """Show observed coroutine entry, suspension and resumption around owners."""
    positions: dict[str, tuple[float, float]] = {}
    for cluster in clusters:
        positions[cluster.key] = (cluster.center_x, cluster.center_y)
        positions.setdefault(
            cluster.key.removeprefix("component:"),
            (cluster.center_x, cluster.center_y),
        )
    for reference, position in (declared_positions or {}).items():
        positions.setdefault(reference, position)
        if reference.startswith("component:"):
            positions.setdefault(reference.removeprefix("component:"), position)

    event_styles = {
        "coroutine.enter": (0.68, (0.20, 0.78, 1.0, 0.94)),
        "coroutine.suspend": (0.82, (0.70, 0.48, 1.0, 0.94)),
        "coroutine.resume": (0.96, (0.88, 0.96, 1.0, 0.98)),
    }
    activity: dict[tuple[str, str], float] = {}
    for point in points:
        if point.activity_type != "python.execution" or not point.component_id:
            continue
        event_kind = point.activity.get("event")
        if not isinstance(event_kind, str) or event_kind not in event_styles:
            continue
        position_ref = point.component_id
        if position_ref not in positions:
            position_ref = position_ref.removeprefix("component:")
        if position_ref not in positions:
            continue
        observed_at = _journal_datetime(point.observed_at)
        if observed_at is None:
            continue
        age = (cursor_time - observed_at).total_seconds()
        if age < 0.0 or age > lifetime_seconds:
            continue
        weight = math.exp(-age / max(0.1, lifetime_seconds * 0.5))
        key = (position_ref, event_kind)
        activity[key] = activity.get(key, 0.0) + weight

    entries = []
    for (reference, event_kind), weight in sorted(activity.items()):
        radius, base_color = event_styles[event_kind]
        intensity = min(1.0, weight)
        pulse = math.sin(phase_seconds * 4.0 - weight)
        entries.append((
            positions[reference][0],
            positions[reference][1],
            0.025,
            radius + 0.018 * pulse,
            0.010 + 0.018 * intensity,
            (*base_color[:3], min(1.0, base_color[3] * (0.35 + 0.65 * intensity))),
            0.18,
        ))
    return entries


def _kernel_source_geometry(
    points: tuple[CellRenderPoint, ...],
) -> tuple[list[tuple[float, float]], list[tuple[str, str, float, float]]]:
    """Place only tracepoints explicitly advertised by KernelTelemetry."""
    kernel = next(
        (
            point for point in points
            if point.component_id == "component:kernel-telemetry"
            and point.activity_type == "kernel.ebpf_gateway"
        ),
        None,
    )
    if kernel is None:
        return [], []
    raw_sources = kernel.activity.get("events", ())
    if not isinstance(raw_sources, (tuple, list, set, frozenset)):
        return [], []
    event_kinds = tuple(
        kind for kind in ("fork", "exec", "exit")
        if kind in raw_sources
    )
    if not event_kinds:
        return [], []
    center = (kernel.x, kernel.y)
    radius = 1.42
    segments: list[tuple[float, float]] = []
    satellites: list[tuple[str, str, float, float]] = []
    start_angle = -math.pi / 2.0
    for index, kind in enumerate(event_kinds):
        angle = start_angle + math.tau * index / len(event_kinds)
        position = (
            center[0] + math.cos(angle) * radius,
            center[1] + math.sin(angle) * radius,
        )
        source_ref = f"tracepoint:sched:sched_process_{kind}"
        label = f"sched_process_{kind}"
        segments.extend((center, position))
        satellites.append((source_ref, label, position[0], position[1]))
    return segments, satellites


def _process_satellite_geometry(
    process_points: tuple[CellRenderPoint, ...],
    clusters: tuple[CellCluster, ...],
) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Place only explicitly bound process observations as peripheral satellites."""
    centers = {item.key: (item.center_x, item.center_y, item.radius) for item in clusters}
    centers.update({
        key.removeprefix("component:"): value
        for key, value in tuple(centers.items())
        if key.startswith("component:")
    })
    links: list[tuple[float, float]] = []
    satellites: list[tuple[float, float]] = []
    counters: Counter[str] = Counter()
    for point in process_points:
        if point.activity_type != "process" and point.source_class != "process":
            continue
        targets = {
            str(item.get("target", ""))
            for item in point.interactions
            if item.get("kind") == "virtual-process-component-binding"
        }
        for target in sorted(targets):
            component = target.removeprefix("component:")
            center = centers.get(target) or centers.get(component)
            if center is None:
                continue
            index = counters[target]
            counters[target] += 1
            angle, _radial = unit_hash(point.cell_id + ":" + target)
            spread = center[2] + 0.30 + 0.16 * (index // 12)
            position = (
                center[0] + math.cos(angle) * spread,
                center[1] + math.sin(angle) * spread,
            )
            satellites.append(position)
            links.extend(((center[0], center[1]), position))
    return links, satellites


def _journal_datetime(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _legend_overlay_geometry(
    canvas_width: float,
    canvas_height: float,
) -> tuple[float, float, float, float, int]:
    """Fit the persistent legend inside the canvas and above playback controls."""
    canvas_width = max(1.0, float(canvas_width))
    canvas_height = max(1.0, float(canvas_height))
    left = min(14.0, max(0.0, canvas_width - 1.0))
    width = max(1.0, min(310.0, canvas_width - left - 14.0))
    height = max(1.0, min(176.0, canvas_height - 28.0))
    top = min(
        max(14.0, canvas_height - height - 112.0),
        max(0.0, canvas_height - height - 14.0),
    )
    visible_lines = max(0, min(8, int((height - 40.0) // 17.0)))
    return left, top, width, height, visible_lines


def _inspection_overlay_geometry(
    canvas_width: float,
    canvas_height: float,
) -> tuple[float, float, float, float, int, int]:
    """Return a fully clamped top-right overlay rectangle and text capacity."""
    canvas_width = max(1.0, float(canvas_width))
    canvas_height = max(1.0, float(canvas_height))
    width = min(420.0, max(1.0, canvas_width - 24.0))
    height = min(290.0, max(1.0, canvas_height - 36.0))
    left = max(0.0, min(canvas_width - width, canvas_width - width - 12.0))
    top = min(18.0, max(0.0, canvas_height - height))
    wrap_width = max(12, min(52, int((width - 48.0) / 7.2)))
    visible_lines = max(1, min(10, int((height - 100.0) / 16.0)))
    return left, top, width, height, wrap_width, visible_lines


def _inspection_scroll_offset_for_position(
    y: float,
    *,
    track_top: float,
    track_bottom: float,
    thumb_height: float,
    maximum: int,
) -> int:
    """Map a pointer position on the scrollbar track to a bounded line offset."""
    if maximum <= 0:
        return 0
    travel = max(0.0, float(track_bottom) - float(track_top) - float(thumb_height))
    if travel <= 0.0:
        return 0
    fraction = (float(y) - float(track_top) - float(thumb_height) / 2.0) / travel
    return max(0, min(int(maximum), round(fraction * int(maximum))))


def _active_transport_events(
    events: tuple[CellTransportEvent, ...],
    cursor_time: datetime,
    *,
    lifetime_seconds: float = 2.4,
) -> tuple[CellTransportEvent, ...]:
    """Keep transient endpoint satellites visible only while their laser pulse lives."""
    active = []
    for event in events:
        event_time = _journal_datetime(event.observed_at)
        if event_time is None:
            continue
        age = (cursor_time - event_time).total_seconds()
        if 0.0 <= age <= lifetime_seconds:
            active.append(event)
    return tuple(active)


def _transport_message_label(event: CellTransportEvent) -> str:
    """Expose the observed event kind and correlation, never an invented payload."""
    label = event.event_type.replace("_", " ")
    if event.correlation_id:
        label += f" · {event.correlation_id[:10]}"
    return label[:42]


def _transport_label_paths(
    event: CellTransportEvent,
    positions: dict[str, tuple[float, float]],
    points: tuple[CellRenderPoint, ...],
) -> tuple[tuple[tuple[float, float], tuple[float, float]], ...]:
    """Return observed pipe paths for a message label, including real broadcast fan-out."""
    source = positions.get(event.source)
    if source is None or _is_passive_observer_endpoint(event.destination):
        return ()
    if event.destination in {"*", "all", "broadcast"}:
        observed_components = {
            point.component_id for point in points
            if point.component_id and point.component_id != event.source
        }
        destinations = tuple(
            positions[reference] for reference in sorted(observed_components)
            if reference in positions and positions[reference] != source
        )
    else:
        destination = positions.get(event.destination)
        destinations = (
            (destination,)
            if destination is not None and destination != source
            else ()
        )
    return tuple((source, destination) for destination in destinations)


def run_vispy_viewer(
    journal: Path,
    *,
    tail: bool,
    interval_seconds: float,
    limit: int | None,
    transport_journal: Path | None = None,
    history_limit: int = 5000,
) -> int:
    try:
        import numpy as np
        from vispy import app, scene
    except ImportError as exc:
        raise SystemExit(
            "VisPy is required for the desktop viewer. Install it in the active environment before running this tool."
        ) from exc

    if history_limit < 1:
        raise ValueError("history_limit must be >= 1")
    cell_read = read_cell_snapshot_jsonl_recent(journal, limit=history_limit)
    history = [item for item in cell_read.snapshots if not _is_process_record(item)]
    process_history = [item for item in cell_read.snapshots if _is_process_record(item)]
    process_latest = latest_snapshot_by_cell(process_history)
    if limit is not None:
        if limit < 1:
            raise ValueError("limit must be >= 1")
        history = history[-limit:]
    latest = latest_snapshot_by_cell(history)
    offset = cell_read.next_offset or 0
    transport_path = transport_journal or journal.with_name("cell-transport.jsonl")
    transport_read = read_cell_transport_jsonl_recent(
        transport_path, limit=history_limit
    )
    transport_events: list[CellTransportEvent] = list(transport_read.events)
    transport_offset = transport_read.next_offset
    timeline_state: dict[str, Any] = {"live": True, "playing": False, "cursor": None, "dragging": False, "speed": 1.0, "playback_stop": None}
    profile_enabled = os.environ.get("AUTODOC_VISPY_PROFILE") == "1"
    profile_window: dict[str, Any] = {
        "started": time.perf_counter(), "frames": 0, "redraw_calls": 0,
        "points": 0, "events": 0, "totals_ms": Counter(), "max_ms": Counter(),
    }

    def _profile_add(name: str, elapsed_seconds: float) -> None:
        if not profile_enabled:
            return
        elapsed_ms = elapsed_seconds * 1000.0
        profile_window["totals_ms"][name] += elapsed_ms
        profile_window["max_ms"][name] = max(
            profile_window["max_ms"][name], elapsed_ms,
        )

    filters: dict[str, bool] = {
        "groups": True, "cell_messages": True, "other_events": True,
"git": True, "metrics": True,
        "relations": True, "isolate": False,
    }

    def _time_bounds() -> tuple[datetime, datetime] | None:
        values = [value for value in (
            *(_journal_datetime(item.observed_at) for item in history),
            *(_journal_datetime(item.observed_at) for item in process_history),
            *(_journal_datetime(item.observed_at) for item in transport_events),
        ) if value is not None]
        playback_stop = timeline_state.get("playback_stop")
        if playback_stop is not None:
            values.append(playback_stop)
        return (min(values), max(values)) if values else None

    def _events_at_cursor() -> tuple[CellTransportEvent, ...]:
        if timeline_state["live"] or timeline_state["cursor"] is None:
            return tuple(transport_events)
        cursor = timeline_state["cursor"]
        return tuple(
            item for item in transport_events
            if (value := _journal_datetime(item.observed_at)) is not None and value <= cursor
        )

    def _rebuild_at_cursor() -> None:
        if timeline_state["live"] or timeline_state["cursor"] is None:
            visible = history
        else:
            cursor = timeline_state["cursor"]
            visible = [
                item for item in history
                if (value := _journal_datetime(item.observed_at)) is not None and value <= cursor
            ]
        latest.clear()
        latest.update(latest_snapshot_by_cell(visible))
        process_visible = (
            process_history if timeline_state["live"] or timeline_state["cursor"] is None
            else [
                item for item in process_history
                if (value := _journal_datetime(item.observed_at)) is not None and value <= timeline_state["cursor"]
            ]
        )
        process_latest.clear()
        process_latest.update(latest_snapshot_by_cell(process_visible))

    canvas = scene.SceneCanvas(
        keys="interactive", title="MissiPy Cell Lens — flux cellulaires, données et environnement",
        size=(1200, 900), bgcolor="#000000", show=True,
    )
    view = canvas.central_widget.add_view()
    # Start in the actual 3-D renderer: perspective, depth buffer, lit meshes,
    # and orbit navigation are the primary scene rather than an optional mode.
    view.camera = scene.cameras.TurntableCamera(
        fov=42.0, azimuth=32.0, elevation=27.0,
        distance=72.0, center=(8.0, 0.0, 0.0),
        interactive=False,
    )
    # A restrained deep-space backdrop gives the scene depth without competing
    # with the live state colors. It is static: no CPU-side animation cost.
    _star_rng = np.random.default_rng(17028)
    _star_positions = np.column_stack((
        _star_rng.uniform(-64.0, 64.0, 520),
        _star_rng.uniform(-42.0, 42.0, 520),
    )).astype(np.float32)
    _star_alpha = _star_rng.uniform(0.10, 0.42, len(_star_positions)).astype(np.float32)
    _star_colors = np.column_stack((
        _star_rng.uniform(0.48, 0.78, len(_star_positions)),
        _star_rng.uniform(0.62, 0.86, len(_star_positions)),
        _star_rng.uniform(0.78, 1.0, len(_star_positions)),
        _star_alpha,
    )).astype(np.float32)
    starfield = scene.visuals.Markers(parent=view.scene, symbol="disc")
    starfield.set_data(
        _star_positions, face_color=_star_colors,
        edge_color=(0.0, 0.0, 0.0, 0.0),
        size=_star_rng.uniform(1.0, 2.4, len(_star_positions)).astype(np.float32),
        edge_width=0.0,
    )
    status = scene.visuals.Text(
        "CELL LENS  /  initialisation…",
        pos=(-1.0, 1.0),
        color=(0.91, 0.95, 1.0, 1.0),
        font_size=11,
        anchor_x="left",
        anchor_y="top",
        parent=view.scene,
    )
    detail = scene.visuals.Text(
        "",
        pos=(-1.0, 0.92),
        color=(0.72, 0.80, 0.88, 0.95),
        font_size=9,
        anchor_x="left",
        anchor_y="top",
        parent=view.scene,
    )
    selected_detail = scene.visuals.Text(
        "CLIQUEZ SUR UN GROUPE POUR L'EXPLORER",
        pos=(1.0, -1.0),
        color=(0.95, 0.82, 0.55, 0.98),
        font_size=10,
        anchor_x="right",
        anchor_y="bottom",
        parent=view.scene,
    )
    history_title = scene.visuals.Text(
        "HISTORIQUE DES MESSAGES  /  sélectionner pour rejouer",
        pos=(0.0, 0.0), color=(0.52, 0.86, 1.0, 1.0),
        font_size=9, bold=True, anchor_x="left", anchor_y="top", parent=view.scene,
    )
    history_row_visuals: list[Any] = []
    history_panel_geometry: dict[str, Any] = {"left": 0.0, "right": 0.0, "rows": []}
    hover_tooltip = scene.visuals.Text(
        "", pos=(0.0, 0.0), color=(0.96, 0.98, 1.0, 1.0),
        font_size=9, bold=True, anchor_x="left", anchor_y="bottom", parent=view.scene,
    )

    def _consume_overlay_scene_event(event: Any) -> None:
        # SceneCanvas routes picked-visual events to the camera before the
        # canvas callback. Consume here so overlay clicks cannot orbit/zoom.
        event.handled = True

    def _protect_overlay_visual(visual: Any) -> None:
        visual.events.mouse_press.connect(_consume_overlay_scene_event)
        visual.events.mouse_wheel.connect(_consume_overlay_scene_event)
    # Per-sphere identity labels and a two-layer translucent inspection card.
    sphere_title_labels: dict[str, Any] = {}
    transport_message_labels = [
        scene.visuals.Text(
            "", pos=(0.0, 0.0, 0.0), color=(0.56, 0.94, 1.0, 0.98),
            font_size=7, bold=True, anchor_x="center", anchor_y="center",
            parent=view.scene,
        )
        for _ in range(8)
    ]
    for visual in transport_message_labels:
        visual.visible = False
    # Inspection text lives in the canvas overlay, not on world-space quads:
    # it stays screen-facing and follows the selected sphere's projected point.
    inspection_panel = scene.visuals.Rectangle(
        center=(0.0, 0.0), width=390.0, height=250.0,
        color=(0.025, 0.12, 0.24, 0.88),
        border_color=(0.24, 0.68, 0.98, 0.98), border_width=1.6,
        radius=8.0, parent=canvas.scene,
    )
    inspection_panel.visible = False
    inspection_title = scene.visuals.Text(
        "", pos=(0.0, 0.0), color=(0.96, 0.98, 1.0, 1.0),
        font_size=12, bold=True, anchor_x="left", anchor_y="top", parent=canvas.scene,
    )
    inspection_details = scene.visuals.Text(
        "", pos=(0.0, 0.0), color=(0.82, 0.90, 0.99, 1.0),
        font_size=9, anchor_x="left", anchor_y="top", parent=canvas.scene,
    )
    inspection_scroll_track = scene.visuals.Rectangle(
        center=(0.0, 0.0), width=3.0, height=1.0,
        color=(0.10, 0.24, 0.36, 0.92), radius=0.5, parent=canvas.scene,
    )
    inspection_scroll_thumb = scene.visuals.Rectangle(
        center=(0.0, 0.0), width=5.0, height=1.0,
        color=(0.30, 0.72, 0.98, 0.98), radius=0.5, parent=canvas.scene,
    )
    inspection_scroll_track.visible = False
    inspection_scroll_thumb.visible = False
    inspection_scroll_state: dict[str, Any] = {
        "source_lines": (), "lines": (), "offset": 0, "visible_lines": 5, "owner": None,
        "track_top": 0.0, "track_bottom": 0.0, "dragging": False,
    }
    _protect_overlay_visual(inspection_panel)
    _protect_overlay_visual(inspection_title)
    _protect_overlay_visual(inspection_details)
    _protect_overlay_visual(inspection_scroll_track)
    _protect_overlay_visual(inspection_scroll_thumb)

    def _layout_inspection_scrollbar(
        left: float, top: float, width: float, height: float,
    ) -> None:
        lines = inspection_scroll_state["lines"]
        visible = inspection_scroll_state["visible_lines"]
        track_top = top + 104.0
        track_bottom = top + height - 18.0
        track_height = max(24.0, track_bottom - track_top)
        maximum = max(0, len(lines) - visible)
        if maximum <= 0 or height <= 100.0 or width <= 64.0:
            inspection_scroll_track.visible = False
            inspection_scroll_thumb.visible = False
            inspection_scroll_state["track_top"] = track_top
            inspection_scroll_state["track_bottom"] = track_bottom
            return
        thumb_height = max(22.0, track_height * visible / len(lines))
        thumb_travel = max(0.0, track_height - thumb_height)
        thumb_top = track_top + thumb_travel * (
            inspection_scroll_state["offset"] / maximum
        )
        inspection_scroll_track.center = (
            left + width - 12.0, (track_top + track_bottom) / 2.0,
        )
        inspection_scroll_track.width = 3.0
        inspection_scroll_track.height = track_height
        inspection_scroll_thumb.center = (
            left + width - 12.0, thumb_top + thumb_height / 2.0,
        )
        inspection_scroll_thumb.width = 5.0
        inspection_scroll_thumb.height = thumb_height
        inspection_scroll_track.visible = True
        inspection_scroll_thumb.visible = True
        inspection_scroll_state["track_top"] = track_top
        inspection_scroll_state["track_bottom"] = track_bottom

    def _scroll_inspection_to_y(y: float) -> None:
        lines = inspection_scroll_state["lines"]
        visible = inspection_scroll_state["visible_lines"]
        maximum = max(0, len(lines) - visible)
        track_top = float(inspection_scroll_state["track_top"])
        track_bottom = float(inspection_scroll_state["track_bottom"])
        track_height = max(0.0, track_bottom - track_top)
        thumb_height = max(
            22.0,
            track_height * visible / max(1, len(lines)),
        )
        inspection_scroll_state["offset"] = _inspection_scroll_offset_for_position(
            y,
            track_top=track_top,
            track_bottom=track_bottom,
            thumb_height=thumb_height,
            maximum=maximum,
        )
        inspection_details.text = "\n".join(
            lines[
                inspection_scroll_state["offset"]:
                inspection_scroll_state["offset"] + visible
            ]
        )
        geometry = inspection_hit_geometry
        _layout_inspection_scrollbar(
            float(geometry["left"]),
            float(geometry["top"]),
            float(inspection_panel.width),
            float(inspection_panel.height),
        )
        canvas.update()

    component_menu_panel = scene.visuals.Rectangle(
        center=(150.0, 300.0), width=286.0, height=520.0,
        color=(0.015, 0.065, 0.13, 0.82),
        border_color=(0.18, 0.46, 0.68, 0.88), border_width=1.0,
        radius=6.0, parent=canvas.scene,
    )
    _protect_overlay_visual(component_menu_panel)
    component_menu_title = scene.visuals.Text(
        "ARCHITECTURE  /  3 GROUPES",
        pos=(22.0, 18.0), color=(0.62, 0.86, 1.0, 1.0),
        font_size=10, bold=True, anchor_x="left", anchor_y="top",
        parent=canvas.scene,
    )
    component_menu_hint = scene.visuals.Text(
        "Cliquer pour inspecter · molette pour défiler",
        pos=(22.0, 38.0), color=(0.58, 0.72, 0.84, 0.92),
        font_size=8, anchor_x="left", anchor_y="top",
        parent=canvas.scene,
    )
    _protect_overlay_visual(component_menu_title)
    _protect_overlay_visual(component_menu_hint)
    # Persistent visual key: explains observed cells, status rings and the
    # single EventBus transport layer without implying static dependencies.
    legend_panel = scene.visuals.Rectangle(
        center=(0.0, 0.0), width=320.0, height=132.0,
        color=(0.015, 0.065, 0.13, 0.88),
        border_color=(0.18, 0.52, 0.78, 0.98), border_width=1.2,
        radius=7.0, parent=canvas.scene,
    )
    legend_title = scene.visuals.Text(
        "LÉGENDE  /  CELL LENS",
        pos=(0.0, 0.0), color=(0.62, 0.86, 1.0, 1.0),
        font_size=10, bold=True, anchor_x="left", anchor_y="top",
        parent=canvas.scene,
    )
    legend_detail_lines = [
        scene.visuals.Text(
            label, pos=(0.0, 0.0), color=(0.82, 0.91, 1.0, 0.98),
            font_size=8, anchor_x="left", anchor_y="top", parent=canvas.scene,
        )
        for label in (
            "Sphère métallique : composant / cellule / source",
            "Reflet renforcé : sphère sélectionnée",
            "Anneau cyan : composant instancié",
            "Anneau ambre : charge matérielle mesurée",
            "Anneau cyan pulsé : messages récents par composant",
            "Anneaux cyan / violet / blanc : entrée / suspension / reprise coroutine",
            "Tube lumineux : message réellement transmis (EventBus)",
            "Texte mobile : type et corrélation du message",
        )
    ]
    _protect_overlay_visual(legend_panel)
    _protect_overlay_visual(legend_title)
    for visual in legend_detail_lines:
        _protect_overlay_visual(visual)
    legend_hit_geometry: dict[str, Any] = {
        "left": 0.0, "right": 0.0, "top": 0.0, "bottom": 0.0,
    }
    component_menu_items: list[Any] = []
    component_menu_state: dict[str, Any] = {
        "left": 12.0, "top": 12.0, "width": 286.0,
        "row_height": 21.0, "visible_rows": 22, "scroll": 0,
        "rows": (), "hit_rows": (), "bottom": 0.0,
    }
    inspection_hit_geometry: dict[str, Any] = {
        "left": 0.0, "right": 0.0, "top": 0.0, "bottom": 0.0,
        "active": False,
    }
    selection: dict[str, Any] = {
        "cluster_key": None, "cluster_keys": set(), "declaration_ref": None,
        "cell_id": None,
    }
    camera_fitted = False
    camera_mode = {"value": "3d", "saved_range": None}
    camera_focus = {
        "target": None, "phase": 1.0, "last_tick": time.monotonic(),
        "global_center": (8.0, 0.0, 0.0), "global_distance": 72.0,
        "global_azimuth": 32.0, "global_elevation": 27.0,
        "transition_start": None, "transition_end": None, "return_pose": None,
    }
    # Camera gestures are handled here, after screen-space overlay hit testing.
    # VisPy's native camera handlers are disabled so transparent panel interiors
    # can never leak mouse gestures into the scene camera.
    camera_drag: dict[str, Any] = {
        "active": False, "button": None, "last": None, "origin": None, "moved": False,
    }

    def _camera_pose(camera: Any) -> tuple[tuple[float, float, float], float, float, float]:
        center = camera.center
        return (
            (float(center[0]), float(center[1]), float(center[2])),
            float(camera.distance), float(camera.elevation), float(camera.azimuth),
        )

    def _begin_camera_transition(target: tuple[float, float] | None) -> None:
        camera = view.camera
        if not isinstance(camera, scene.cameras.TurntableCamera):
            return
        current_pose = _camera_pose(camera)
        previous_target = camera_focus.get("target")
        if target is not None:
            # Preserve the actual pre-focus camera pose across sphere-to-sphere
            # switches, so leaving inspection returns exactly where the user was.
            if previous_target is None:
                camera_focus["return_pose"] = current_pose
            end_pose = ((float(target[0]), float(target[1]), 0.0), 4.9, 24.0, current_pose[3])
        else:
            end_pose = camera_focus.get("return_pose") or current_pose
        camera_focus["transition_start"] = current_pose
        camera_focus["transition_end"] = end_pose
        camera_focus["target"] = target
        camera_focus["phase"] = 0.0
        camera_focus["last_tick"] = time.monotonic()

    def _project_world_xy(x: float, y: float, z: float = 0.0) -> tuple[float, float] | None:
        """Project a mesh-local 3-D point into logical canvas pixels."""
        try:
            transform = sphere_mesh.get_transform("visual", "canvas")
            homogeneous = transform.map(
                np.asarray((x, y, z, 1.0), dtype=np.float32)
            )
            if homogeneous is None or not np.all(np.isfinite(homogeneous)):
                return None
            w = float(homogeneous[3])
            if abs(w) < 1e-8:
                return None
            projected = homogeneous[:2] / w
            return float(projected[0]), float(projected[1])
        except Exception:  # noqa: BLE001 — VisPy projection can fail for transient camera transforms.
            return None

    def _sphere_hit_ratio(point: CellRenderPoint, mouse_pos: Any) -> float:
        """Return normalized screen-space hit distance for one rendered sphere.

        Estimate the projected radius along both world axes. In an orbit camera,
        measuring only +X can collapse the hit target for spheres viewed edge-on.
        """
        center = _project_world_xy(point.x, point.y, 0.0)
        edges = (
            _project_world_xy(point.x + 0.235, point.y, 0.0),
            _project_world_xy(point.x - 0.235, point.y, 0.0),
            _project_world_xy(point.x, point.y + 0.235, 0.0),
            _project_world_xy(point.x, point.y - 0.235, 0.0),
        )
        if center is None:
            return float("inf")
        radii = [
            math.hypot(edge[0] - center[0], edge[1] - center[1])
            for edge in edges if edge is not None
        ]
        if not radii:
            return float("inf")
        pixel_radius = max(radii)
        # The rendered sphere is 0.235 world units in radius. The hit target
        # deliberately includes its visible rim and anti-aliased edge, but is
        # capped to avoid selecting a distant neighbour through empty space.
        hit_radius = max(30.0, min(150.0, pixel_radius * 3.0))
        mouse_x, mouse_y = float(mouse_pos[0]), float(mouse_pos[1])
        candidates = [(mouse_x, mouse_y)]
        # HiDPI backends can report event positions in logical pixels while
        # the visual-to-canvas transform returns physical pixels (or vice
        # versa). Evaluate both coordinate spaces instead of silently making
        # every sphere miss on scaled displays.
        try:
            logical = tuple(float(value) for value in canvas.size)
            physical = tuple(float(value) for value in canvas.physical_size)
            if logical[0] > 0.0 and logical[1] > 0.0:
                sx, sy = physical[0] / logical[0], physical[1] / logical[1]
                if abs(sx - 1.0) > 1e-3 or abs(sy - 1.0) > 1e-3:
                    candidates.extend(((mouse_x * sx, mouse_y * sy),
                                       (mouse_x / sx, mouse_y / sy)))
        except Exception:  # noqa: BLE001, S110 — unavailable screen transform skips only this optional hit test.
            pass
        distance = min(
            math.hypot(center[0] - candidate[0], center[1] - candidate[1])
            for candidate in candidates
        )
        return distance / hit_radius

    def _zoom_camera(factor: float) -> None:
        """Zoom the active camera without changing the selected focus target."""
        camera = view.camera
        factor = max(0.10, min(10.0, float(factor)))
        if isinstance(camera, scene.cameras.TurntableCamera):
            distance = camera.distance
            if distance is None:
                return
            camera.distance = max(1.2, min(10000.0, distance * factor))
            if camera_focus.get("target") is None:
                camera_focus["global_distance"] = float(camera.distance)
        elif isinstance(camera, scene.cameras.PanZoomCamera):
            rect = camera.rect
            center_x = (float(rect.left) + float(rect.right)) * 0.5
            center_y = (float(rect.bottom) + float(rect.top)) * 0.5
            half_width = max(0.01, (float(rect.right) - float(rect.left)) * 0.5 * factor)
            half_height = max(0.01, (float(rect.top) - float(rect.bottom)) * 0.5 * factor)
            camera.set_range(
                x=(center_x - half_width, center_x + half_width),
                y=(center_y - half_height, center_y + half_height),
                margin=0.0,
            )
        canvas.update()

    def _overlay_region_at(pos: Any) -> str | None:
        x, y = float(pos[0]), float(pos[1])
        menu = component_menu_state
        if menu["left"] <= x <= menu["left"] + menu["width"] and menu["top"] <= y <= menu["bottom"]:
            return "menu"
        popup = inspection_hit_geometry
        if popup.get("active") and popup["left"] <= x <= popup["right"] and popup["top"] <= y <= popup["bottom"]:
            return "inspection"
        legend = legend_hit_geometry
        if legend["left"] <= x <= legend["right"] and legend["top"] <= y <= legend["bottom"]:
            return "legend"
        controls = overlay_control_geometry
        if controls.get("active"):
            if controls["left"] <= x <= controls["right"] and controls["top"] <= y <= controls["bottom"]:
                return "controls"
            if (
                controls.get("timeline_card_left", 0.0) <= x <= controls.get("timeline_card_right", -1.0)
                and controls.get("timeline_card_top", 1.0) <= y <= controls.get("timeline_card_bottom", 0.0)
            ):
                return "timeline"
        return None

    def _translate_camera(dx: float, dy: float) -> None:
        camera = view.camera
        width, height = (max(1.0, float(value)) for value in canvas.size)
        if isinstance(camera, scene.cameras.TurntableCamera):
            distance = camera.distance
            if distance is None:
                return
            scale = (
                2.0 * distance
                * math.tan(math.radians(float(camera.fov)) * 0.5) / height
            )
            azimuth = math.radians(float(camera.azimuth))
            elevation = math.radians(float(camera.elevation))
            right = (math.cos(azimuth), math.sin(azimuth), 0.0)
            up = (
                -math.sin(azimuth) * math.sin(elevation),
                math.cos(azimuth) * math.sin(elevation),
                math.cos(elevation),
            )
            camera_center = camera.center
            center = (
                float(camera_center[0]),
                float(camera_center[1]),
                float(camera_center[2]),
            )
            camera.center = (
                center[0] - scale * (dx * right[0] - dy * up[0]),
                center[1] - scale * (dx * right[1] - dy * up[1]),
                center[2] - scale * (dx * right[2] - dy * up[2]),
            )
        elif isinstance(camera, scene.cameras.PanZoomCamera):
            rect = camera.rect
            world_per_pixel_x = (float(rect.right) - float(rect.left)) / width
            world_per_pixel_y = (float(rect.top) - float(rect.bottom)) / height
            shift_x = -dx * world_per_pixel_x
            shift_y = dy * world_per_pixel_y
            camera.set_range(
                x=(float(rect.left) + shift_x, float(rect.right) + shift_x),
                y=(float(rect.bottom) + shift_y, float(rect.top) + shift_y),
                margin=0.0,
            )
        canvas.update()

    def on_mouse_wheel(event: Any) -> None:
        delta = getattr(event, "delta", (0.0, 0.0))
        try:
            vertical = float(delta[1])
        except (TypeError, IndexError, ValueError):
            return
        if not math.isfinite(vertical) or abs(vertical) < 1e-9:
            return
        pos = getattr(event, "pos", (float("inf"), float("inf")))
        region = _overlay_region_at(pos)
        if region == "inspection":
            lines = inspection_scroll_state["lines"]
            maximum = max(0, len(lines) - inspection_scroll_state["visible_lines"])
            inspection_scroll_state["offset"] = max(
                0, min(maximum, int(
                    inspection_scroll_state["offset"] - vertical * 2
                ))
            )
            inspection_details.text = "\n".join(
                lines[inspection_scroll_state["offset"]:
                      inspection_scroll_state["offset"] + inspection_scroll_state["visible_lines"]]
            )
            selected_width = float(inspection_panel.width)
            selected_height = float(inspection_panel.height)
            selected_left = inspection_hit_geometry["left"]
            selected_top = inspection_hit_geometry["top"]
            _layout_inspection_scrollbar(
                selected_left, selected_top, selected_width, selected_height,
            )
            canvas.update()
            event.handled = True
            return
        if region == "menu":
            component_menu_state["scroll"] = max(
                0,
                min(
                    max(0, len(component_menu_state["rows"]) - component_menu_state["visible_rows"]),
                    int(component_menu_state["scroll"] - vertical * 3),
                ),
            )
            redraw()
            event.handled = True
            return
        # Every other overlay surface is also a hard interaction boundary.
        # Its blank interior must never be interpreted as a camera gesture.
        if _overlay_region_at(pos) is not None:
            event.handled = True
            return
        # A positive wheel delta zooms in; camera-native wheel handling is off.
        _zoom_camera(math.exp(-vertical * 0.12))
        event.handled = True

    def _camera_bounds() -> tuple[float, float, float, float]:
        """Return an XY viewport for both PanZoom and perspective cameras."""
        camera = view.camera
        if isinstance(camera, scene.cameras.PanZoomCamera):
            rect = camera.rect
            return (
                float(rect.left), float(rect.right),
                float(rect.bottom), float(rect.top),
            )
        if not isinstance(camera, scene.cameras.TurntableCamera):
            return (-1.0, 1.0, -1.0, 1.0)
        # TurntableCamera has no rect: derive its perspective viewport from
        # vertical FOV, camera distance and canvas aspect ratio.
        camera_center = camera.center
        center = (
            float(camera_center[0]),
            float(camera_center[1]),
            float(camera_center[2]),
        )
        camera_distance = camera.distance
        distance = max(0.1, camera_distance if camera_distance is not None else 1.0)
        half_height = distance * math.tan(math.radians(float(camera.fov)) * 0.5)
        width, height = canvas.size
        aspect = max(0.1, float(width) / max(1.0, float(height)))
        return (
            center[0] - half_height * aspect,
            center[0] + half_height * aspect,
            center[1] - half_height,
            center[1] + half_height,
        )
    # VisPy computes scene bounds from every Line visual. Empty vertex arrays
    # make that bounds calculation fail, so keep an invisible zero-length
    # segment whenever a layer has no geometry.
    _empty_line = np.zeros((2, 2), dtype=np.float32)
    tube_glow = scene.visuals.Line(
        pos=_empty_line, connect="segments",
        color=(0.12, 0.68, 1.0, 0.16), width=9.0, parent=view.scene,
    )
    links = scene.visuals.Line(
        pos=_empty_line,
        connect="segments",
        color=(0.48, 0.82, 0.96, 0.82),
        width=2.8,
        parent=view.scene,
    )
    relations = scene.visuals.Line(
        pos=_empty_line,
        connect="segments",
        color=(1.0, 0.65, 0.20, 0.42),
        width=1.4,
        parent=view.scene,
    )
    architecture_dependencies = scene.visuals.Line(
        pos=_empty_line, connect="segments",
        color=(0.22, 0.70, 0.98, 0.48), width=1.8, parent=view.scene,
    )
    architecture_handler_routes = scene.visuals.Line(
        pos=_empty_line, connect="segments",
        color=(0.96, 0.40, 0.70, 0.88), width=2.4, parent=view.scene,
    )
    controlproxy_integration_routes = scene.visuals.Line(
        pos=_empty_line, connect="segments",
        color=(0.72, 0.52, 1.0, 0.78), width=2.0, parent=view.scene,
    )
    process_satellite_links = scene.visuals.Line(
        pos=_empty_line, connect="segments",
        color=(0.76, 0.48, 0.94, 0.56), width=1.2, parent=view.scene,
    )
    process_satellite_markers = scene.visuals.Markers(parent=view.scene, symbol="ring")
    virtual_links = scene.visuals.Line(
        pos=_empty_line,
        connect="segments",
        color=(0.78, 0.38, 1.0, 0.88),
        width=2.2,
        parent=view.scene,
    )
    git_links = scene.visuals.Line(
        pos=_empty_line, connect="segments",
        color=(0.50, 0.68, 0.82, 0.78), width=2.0, parent=view.scene,
    )
    git_active_links = scene.visuals.Line(
        pos=_empty_line, connect="segments",
        color=(1.0, 0.48, 0.12, 0.98), width=3.2, parent=view.scene,
    )
    git_zone_frames = scene.visuals.Line(
        pos=_empty_line, connect="segments",
        color=(0.78, 0.38, 0.72, 0.68), width=2.0, parent=view.scene,
    )
    git_issue_markers = scene.visuals.Markers(parent=view.scene, symbol="diamond")
    git_issue_labels: dict[str, Any] = {}
    git_zone_label = scene.visuals.Text(
        "ISSUES GITHUB / échanges par cycle", pos=(-4.0, -13.6),
        color=(0.92, 0.62, 0.86, 0.98), font_size=11, bold=True,
        anchor_x="left", anchor_y="bottom", parent=view.scene,
    )
    timeline_line = scene.visuals.Line(
        pos=_empty_line, connect="segments",
        color=(0.32, 0.78, 0.96, 0.82), width=3.0, parent=view.scene,
    )
    history_panel_frame = scene.visuals.Line(
        pos=_empty_line, connect="segments",
        color=(0.24, 0.58, 0.76, 0.62), width=1.2, parent=view.scene,
    )
    timeline_knob = scene.visuals.Markers(parent=view.scene, symbol="o")
    timeline_label = scene.visuals.Text(
        "TEMPS / LIVE",
        pos=(0.0, 0.0), color=(0.68, 0.86, 0.96, 0.98),
        font_size=9, anchor_x="left", anchor_y="bottom", parent=view.scene,
    )
    playback_controls = [
        {"action": "start", "label": "|◀"},
        {"action": "back", "label": "−5 s"},
        {"action": "toggle", "label": "▶"},
        {"action": "forward", "label": "+5 s"},
        {"action": "end", "label": "▶|"},
        {"action": "speed", "label": "x1"},
        {"action": "live", "label": "LIVE"},
    ]
    filter_controls = [
        {"action": "groups", "label": "GROUPES"},
        {"action": "cell_messages", "label": "CELL"},
        {"action": "other_events", "label": "ÉVTS"},
        {"action": "git", "label": "GIT"},
        {"action": "relations", "label": "LIENS"},
        {"action": "metrics", "label": "MÉTR."},
        {"action": "isolate", "label": "ISOLER"},
    ]
    playback_visuals = [
        scene.visuals.Text(
            item["label"], pos=(0.0, 0.0), color=(0.88, 0.93, 0.98, 1.0),
            font_size=9, bold=True, anchor_x="center", anchor_y="center",
            parent=view.scene,
        ) for item in playback_controls
    ]
    filter_visuals = [
        scene.visuals.Text(
            item["label"], pos=(0.0, 0.0), color=(0.65, 0.82, 0.94, 1.0),
            font_size=8, bold=True, anchor_x="center", anchor_y="center",
            parent=view.scene,
        ) for item in filter_controls
    ]

    # Fixed screen-space control surfaces: playback/filter controls on the left,
    # time navigation on the right. They never rotate with the 3-D camera.
    controls_panel = scene.visuals.Rectangle(
        center=(0.0, 0.0), width=460.0, height=94.0,
        color=(0.025, 0.12, 0.24, 0.90),
        border_color=(0.24, 0.68, 0.98, 0.96), border_width=1.4,
        radius=8.0, parent=canvas.scene,
    )
    timeline_panel = scene.visuals.Rectangle(
        center=(0.0, 0.0), width=420.0, height=94.0,
        color=(0.025, 0.12, 0.24, 0.90),
        border_color=(0.24, 0.68, 0.98, 0.96), border_width=1.4,
        radius=8.0, parent=canvas.scene,
    )
    _protect_overlay_visual(controls_panel)
    _protect_overlay_visual(timeline_panel)
    controls_heading = scene.visuals.Text(
        "LECTURE  /  FILTRES", pos=(0.0, 0.0),
        color=(0.62, 0.86, 1.0, 1.0), font_size=9, bold=True,
        anchor_x="left", anchor_y="top", parent=canvas.scene,
    )
    timeline_heading = scene.visuals.Text(
        "NAVIGATION TEMPORELLE", pos=(0.0, 0.0),
        color=(0.62, 0.86, 1.0, 1.0), font_size=9, bold=True,
        anchor_x="left", anchor_y="top", parent=canvas.scene,
    )
    overlay_playback_visuals = [
        scene.visuals.Text(
            item["label"], pos=(0.0, 0.0), color=(0.90, 0.96, 1.0, 1.0),
            font_size=9, bold=True, anchor_x="center", anchor_y="center",
            parent=canvas.scene,
        ) for item in playback_controls
    ]
    overlay_filter_visuals = [
        scene.visuals.Text(
            item["label"], pos=(0.0, 0.0), color=(0.70, 0.86, 0.96, 1.0),
            font_size=8, bold=True, anchor_x="center", anchor_y="center",
            parent=canvas.scene,
        ) for item in filter_controls
    ]
    overlay_timeline_line = scene.visuals.Line(
        pos=np.zeros((0, 2), dtype=np.float32), connect="segments",
        color=(0.32, 0.78, 0.96, 0.96), width=3.0, parent=canvas.scene,
    )
    overlay_timeline_knob = scene.visuals.Markers(parent=canvas.scene, symbol="o")
    overlay_timeline_label = scene.visuals.Text(
        "", pos=(0.0, 0.0), color=(0.82, 0.92, 1.0, 1.0),
        font_size=8, anchor_x="left", anchor_y="bottom", parent=canvas.scene,
    )
    for visual in (
        controls_heading, timeline_heading, overlay_timeline_label,
        overlay_timeline_line, overlay_timeline_knob,
        *overlay_playback_visuals, *overlay_filter_visuals,
    ):
        _protect_overlay_visual(visual)
    overlay_control_geometry: dict[str, Any] = {
        "left": 0.0, "right": 0.0, "top": 0.0, "bottom": 0.0,
        "timeline_left": 0.0, "timeline_right": 0.0, "timeline_y": 0.0,
        "playback_y": 0.0, "filter_y": 0.0, "active": False,
    }
    cluster_rings = scene.visuals.Line(
        pos=_empty_line,
        connect="segments",
        color=(0.50, 0.68, 0.82, 0.24),
        width=1.0,
        parent=view.scene,
    )
    markers = scene.visuals.Markers(parent=view.scene, symbol="disc")
    # Two translucent point-sprite layers create a restrained halo behind each
    # OpenGL sphere; the metallic mesh remains the crisp foreground object.
    # Genuine 3-D UV sphere meshes with per-vertex normals and smooth lighting.
    sphere_mesh = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading=None, parent=view.scene,
    )
    declaration_sphere_mesh = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading=None, parent=view.scene,
    )

    # Sphere chrome is lit in vertex colors. Disabling the optional GPU Phong
    # filter avoids black meshes on integrated GPUs/drivers with weak shader
    # support while retaining the baked studio reflections.
    # Status rings are true torus meshes, not billboard marker circles.
    instantiated_rings = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading="smooth", parent=view.scene,
    )
    working_rings = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading="smooth", parent=view.scene,
    )
    load_rings = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading="smooth", parent=view.scene,
    )
    message_activity_rings = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading="smooth", parent=view.scene,
    )
    python_execution_rings = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading="smooth", parent=view.scene,
    )
    selected_rings = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading="smooth", parent=view.scene,
    )
    declaration_selected_rings = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading="smooth", parent=view.scene,
    )
    declaration_instantiated_rings = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading="smooth", parent=view.scene,
    )
    declaration_working_rings = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading="smooth", parent=view.scene,
    )
    particle_halos = scene.visuals.Markers(parent=view.scene, symbol="disc")
    particles = scene.visuals.Markers(parent=view.scene, symbol="disc")
    incidence_markers = scene.visuals.Markers(parent=view.scene, symbol="ring")
    transport_pulses = scene.visuals.Markers(parent=view.scene, symbol="ring")
    # Dedicated 3-D communication layer: curved beams and travelling light
    # particles have real Z coordinates and become visible in orbit mode.
    transport_3d_glow = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading="smooth", parent=view.scene,
    )
    transport_3d_beams = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading="smooth", parent=view.scene,
    )
    transport_3d_particle_glow = scene.visuals.Markers(parent=view.scene, symbol="disc")
    transport_3d_particles = scene.visuals.Markers(parent=view.scene, symbol="disc")
    zone_labels: dict[str, Any] = {}
    transport_endpoint_labels: dict[str, Any] = {}
    transport_endpoint_markers = scene.visuals.Markers(parent=view.scene, symbol="diamond")
    transport_endpoint_sphere_mesh = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading=None, parent=view.scene,
    )
    transport_endpoint_sphere_mesh.visible = False
    kernel_source_links = scene.visuals.Line(
        pos=_empty_line, connect="segments",
        color=(0.40, 0.86, 1.0, 0.82), width=1.8, parent=view.scene,
    )
    kernel_source_mesh = scene.visuals.Mesh(
        vertices=np.zeros((3, 3), dtype=np.float32),
        faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
        vertex_colors=np.zeros((3, 4), dtype=np.float32),
        shading=None, parent=view.scene,
    )
    kernel_source_labels: dict[str, Any] = {}
    declaration_labels: dict[str, Any] = {}
    declaration_records: list[dict[str, str]] = []
    declaration_records.append({
        "ref": "component:git-exchange-server",
        "name": "Git Exchange Server",
        "role": "collecte du contexte et publication des réponses Git",
        "kind": "composant Git",
    })
    # The Kernel/Scheduler is the actual orchestration authority. Give it
    # an explicit architecture node so its dependencies remain visible even
    # before its first CellState publication.
    declaration_records.append({
        "ref": "scheduler:main",
        "name": "Kernel / Scheduler",
        "role": "autorité unique d'admission, de priorité et de dispatch",
        "kind": "composant runtime",
    })
    # Internal Scheduler units use the exact same inventory metadata as the
    # live publisher. They remain declaration-only until an observed CellState
    # proves that the corresponding object exists in this Scheduler instance.
    for component_ref, label, _attribute, _activity_type, _source_class in SCHEDULER_RUNTIME_COMPONENT_SPECS:
        # SchedulerTelemetry is an internal recorder, not a ComponentProxy.
        if component_ref == "component:scheduler-telemetry":
            continue
        declaration_records.append({
            "ref": component_ref,
            "name": label,
            "role": "composant MissiPy",
            "kind": "composant déclaré",
        })
    # These two handlers are installed by every canonical Scheduler instance.
    # Their concrete CellState publications determine the instantiated ring.
    declaration_records.extend((
        {
            "ref": "handler:dispatcher:context_request",
            "name": "ContextRequestHandler",
            "role": "handler Dispatcher",
            "kind": "handler déclaré",
        },
        {
            "ref": "handler:dispatcher:scheduler_route_request",
            "name": "SchedulerRouteRequestHandler",
            "role": "handler Dispatcher",
            "kind": "handler déclaré",
        },
    ))
    # Future ControlProxy/RouteProxy experiments are not registered by the
    # current OpenRC Scheduler and therefore do not appear in its live inventory.
    # The same immutable handler-type tuple consumed by the grouped bootstrap
    # supplies the ten declaration-only handler nodes. It does not instantiate.
    for handler_type in GITHUB_RESEARCH_LOVE_FULL_GROUPED_HANDLER_TYPES:
        declaration_records.append({
            "ref": str(handler_type.HANDLER_REF),
            "name": str(handler_type.INFORMATION.title),
            "role": "handler Scheduler",
            "kind": "handler déclaré",
        })
    # Several canonical inventories intentionally overlap (for example the
    # EventBus is both a canonical service and a Scheduler-owned runtime unit).
    # Render one physical node per typed reference, with the most specific
    # Scheduler runtime description taking precedence.
    declaration_records = list({
        item["ref"]: item for item in declaration_records
    }.values())
    declaration_group_order = (
        "Composants du Scheduler",
        "Processus et applications",
        "Ressources matérielles",
    )
    declaration_positions: dict[str, tuple[float, float]] = {}
    declaration_group_centers: dict[str, float] = {}
    declaration_group_centers.update({
        "Composants du Scheduler": -31.0,
        "Processus et applications": 31.0,
        "Ressources matérielles": 0.0,
    })
    for group in declaration_group_order:
        members = sorted(
            (item for item in declaration_records if _declaration_group(item) == group),
            key=lambda item: item["name"].casefold(),
        )
        columns = max(1, min(4, math.ceil(math.sqrt(len(members))))) if members else 1
        for index, item in enumerate(members):
            column, row = index % columns, index // columns
            declaration_positions[item["ref"]] = (
                declaration_group_centers[group] + (column - (columns - 1) / 2.0) * 3.8,
                42.0 - row * 2.1,
            )
    declaration_base_positions = dict(declaration_positions)
    declaration_group_labels = {
        group: scene.visuals.Text(
            group.upper(), pos=(declaration_group_centers[group], 45.0),
            color=(0.50, 0.82, 1.0, 0.98), font_size=10, bold=True,
            anchor_x="center", anchor_y="bottom", parent=view.scene,
        )
        for group in declaration_group_order
        if any(_declaration_group(item) == group for item in declaration_records)
    }
    declaration_title = scene.visuals.Text(
        "ARCHITECTURE DÉCLARÉE  /  les trois familles de composants",
        pos=(18.0, 16.4), color=(0.72, 0.84, 0.96, 0.98),
        font_size=11, bold=True, anchor_x="left", anchor_y="bottom",
        parent=view.scene,
    )

    zone_frames = scene.visuals.Line(
        pos=_empty_line,
        connect="segments",
        color=(0.35, 0.55, 0.72, 0.38),
        width=2.0,
        parent=view.scene,
    )
    _empty_marker_pos = np.zeros((1, 2), dtype=np.float32)

    def _set_marker_geometry(
        visual: Any,
        positions: Any,
        *,
        face_color: Any,
        edge_color: Any = None,
        size: Any = 1.0,
        edge_width: float = 0.0,
    ) -> None:
        array = np.asarray(positions, dtype=np.float32)
        if array.size == 0:
            # Markers.bounds() dereferences internal data even before the
            # first draw. Keep one fully transparent point at the origin.
            visual.set_data(
                _empty_marker_pos,
                face_color=(0.0, 0.0, 0.0, 0.0),
                edge_color=(0.0, 0.0, 0.0, 0.0),
                size=1.0,
                edge_width=0.0,
            )
            return
        visual.set_data(
            array,
            face_color=face_color,
            edge_color=edge_color,
            size=size,
            edge_width=edge_width,
        )

    def _set_line_geometry(visual: Any, positions: Any) -> None:
        array = np.asarray(positions, dtype=np.float32)
        if array.size == 0:
            array = _empty_line
        visual.set_data(pos=array)
    def _set_3d_line_geometry(visual: Any, positions: Any) -> None:
        array = np.asarray(positions, dtype=np.float32)
        if array.size == 0:
            array = np.zeros((2, 3), dtype=np.float32)
        visual.set_data(pos=array)

    # Initialise every marker visual before the camera asks it for bounds.
    for _visual in (transport_3d_particle_glow, transport_3d_particles):
        _set_marker_geometry(_visual, (), face_color=(0.0, 0.0, 0.0, 0.0))
    for _visual in (
        markers, particle_halos, particles, incidence_markers, transport_pulses,
        timeline_knob, transport_3d_particle_glow, transport_3d_particles,
        process_satellite_markers,
    ):
        _set_marker_geometry(_visual, (), face_color=(0.0, 0.0, 0.0, 0.0))

    # One shared unit-sphere topology is reused for every mesh upload.
    # NumPy performs the transforms in bulk; OpenGL handles per-fragment lighting.
    _sphere_rows, _sphere_columns = 16, 28
    _sphere_theta = np.linspace(0.0, math.pi, _sphere_rows + 1, dtype=np.float32)
    _sphere_phi = np.linspace(0.0, math.tau, _sphere_columns + 1, dtype=np.float32)
    _theta_grid, _phi_grid = np.meshgrid(_sphere_theta, _sphere_phi, indexing="ij")
    _sphere_unit = np.stack((
        np.sin(_theta_grid) * np.cos(_phi_grid),
        np.sin(_theta_grid) * np.sin(_phi_grid),
        np.cos(_theta_grid),
    ), axis=-1).reshape(-1, 3).astype(np.float32)
    _sphere_stride = _sphere_columns + 1
    _sphere_faces_base = []
    for _row in range(_sphere_rows):
        for _column in range(_sphere_columns):
            _a = _row * _sphere_stride + _column
            _b = _a + _sphere_stride
            _sphere_faces_base.extend(((_a, _b, _a + 1), (_a + 1, _b, _b + 1)))
    _sphere_faces_base = np.asarray(_sphere_faces_base, dtype=np.uint32)
    _sphere_vertex_count = len(_sphere_unit)
    # Keep GPU buffers intact until observed geometry actually changes.
    _mesh_upload_cache: dict[int, object] = {}

    def _set_sphere_mesh(visual: Any, entries: list[tuple[float, float, float, float, tuple[float, float, float, float]]]) -> None:
        """Batch-upload sphere instances only when observed geometry changes."""
        cache_key = tuple(entries)
        visual_key = id(visual)
        if _mesh_upload_cache.get(visual_key) == cache_key:
            return
        if not entries:
            visual.set_data(
                vertices=np.zeros((3, 3), dtype=np.float32),
                faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
                vertex_colors=np.zeros((3, 4), dtype=np.float32),
            )
            _mesh_upload_cache[visual_key] = cache_key
            return
        centers = np.asarray([entry[:3] for entry in entries], dtype=np.float32)[:, None, :]
        radii = np.asarray([entry[3] for entry in entries], dtype=np.float32)[:, None, None]
        base = np.asarray([entry[4] for entry in entries], dtype=np.float32)
        vertices = (centers + radii * _sphere_unit[None, :, :]).reshape(-1, 3)
        # Chrome reflects its environment rather than carrying a flat
        # diffuse pigment. Approximate a studio environment with broad white
        # strip lights, a cool fill card and a warm edge card. Their narrow,
        # high-contrast reflections make each sphere read as polished metal.
        normals = _sphere_unit
        def _unit_light(direction):
            vector = np.asarray(direction, dtype=np.float32)
            return vector / max(float(np.linalg.norm(vector)), 1e-8)
        key_dir = _unit_light((-0.48, 0.62, 0.62))
        fill_dir = _unit_light((0.78, 0.18, 0.60))
        rim_dir = _unit_light((0.08, -0.82, 0.56))
        key_dot = np.clip(normals @ key_dir, -1.0, 1.0)
        fill_dot = np.clip(normals @ fill_dir, -1.0, 1.0)
        rim_dot = np.clip(normals @ rim_dir, -1.0, 1.0)
        key_strip = np.exp(-np.square((1.0 - key_dot) / 0.30))
        fill_strip = np.exp(-np.square((1.0 - fill_dot) / 0.24))
        rim_strip = np.exp(-np.square((1.0 - rim_dot) / 0.19))
        # A dark reflective base between bright studio panels is essential
        # to chrome; a uniformly bright sphere would look like matte plastic.
        environment = (
            0.20
            + 0.78 * key_strip
            + 0.56 * fill_strip
            + 0.42 * rim_strip
        )
        environment = np.clip(environment, 0.16, 1.0)
        silver = np.stack((
            environment * 0.91,
            environment * 0.96,
            environment,
        ), axis=1)
        # Every node uses the same neutral chrome material. Lifecycle, family
        # and selection are carried by rings, halos and labels, never by sphere
        # pigment: there is only one visual class of sphere in Cell Lens.
        lit_rgb = np.broadcast_to(
            silver[None, :, :], (len(entries), _sphere_vertex_count, 3)
        ).copy()
        # Small, sharp white glint on the key light reflection.
        glint = np.power(np.clip(key_dot, 0.0, 1.0), 52.0)
        lit_rgb += glint[None, :, None] * np.asarray(
            (0.32, 0.34, 0.38), dtype=np.float32
        )[None, None, :]
        lit_rgb = np.clip(lit_rgb, 0.0, 1.0)
        colors = np.concatenate((
            lit_rgb,
            np.broadcast_to(base[:, None, 3:4], (len(entries), _sphere_vertex_count, 1)),
        ), axis=2).reshape(-1, 4)
        offsets = (np.arange(len(entries), dtype=np.uint32) * _sphere_vertex_count)[:, None, None]
        faces = (_sphere_faces_base[None, :, :] + offsets).reshape(-1, 3)
        visual.set_data(
            vertices=vertices,
            faces=faces,
            vertex_colors=colors,
        )
        _mesh_upload_cache[visual_key] = cache_key

    def _set_torus_mesh(
        visual: Any,
        entries: list[tuple[float, float, float, float, float, tuple[float, float, float, float], float]],
    ) -> None:
        """Upload real 3-D torus rings around cell spheres.

        Each entry is (x, y, z, major radius, tube radius, RGBA, tilt).
        """
        cache_key = tuple(entries)
        visual_key = id(visual)
        if _mesh_upload_cache.get(visual_key) == cache_key:
            return
        if not entries:
            visual.set_data(
                vertices=np.zeros((3, 3), dtype=np.float32),
                faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
                vertex_colors=np.zeros((3, 4), dtype=np.float32),
            )
            _mesh_upload_cache[visual_key] = cache_key
            return
        around, tube = 40, 8
        angle = np.linspace(0.0, math.tau, around, endpoint=False, dtype=np.float32)
        cross = np.linspace(0.0, math.tau, tube, endpoint=False, dtype=np.float32)
        aa, cc = np.meshgrid(angle, cross, indexing="ij")
        ca, sa, ct, st = np.cos(aa), np.sin(aa), np.cos(cc), np.sin(cc)
        vertices_all, colors_all, faces_all = [], [], []
        base_faces = []
        for i in range(around):
            for j in range(tube):
                a = i * tube + j
                b = ((i + 1) % around) * tube + j
                c = i * tube + ((j + 1) % tube)
                d = ((i + 1) % around) * tube + ((j + 1) % tube)
                base_faces.extend(((a, b, c), (c, b, d)))
        base_faces = np.asarray(base_faces, dtype=np.uint32)
        for x, y, z, major, minor, rgba, tilt in entries:
            radial = major + minor * ct
            local = np.stack((radial * ca, radial * sa, minor * st), axis=-1).reshape(-1, 3)
            # Keep every status torus horizontal in the shared XY plane.
            # The legacy per-ring tilt value is retained in entry tuples only
            # for call-site compatibility; it no longer changes orientation.
            local += np.asarray((x, y, z), dtype=np.float32)
            vertices_all.extend(local)
            colors_all.extend([rgba] * len(local))
            faces_all.extend(base_faces + (len(vertices_all) - len(local)))
        visual.set_data(
            vertices=np.asarray(vertices_all, dtype=np.float32),
            faces=np.asarray(faces_all, dtype=np.uint32),
            vertex_colors=np.asarray(colors_all, dtype=np.float32),
        )
        _mesh_upload_cache[visual_key] = cache_key

    def _set_tube_mesh(
        visual: Any,
        paths: list[list[tuple[float, float, float]]],
        *,
        radius: float,
        color: tuple[float, float, float, float],
    ) -> None:
        """Build round 3-D communication tubes only when message paths change."""
        cache_key = (tuple(tuple(path) for path in paths), radius, color)
        visual_key = id(visual)
        if _mesh_upload_cache.get(visual_key) == cache_key:
            return
        vertices_all, colors_all, faces_all = [], [], []
        sides = 7
        for path_points in paths:
            if len(path_points) < 2:
                continue
            path_array = np.asarray(path_points, dtype=np.float32)
            start = len(vertices_all)
            for index, point in enumerate(path_array):
                tangent = path_array[min(index + 1, len(path_array) - 1)] - path_array[max(index - 1, 0)]
                tangent /= max(float(np.linalg.norm(tangent)), 1e-8)
                reference = np.asarray((0.0, 0.0, 1.0), dtype=np.float32)
                if abs(float(np.dot(tangent, reference))) > 0.92:
                    reference = np.asarray((0.0, 1.0, 0.0), dtype=np.float32)
                side = np.cross(tangent, reference)
                side /= max(float(np.linalg.norm(side)), 1e-8)
                up = np.cross(tangent, side)
                for side_index in range(sides):
                    angle = math.tau * side_index / sides
                    normal = side * math.cos(angle) + up * math.sin(angle)
                    vertices_all.append(point + normal * radius)
                    colors_all.append(color)
            for segment in range(len(path_array) - 1):
                for side_index in range(sides):
                    a = start + segment * sides + side_index
                    b = start + segment * sides + (side_index + 1) % sides
                    c = a + sides
                    d = b + sides
                    faces_all.extend(((a, c, b), (b, c, d)))
        if not vertices_all:
            visual.set_data(
                vertices=np.zeros((3, 3), dtype=np.float32),
                faces=np.asarray(((0, 1, 2),), dtype=np.uint32),
                vertex_colors=np.zeros((3, 4), dtype=np.float32),
            )
            _mesh_upload_cache[visual_key] = cache_key
            return
        visual.set_data(
            vertices=np.asarray(vertices_all, dtype=np.float32),
            faces=np.asarray(faces_all, dtype=np.uint32),
            vertex_colors=np.asarray(colors_all, dtype=np.float32),
        )
        _mesh_upload_cache[visual_key] = cache_key

    render_cache: dict[str, Any] = {"points": (), "clusters": ()}

    def current_points() -> tuple[CellRenderPoint, ...]:
        return render_cache["points"]

    def _family_color(point: CellRenderPoint) -> tuple[float, float, float, float]:
        return _cell_color(point)

    def _zone_geometry(
        clusters: tuple[CellCluster, ...],
    ) -> tuple[list[tuple[float, float]], dict[str, tuple[float, float]], dict[str, str]]:
        grouped: dict[str, list[CellCluster]] = {}
        labels: dict[str, str] = {}
        for cluster in clusters:
            grouped.setdefault(cluster.zone_id, []).append(cluster)
            labels[cluster.zone_id] = cluster.zone_label
        segments: list[tuple[float, float]] = []
        anchors: dict[str, tuple[float, float]] = {}
        for zone_id, members in grouped.items():
            pad = 1.0
            x_min = min(item.center_x - item.radius for item in members) - pad
            x_max = max(item.center_x + item.radius for item in members) + pad
            y_min = min(item.center_y - item.radius for item in members) - pad
            y_max = max(item.center_y + item.radius for item in members) + pad
            corners = ((x_min, y_min), (x_max, y_min), (x_max, y_max), (x_min, y_max))
            for index in range(4):
                segments.extend((corners[index], corners[(index + 1) % 4]))
            anchors[zone_id] = (x_min, y_max + 0.55)
        return segments, anchors, labels

    def _ring_geometry(clusters: tuple[CellCluster, ...]) -> list[tuple[float, float]]:
        result: list[tuple[float, float]] = []
        steps = 48
        for cluster in clusters:
            radius = max(0.20, cluster.radius + 0.10)
            for index in range(steps):
                angle_a = (index / steps) * math.tau
                angle_b = ((index + 1) / steps) * math.tau
                result.extend((
                    (
                        cluster.center_x + radius * math.cos(angle_a),
                        cluster.center_y + radius * math.sin(angle_a),
                    ),
                    (
                        cluster.center_x + radius * math.cos(angle_b),
                        cluster.center_y + radius * math.sin(angle_b),
                    ),
                ))
        return result

    def _cell_description(point: CellRenderPoint) -> str:
        activity = dict(point.activity)
        lens = activity.get("cell_lens")
        if not isinstance(lens, dict):
            lens = {}
        name = str(activity.get("name", activity.get("model", point.activity_type)))
        role = str(activity.get("role") or lens.get("role") or "")
        description = str(activity.get("description") or lens.get("description") or "")
        pid = activity.get("pid")
        load_parts = _load_summary(point)
        suffix = " · ".join(load_parts[:2]) or "charge non renseignée"
        identity = f"PID {pid}" if pid is not None else (point.component_id or point.cell_id)
        host = point.host_ref.removeprefix("host:") if point.host_ref else ""
        age = point.age
        age_label = f"{age:.1f}s" if age is not None else "âge inconnu"
        capabilities = ", ".join(point.capabilities[:3])
        needs = ", ".join(point.needs[:3])
        memory_context = " · ".join(_memory_observation_lines(activity))
        context = " · ".join(item for item in (
            host, age_label, role, description, capabilities,
            f"besoins: {needs}" if needs else "",
            memory_context,
        ) if item)
        return (
            f"{name[:36]} [{identity[:52]}] · {suffix} · "
            f"{point.lifecycle_state if point.lifecycle_state != 'observed' else point.status}"
            + (f" · {context[:150]}" if context else "")
        )

    def _inspection_lines(point: CellRenderPoint) -> tuple[str, ...]:
        activity = dict(point.activity)
        lens = activity.get("cell_lens")
        if not isinstance(lens, dict):
            lens = {}
        role = str(activity.get("role") or lens.get("role") or "non précisé")
        description = str(activity.get("description") or lens.get("description") or "")
        host = point.host_ref.removeprefix("host:") if point.host_ref else "hôte inconnu"
        state = point.lifecycle_state if point.lifecycle_state != "observed" else point.status
        freshness = str(point.freshness.get("status") or point.status or "inconnue")
        lines = [
            f"IDENTIFIANT · {point.cell_id[:44]}",
            f"COMPOSANT · {(point.component_id or 'non précisé')[:52]}",
            f"SOURCE · {(point.source_class or 'non précisée')[:32]}",
            f"RÔLE · {role[:52]}",
            f"ACTIVITÉ · {(point.activity_type or 'non précisée')[:52]}",
            f"ÉTAT · {state} · fraîcheur {freshness}",
            f"HÔTE · {host[:52]}",
        ]
        if description:
            lines.append("MISSION · " + description[:82])
        if point.capabilities:
            lines.append("CAPACITÉS · " + ", ".join(point.capabilities[:3])[:72])
        if point.needs:
            lines.append("BESOINS · " + ", ".join(point.needs[:3])[:72])
        lines.extend(_memory_observation_lines(activity))
        load_parts = _load_summary(point)
        if load_parts:
            lines.append("CHARGE · " + " · ".join(load_parts[:3]))
        # Wrapped continuation lines are indented so they remain visually
        # attached to their field instead of looking like new fields.
        return tuple(
            textwrap.fill(line, width=48, subsequent_indent="    ")
            for line in lines[:14]
        )

    def _component_menu_rows(
        clusters: tuple[CellCluster, ...],
        points: tuple[CellRenderPoint, ...],
        *,
        observed_refs: set[str],
        instantiated_refs: set[str],
        active_refs: set[str],
    ) -> tuple[dict[str, Any], ...]:
        rows: list[dict[str, Any]] = [
            {"kind": "section", "label": "TOPOLOGIE CELLULAIRE · 3 GROUPES"}
        ]
        for zone_label in sorted({item.zone_label for item in clusters}):
            rows.append({"kind": "zone", "label": "▾ " + zone_label.upper()})
            for cluster in sorted(
                (item for item in clusters if item.zone_label == zone_label),
                key=lambda item: item.label.casefold(),
            ):
                members = tuple(
                    point for point in points if point.component_id == cluster.key
                )
                if not members:
                    members = cluster.points
                representative = members[0] if members else None
                state_label = _component_state_label(
                    cluster.key,
                    observed_refs=observed_refs,
                    instantiated_refs=instantiated_refs,
                    active_refs=active_refs,
                )
                rows.append({
                    "kind": "component",
                    "label": f"  ◉ {cluster.label[:27]} · {state_label} ({cluster.cell_count})",
                    "cell_id": representative.cell_id if representative else None,
                    "component_id": cluster.key,
                })
                if len(members) > 1:
                    for member in members:
                        identity = (
                            dict(member.activity).get("display_name")
                            or dict(member.activity).get("name")
                            or member.task_id
                            or member.cell_id
                        )
                        rows.append({
                            "kind": "cell",
                            "label": f"      · {str(identity)[:34]}",
                            "cell_id": member.cell_id,
                            "component_id": cluster.key,
                        })
        live_refs = set()
        for point in points:
            if point.component_id:
                live_refs.add(point.component_id)
                live_refs.add(
                    point.component_id if point.component_id.startswith("component:")
                    else "component:" + point.component_id
                )
        declarations = [
            item for item in declaration_records
            if item["ref"] not in live_refs
            and item["ref"].removeprefix("component:") not in live_refs
        ]
        if declarations:
            rows.append({"kind": "section", "label": "ÉLÉMENTS D'ARCHITECTURE DÉCLARÉS"})
            by_group: dict[str, list[dict[str, str]]] = {}
            for item in declarations:
                by_group.setdefault(_declaration_group(item), []).append(item)
            for group in declaration_group_order:
                members = by_group.get(group, ())
                if not members:
                    continue
                rows.append({"kind": "zone", "label": "▾ " + group.upper()})
                for item in sorted(members, key=lambda value: value["name"].casefold()):
                    state_label = _component_state_label(
                        item["ref"],
                        observed_refs=observed_refs,
                        instantiated_refs=instantiated_refs,
                        active_refs=active_refs,
                    )
                    rows.append({
                        "kind": "declaration",
                        "label": f"  ◇ {item['name'][:25]} · {state_label}",
                        "declaration_ref": item["ref"],
                    })
        return tuple(rows)

    def _update_component_menu(
        clusters: tuple[CellCluster, ...],
        points: tuple[CellRenderPoint, ...],
        *,
        observed_refs: set[str],
        instantiated_refs: set[str],
        active_refs: set[str],
    ) -> None:
        _, height = (float(value) for value in canvas.size)
        state = component_menu_state
        state["rows"] = _component_menu_rows(
            clusters, points,
            observed_refs=observed_refs,
            instantiated_refs=instantiated_refs,
            active_refs=active_refs,
        )
        visible_count = max(4, min(
            int(state["visible_rows"]),
            int(max(4.0, (height - 110.0) / state["row_height"])),
        ))
        state["visible_rows"] = visible_count
        max_scroll = max(0, len(state["rows"]) - visible_count)
        state["scroll"] = min(max(0, int(state["scroll"])), max_scroll)
        left, top, panel_width = state["left"], state["top"], state["width"]
        row_top = top + 64.0
        panel_height = min(height - 24.0, 76.0 + visible_count * state["row_height"])
        state["bottom"] = top + panel_height
        component_menu_panel.center = (left + panel_width / 2.0, top + panel_height / 2.0)
        component_menu_panel.width = panel_width
        component_menu_panel.height = panel_height
        component_menu_title.pos = (left + 12.0, top + 12.0)
        component_menu_hint.pos = (left + 12.0, top + 34.0)
        visible_rows = state["rows"][state["scroll"]:state["scroll"] + visible_count]
        while len(component_menu_items) < len(visible_rows):
            row_visual = scene.visuals.Text(
                "", pos=(0.0, 0.0), color=(0.78, 0.88, 0.96, 0.96),
                font_size=8, anchor_x="left", anchor_y="top",
                parent=canvas.scene,
            )
            _protect_overlay_visual(row_visual)
            component_menu_items.append(row_visual)
        hit_rows = []
        for index, row in enumerate(visible_rows):
            y = row_top + index * state["row_height"]
            visual = component_menu_items[index]
            visual.text = row["label"]
            visual.pos = (left + 12.0, y)
            visual.color = (
                (0.50, 0.82, 1.0, 1.0) if row["kind"] == "section"
                else (0.55, 0.72, 0.86, 0.98) if row["kind"] == "zone"
                else (0.96, 0.78, 0.42, 0.98) if row["kind"] == "declaration"
                else (0.82, 0.92, 1.0, 0.98) if row["kind"] == "component"
                else (0.64, 0.78, 0.90, 0.94)
            )
            visual.visible = True
            hit_rows.append((y, row))
        for visual in component_menu_items[len(visible_rows):]:
            visual.visible = False
        state["hit_rows"] = tuple(hit_rows)
        component_menu_panel.visible = True
        component_menu_title.visible = True
        component_menu_hint.visible = True

    def redraw() -> None:
        profile_started = time.perf_counter() if profile_enabled else 0.0
        canvas_width, canvas_height = (float(value) for value in canvas.size)
        # This is the one global HUD legend, parented to canvas.scene rather
        # than view.scene: camera zoom, orbit and focus transitions cannot
        # scale, rotate or move it with the cellular topology.
        (
            legend_left, legend_top, legend_actual_width,
            legend_height, legend_visible_lines,
        ) = _legend_overlay_geometry(canvas_width, canvas_height)
        legend_panel.width = legend_actual_width
        legend_panel.height = legend_height
        legend_panel.center = (
            legend_left + legend_actual_width / 2.0,
            legend_top + legend_height / 2.0,
        )
        legend_hit_geometry.update(
            left=legend_left, right=legend_left + legend_actual_width,
            top=legend_top, bottom=legend_top + legend_height,
        )
        legend_title.pos = (legend_left + 14.0, legend_top + 14.0)
        for index, visual in enumerate(legend_detail_lines):
            visual.pos = (
                legend_left + 14.0,
                legend_top + 38.0 + index * 17.0,
            )
            visual.visible = index < legend_visible_lines
        projected = project_cell_snapshots(
            (*latest.values(), *process_latest.values()), latest_only=False
        )
        points, clusters = cluster_cell_points(projected)
        render_cache["points"] = points
        render_cache["clusters"] = clusters
        # Declarations and observations describe one physical component.
        # Reuse the observed cluster position whenever a component has published
        # a CellState, and draw a declaration sphere only while no observed node
        # exists. This prevents the former duplicate two-graph representation.
        observed_refs = {point.component_id for point in points if point.component_id}
        merged_declaration_positions, declaration_only_refs = (
            _merge_component_declarations(
                tuple(declaration_records),
                declaration_base_positions,
                clusters,
                observed_refs,
            )
        )
        declaration_positions.clear()
        declaration_positions.update(merged_declaration_positions)
        declared_records = [
            item for item in declaration_records
            if item["ref"] in declaration_only_refs
        ]
        declared_positions = [
            declaration_positions[item["ref"]] for item in declared_records
        ]
        selected_declaration_ref = selection.get("declaration_ref")
        _set_sphere_mesh(
            declaration_sphere_mesh,
            [
                (
                    declaration_positions[item["ref"]][0],
                    declaration_positions[item["ref"]][1],
                    -0.02,
                    0.268 if item["ref"] == selected_declaration_ref else 0.235,
                    (0.98, 0.99, 1.0, 1.0)
                    if item["ref"] == selected_declaration_ref
                    else (0.82, 0.86, 0.90, 0.98),
                )
                for item in declared_records
            ],
        )
        # Instantiation is evidenced by a real published CellState. A mere
        # EventBus endpoint is participation evidence, not registry membership.
        # Git-exchange context_collection_completed carries refs collected from
        # Scheduler.registry.all(); this is explicit runtime membership evidence,
        # unlike an arbitrary transport endpoint or a static handler declaration.
        registry_refs: set[str] = set()
        for event in _events_at_cursor():
            if (
                event.observation_kind == "git_exchange"
                and event.stage == "context_collection_completed"
            ):
                registry_refs.update(event.component_refs)
        instantiated_refs = {
            item["ref"] for item in declaration_records
            if item["ref"] in observed_refs
            or item["ref"].removeprefix("component:") in observed_refs
            or item["ref"] in registry_refs
            or item["ref"].removeprefix("component:") in registry_refs
        }
        declaration_clock = (
            timeline_state["cursor"]
            if not timeline_state["live"] and timeline_state["cursor"] is not None
            else datetime.now(UTC)
        )
        active_refs = {
            item["ref"] for item in declaration_records
            if any(
                point.component_id in {item["ref"], item["ref"].removeprefix("component:")}
                and point.lifecycle_state in {"running", "active", "busy", "executing"}
                for point in points
            )
            or any(
                event.observation_kind != "git_exchange"
                and item["ref"] in {event.source, event.destination, *event.component_refs}
                and (event_time := _journal_datetime(event.observed_at)) is not None
                and 0.0 <= (declaration_clock - event_time).total_seconds() <= 3.0
                for event in _events_at_cursor()[-1000:]
            )
        }
        # A component observed doing work is necessarily instantiated; keep
        # the two visual indicators while retaining the higher-level work state.
        instantiated_refs.update(active_refs)
        declaration_only_instantiated = instantiated_refs & declaration_only_refs
        declaration_only_active = active_refs & declaration_only_refs
        _set_torus_mesh(
            declaration_instantiated_rings,
            [(declaration_positions[ref][0], declaration_positions[ref][1], 0.0,
              0.39, 0.018, (0.40, 0.78, 0.98, 0.96), 0.30)
             for ref in sorted(declaration_only_instantiated)],
        )
        _set_torus_mesh(
            declaration_working_rings,
            [(declaration_positions[ref][0], declaration_positions[ref][1], -0.02,
              0.48, 0.022, (1.0, 0.48, 0.12, 1.0), -0.48)
             for ref in sorted(declaration_only_active)],
        )
        declaration_sphere_mesh.visible = filters["groups"] and bool(declared_positions)
        declaration_instantiated_rings.visible = filters["groups"]
        declaration_working_rings.visible = filters["groups"]
        _set_torus_mesh(
            declaration_selected_rings,
            [(declaration_positions[selection["declaration_ref"]][0],
              declaration_positions[selection["declaration_ref"]][1], 0.0,
              0.56, 0.016, (0.90, 0.96, 1.0, 0.98), 0.92)]
            if selection.get("declaration_ref") in declaration_positions else [],
        )
        declaration_selected_rings.visible = filters["groups"]
        declaration_title.visible = (
            filters["groups"]
            and bool(declaration_only_refs)
            and selection.get("cell_id") is None
        )
        for group, group_label in declaration_group_labels.items():
            group_label.visible = (
                filters["groups"]
                and any(
                    item["ref"] in declaration_only_refs
                    and _declaration_group(item) == group
                    for item in declaration_records
                )
            )
        for item in declaration_records:
            ref = item["ref"]
            x, y = declaration_positions[ref]
            state_label = "EN TRAVAIL" if ref in active_refs else (
                "INSTANCIÉ" if ref in instantiated_refs else "DÉCLARÉ"
            )
            label = f'{item["name"][:30]}  ·  {state_label}'
            visual = declaration_labels.get(ref)
            color = (0.96, 0.98, 1.0, 1.0)
            if visual is None:
                visual = scene.visuals.Text(
                    label, pos=(x, y + 0.38, 0.30), color=color, font_size=8,
                    anchor_x="center", anchor_y="bottom", parent=view.scene,
                )
                declaration_labels[ref] = visual
            else:
                visual.text = label
                visual.pos = (x, y + 0.38, 0.30)
                visual.color = color
            visual.visible = filters["groups"] and ref in declaration_only_refs
        selected_keys = set(selection["cluster_keys"])
        if filters["isolate"] and selected_keys:
            points = tuple(point for point in points if point.component_id in selected_keys)
            clusters = tuple(cluster for cluster in clusters if cluster.key in selected_keys)
        # Hit testing and inspection must use exactly the cells that are
        # currently visible, never hidden cells behind an isolation filter.
        render_cache["points"] = points
        render_cache["clusters"] = clusters
        degraded_count = sum(
            1 for point in points if point.status in {"degraded", "stale", "late", "failed", "error"}
        )
        git_events = tuple(
            message for message in _events_at_cursor()[-300:]
            if message.observation_kind == "git_exchange" and message.stage
        )
        data_handle_event_count = sum(
            1 for event in _events_at_cursor() if event.data_handle_ids
        )
        status.text = (
            f"MISSIPY  /  CELL LENS     {len(points)} cellules   "
            f"{len(clusters)} groupes   {len(declaration_records)} déclarations   "
            f"{len(_events_at_cursor())} événements · {data_handle_event_count} avec DataHandle\n"
            f"FLUX CELLULAIRE UNIQUE  ·  vues extraites : messages / données / interactions externes\n"
            f"{len(git_events)} étapes Git  ·  {degraded_count} états à vérifier  ·  "
            + ("EN ATTENTE" if not points else ("OBSERVATION EN DIRECT" if timeline_state["live"] else "RELECTURE HISTORIQUE"))
        )
        markers.visible = False
        sphere_mesh.visible = filters["groups"]
        kernel_source_mesh.visible = False
        kernel_source_links.visible = False
        instantiated_rings.visible = filters["groups"]
        working_rings.visible = filters["groups"]
        load_rings.visible = False
        cluster_rings.visible = filters["groups"]
        zone_frames.visible = filters["groups"]
        process_satellite_markers.visible = False
        process_satellite_links.visible = False
        for visual in zone_labels.values():
            visual.visible = filters["groups"]
        detail.visible = filters["metrics"]
        selected_detail.visible = filters["metrics"]
        positions = [(point.x, point.y) for point in points]
        sizes = [7.0 for point in points]
        colors = [_family_color(point) for point in points]
        positions_array = np.asarray(positions, dtype=np.float32) if positions else np.empty((0, 2), dtype=np.float32)
        colors_array = np.asarray(colors, dtype=np.float32) if colors else np.empty((0, 4), dtype=np.float32)
        sizes_array = np.asarray(sizes, dtype=np.float32) if sizes else np.empty((0,), dtype=np.float32)
        _set_marker_geometry(
            markers,
            positions_array,
            face_color=colors_array if positions else (0.0, 0.0, 0.0, 0.0),
            edge_color=(0.035, 0.055, 0.075, 0.95) if positions else None,
            edge_width=0.8 if positions else 0.0,
            size=sizes_array if positions else 1.0,
        )
        selected_component_ids = set(selection.get("cluster_keys", ()))
        if selection.get("cluster_key"):
            selected_component_ids.add(selection["cluster_key"])
        selected_cell_id = selection.get("cell_id")
        _set_sphere_mesh(
            sphere_mesh,
            _sphere_mesh_entries(
                points,
                selected_cell_id=selected_cell_id,
                selected_component_ids=selected_component_ids,
            ),
        )
        kernel_source_segments, kernel_sources = _kernel_source_geometry(points)
        _set_line_geometry(kernel_source_links, kernel_source_segments)
        kernel_source_links.visible = filters["groups"] and bool(kernel_sources)
        _set_sphere_mesh(
            kernel_source_mesh,
            [
                (x, y, 0.0, 0.135, (0.82, 0.86, 0.90, 1.0))
                for _source_ref, _label, x, y in kernel_sources
            ],
        )
        kernel_source_mesh.visible = filters["groups"] and bool(kernel_sources)
        live_kernel_sources = set()
        for source_ref, label, x, y in kernel_sources:
            live_kernel_sources.add(source_ref)
            visual = kernel_source_labels.get(source_ref)
            label_pos = (x, y + 0.19, 0.18)
            if visual is None:
                visual = scene.visuals.Text(
                    label, pos=label_pos, color=(0.72, 0.90, 1.0, 0.98),
                    font_size=7, bold=True, anchor_x="center",
                    anchor_y="bottom", parent=view.scene,
                )
                kernel_source_labels[source_ref] = visual
            else:
                visual.text = label
                visual.pos = label_pos
            visual.visible = filters["groups"]
        for source_ref in tuple(kernel_source_labels):
            if source_ref not in live_kernel_sources:
                kernel_source_labels.pop(source_ref).parent = None
        _set_torus_mesh(
            instantiated_rings,
            [(point.x, point.y, 0.0, 0.36, 0.016,
              (0.36, 0.78, 1.0, 0.96), 0.28)
             for point in points],
        )
        working_points = tuple(
            point for point in points
            if point.lifecycle_state in {"running", "active", "busy", "executing"}
        )
        _set_torus_mesh(
            working_rings,
            [(point.x, point.y, 0.0, 0.44, 0.022,
              (1.0, 0.48, 0.12, 1.0), -0.48)
             for point in working_points],
        )
        load_ring_entries = _load_ring_geometry(points)
        _set_torus_mesh(load_rings, load_ring_entries)
        load_rings.visible = filters["metrics"] and bool(load_ring_entries)
        message_activity_entries = _message_activity_ring_geometry(
            points,
            tuple(_events_at_cursor()[-300:]),
            declaration_clock,
            phase_seconds=time.monotonic(),
            declared_positions=declaration_positions,
        )
        _set_torus_mesh(message_activity_rings, message_activity_entries)
        message_activity_rings.visible = (
            filters["groups"] and filters["cell_messages"]
            and bool(message_activity_entries)
        )
        selected_points = tuple(
            point for point in points
            if (
                point.cell_id == selected_cell_id
                if selected_cell_id is not None
                else point.component_id in selected_component_ids
            )
        )
        _set_torus_mesh(
            selected_rings,
            [(point.x, point.y, 0.0, 0.57, 0.024,
              (0.98, 1.0, 1.0, 1.0), 0.96)
             for point in selected_points],
        )
        selected_rings.visible = filters["groups"]

        ring_positions = _ring_geometry(clusters)
        ring_array = np.asarray(ring_positions, dtype=np.float32) if ring_positions else np.empty((0, 2), dtype=np.float32)
        _set_line_geometry(cluster_rings, ring_array)

        zone_segments, zone_anchors, zone_names = _zone_geometry(clusters)
        zone_array = np.asarray(zone_segments, dtype=np.float32) if zone_segments else np.empty((0, 2), dtype=np.float32)
        _set_line_geometry(zone_frames, zone_array)
        zone_frames.visible = (
            filters["groups"] and bool(zone_segments)
            and camera_focus["target"] is None
        )
        for zone_id, anchor in zone_anchors.items():
            label = f"{zone_names[zone_id]}  /  {sum(item.cell_count for item in clusters if item.zone_id == zone_id)} cellules"
            visual = zone_labels.get(zone_id)
            if visual is None:
                visual = scene.visuals.Text(
                    label, pos=anchor, color=(0.60, 0.78, 0.92, 0.95),
                    font_size=12, bold=True, anchor_x="left", anchor_y="bottom",
                    parent=view.scene,
                )
                zone_labels[zone_id] = visual
            else:
                visual.text = label
                visual.pos = anchor
            visual.visible = filters["groups"] and selection.get("cell_id") is None
        for zone_id in tuple(zone_labels):
            if zone_id not in zone_anchors:
                zone_labels.pop(zone_id).parent = None

        # A compact title remains beside every observed sphere, even when it
        # is not selected. Labels are keyed by stable cell identity.
        live_cell_ids = set()
        for point in points:
            live_cell_ids.add(point.cell_id)
            title = _component_sphere_label(point)
            label_visual = sphere_title_labels.get(point.cell_id)
            label_pos = (point.x, point.y + 0.38, 0.30)
            if label_visual is None:
                label_visual = scene.visuals.Text(
                    title, pos=label_pos, color=(0.92, 0.96, 1.0, 0.96),
                    font_size=8, bold=True, anchor_x="center", anchor_y="bottom",
                    parent=view.scene,
                )
                sphere_title_labels[point.cell_id] = label_visual
            else:
                label_visual.text = title
                label_visual.pos = label_pos
            label_visual.visible = filters["groups"]
        for cell_id in tuple(sphere_title_labels):
            if cell_id not in live_cell_ids:
                sphere_title_labels.pop(cell_id).parent = None

        selected_point = next(
            (point for point in points if point.cell_id == selection.get("cell_id")),
            None,
        )
        # The world-space hover label can otherwise remain above the fixed
        # inspection card after a click, making its title look duplicated.
        if selection.get("cell_id") is not None or selection.get("declaration_ref") is not None:
            hover_tooltip.text = ""
            hover_tooltip.visible = False
        if selected_point is not None:
            width, height = (float(value) for value in canvas.size)
            (
                popup_left, popup_top, popup_actual_width, popup_height,
                popup_wrap_width, popup_visible_lines,
            ) = _inspection_overlay_geometry(width, height)
            inspection_scroll_state["visible_lines"] = popup_visible_lines
            inspection_panel.center = (
                popup_left + popup_actual_width / 2.0,
                popup_top + popup_height / 2.0,
            )
            inspection_panel.width = popup_actual_width
            inspection_panel.height = popup_height
            inspection_hit_geometry.update(
                left=popup_left, right=popup_left + inspection_panel.width,
                top=popup_top, bottom=popup_top + popup_height,
                active=bool(filters["groups"] and camera_focus["phase"] >= 1.0),
            )
            activity = dict(selected_point.activity)
            display_name = str(
                activity.get("name") or activity.get("display_name")
                or selected_point.component_id or selected_point.cell_id
            )
            inspection_title.text = (
                f"{display_name[:42]}  ·  {selected_point.lifecycle_state.upper()}"
            )
            inspection_title.pos = (popup_left + 18.0, popup_top + 34.0)
            if inspection_scroll_state["owner"] != selected_point.cell_id:
                inspection_scroll_state["owner"] = selected_point.cell_id
                inspection_scroll_state["offset"] = 0
            inspection_scroll_state["source_lines"] = _inspection_lines(selected_point)
            inspection_scroll_state["lines"] = tuple(
                wrapped_line
                for line in inspection_scroll_state["source_lines"]
                for wrapped_line in textwrap.wrap(
                    line, width=popup_wrap_width, subsequent_indent="    ",
                    break_long_words=True, break_on_hyphens=False,
                )
            )
            maximum_scroll = max(
                0, len(inspection_scroll_state["lines"]) - inspection_scroll_state["visible_lines"]
            )
            inspection_scroll_state["offset"] = min(
                inspection_scroll_state["offset"], maximum_scroll,
            )
            offset = inspection_scroll_state["offset"]
            inspection_details.text = "\n".join(
                inspection_scroll_state["lines"][offset:offset + inspection_scroll_state["visible_lines"]]
            )
            inspection_details.pos = (popup_left + 18.0, popup_top + 94.0)
            _layout_inspection_scrollbar(
                popup_left, popup_top, inspection_panel.width, popup_height,
            )
            inspection_panel.visible = (
                filters["groups"] and camera_focus["phase"] >= 1.0
            )
            inspection_title.visible = inspection_panel.visible
            inspection_details.visible = inspection_panel.visible
        elif selection.get("cell_id") is not None:
            # Keep the last complete inspection snapshot when the selected
            # cell is briefly absent from a refreshed projection. Selection is
            # stable identity; a cache miss is not a user deselection.
            visible_after_zoom = bool(
                filters["groups"] and camera_focus["phase"] >= 1.0
            )
            inspection_panel.visible = visible_after_zoom
            inspection_title.visible = visible_after_zoom
            inspection_details.visible = visible_after_zoom
            has_overflow = (
                len(inspection_scroll_state["lines"])
                > inspection_scroll_state["visible_lines"]
            )
            inspection_scroll_track.visible = visible_after_zoom and has_overflow
            inspection_scroll_thumb.visible = visible_after_zoom and has_overflow
            inspection_hit_geometry["active"] = visible_after_zoom
        elif selection.get("declaration_ref"):
            selected_decl = next(
                (item for item in declaration_records
                 if item["ref"] == selection["declaration_ref"]),
                None,
            )
            if selected_decl is not None:
                width, height = (float(value) for value in canvas.size)
                (
                    popup_left, popup_top, popup_actual_width, popup_height,
                    popup_wrap_width, popup_visible_lines,
                ) = _inspection_overlay_geometry(width, height)
                inspection_scroll_state["visible_lines"] = popup_visible_lines
                inspection_panel.center = (
                    popup_left + popup_actual_width / 2.0,
                    popup_top + popup_height / 2.0,
                )
                inspection_panel.width = popup_actual_width
                inspection_panel.height = popup_height
                inspection_hit_geometry.update(
                    left=popup_left, right=popup_left + inspection_panel.width,
                    top=popup_top, bottom=popup_top + popup_height,
                    active=bool(filters["groups"] and camera_focus["phase"] >= 1.0),
                )
                inspection_title.text = selected_decl["name"]
                inspection_title.pos = (popup_left + 18.0, popup_top + 34.0)
                if inspection_scroll_state["owner"] != selected_decl["ref"]:
                    inspection_scroll_state["owner"] = selected_decl["ref"]
                    inspection_scroll_state["offset"] = 0
                inspection_scroll_state["source_lines"] = (
                    "TYPE · " + selected_decl["kind"],
                    "RÔLE · " + selected_decl["role"],
                    "RÉFÉRENCE · " + selected_decl["ref"],
                    "ÉTAT · déclaration architecturale, instance non confirmée",
                )
                inspection_scroll_state["lines"] = tuple(
                    wrapped_line
                    for line in inspection_scroll_state["source_lines"]
                    for wrapped_line in textwrap.wrap(
                        line, width=popup_wrap_width, subsequent_indent="    ",
                        break_long_words=True, break_on_hyphens=False,
                    )
                )
                inspection_scroll_state["offset"] = min(
                    inspection_scroll_state["offset"],
                    max(0, len(inspection_scroll_state["lines"]) - inspection_scroll_state["visible_lines"]),
                )
                offset = inspection_scroll_state["offset"]
                inspection_details.text = "\n".join(
                    inspection_scroll_state["lines"][offset:offset + inspection_scroll_state["visible_lines"]]
                )
                inspection_details.pos = (popup_left + 18.0, popup_top + 94.0)
                _layout_inspection_scrollbar(
                    popup_left, popup_top, inspection_panel.width, popup_height,
                )
                inspection_panel.visible = filters["groups"] and camera_focus["phase"] >= 1.0
                inspection_title.visible = inspection_panel.visible
                inspection_details.visible = inspection_panel.visible
            else:
                inspection_panel.visible = False
                inspection_title.visible = False
                inspection_details.visible = False
                inspection_scroll_track.visible = False
                inspection_scroll_thumb.visible = False
        else:
            inspection_panel.visible = False
            inspection_title.visible = False
            inspection_details.visible = False
            inspection_scroll_track.visible = False
            inspection_scroll_thumb.visible = False
            inspection_hit_geometry["active"] = False

        _update_component_menu(
            clusters, points,
            observed_refs=observed_refs,
            instantiated_refs=instantiated_refs,
            active_refs=active_refs,
        )

        visible_transport_events = tuple(
            item for item in _events_at_cursor()[-300:]
            if (
                (item.event_type == "CELL_MESSAGE" and filters["cell_messages"])
                or (item.event_type != "CELL_MESSAGE" and item.observation_kind != "git_exchange" and filters["other_events"])
                or (item.observation_kind == "git_exchange" and filters["git"])
            )
        )
        endpoint_cursor_time = (
            timeline_state["cursor"]
            if not timeline_state["live"] and timeline_state["cursor"] is not None
            else datetime.now(UTC)
        )
        active_endpoint_events = _active_transport_events(
            tuple(visible_transport_events), endpoint_cursor_time,
        )
        endpoint_positions = _transport_component_positions(active_endpoint_events, points, declaration_positions)
        known_components = {point.component_id for point in points if point.component_id}
        for item in declaration_records:
            known_components.add(item["ref"])
            known_components.add(item["ref"].removeprefix("component:"))
        endpoint_ids = [
            component_id for component_id in sorted(endpoint_positions)
            if component_id not in known_components
        ]
        endpoint_coords = [endpoint_positions[component_id] for component_id in endpoint_ids]
        _set_marker_geometry(
            transport_endpoint_markers, (),
            face_color=(0.0, 0.0, 0.0, 0.0),
        )
        _set_sphere_mesh(
            transport_endpoint_sphere_mesh,
            [
                (position[0], position[1], 0.0, 0.235, (0.82, 0.86, 0.90, 0.98))
                for position in endpoint_coords
            ],
        )
        transport_endpoint_sphere_mesh.visible = (
            filters["cell_messages"] or filters["other_events"] or filters["git"]
        )
        transport_endpoint_markers.visible = False
        for component_id, position in endpoint_positions.items():
            if component_id in known_components:
                continue
            endpoint_kind = (
                "handler observé" if component_id.startswith("handler:")
                else "composant participant" if component_id.startswith("component:")
                else "participant Scheduler" if component_id.startswith("scheduler:")
                else "participant externe"
            )
            label = f"{component_id} · {endpoint_kind}"
            visual = transport_endpoint_labels.get(component_id)
            if visual is None:
                visual = scene.visuals.Text(
                    label, pos=(position[0], position[1] + 0.35),
                    color=(0.45, 0.82, 1.0, 0.95), font_size=8,
                    anchor_x="center", anchor_y="bottom", parent=view.scene,
                )
                transport_endpoint_labels[component_id] = visual
            else:
                visual.text = label
                visual.pos = (position[0], position[1] + 0.35)
            visual.visible = (
                filters["cell_messages"] or filters["other_events"] or filters["git"]
            )
        active_endpoint_ids = set(endpoint_positions) - known_components
        for component_id in tuple(transport_endpoint_labels):
            if component_id not in active_endpoint_ids:
                transport_endpoint_labels.pop(component_id).parent = None

        # GitHub exchanges are external-work observations in this same
        # topology. Their recorded source/destination is rendered by the same
        # edge engine; there is no separate issue lane or parallel tunnel.
        ordinary_transport_events = tuple(
            item for item in visible_transport_events
            if (
                (item.observation_kind == "git_exchange" and filters["git"])
                or (
                    item.observation_kind != "git_exchange"
                    and (
                        (item.event_type == "CELL_MESSAGE" and filters["cell_messages"])
                        or (item.event_type != "CELL_MESSAGE" and filters["other_events"])
                    )
                )
            )
        )
        segments, _ = _transport_geometry(ordinary_transport_events, points, declaration_positions)
        links.visible = filters["cell_messages"] or filters["other_events"] or filters["git"]
        line_positions = np.asarray(segments, dtype=np.float32) if segments else np.empty((0, 2), dtype=np.float32)
        _set_line_geometry(tube_glow, line_positions)
        tube_glow.visible = filters["cell_messages"] or filters["other_events"] or filters["git"]
        _set_line_geometry(links, line_positions)
        relation_positions = _relationship_geometry(points) if filters["relations"] else []
        virtual_positions = _relationship_geometry(points, virtual_only=True) if filters["relations"] else []
        (
            architecture_dependency_positions,
            architecture_handler_positions,
            controlproxy_route_positions,
        ) = (
            _architecture_relationship_geometry(declaration_positions, points)
            if filters["relations"] else ([], [], [])
        )
        relations.visible = filters["relations"]
        virtual_links.visible = filters["relations"]
        architecture_dependencies.visible = filters["relations"]
        architecture_handler_routes.visible = filters["relations"]
        controlproxy_integration_routes.visible = filters["relations"]
        # Process cells now live in the same topology and are selectable like
        # every other observed cell. Their explicit bindings are rendered by
        # the shared relationship layer, not by a duplicate satellite layer.
        _set_line_geometry(process_satellite_links, ())
        _set_marker_geometry(
            process_satellite_markers, (),
            face_color=(0.0, 0.0, 0.0, 0.0),
        )
        git_events = tuple(
            message for message in _events_at_cursor()
            if message.observation_kind == "git_exchange" and message.stage
        )
        # Git issue/cycle metadata remains in the inspection/history panel;
        # it is not materialized as a second node-and-tunnel network.
        git_links.visible = False
        git_active_links.visible = False
        git_zone_frames.visible = False
        git_issue_markers.visible = False
        git_zone_label.visible = False
        for visual in git_issue_labels.values():
            visual.visible = False
        virtual_array = np.asarray(virtual_positions, dtype=np.float32) if virtual_positions else np.empty((0, 2), dtype=np.float32)
        _set_line_geometry(virtual_links, virtual_array)
        relation_array = np.asarray(relation_positions, dtype=np.float32) if relation_positions else np.empty((0, 2), dtype=np.float32)
        _set_line_geometry(relations, relation_array)
        dependency_array = (
            np.asarray(architecture_dependency_positions, dtype=np.float32)
            if architecture_dependency_positions else np.empty((0, 2), dtype=np.float32)
        )
        handler_array = (
            np.asarray(architecture_handler_positions, dtype=np.float32)
            if architecture_handler_positions else np.empty((0, 2), dtype=np.float32)
        )
        _set_line_geometry(architecture_dependencies, dependency_array)
        _set_line_geometry(architecture_handler_routes, handler_array)
        controlproxy_array = (
            np.asarray(controlproxy_route_positions, dtype=np.float32)
            if controlproxy_route_positions else np.empty((0, 2), dtype=np.float32)
        )
        _set_line_geometry(controlproxy_integration_routes, controlproxy_array)

        zone_counts: dict[str, int] = {}
        for cluster in clusters:
            zone_counts[cluster.zone_label] = zone_counts.get(cluster.zone_label, 0) + cluster.cell_count
        communication_counts = Counter(
            (message.source, message.destination, message.event_type)
            for message in visible_transport_events
            if message.observation_kind != "git_exchange"
        )
        participant_count = len({
            endpoint
            for message in visible_transport_events
            for endpoint in (message.source, message.destination)
            if endpoint and endpoint not in {"*", "all", "broadcast"}
        })
        detail_lines = [
            f"EVENTBUS  /  {len(visible_transport_events)} événements récents · {participant_count} participants observés",
            "COMMUNICATIONS  /  source → destination · type · occurrences",
        ]
        for (source, destination, event_type), count in communication_counts.most_common(7):
            detail_lines.append(
                f"  {source[:22]} → {destination[:22]} · {event_type[:16]} · {count}"
            )
        if git_events:
            detail_lines.append("ÉCHANGES GIT  /  issue · cycle · étape")
            for item in git_events[-12:]:
                detail_lines.append(
                    f"  #{item.issue_number or '?'} · cycle {item.cycle_ordinal or '?'} · "
                    f"{item.stage} · {item.repository or 'dépôt inconnu'}"
                )
        detail_lines.extend([
            "ZONES  /  " + "  |  ".join(f"{name}: {count}" for name, count in sorted(zone_counts.items())),
            "GROUPES  /  cellules par composant ou hôte",
        ])
        for cluster in sorted(clusters, key=lambda item: (-item.cell_count, item.label))[:10]:
            activity = ", ".join(cluster.activity_types[:3]) or "activité non précisée"
            detail_lines.append(
                f"  {cluster.label[:30]}  |  {cluster.cell_count:>4} cellules  |  {activity[:28]}"
            )
        detail_lines.append("CELLULES  /  échantillon des états observés")
        for point in sorted(
            points,
            key=lambda item: (
                item.status not in {"degraded", "stale", "late", "failed", "error"},
                -item.size,
            ),
        )[:12]:
            detail_lines.append(_cell_description(point))
        detail.text = "\n".join(detail_lines) if filters["metrics"] else ""

        selected_ref = selection.get("declaration_ref")
        selected_declaration = next(
            (item for item in declaration_records if item["ref"] == selected_ref),
            None,
        )
        selected_cluster = next(
            (item for item in clusters if item.key == selection["cluster_key"]),
            None,
        )
        if selected_declaration is not None:
            selected_lines = [
                f"ARCHITECTURE  /  {selected_declaration['name']}",
                f"Référence : {selected_ref}",
                f"Rôle : {selected_declaration['role']}",
                f"État : {'EN TRAVAIL' if selected_ref in active_refs else 'INSTANCIÉ' if selected_ref in instantiated_refs else 'DÉCLARÉ'}",
            ]
            selected_lines.append("RELATIONS OBSERVÉES")
            selected_lines.append(
                "  Les liaisons sont dessinées depuis les interactions explicites "
                "et les messages réellement journalisés."
            )
            recent_messages = [
                event for event in _events_at_cursor()[-1000:]
                if event.observation_kind != "git_exchange"
                and selected_ref in {event.source, event.destination, *event.component_refs}
            ][-8:]
            selected_lines.append("COMMUNICATIONS EVENTBUS RÉELLES")
            if recent_messages:
                selected_lines.extend(
                    f"  {event.event_type} · {event.source} → {event.destination} · {event.observed_at}"
                    for event in recent_messages
                )
            else:
                selected_lines.append("  Aucun échange observé pour ce composant à cet instant")
            selected_detail.text = "\n".join(selected_lines)
        elif selected_cluster is None:
            selected_detail.text = "CLIQUEZ SUR UN GROUPE OU UNE SPHÈRE D'ARCHITECTURE"
        else:
            selected_lines = [
                f"COMPOSANT  /  {selected_cluster.label}",
                f"Référence : {selected_cluster.key}",
                f"Rôle : {selected_cluster.role or 'non publié'}",
                f"Description : {selected_cluster.description or 'non publiée'}",
                f"Zone : {selected_cluster.zone_label}",
                f"{selected_cluster.cell_count} cellules · {selected_cluster.degraded_count} états à vérifier",
                "Cellules :",
            ]
            capabilities = sorted({value for member in selected_cluster.points for value in member.capabilities})
            needs = sorted({value for member in selected_cluster.points for value in member.needs})
            if capabilities:
                selected_lines.append("Capacités : " + ", ".join(capabilities[:8]))
            if needs:
                selected_lines.append("Besoins déclarés : " + ", ".join(needs[:8]))
            for member in selected_cluster.points[:18]:
                activity_name = str(
                    member.activity.get("name")
                    or member.activity.get("model")
                    or member.activity_type
                    or "activité inconnue"
                )
                pid = member.activity.get("pid")
                suffix = f" · PID {pid}" if pid is not None else ""
                selected_lines.append(
                    f"  {activity_name[:28]}{suffix} · {member.status} · {member.cell_id[-22:]}"
                )
            if len(selected_cluster.points) > 18:
                selected_lines.append(f"  … {len(selected_cluster.points) - 18} autres cellules")
            selected_detail.text = "\n".join(selected_lines)

        nonlocal camera_fitted
        if not camera_fitted and (points or endpoint_positions or declaration_positions):
            xs = [point.x for point in points]
            ys = [point.y for point in points]
            xs.extend(coord[0] for coord in zone_segments)
            ys.extend(coord[1] for coord in zone_segments)
            xs.extend(position[0] for component, position in endpoint_positions.items() if component not in known_components)
            ys.extend(position[1] for component, position in endpoint_positions.items() if component not in known_components)
            xs.extend(position[0] for position in declaration_positions.values())
            ys.extend(position[1] for position in declaration_positions.values())
            ys.extend(45.0 for _ in declaration_group_labels)
            xs.append(18.0)
            ys.append(16.4)
            margin = 1.15
            x_min, x_max = min(xs) - margin, max(xs) + margin
            y_min, y_max = min(ys) - margin, max(ys) + margin
            fitted_x_max = x_max + 10.0
            camera_mode["saved_range"] = (x_min, fitted_x_max, y_min, y_max)
            if isinstance(view.camera, scene.cameras.TurntableCamera):
                center_x = (x_min + fitted_x_max) * 0.5
                center_y = (y_min + y_max) * 0.5
                half_width = (fitted_x_max - x_min) * 0.5
                half_height = (y_max - y_min) * 0.5
                width, height = canvas.size
                aspect = max(0.1, float(width) / max(1.0, float(height)))
                half_vertical = max(half_height, half_width / aspect)
                distance = half_vertical / math.tan(math.radians(float(view.camera.fov)) * 0.5) * 1.22
                view.camera.center = (center_x, center_y, 0.0)
                view.camera.distance = max(8.0, distance)
                camera_focus["global_center"] = (center_x, center_y, 0.0)
                camera_focus["global_distance"] = float(view.camera.distance)
                camera_focus["global_azimuth"] = float(view.camera.azimuth)
                camera_focus["global_elevation"] = float(view.camera.elevation)
            else:
                view.camera.set_range(x=(x_min, fitted_x_max), y=(y_min, y_max))
            camera_fitted = True
        else:
            x_min, x_max, y_min, y_max = _camera_bounds()
        bounds = _time_bounds()
        # Hide camera-space controls; all interaction now uses the fixed overlay.
        for visual in (*playback_visuals, *filter_visuals):
            visual.visible = False
        timeline_label.visible = False
        timeline_line.visible = False
        timeline_knob.visible = False
        if bounds is not None:
            for visual in (*playback_visuals, *filter_visuals):
                visual.visible = True
            timeline_label.visible = True
            first_time, last_time = bounds
            cursor_time = last_time if timeline_state["live"] else (timeline_state["cursor"] or first_time)
            span = max(0.001, (last_time - first_time).total_seconds())
            left_x, right_x = x_min + 0.55, x_max - 10.40
            if right_x <= left_x:
                left_x, right_x = x_min, x_max
            timeline_y = y_min + 0.40
            _set_line_geometry(timeline_line, ((left_x, timeline_y), (right_x, timeline_y)))
            fraction = min(1.0, max(0.0, (cursor_time - first_time).total_seconds() / span))
            knob_x = left_x + (right_x - left_x) * fraction
            _set_marker_geometry(
                timeline_knob, ((knob_x, timeline_y),),
                face_color=(0.98, 0.74, 0.30, 1.0),
                edge_color=(0.08, 0.12, 0.16, 1.0), size=13.0, edge_width=1.0,
            )
            mode = "LIVE" if timeline_state["live"] else ("LECTURE" if timeline_state["playing"] else "PAUSE")
            timeline_label.text = (
                f"TEMPS / {mode} · {cursor_time.astimezone().strftime('%Y-%m-%d %H:%M:%S')}"
            )
            timeline_label.pos = (left_x, timeline_y + 0.20)
            playback_y = y_min + 1.45
            filter_y = y_min + 0.95
            for index, (control, visual) in enumerate(zip(playback_controls, playback_visuals)):
                visual.pos = (left_x + (right_x - left_x) * (index + 0.5) / len(playback_controls), playback_y)
                if control["action"] == "toggle":
                    visual.text = "Ⅱ" if timeline_state["playing"] else "▶"
                elif control["action"] == "speed":
                    visual.text = f"x{timeline_state['speed']:g}"
                visual.color = (0.98, 0.78, 0.34, 1.0) if control["action"] == "live" and timeline_state["live"] else (0.88, 0.93, 0.98, 1.0)
            for index, (control, visual) in enumerate(zip(filter_controls, filter_visuals)):
                visual.pos = (left_x + (right_x - left_x) * (index + 0.5) / len(filter_controls), filter_y)
                enabled = filters[control["action"]]
                visual.text = f"[x] {control['label']}" if enabled else f"[ ] {control['label']}"
                visual.color = (0.45, 0.88, 0.68, 1.0) if enabled else (0.58, 0.64, 0.70, 0.82)

            canvas_width, canvas_height = (float(value) for value in canvas.size)
            panel_gap = 12.0
            panel_margin = 12.0
            left_panel_x = min(314.0, max(12.0, canvas_width * 0.25))
            right_panel_width = min(420.0, max(300.0, canvas_width * 0.38))
            left_panel_width = min(460.0, max(330.0, canvas_width - left_panel_x - right_panel_width - 3 * panel_gap))
            panel_y = canvas_height - 12.0 - 47.0
            controls_panel.center = (left_panel_x + left_panel_width / 2.0, panel_y)
            controls_panel.width = left_panel_width
            controls_panel.height = 94.0
            timeline_left = max(left_panel_x + left_panel_width + panel_gap, canvas_width - right_panel_width - panel_margin)
            timeline_right = canvas_width - panel_margin
            timeline_panel.center = ((timeline_left + timeline_right) / 2.0, panel_y)
            timeline_panel.width = max(280.0, timeline_right - timeline_left)
            timeline_panel.height = 94.0
            overlay_control_geometry.update(
                timeline_card_left=timeline_left, timeline_card_right=timeline_right,
                timeline_card_top=canvas_height - 12.0 - 94.0,
                timeline_card_bottom=canvas_height - 12.0,
            )
            controls_heading.pos = (left_panel_x + 12.0, canvas_height - 12.0 - 80.0)
            timeline_heading.pos = (timeline_left + 12.0, canvas_height - 12.0 - 80.0)
            playback_row_y = canvas_height - 12.0 - 24.0
            filter_row_y = canvas_height - 12.0 - 48.0
            for index, (control, visual) in enumerate(zip(playback_controls, overlay_playback_visuals)):
                visual.pos = (
                    left_panel_x + 12.0 + (left_panel_width - 24.0) * (index + 0.5) / len(playback_controls),
                    playback_row_y,
                )
                if control["action"] == "toggle":
                    visual.text = "Ⅱ" if timeline_state["playing"] else "▶"
                elif control["action"] == "speed":
                    visual.text = f"x{timeline_state['speed']:g}"
                visual.color = (0.98, 0.78, 0.34, 1.0) if control["action"] == "live" and timeline_state["live"] else (0.90, 0.96, 1.0, 1.0)
            for index, (control, visual) in enumerate(zip(filter_controls, overlay_filter_visuals)):
                visual.pos = (
                    left_panel_x + 12.0 + (left_panel_width - 24.0) * (index + 0.5) / len(filter_controls),
                    filter_row_y,
                )
                enabled = filters[control["action"]]
                visual.text = f"[x] {control['label']}" if enabled else f"[ ] {control['label']}"
                visual.color = (0.45, 0.88, 0.68, 1.0) if enabled else (0.65, 0.74, 0.82, 0.92)
            overlay_timeline_left = timeline_left + 16.0
            overlay_timeline_right = timeline_right - 16.0
            overlay_timeline_y = canvas_height - 12.0 - 48.0
            overlay_timeline_label.pos = (overlay_timeline_left, canvas_height - 12.0 - 24.0)
            overlay_timeline_label.text = (
                f"{mode}  ·  {cursor_time.astimezone().strftime('%d/%m/%Y  %H:%M:%S')}"
            )
            overlay_timeline_line.set_data(
                pos=np.asarray(((overlay_timeline_left, overlay_timeline_y),
                                (overlay_timeline_right, overlay_timeline_y)), dtype=np.float32)
            )
            overlay_knob_x = overlay_timeline_left + (overlay_timeline_right - overlay_timeline_left) * fraction
            _set_marker_geometry(
                overlay_timeline_knob, ((overlay_knob_x, overlay_timeline_y),),
                face_color=(0.98, 0.74, 0.30, 1.0),
                edge_color=(0.08, 0.12, 0.16, 1.0), size=13.0, edge_width=1.0,
            )
            overlay_control_geometry.update(
                left=left_panel_x, right=left_panel_x + left_panel_width,
                top=canvas_height - 12.0 - 94.0, bottom=canvas_height - 12.0,
                timeline_left=overlay_timeline_left, timeline_right=overlay_timeline_right,
                timeline_y=overlay_timeline_y, playback_y=playback_row_y,
                filter_y=filter_row_y, active=True,
            )
            for visual in (*overlay_playback_visuals, *overlay_filter_visuals):
                visual.visible = True
            controls_panel.visible = True
            timeline_panel.visible = True
            controls_heading.visible = True
            timeline_heading.visible = True
            overlay_timeline_label.visible = True
            overlay_timeline_line.visible = True
            overlay_timeline_knob.visible = True
        else:
            _set_line_geometry(timeline_line, ())
            _set_marker_geometry(timeline_knob, (), face_color=(0, 0, 0, 0))
            timeline_label.text = "TEMPS / aucun horodatage disponible"
            for visual in (*playback_visuals, *filter_visuals, *overlay_playback_visuals, *overlay_filter_visuals):
                visual.visible = False
            for visual in (controls_panel, timeline_panel, controls_heading, timeline_heading,
                           overlay_timeline_label, overlay_timeline_line, overlay_timeline_knob):
                visual.visible = False
            overlay_control_geometry["active"] = False
        # Keep the information layer anchored to the visible upper-left corner
        # even when the spatial layout expands as new component groups appear.
        # Remove floating diagnostic/reference HUD text from the scene.
        status.visible = False
        detail.visible = False
        selected_detail.visible = False
        declaration_title.visible = False
        git_zone_label.visible = False
        panel_left = x_max - 9.35
        panel_top = y_max - 0.65
        history_title.pos = (panel_left, panel_top)
        history_title.visible = selection.get("cell_id") is None
        # No rectangular frame behind the message history: keep the scene
        # unobstructed and let spacing/typography define the list.
        _set_line_geometry(history_panel_frame, ())
        history_panel_frame.visible = False
        recent_history = sorted(
            _events_at_cursor(),
            key=lambda item: item.timestamp_ns,
            reverse=True,
        )[:14]
        while len(history_row_visuals) < len(recent_history):
            history_row_visuals.append(scene.visuals.Text(
                "", pos=(0.0, 0.0), color=(0.72, 0.84, 0.92, 0.95),
                font_size=8, anchor_x="left", anchor_y="top", parent=view.scene,
            ))
        row_hits = []
        for index, item in enumerate(recent_history):
            row_y = panel_top - 0.48 - index * 0.40
            event_clock = _journal_datetime(item.observed_at)
            clock_label = event_clock.astimezone().strftime("%H:%M:%S") if event_clock else "--:--:--"
            destination = "diffusion" if item.destination in {"*", "all", "broadcast"} else item.destination
            visual = history_row_visuals[index]
            visual.text = f"{clock_label}  {item.event_type[:13]}  {item.source[-18:]} → {destination[-18:]}"
            visual.pos = (panel_left, row_y)
            visual.color = (0.46, 0.90, 1.0, 1.0) if index == 0 else (0.72, 0.84, 0.92, 0.92)
            visual.visible = selection.get("cell_id") is None
            row_hits.append((row_y, item))
        for visual in history_row_visuals[len(recent_history):]:
            visual.visible = False
        history_panel_geometry.update(left=panel_left, right=x_max - 0.25, rows=row_hits)
        canvas.update()
        if profile_enabled:
            _profile_add("redraw", time.perf_counter() - profile_started)
            profile_window["redraw_calls"] += 1

    def poll_tail(event: object | None = None) -> None:
        nonlocal offset, transport_offset
        if not tail:
            return
        cell_result = tail_cell_snapshot_jsonl(journal, offset=offset, max_lines=2048)
        offset = cell_result.next_offset
        for snapshot in cell_result.snapshots:
            if _is_process_record(snapshot):
                process_history.append(snapshot)
                if timeline_state["live"]:
                    process_latest[snapshot.cell_id] = snapshot
            else:
                history.append(snapshot)
                if timeline_state["live"]:
                    latest[snapshot.cell_id] = snapshot
        if len(history) > history_limit:
            del history[:-history_limit]
        if len(process_history) > history_limit:
            del process_history[:-history_limit]

        transport_result = read_cell_transport_jsonl(
            transport_path, offset=transport_offset, max_lines=4096
        )
        transport_offset = transport_result.next_offset
        transport_events.extend(transport_result.events)
        if len(transport_events) > 5000:
            del transport_events[:-5000]
        if timeline_state["live"]:
            _rebuild_at_cursor()
        redraw()

    def animate(event: object | None = None) -> None:
        profile_started = time.perf_counter() if profile_enabled else 0.0
        phase_started = profile_started
        bounds = _time_bounds()
        if profile_enabled:
            _profile_add("time_bounds", time.perf_counter() - phase_started)
        cursor_time = (
            timeline_state["cursor"]
            if not timeline_state["live"] and timeline_state["cursor"] is not None
            else datetime.now(UTC)
        )
        if timeline_state["playing"] and not timeline_state["live"] and bounds is not None:
            cursor = timeline_state["cursor"] or bounds[0]
            stop_at = timeline_state.get("playback_stop")
            playback_limit = stop_at if stop_at is not None else bounds[1]
            cursor = min(playback_limit, cursor + timedelta(seconds=1.0 / 30.0 * timeline_state["speed"]))
            timeline_state["cursor"] = cursor
            if cursor >= playback_limit:
                timeline_state["playing"] = False
                timeline_state["playback_stop"] = None
            _rebuild_at_cursor()
            redraw()
        # Camera motion is event-driven: while the user is in the global view,
        # never overwrite manual orbit/pan/zoom with a stale remembered pose.
        now_mono = time.monotonic()
        camera = view.camera
        if camera_mode["value"] == "3d" and isinstance(camera, scene.cameras.TurntableCamera):
            focus = camera_focus["target"]
            if camera_focus["phase"] < 1.0:
                dt_camera = min(0.10, max(0.0, now_mono - camera_focus["last_tick"]))
                camera_focus["last_tick"] = now_mono
                camera_focus["phase"] = min(1.0, camera_focus["phase"] + dt_camera / 1.15)
                blend = camera_focus["phase"] * camera_focus["phase"] * (3.0 - 2.0 * camera_focus["phase"])
                start = camera_focus["transition_start"] or _camera_pose(camera)
                end = camera_focus["transition_end"] or start
                start_center, start_distance, start_elevation, start_azimuth = start
                end_center, end_distance, end_elevation, end_azimuth = end
                camera.center = (
                    start_center[0] + (end_center[0] - start_center[0]) * blend,
                    start_center[1] + (end_center[1] - start_center[1]) * blend,
                    start_center[2] + (end_center[2] - start_center[2]) * blend,
                )
                camera.distance = start_distance + (end_distance - start_distance) * blend
                camera.elevation = start_elevation + (end_elevation - start_elevation) * blend
                azimuth_delta = ((end_azimuth - start_azimuth + 180.0) % 360.0) - 180.0
                camera.azimuth = start_azimuth + azimuth_delta * blend
                if camera_focus["phase"] >= 1.0:
                    camera_focus["transition_start"] = None
                    camera_focus["transition_end"] = None
                    if focus is None:
                        camera_focus["return_pose"] = None
            elif focus is not None:
                # Rotation starts only after the camera has arrived at its target.
                camera.azimuth = (float(camera.azimuth) + 13.0 / 30.0) % 360.0
        # Keep the screen-space inspection label attached to the sphere while
        # the camera orbits, zooms, or transitions; its text never lies on a
        # world-space plane.
        selected_id = selection.get("cell_id")
        selected_point = next(
            (item for item in render_cache.get("points", ()) if item.cell_id == selected_id),
            None,
        ) if selected_id is not None else None
        if selected_id is not None and selected_point is not None:
            width, height = canvas.size
            (
                popup_left, popup_top, popup_actual_width, popup_height,
                popup_wrap_width, popup_visible_lines,
            ) = _inspection_overlay_geometry(float(width), float(height))
            inspection_scroll_state["visible_lines"] = popup_visible_lines
            inspection_scroll_state["lines"] = tuple(
                wrapped_line
                for line in inspection_scroll_state["source_lines"]
                for wrapped_line in textwrap.wrap(
                    line, width=popup_wrap_width, subsequent_indent="    ",
                    break_long_words=True, break_on_hyphens=False,
                )
            )
            maximum_scroll = max(
                0,
                len(inspection_scroll_state["lines"]) - popup_visible_lines,
            )
            inspection_scroll_state["offset"] = min(
                inspection_scroll_state["offset"], maximum_scroll,
            )
            offset = inspection_scroll_state["offset"]
            inspection_details.text = "\n".join(
                inspection_scroll_state["lines"][offset:offset + popup_visible_lines]
            )
            inspection_panel.width = popup_actual_width
            inspection_panel.height = popup_height
            inspection_panel.center = (
                popup_left + popup_actual_width / 2.0,
                popup_top + popup_height / 2.0,
            )
            inspection_hit_geometry.update(
                left=popup_left, right=popup_left + popup_actual_width,
                top=popup_top, bottom=popup_top + popup_height,
                active=bool(filters["groups"] and camera_focus["phase"] >= 1.0),
            )
            inspection_title.pos = (popup_left + 18.0, popup_top + 34.0)
            inspection_details.pos = (popup_left + 18.0, popup_top + 94.0)
            _layout_inspection_scrollbar(
                popup_left, popup_top, popup_actual_width, popup_height,
            )
            visible_after_zoom = camera_focus["phase"] >= 1.0
            inspection_panel.visible = visible_after_zoom
            inspection_title.visible = visible_after_zoom
            inspection_details.visible = visible_after_zoom
        elif selected_id is not None:
            # The selected point is temporarily absent from the projection:
            # preserve the last panel geometry, text, and scroll position.
            visible_after_zoom = bool(
                filters["groups"] and camera_focus["phase"] >= 1.0
            )
            inspection_panel.visible = visible_after_zoom
            inspection_title.visible = visible_after_zoom
            inspection_details.visible = visible_after_zoom
            has_overflow = (
                len(inspection_scroll_state["lines"])
                > inspection_scroll_state["visible_lines"]
            )
            inspection_scroll_track.visible = visible_after_zoom and has_overflow
            inspection_scroll_thumb.visible = visible_after_zoom and has_overflow
            inspection_hit_geometry["active"] = visible_after_zoom
        elif selection.get("declaration_ref"):
            width, height = canvas.size
            (
                popup_left, popup_top, popup_actual_width, popup_height,
                _popup_wrap_width, popup_visible_lines,
            ) = _inspection_overlay_geometry(float(width), float(height))
            inspection_scroll_state["visible_lines"] = popup_visible_lines
            inspection_scroll_state["lines"] = tuple(
                wrapped_line
                for line in inspection_scroll_state["source_lines"]
                for wrapped_line in textwrap.wrap(
                    line, width=_popup_wrap_width, subsequent_indent="    ",
                    break_long_words=True, break_on_hyphens=False,
                )
            )
            maximum_scroll = max(
                0,
                len(inspection_scroll_state["lines"]) - popup_visible_lines,
            )
            inspection_scroll_state["offset"] = min(
                inspection_scroll_state["offset"], maximum_scroll,
            )
            offset = inspection_scroll_state["offset"]
            inspection_details.text = "\n".join(
                inspection_scroll_state["lines"][offset:offset + popup_visible_lines]
            )
            inspection_panel.width = popup_actual_width
            inspection_panel.height = popup_height
            inspection_panel.center = (
                popup_left + popup_actual_width / 2.0,
                popup_top + popup_height / 2.0,
            )
            inspection_hit_geometry.update(
                left=popup_left, right=popup_left + popup_actual_width,
                top=popup_top, bottom=popup_top + popup_height,
            )
            inspection_title.pos = (popup_left + 18.0, popup_top + 34.0)
            inspection_details.pos = (popup_left + 18.0, popup_top + 94.0)
            _layout_inspection_scrollbar(
                popup_left, popup_top, popup_actual_width, popup_height,
            )
            visible_after_zoom = bool(
                filters["groups"] and camera_focus["phase"] >= 1.0
            )
            inspection_panel.visible = visible_after_zoom
            inspection_title.visible = visible_after_zoom
            inspection_details.visible = visible_after_zoom
            inspection_scroll_track.visible = (
                visible_after_zoom
                and len(inspection_scroll_state["lines"])
                > inspection_scroll_state["visible_lines"]
            )
            inspection_scroll_thumb.visible = inspection_scroll_track.visible
            inspection_hit_geometry["active"] = visible_after_zoom
        else:
            inspection_panel.visible = False
            inspection_title.visible = False
            inspection_details.visible = False
            inspection_scroll_track.visible = False
            inspection_scroll_thumb.visible = False
            inspection_hit_geometry["active"] = False
        phase_started = time.perf_counter() if profile_enabled else 0.0
        points = current_points()
        recent_events = _events_at_cursor()[-300:]
        if profile_enabled:
            _profile_add("event_window", time.perf_counter() - phase_started)
            profile_window["points"] = len(points)
            profile_window["events"] = len(recent_events)
        phase_started = time.perf_counter() if profile_enabled else 0.0
        # Agitation is derived from actual EventBus activity around each
        # component, not from CPU/RAM counters or an invented load metric.
        activity_counts: Counter[str] = Counter()
        for observed in recent_events:
            if observed.observation_kind == "git_exchange":
                continue
            observed_at = _journal_datetime(observed.observed_at)
            if observed_at is None:
                continue
            age_seconds = (cursor_time - observed_at).total_seconds()
            if 0.0 <= age_seconds <= 3.0:
                activity_counts[observed.source] += 1
                if observed.destination not in {"*", "all", "broadcast"}:
                    activity_counts[observed.destination] += 1
        # The amber ring follows explicit active lifecycle states and recent
        # real EventBus participation; it is not inferred from CPU/RAM metrics.
        working_points = tuple(
            point for point in points
            if point.lifecycle_state in {"running", "active", "busy", "executing"}
            or activity_counts.get(point.component_id, 0) > 0
        )
        if profile_enabled:
            _profile_add("activity_aggregation", time.perf_counter() - phase_started)
        # A stable amber torus communicates activity without rebuilding
        # vertices each frame just to pulse its radius or colour.
        _set_torus_mesh(
            working_rings,
            [(point.x, point.y, 0.0, 0.44, 0.022,
              (1.0, 0.54, 0.14, 0.94), -0.48)
             for point in working_points],
        )
        python_execution_entries = _python_execution_ring_geometry(
            points,
            tuple(render_cache.get("clusters", ())),
            cursor_time,
            phase_seconds=time.monotonic(),
            declared_positions=declaration_positions,
        )
        _set_torus_mesh(python_execution_rings, python_execution_entries)
        python_execution_rings.visible = (
            filters["groups"] and filters["other_events"]
            and bool(python_execution_entries)
        )
        non_git_events = tuple(
            item for item in recent_events if item.observation_kind != "git_exchange"
        )
        phase_started = time.perf_counter() if profile_enabled else 0.0
        _, paths = _transport_geometry(non_git_events, points, declaration_positions)
        if profile_enabled:
            _profile_add("transport_geometry", time.perf_counter() - phase_started)
        phase_started = time.perf_counter() if profile_enabled else 0.0
        bounds = _time_bounds()
        cursor_time = (
            timeline_state["cursor"]
            if not timeline_state["live"] and timeline_state["cursor"] is not None
            else datetime.now(UTC)
        )
        event_times = {item.timestamp_ns: _journal_datetime(item.observed_at) for item in recent_events}
        particle_positions: list[tuple[float, float]] = []
        particle_3d_positions: list[tuple[float, float, float]] = []
        particle_3d_sizes: list[float] = []
        particle_3d_colors: list[tuple[float, float, float, float]] = []
        beam_3d_paths: list[list[tuple[float, float, float]]] = []
        def _beam_height(x1: float, y1: float, x2: float, y2: float) -> float:
            # Stable, endpoint-derived depth separates crossings without
            # altering the authoritative 2-D cellular layout.
            token = f"{x1:.3f}:{y1:.3f}:{x2:.3f}:{y2:.3f}"
            value = sum((index + 1) * ord(char) for index, char in enumerate(token))
            return 0.65 + (value % 125) / 100.0
        particle_sizes: list[float] = []
        particle_colors: list[tuple[float, float, float, float]] = []
        duration_seconds = 2.4
        for x1, y1, x2, y2, timestamp_ns in paths:
            event_time = event_times.get(timestamp_ns)
            if event_time is None:
                continue
            elapsed = (cursor_time - event_time).total_seconds()
            if elapsed < 0 or elapsed > duration_seconds:
                continue
            phase = min(1.66, max(0.0, elapsed / duration_seconds * 1.66))
            height = _beam_height(x1, y1, x2, y2)
            for packet in range(4):
                progress = phase - packet * 0.22
                if not 0.0 <= progress <= 1.0:
                    continue
                px = x1 + (x2 - x1) * progress
                py = y1 + (y2 - y1) * progress
                particle_positions.append((px, py))
                particle_3d_positions.append((px, py, height * math.sin(math.pi * progress)))
                particle_3d_sizes.append(12.0 if packet == 0 else 8.0)
                particle_3d_colors.append((0.46, 0.94, 1.0, 1.0 if packet == 0 else 0.62))
                particle_sizes.append(9.0 if packet == 0 else 6.0)
                particle_colors.append((0.48, 0.94, 1.0, 1.0 if packet == 0 else 0.62))

        git_component_positions = _transport_component_positions(recent_events, points, declaration_positions)
        for message in recent_events:
            if message.observation_kind != "git_exchange" or not message.issue_number:
                continue
            source = git_component_positions.get(message.source)
            destination = git_component_positions.get(message.destination)
            if source is None or destination is None or source == destination:
                continue
            message_time = _journal_datetime(message.observed_at)
            if message_time is None:
                continue
            elapsed = (cursor_time - message_time).total_seconds()
            if elapsed < 0 or elapsed > 2.4:
                continue
            git_phase = min(1.66, max(0.0, elapsed / 2.4 * 1.66))
            git_height = _beam_height(*source, *destination) * 1.25
            for packet in range(4):
                progress = git_phase - packet * 0.22
                if not 0.0 <= progress <= 1.0:
                    continue
                gx = source[0] + (destination[0] - source[0]) * progress
                gy = source[1] + (destination[1] - source[1]) * progress
                particle_positions.append((gx, gy))
                particle_3d_positions.append((gx, gy, git_height * math.sin(math.pi * progress)))
                particle_3d_sizes.append(13.0 if packet == 0 else 8.0)
                particle_3d_colors.append((1.0, 0.56, 0.20, 1.0 if packet == 0 else 0.64))
                particle_sizes.append(10.0 if packet == 0 else 6.0)
                particle_colors.append((1.0, 0.50, 0.16, 1.0 if packet == 0 else 0.64))

        # Curved 3-D beams are a separate render layer, so the 2-D map and
        # its existing playback controls retain their exact geometry.
        for x1, y1, x2, y2, timestamp_ns in paths:
            event_time = event_times.get(timestamp_ns)
            if event_time is None:
                continue
            beam_age = (cursor_time - event_time).total_seconds()
            if beam_age < 0.0 or beam_age > duration_seconds:
                continue
            height = _beam_height(x1, y1, x2, y2)
            path_points = [(x1, y1, 0.0)]
            for step in range(1, 17):
                t = step / 16.0
                path_points.append((
                    x1 + (x2 - x1) * t,
                    y1 + (y2 - y1) * t,
                    height * math.sin(math.pi * t),
                ))
            beam_3d_paths.append(path_points)
        _set_tube_mesh(
            transport_3d_glow, beam_3d_paths,
            radius=0.105, color=(0.04, 0.58, 1.0, 0.16),
        )
        _set_tube_mesh(
            transport_3d_beams, beam_3d_paths,
            radius=0.026, color=(0.36, 0.88, 1.0, 0.96),
        )
        # Put a short, readable event label directly on each currently active
        # EventBus tube. The journal stores metadata, not arbitrary payloads, so
        # labels expose the real event type and correlation token only.
        message_positions = _transport_component_positions(recent_events, points, declaration_positions)
        active_message_labels: list[tuple[str, tuple[float, float, float]]] = []
        for message in reversed(recent_events):
            if message.observation_kind == "git_exchange":
                continue
            message_paths = _transport_label_paths(
                message, message_positions, points,
            )
            if not message_paths:
                continue
            message_time = _journal_datetime(message.observed_at)
            if message_time is None:
                continue
            message_age = (cursor_time - message_time).total_seconds()
            if not 0.0 <= message_age <= duration_seconds:
                continue
            progress = min(1.0, message_age / duration_seconds)
            for source, destination in message_paths:
                height = _beam_height(*source, *destination)
                x = source[0] + (destination[0] - source[0]) * progress
                y = source[1] + (destination[1] - source[1]) * progress
                z = height * math.sin(math.pi * progress) + 0.18
                active_message_labels.append(
                    (_transport_message_label(message), (x, y, z))
                )
                if len(active_message_labels) >= len(transport_message_labels):
                    break
            if len(active_message_labels) >= len(transport_message_labels):
                break
        for index, visual in enumerate(transport_message_labels):
            if index < len(active_message_labels):
                label, position = active_message_labels[index]
                visual.text = label
                visual.pos = position
                visual.visible = camera_mode["value"] == "3d"
            else:
                visual.visible = False
        _set_marker_geometry(
            transport_3d_particle_glow, particle_3d_positions,
            face_color=(0.20, 0.86, 1.0, 0.34) if particle_3d_positions else (0, 0, 0, 0),
            edge_color=(0, 0, 0, 0),
            size=np.asarray(particle_3d_sizes, dtype=np.float32) * 3.0 if particle_3d_sizes else 1.0,
        )
        _set_marker_geometry(
            transport_3d_particles, particle_3d_positions,
            face_color=np.asarray(particle_3d_colors, dtype=np.float32) if particle_3d_colors else (0, 0, 0, 0),
            edge_color=(0, 0, 0, 0),
            size=particle_3d_sizes if particle_3d_sizes else 1.0,
        )
        for _visual in (transport_3d_glow, transport_3d_beams,
                        transport_3d_particle_glow, transport_3d_particles):
            _visual.visible = camera_mode["value"] == "3d"
        pos = np.asarray(particle_positions, dtype=np.float32) if particle_positions else np.empty((0, 2), dtype=np.float32)
        cols = np.asarray(particle_colors, dtype=np.float32) if particle_colors else np.empty((0, 4), dtype=np.float32)
        sizes = np.asarray(particle_sizes, dtype=np.float32) if particle_sizes else np.empty((0,), dtype=np.float32)
        _set_marker_geometry(
            particle_halos, pos,
            face_color=(0.16, 0.76, 1.0, 0.24) if particle_positions else (0, 0, 0, 0),
            size=sizes * 2.6 if particle_positions else 1.0,
        )
        _set_marker_geometry(
            particles,
            pos,
            face_color=cols if particle_positions else (0.0, 0.0, 0.0, 0.0),
            size=sizes * 0.82 if particle_positions else 1.0,
        )

        # A real CELL_MESSAGE also produces a short-lived pulse at each
        # observed endpoint. Broadcasts only pulse their known source; no
        # destination is fabricated when it has not published a cell.
        component_positions = _transport_component_positions(recent_events, points, declaration_positions)
        pulse_positions: list[tuple[float, float]] = []
        pulse_sizes: list[float] = []
        pulse_colors: list[tuple[float, float, float, float]] = []
        pulse_duration_ns = 1_400_000_000
        for message in recent_events:
            if message.observation_kind == "git_exchange":
                continue
            message_time = _journal_datetime(message.observed_at)
            if message_time is None:
                continue
            elapsed = (cursor_time - message_time).total_seconds()
            pulse_duration_seconds = pulse_duration_ns / 1_000_000_000
            if elapsed < 0 or elapsed > pulse_duration_seconds:
                continue
            progress = elapsed / pulse_duration_seconds
            endpoints = [component_positions.get(message.source)]
            if message.destination != "*":
                endpoints.append(component_positions.get(message.destination))
            for endpoint in endpoints:
                if endpoint is None:
                    continue
                pulse_positions.append(endpoint)
                pulse_sizes.append(10.0 + 22.0 * progress)
                pulse_colors.append((0.30, 0.88, 1.0, max(0.08, 0.92 * (1.0 - progress))))
        pulse_array = np.asarray(pulse_positions, dtype=np.float32) if pulse_positions else np.empty((0, 2), dtype=np.float32)
        pulse_color_array = np.asarray(pulse_colors, dtype=np.float32) if pulse_colors else np.empty((0, 4), dtype=np.float32)
        pulse_size_array = np.asarray(pulse_sizes, dtype=np.float32) if pulse_sizes else np.empty((0,), dtype=np.float32)
        _set_marker_geometry(
            transport_pulses,
            pulse_array,
            face_color=(0.0, 0.0, 0.0, 0.0),
            edge_color=pulse_color_array if pulse_positions else (0.0, 0.0, 0.0, 0.0),
            size=pulse_size_array if pulse_positions else 1.0,
            edge_width=1.6,
        )

        phase_started = time.perf_counter() if profile_enabled else 0.0
        correlated = _correlated_state_updates(recent_events, points)
        if profile_enabled:
            _profile_add("correlation_matching", time.perf_counter() - phase_started)
        incidence_positions = np.asarray(
            [(point.x, point.y) for point in correlated], dtype=np.float32
        ) if correlated else np.empty((0, 2), dtype=np.float32)
        incidence_colors = np.asarray(
            [(1.0, 0.65, 0.15, 0.95)] * len(correlated), dtype=np.float32
        ) if correlated else np.empty((0, 4), dtype=np.float32)
        incidence_sizes = np.asarray(
            [max(12.0, point.size + 5.0) for point in correlated], dtype=np.float32
        ) if correlated else np.empty((0,), dtype=np.float32)
        _set_marker_geometry(
            incidence_markers,
            incidence_positions,
            face_color=(0.0, 0.0, 0.0, 0.0),
            edge_color=incidence_colors if correlated else (0.0, 0.0, 0.0, 0.0),
            size=incidence_sizes if correlated else 1.0,
        )
        canvas.update()
        if profile_enabled:
            _profile_add("animation_geometry_and_upload", time.perf_counter() - phase_started)
            _profile_add("animate_total", time.perf_counter() - profile_started)
            profile_window["frames"] += 1
            elapsed = time.perf_counter() - profile_window["started"]
            if elapsed >= 5.0:
                frames = max(1, int(profile_window["frames"]))
                totals = profile_window["totals_ms"]
                maxima = profile_window["max_ms"]
                names = (
                    "animate_total", "redraw", "time_bounds", "event_window",
                    "activity_aggregation", "transport_geometry",
                    "correlation_matching", "animation_geometry_and_upload",
                )
                phases = " ".join(
                    f"{name}={totals[name] / max(1, profile_window['redraw_calls'] if name == 'redraw' else frames):.2f}/{maxima[name]:.2f}ms"
                    for name in names if totals[name]
                )
                print(
                    "[cell-lens-profile] "
                    f"fps={frames / elapsed:.1f} frames={frames} "
                    f"points={profile_window['points']} events={profile_window['events']} "
                    f"{phases}",
                    flush=True,
                )
                profile_window.update(
                    started=time.perf_counter(), frames=0, redraw_calls=0,
                    totals_ms=Counter(), max_ms=Counter(),
                )

    def _seek_to_fraction(fraction: float) -> None:
        bounds = _time_bounds()
        if bounds is None:
            return
        fraction = min(1.0, max(0.0, float(fraction)))
        timeline_state["live"] = False
        timeline_state["playing"] = False
        timeline_state["playback_stop"] = None
        timeline_state["cursor"] = bounds[0] + (bounds[1] - bounds[0]) * fraction
        _rebuild_at_cursor()
        redraw()

    def _seek_to_x(click_x: float) -> None:
        geometry = overlay_control_geometry
        fraction = (click_x - geometry["timeline_left"]) / max(
            0.001, geometry["timeline_right"] - geometry["timeline_left"],
        )
        _seek_to_fraction(fraction)

    def _playback_action(action: str) -> None:
        bounds = _time_bounds()
        if bounds is None:
            return
        cursor = timeline_state["cursor"] or bounds[1]
        timeline_state["playback_stop"] = None
        if action == "start":
            timeline_state.update(live=False, playing=False, cursor=bounds[0])
        elif action == "back":
            timeline_state.update(live=False, playing=False, cursor=max(bounds[0], cursor - timedelta(seconds=5)))
        elif action == "toggle":
            if timeline_state["live"]:
                timeline_state.update(live=False, cursor=bounds[1])
            timeline_state["playing"] = not timeline_state["playing"]
        elif action == "forward":
            timeline_state.update(live=False, playing=False, cursor=min(bounds[1], cursor + timedelta(seconds=5)))
        elif action == "end":
            timeline_state.update(live=False, playing=False, cursor=bounds[1])
        elif action == "speed":
            speeds = (0.25, 0.5, 1.0, 2.0, 4.0)
            current = timeline_state["speed"]
            timeline_state["speed"] = speeds[(speeds.index(current) + 1) % len(speeds)] if current in speeds else 1.0
        elif action == "live":
            timeline_state.update(live=True, playing=False, cursor=None)
        _rebuild_at_cursor()
        redraw()

    def on_mouse_press(event: Any) -> None:
        debug_clicks = os.environ.get("AUTODOC_VISPY_DEBUG_CLICKS") == "1"
        if debug_clicks:
            print(f"[cell-lens-click] received button={getattr(event, 'button', None)!r} pos={getattr(event, 'pos', None)!r}", flush=True)
        button = getattr(event, "button", None)
        region = _overlay_region_at(event.pos)
        if region == "legend":
            event.handled = True
            return
        if region is not None and button != 1:
            event.handled = True
            return
        if region is None and button in {1, 2, 3}:
            camera_drag.update(
                active=True, button=button,
                last=(float(event.pos[0]), float(event.pos[1])),
                origin=(float(event.pos[0]), float(event.pos[1])), moved=False,
            )
            if button != 1:
                event.handled = True
                return
        if button != 1:
            return
        # The hierarchical component navigator is a true screen-space control.
        # It remains usable regardless of perspective transforms or camera zoom.
        menu_x, menu_y = float(event.pos[0]), float(event.pos[1])
        menu_state = component_menu_state
        if (
            menu_state["left"] <= menu_x <= menu_state["left"] + menu_state["width"]
            and menu_state["top"] <= menu_y <= menu_state["bottom"]
        ):
            for row_y, row in menu_state.get("hit_rows", ()):
                if row_y - 3.0 <= menu_y <= row_y + menu_state["row_height"]:
                    if row["kind"] in {"component", "cell"}:
                        target_point = next(
                            (point for point in current_points()
                             if point.cell_id == row.get("cell_id")),
                            None,
                        )
                        if target_point is None and row.get("component_id"):
                            target_point = next(
                                (point for point in current_points()
                                 if point.component_id == row["component_id"]),
                                None,
                            )
                        if target_point is not None:
                            selection["cell_id"] = target_point.cell_id
                            selection["declaration_ref"] = None
                            selection["cluster_key"] = target_point.component_id or None
                            selection["cluster_keys"] = (
                                {target_point.component_id}
                                if target_point.component_id else set()
                            )
                            _begin_camera_transition((target_point.x, target_point.y))
                            redraw()
                    elif row["kind"] == "declaration":
                        ref = row.get("declaration_ref")
                        if ref in declaration_positions:
                            selection["cell_id"] = None
                            selection["declaration_ref"] = ref
                            selection["cluster_key"] = None
                            selection["cluster_keys"].clear()
                            _begin_camera_transition(declaration_positions[ref])
                            redraw()
                    event.handled = True
                    return
            event.handled = True
            return
        popup = inspection_hit_geometry
        if (
            popup.get("active")
            and popup["left"] <= menu_x <= popup["right"]
            and popup["top"] <= menu_y <= popup["bottom"]
        ):
            scrollbar_x = float(popup["right"]) - 22.0
            if (
                button == 1
                and inspection_scroll_track.visible
                and abs(menu_x - scrollbar_x) <= 12.0
                and inspection_scroll_state["track_top"] <= menu_y
                <= inspection_scroll_state["track_bottom"]
            ):
                inspection_scroll_state["dragging"] = True
                _scroll_inspection_to_y(menu_y)
            event.handled = True
            return
        # Screen-space transport controls are hit-tested before any camera transform.
        geometry = overlay_control_geometry
        if geometry.get("active"):
            sx, sy = float(event.pos[0]), float(event.pos[1])
            if geometry["top"] <= sy <= geometry["bottom"]:
                if geometry["timeline_left"] <= sx <= geometry["timeline_right"] and abs(sy - geometry["timeline_y"]) <= 20.0:
                    event.handled = True
                    timeline_state["dragging"] = True
                    _seek_to_x(sx)
                    return
                if (
                    geometry.get("timeline_card_left", 0.0) <= sx <= geometry.get("timeline_card_right", -1.0)
                    and geometry.get("timeline_card_top", 1.0) <= sy <= geometry.get("timeline_card_bottom", 0.0)
                ):
                    event.handled = True
                    return
                if geometry["left"] <= sx <= geometry["right"]:
                    if abs(sy - geometry["playback_y"]) <= 15.0:
                        index = min(len(playback_controls) - 1, max(
                            0, int((sx - geometry["left"]) / max(1.0, geometry["right"] - geometry["left"]) * len(playback_controls)),
                        ))
                        _playback_action(playback_controls[index]["action"])
                        event.handled = True
                        return
                    if abs(sy - geometry["filter_y"]) <= 15.0:
                        index = min(len(filter_controls) - 1, max(
                            0, int((sx - geometry["left"]) / max(1.0, geometry["right"] - geometry["left"]) * len(filter_controls)),
                        ))
                        action = filter_controls[index]["action"]
                        filters[action] = not filters[action]
                        if action == "groups" and not filters["groups"]:
                            selection["cluster_key"] = None
                            selection["cluster_keys"].clear()
                            selection["declaration_ref"] = None
                            filters["isolate"] = False
                        redraw()
                        event.handled = True
                        return
                # Consume clicks anywhere on either control card; never pass
                # through to the camera or a sphere behind the overlay.
                event.handled = True
                return
        # In perspective mode the inverse scene transform may be undefined
        # at the event depth. Never abort the screen-space sphere hit test for
        # that reason: projected sphere picking does not need world XY coords.
        click_x = click_y = None
        try:
            # Keep HUD hit testing best-effort; 3-D sphere picking below uses
            # the mesh's camera-aware visual-to-canvas projection.
            scene_position = view.scene.transform.imap(event.pos)
            click_x, click_y = float(scene_position[0]), float(scene_position[1])
        except Exception:  # noqa: BLE001, S110 — 3-D hit testing continues without HUD coordinates.
            pass
        for row_y, message in history_panel_geometry.get("rows", ()):
            if (click_x is not None and click_y is not None
                    and history_panel_geometry["left"] <= click_x <= history_panel_geometry["right"]
                    and abs(click_y - row_y) <= 0.22):
                bounds = _time_bounds()
                message_time = _journal_datetime(message.observed_at)
                if bounds is not None and message_time is not None:
                    timeline_state.update(
                        live=False, playing=True, cursor=message_time,
                        playback_stop=message_time + timedelta(seconds=2.4),
                    )
                    _rebuild_at_cursor()
                    redraw()
                event.handled = True
                return
        # A direct sphere hit takes precedence over its surrounding cluster.
        visible_points = current_points() if filters["groups"] else ()
        nearest_sphere = min(
            visible_points,
            key=lambda point: _sphere_hit_ratio(point, event.pos),
            default=None,
        )
        nearest_hit_ratio = (
            _sphere_hit_ratio(nearest_sphere, event.pos)
            if nearest_sphere is not None else float("inf")
        )
        if debug_clicks:
            nearest_projection = (
                _project_world_xy(nearest_sphere.x, nearest_sphere.y, 0.0)
                if nearest_sphere is not None else None
            )
            print(
                f"[cell-lens-click] candidates={len(visible_points)} "
                f"nearest={getattr(nearest_sphere, 'cell_id', None)!r} "
                f"projected={nearest_projection!r} "
                f"canvas={tuple(int(value) for value in canvas.size)!r} "
                f"hit_ratio={nearest_hit_ratio:.2f}",
                flush=True,
            )
        if nearest_sphere is not None and nearest_hit_ratio <= 1.0:
            selection["cell_id"] = nearest_sphere.cell_id
            selection["declaration_ref"] = None
            selection["cluster_key"] = nearest_sphere.component_id or None
            selection["cluster_keys"] = {nearest_sphere.component_id} if nearest_sphere.component_id else set()
            _begin_camera_transition((nearest_sphere.x, nearest_sphere.y))
            redraw()
            event.handled = True
            return
        # Remaining architecture and cluster hit tests use world XY and are
        # intentionally skipped when a perspective inverse transform is absent.
        if click_x is None or click_y is None:
            return
        # Architecture declarations occupy their own fixed node field.
        # Hit-test them before the dynamic cell clusters to make each node explorable.
        if filters["groups"]:
            nearest_declaration = min(
                declaration_records,
                key=lambda item: (
                    declaration_positions[item["ref"]][0] - click_x
                ) ** 2 + (
                    declaration_positions[item["ref"]][1] - click_y
                ) ** 2,
                default=None,
            )
            if nearest_declaration is not None:
                node_x, node_y = declaration_positions[nearest_declaration["ref"]]
                if math.hypot(node_x - click_x, node_y - click_y) <= 1.15:
                    selection["cell_id"] = None
                    _begin_camera_transition((node_x, node_y))
                    selection["declaration_ref"] = nearest_declaration["ref"]
                    selection["cluster_key"] = None
                    selection["cluster_keys"].clear()
                    redraw()
                    event.handled = True
                    return
        # Clicking outside an inspected live sphere or declared component
        # returns to the exact global camera pose captured before inspection.
        if (
            selection.get("cell_id") is not None
            or selection.get("declaration_ref") is not None
        ):
            selection["cell_id"] = None
            _begin_camera_transition(None)
            selection["cluster_key"] = None
            selection["cluster_keys"].clear()
            selection["declaration_ref"] = None
            redraw()
            event.handled = True
            return
        selection["declaration_ref"] = None
        clusters = render_cache["clusters"]
        nearest = min(
            clusters,
            key=lambda item: (item.center_x - click_x) ** 2 + (item.center_y - click_y) ** 2,
            default=None,
        )
        selection["declaration_ref"] = None
        if nearest is None:
            selection["cluster_key"] = None
            if "Shift" not in tuple(getattr(event, "modifiers", ()) or ()):
                selection["cluster_keys"].clear()
        else:
            distance = math.hypot(nearest.center_x - click_x, nearest.center_y - click_y)
            if distance <= nearest.radius + 0.85:
                selection["cluster_key"] = nearest.key
                if "Shift" in tuple(getattr(event, "modifiers", ()) or ()):
                    if nearest.key in selection["cluster_keys"]:
                        selection["cluster_keys"].remove(nearest.key)
                    else:
                        selection["cluster_keys"].add(nearest.key)
                    if selection["cluster_key"] not in selection["cluster_keys"]:
                        selection["cluster_key"] = next(iter(selection["cluster_keys"]), None)
                else:
                    selection["cluster_keys"] = {nearest.key}
            else:
                selection["cluster_key"] = None
                if "Shift" not in tuple(getattr(event, "modifiers", ()) or ()):
                    selection["cluster_keys"].clear()
        redraw()

    def on_mouse_move(event: Any) -> None:
        if inspection_scroll_state["dragging"]:
            event.handled = True
            _scroll_inspection_to_y(float(event.pos[1]))
            return
        if timeline_state["dragging"]:
            event.handled = True
            _seek_to_x(float(event.pos[0]))
            return
        if camera_drag["active"] and camera_drag["last"] is not None:
            event.handled = True
            current = (float(event.pos[0]), float(event.pos[1]))
            if _overlay_region_at(current) is not None:
                # A drag that enters a panel is suspended there. Reset the
                # anchor so leaving the panel cannot cause a camera jump.
                camera_drag["last"] = current
                return
            previous = camera_drag["last"]
            dx, dy = current[0] - previous[0], current[1] - previous[1]
            camera_drag["last"] = current
            origin = camera_drag["origin"] or previous
            if not camera_drag["moved"] and math.hypot(
                current[0] - origin[0], current[1] - origin[1],
            ) >= 4.0:
                camera_drag["moved"] = True
                if camera_drag["button"] == 1:
                    # A left-button drag is navigation, not a sphere selection.
                    selection["cell_id"] = None
                    selection["declaration_ref"] = None
                    selection["cluster_key"] = None
                    selection["cluster_keys"].clear()
                    camera_focus.update(
                        target=None, phase=1.0, transition_start=None,
                        transition_end=None, return_pose=None,
                    )
                    inspection_panel.visible = False
                    inspection_title.visible = False
                    inspection_details.visible = False
            if not camera_drag["moved"]:
                return
            camera = view.camera
            if isinstance(camera, scene.cameras.TurntableCamera):
                if camera_drag["button"] in {1, 2}:
                    camera.azimuth = float(camera.azimuth) - dx * 0.5
                    camera.elevation = max(-85.0, min(85.0, float(camera.elevation) + dy * 0.5))
                else:
                    _translate_camera(dx, dy)
            else:
                _translate_camera(dx, dy)
            canvas.update()
            return
        try:
            scene_position = view.scene.transform.imap(event.pos)
            hover_x, hover_y = float(scene_position[0]), float(scene_position[1])
        except Exception:  # noqa: BLE001 — hover is best-effort while camera transforms change.
            return
        tooltip = ""
        points = current_points()
        nearest_point = min(points, key=lambda p: (p.x-hover_x)**2 + (p.y-hover_y)**2, default=None)
        if nearest_point is not None and math.hypot(nearest_point.x-hover_x, nearest_point.y-hover_y) <= 0.34:
            tooltip = _cell_description(nearest_point)
        if not tooltip and filters["groups"]:
            nearest_node = min(
                declaration_records,
                key=lambda item: (declaration_positions[item["ref"]][0]-hover_x)**2 + (declaration_positions[item["ref"]][1]-hover_y)**2,
                default=None,
            )
            if nearest_node is not None:
                nx, ny = declaration_positions[nearest_node["ref"]]
                if math.hypot(nx-hover_x, ny-hover_y) <= 0.34:
                    tooltip = f"{nearest_node['name']} · {nearest_node['role']} · {nearest_node['kind']} · {nearest_node['ref']}"
        if not tooltip:
            events = _events_at_cursor()[-300:]
            positions = _transport_component_positions(tuple(events), points, declaration_positions)
            best_distance = 0.20
            for message in reversed(events):
                source = positions.get(message.source)
                destination = positions.get(message.destination)
                if source is None or destination is None:
                    continue
                dx, dy = destination[0]-source[0], destination[1]-source[1]
                length_sq = dx*dx + dy*dy
                t = 0.0 if length_sq <= 1e-12 else max(0.0, min(1.0, ((hover_x-source[0])*dx + (hover_y-source[1])*dy)/length_sq))
                distance = math.hypot(hover_x-(source[0]+t*dx), hover_y-(source[1]+t*dy))
                if distance < best_distance:
                    best_distance = distance
                    tooltip = _transport_event_tooltip(message)
        # No architecture-only or inactive ControlProxy edges are used as
        # hover targets; only observed EventBus paths and explicit cell
        # interactions are eligible for visual relationships.
        if selection.get("cell_id") is not None or selection.get("declaration_ref") is not None:
            tooltip = ""
        hover_tooltip.text = tooltip
        hover_tooltip.visible = bool(tooltip)
        hover_tooltip.pos = (hover_x + 0.22, hover_y + 0.30)
        canvas.update()

    def on_mouse_release(event: Any) -> None:
        if inspection_scroll_state["dragging"]:
            inspection_scroll_state["dragging"] = False
            event.handled = True
            return
        if camera_drag["active"]:
            camera_drag.update(active=False, button=None, last=None, origin=None, moved=False)
            event.handled = True
            return
        if timeline_state["dragging"]:
            timeline_state["dragging"] = False
            event.handled = True

    def on_key_press(event: Any) -> None:
        raw_key = getattr(event, "key", "")
        key = str(getattr(raw_key, "name", raw_key)).lower().removeprefix("key.")
        if key in {"plus", "equal", "kp_add", "+"}:
            _zoom_camera(0.82)
            return
        if key in {"minus", "underscore", "kp_subtract", "-"}:
            _zoom_camera(1.22)
            return
        # Perspective orbit is the primary view. Press 2 for the legacy flat map;
        # press 3 to return to the 3-D scene.
        if key in {"3", "orbit", "3d"} and camera_mode["value"] != "3d":
            x_min, x_max, y_min, y_max = _camera_bounds()
            saved = (x_min, x_max, y_min, y_max)
            center_x = (x_min + x_max) * 0.5
            center_y = (y_min + y_max) * 0.5
            span = max(x_max - x_min, y_max - y_min, 1.0)
            turntable_camera = scene.cameras.TurntableCamera(
                fov=42.0,
                azimuth=32.0,
                elevation=27.0,
                distance=span * 1.85,
                center=(center_x, center_y, 0.0),
                interactive=False,
            )
            view.camera = turntable_camera
            camera_mode["saved_range"] = saved
            camera_mode["value"] = "3d"
            camera_focus.update(
                target=None, phase=1.0, transition_start=None,
                transition_end=None, return_pose=None,
                global_center=(
                    float(turntable_camera.center[0]),
                    float(turntable_camera.center[1]),
                    float(turntable_camera.center[2]),
                ),
                global_distance=span * 1.85,
                global_azimuth=32.0,
                global_elevation=27.0,
            )
            canvas.title = "MissiPy Cell Lens — perspective orbit (2D: touche 2)"
            canvas.update()
            return
        if key in {"2", "map", "2d"} and camera_mode["value"] == "3d":
            saved = camera_mode["saved_range"]
            panzoom_camera = scene.cameras.PanZoomCamera()
            panzoom_camera.interactive = False
            view.camera = panzoom_camera
            if saved is not None:
                panzoom_camera.set_range(
                    x=(saved[0], saved[1]),
                    y=(saved[2], saved[3]),
                )
            camera_mode["value"] = "2d"
            camera_focus.update(
                target=None, phase=1.0, transition_start=None,
                transition_end=None, return_pose=None,
            )
            canvas.title = "MissiPy Cell Lens — cellular transport"
            canvas.update()
            return
        bounds = _time_bounds()
        if key in {"l", "live"}:
            timeline_state.update(live=True, playing=False, cursor=None, playback_stop=None)
            _rebuild_at_cursor()
            redraw()
            return
        if bounds is None:
            return
        if key in {"space", " "}:
            if timeline_state["live"]:
                timeline_state["live"] = False
                timeline_state["cursor"] = bounds[1]
                _rebuild_at_cursor()
            timeline_state["playing"] = not timeline_state["playing"]
            redraw()
        elif key in {"left", "right", "home", "end"}:
            timeline_state["playback_stop"] = None
            if timeline_state["live"]:
                timeline_state["live"] = False
                timeline_state["cursor"] = bounds[1]
            cursor = timeline_state["cursor"] or bounds[0]
            if key == "home":
                cursor = bounds[0]
            elif key == "end":
                cursor = bounds[1]
            else:
                cursor += timedelta(seconds=-1 if key == "left" else 1)
            timeline_state["cursor"] = min(bounds[1], max(bounds[0], cursor))
            timeline_state["playing"] = False
            _rebuild_at_cursor()
            redraw()

    def on_canvas_resize(event: Any) -> None:
        # Recompute every screen-space overlay from the new viewport dimensions.
        # VisPy can start windowed and later be maximized; without this event,
        # inspection text keeps coordinates from the previous window size.
        redraw()
        canvas.update()

    canvas.events.resize.connect(on_canvas_resize)
    canvas.events.mouse_press.connect(on_mouse_press)
    canvas.events.mouse_wheel.connect(on_mouse_wheel)
    canvas.events.mouse_move.connect(on_mouse_move)
    canvas.events.mouse_release.connect(on_mouse_release)
    canvas.events.key_press.connect(on_key_press)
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
    parser.add_argument("--limit", type=int, default=None, help="Optional visible cell cap.")
    parser.add_argument("--history-limit", type=int, default=5000, help="Recent cell and transport events retained for the timeline (default: 5000).")
    args = parser.parse_args()

    if args.interval_seconds <= 0:
        raise SystemExit("--interval-seconds must be > 0")

    return run_vispy_viewer(
        Path(args.journal),
        tail=args.tail,
        interval_seconds=args.interval_seconds,
        limit=args.limit,
        transport_journal=Path(args.transport_journal) if args.transport_journal else None,
        history_limit=args.history_limit,
    )


if __name__ == "__main__":
    raise SystemExit(main())
