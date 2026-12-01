from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
import hashlib
import math
import re
from typing import Iterable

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


def _humanize(value: str) -> str:
    value = value.removeprefix("component:").removeprefix("resource:")
    value = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value)
    value = re.sub(r"[_:./-]+", " ", value).strip()
    return value[:1].upper() + value[1:] if value else "Composant sans nom"


def _identity(point: CellRenderPoint) -> tuple[str, str, str]:
    activity = point.activity
    lens = activity.get("cell_lens", {})
    if not isinstance(lens, dict):
        lens = {}
    explicit_name = (
        activity.get("component_name")
        or activity.get("display_name")
        or lens.get("component_name")
    )
    component_id = point.component_id or point.source_class or point.cell_id
    family = point.source_class or "component"

    if point.activity_type == "process" or family == "process":
        # A Linux process is a cell published by the process collector, not
        # an autonomous component/zone. Keep its PID and name in the cell
        # payload for inspection, while grouping it under its publishing
        # component. Host scoping prevents collisions across machines.
        host = str(point.host_ref or point.provenance.get("host_ref") or "unknown-host")
        collector_name = str(explicit_name or "Collecteur de processus Linux").strip()
        collector_key = re.sub(r"[^a-z0-9]+", "-", host.lower()).strip("-")
        component_id = f"component:process-collector:{collector_key or 'unknown-host'}"
        label = collector_name
    elif point.activity_type.startswith("hardware."):
        resource_kind = point.activity_type.removeprefix("hardware.")
        label = str(explicit_name or _humanize(resource_kind))
        if not explicit_name:
            label = _humanize(resource_kind)
    else:
        label = str(explicit_name or activity.get("name") or activity.get("model") or "")
        if not label:
            label = _humanize(component_id)

    label = label.strip() or _humanize(component_id)
    # A component is its own zone. No architectural zone taxonomy is used.
    return component_id, label, family


def _unit_hash(value: str) -> tuple[float, float]:
    digest = hashlib.sha256(value.encode("utf-8")).digest()
    angle = int.from_bytes(digest[:8], "big") / float(2**64 - 1) * math.tau
    radius = math.sqrt(int.from_bytes(digest[8:16], "big") / float(2**64 - 1))
    return angle, radius


def cluster_cell_points(
    points: Iterable[CellRenderPoint],
) -> tuple[tuple[CellRenderPoint, ...], tuple[CellCluster, ...]]:
    """Place one zone per component and all of its cells inside that zone.

    Explicit process-to-component bindings are the only exception: those
    process cells join the referenced component zone. Unbound processes and
    hardware resources retain their own component identities.
    """
    materialized = tuple(points)
    identities: dict[str, tuple[str, str, str]] = {}
    identity_priority: dict[str, bool] = {}
    for point in materialized:
        if not point.component_id:
            continue
        candidate = _identity(point)
        activity = point.activity
        lens = activity.get("cell_lens", {})
        explicit = bool(
            activity.get("component_name")
            or activity.get("display_name")
            or (lens.get("component_name") if isinstance(lens, dict) else None)
        )
        if point.component_id not in identities or (explicit and not identity_priority[point.component_id]):
            identities[point.component_id] = candidate
            identity_priority[point.component_id] = explicit
    buckets: dict[str, list[CellRenderPoint]] = {}
    metadata: dict[str, tuple[str, str]] = {}
    metadata_priority: dict[str, bool] = {}

    for point in materialized:
        component_id, label, family = _identity(point)
        binding = str(point.provenance.get("component_binding", "")).strip()
        if (
            binding
            and (point.activity_type == "process" or point.source_class == "process")
            and binding in identities
        ):
            component_id, label, family = identities[binding]
        key = component_id
        buckets.setdefault(key, []).append(point)
        activity = point.activity
        lens = activity.get("cell_lens", {})
        explicit = bool(
            activity.get("component_name")
            or activity.get("display_name")
            or (lens.get("component_name") if isinstance(lens, dict) else None)
        )
        if key not in metadata or (explicit and not metadata_priority[key]):
            metadata[key] = (label, family)
            metadata_priority[key] = explicit

    placed: list[CellRenderPoint] = []
    clusters: list[CellCluster] = []
    for component_id in sorted(buckets):
        label, family = metadata[component_id]
        angle, radial = _unit_hash(component_id)
        distance = 7.0 + radial * 2.0
        center_x = math.cos(angle) * distance
        center_y = math.sin(angle) * distance
        members = sorted(buckets[component_id], key=lambda item: item.cell_id)
        radius = min(0.82, max(0.22, 0.12 * math.sqrt(len(members))))
        positioned: list[CellRenderPoint] = []
        for point in members:
            cell_angle, cell_radius = _unit_hash(point.cell_id)
            spread = radius * cell_radius
            moved = replace(
                point,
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
            zone_id=component_id,
            zone_label=label,
            center_x=center_x,
            center_y=center_y,
            radius=radius,
            cell_count=len(members),
            degraded_count=sum(degraded.values()),
            activity_types=activities,
            points=tuple(positioned),
        ))
    return tuple(placed), tuple(clusters)
