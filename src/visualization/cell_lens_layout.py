from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace

from visualization.cell_lens_projection import CellRenderPoint


@dataclass(frozen=True, slots=True)
class CellCluster:
    """One real component zone containing its currently published cells."""

    key: str
    label: str
    family: str
    zone_id: str
    zone_label: str
    center_x: float
    center_y: float
    radius: float
    cell_count: int
    degraded_count: int
    activity_types: tuple[str, ...]
    points: tuple[CellRenderPoint, ...]
    role: str = ""
    description: str = ""


def _humanize(value: str) -> str:
    value = value.removeprefix("component:").removeprefix("resource:")
    value = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value)
    value = re.sub(r"[_:./-]+", " ", value).strip()
    return value[:1].upper() + value[1:] if value else "Composant sans nom"


def _identity(point: CellRenderPoint) -> tuple[str, str, str, str, str]:
    activity = point.activity
    lens = activity.get("cell_lens", {})
    if not isinstance(lens, Mapping):
        lens = {}
    explicit_name = (
        activity.get("component_name")
        or activity.get("display_name")
        or lens.get("component_name")
    )
    component_id = point.component_id or point.source_class or point.cell_id
    family = point.source_class or "component"

    # Older journals stored process/resource references in component_id.
    # Normalize current and historical records to their own process/resource identity.
    host = str(point.host_ref or point.provenance.get("host_ref") or "unknown-host")
    host = host.removeprefix("host:")
    host_slug = re.sub(r"[^a-z0-9]+", "-", host.lower()).strip("-") or "unknown-host"
    if point.activity_type == "process" or family == "process":
        process_ref = str(point.process_ref or point.provenance.get("process_ref") or "")
        if process_ref.startswith("process:"):
            component_id = process_ref
        elif component_id.startswith("process:"):
            component_id = f"component:linux-process-collector:{host_slug}"
        explicit_name = explicit_name or str(activity.get("name") or "Processus Linux")
    elif point.activity_type.startswith("hardware.") or family == "hardware":
        resource_ref = str(point.resource_ref or point.provenance.get("resource_ref") or "")
        if resource_ref.startswith("resource:"):
            component_id = resource_ref
        explicit_name = explicit_name or "Ressource matérielle Linux"

    label = str(explicit_name or activity.get("name") or activity.get("model") or "").strip()
    if not label:
        label = _humanize(component_id)
    role = str(activity.get("role") or lens.get("role") or "").strip()
    description = str(activity.get("description") or lens.get("description") or "").strip()
    return component_id, label, family, role, description


def unit_hash(value: str) -> tuple[float, float]:
    digest = hashlib.sha256(value.encode("utf-8")).digest()
    angle = int.from_bytes(digest[:8], "big") / float(2**64 - 1) * math.tau
    radius = math.sqrt(int.from_bytes(digest[8:16], "big") / float(2**64 - 1))
    return angle, radius


_SCHEDULER_COMPONENT_NAMES = {
    "dispatcher", "eventbus", "priority-queue", "registry",
    "context-engine", "policy-engine", "telemetry", "scheduler-telemetry",
    "hardware-collector", "kernel-telemetry", "linux-hardware-collector",
    "controlproxy-scheduler-handler", "controlproxy-scheduler-adapter",
    "scheduler-route-adapter", "controlproxy-route-runtime-handler",
    "route-runtime-manager", "controlproxy-pump", "routeproxy-reconciler",
    "controlproxy-active-routes",
}

_GROUP_LABELS = {
    "scheduler": "Composants du Scheduler",
    "applications": "Processus et applications",
    "hardware": "Ressources matérielles",
}

_GROUP_CENTERS = {
    "scheduler": (-31.0, 11.0),
    "applications": (31.0, 11.0),
    "hardware": (0.0, -32.0),
}


def _semantic_group(point: CellRenderPoint, family: str) -> str:
    """Classify each observed cell into one of the three architectural groups."""
    if point.activity_type == "process" or family == "process":
        return "applications"
    if point.activity_type.startswith("hardware.") or family == "hardware" or point.resource_ref:
        return "hardware"

    component_id = point.component_id or ""
    component_name = component_id.removeprefix("component:")
    if (
        family in {"scheduler", "scheduler-component", "scheduler-handler"}
        or component_id.startswith(("scheduler:", "handler:"))
        or component_name in _SCHEDULER_COMPONENT_NAMES
    ):
        return "scheduler"
    return "applications"


def cluster_cell_points(
    points: Iterable[CellRenderPoint],
) -> tuple[tuple[CellRenderPoint, ...], tuple[CellCluster, ...]]:
    """Place one visual zone per publishing component and its published cells.

    Explicit process-to-component bindings remain relationships between cells;
    they never transfer ownership of a process cell into another component.
    """
    materialized = tuple(points)
    buckets: dict[str, list[CellRenderPoint]] = {}
    metadata: dict[str, tuple[str, str, str, str]] = {}
    metadata_priority: dict[str, bool] = {}

    for point in materialized:
        component_id, label, family, role, description = _identity(point)
        buckets.setdefault(component_id, []).append(point)
        activity = point.activity
        lens = activity.get("cell_lens", {})
        explicit = bool(
            activity.get("component_name")
            or activity.get("display_name")
            or (lens.get("component_name") if isinstance(lens, Mapping) else None)
        )
        if component_id not in metadata or (explicit and not metadata_priority[component_id]):
            metadata[component_id] = (label, family, role, description)
            metadata_priority[component_id] = explicit

    placed: list[CellRenderPoint] = []
    clusters: list[CellCluster] = []
    grouped_components: dict[str, list[str]] = {
        group: [] for group in _GROUP_LABELS
    }
    for component_id, members in buckets.items():
        _label, family, _role, _description = metadata[component_id]
        grouped_components[_semantic_group(members[0], family)].append(component_id)

    for group, component_ids in grouped_components.items():
        component_ids.sort()
        if not component_ids:
            continue
        group_center_x, group_center_y = _GROUP_CENTERS[group]
        for component_id in component_ids:
            label, family, role, description = metadata[component_id]
            members = sorted(buckets[component_id], key=lambda item: item.cell_id)
            member_count = len(members)
            if component_id == "component:kernel-telemetry" and group == "scheduler":
                # KernelTelemetry is the visual center of the Scheduler's
                # observation constellation. Its advertised eBPF tracepoints
                # are arranged as satellites around this stable anchor.
                center_x, center_y = group_center_x, group_center_y
            else:
                angle, radial = unit_hash("component-layout:" + component_id)
                distance = 4.0 + radial * 14.0
                center_x = group_center_x + math.cos(angle) * distance
                center_y = group_center_y + math.sin(angle) * distance
            zone_family = group
            radius = max(0.42, 0.52 * math.sqrt(max(0, member_count - 1)) + 0.30)
            base_angle = unit_hash("component-layout:" + component_id)[0]
            golden_angle = math.pi * (3.0 - math.sqrt(5.0))
            positioned: list[CellRenderPoint] = []
            for index, point in enumerate(members):
                spread = 0.52 * math.sqrt(index)
                cell_angle = base_angle + index * golden_angle
                moved = replace(
                    point,
                    component_id=component_id,
                    x=round(center_x + math.cos(cell_angle) * spread, 6),
                    y=round(center_y + math.sin(cell_angle) * spread, 6),
                )
                positioned.append(moved)
                placed.append(moved)

            degraded = Counter(
                point.lifecycle_state for point in members
                if point.lifecycle_state in {"failed", "cancelled", "dropped"}
                or point.status in {"degraded", "stale", "late", "failed", "error"}
            )
            activities = tuple(sorted({point.activity_type for point in members if point.activity_type}))
            clusters.append(CellCluster(
                key=component_id,
                label=label,
                family=family,
                zone_id=zone_family,
                zone_label=_GROUP_LABELS[zone_family],
                center_x=center_x,
                center_y=center_y,
                radius=radius,
                cell_count=len(members),
                degraded_count=sum(degraded.values()),
                activity_types=activities,
                points=tuple(positioned),
                role=role,
                description=description,
            ))
    return tuple(placed), tuple(clusters)
