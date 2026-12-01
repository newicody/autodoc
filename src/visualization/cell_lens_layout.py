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


def _identity(point: CellRenderPoint) -> tuple[str, str, str, str, str]:
    activity = point.activity
    provenance = point.provenance
    lens = activity.get("cell_lens", {})
    if not isinstance(lens, dict):
        lens = {}
    provenance_lens = provenance.get("cell_lens", {})
    if not isinstance(provenance_lens, dict):
        provenance_lens = {}

    explicit_name = (
        lens.get("component_name")
        or activity.get("component_name")
        or activity.get("display_name")
    )
    if point.activity_type == "process" or point.source_class == "process":
        name = str(activity.get("name") or explicit_name or "Processus inconnu")
        family = "process"
    elif point.activity_type.startswith("hardware."):
        resource_kind = point.activity_type.removeprefix("hardware.")
        name = str(explicit_name or f"Ressource {resource_kind}")
        family = "hardware"
    else:
        name = str(explicit_name or activity.get("name") or activity.get("model") or "")
        if not name:
            name = _humanize(point.component_id or point.source_class or point.cell_id)
        family = point.source_class or "component"

    explicit_zone = (
        lens.get("zone_id")
        or activity.get("zone_id")
        or provenance_lens.get("zone_id")
    )
    if explicit_zone:
        zone_id = str(explicit_zone).strip().lower()
        zone_label = str(
            lens.get("zone_label")
            or activity.get("zone_label")
            or provenance_lens.get("zone_label")
            or _humanize(zone_id)
        )
    elif family in {"hardware", "process"}:
        zone_id, zone_label = "host-infrastructure", "Infrastructure hôte"
    else:
        zone_id, zone_label = "unclassified", "Composants non classés"

    component_name = _humanize(name) if name == (point.component_id or "") else name.strip()
    if not component_name:
        component_name = "Composant sans nom"
    return zone_id, zone_label, component_name, family, explicit_name is not None and bool(str(explicit_name).strip())


def _group_key(
    point: CellRenderPoint,
    component_identities: dict[str, tuple[str, str, str, str, str]],
) -> tuple[str, str, str, str, str]:
    zone_id, zone_label, name, family, _ = _identity(point)
    if point.source_class == "process" or point.activity_type == "process":
        binding = str(point.provenance.get("component_binding", "")).strip()
        if binding:
            target_zone, target_label, target_name, target_family, _ = component_identities.get(
                binding, (zone_id, zone_label, binding.removeprefix("component:"), "component", False)
            )
            return (
                f"{target_zone}:component@{binding}",
                target_name if binding in component_identities else binding.removeprefix("component:"),
                target_family,
                target_zone,
                target_label,
            )
        host = point.host_ref or str(point.provenance.get("host_ref", "")) or "host:unknown"
        process_name = name.lower().replace(" ", "-")[:24] or "processus"
        return (
            f"{zone_id}:process-family@{host}:{process_name}",
            f"{name} · {host.removeprefix('host:')}",
            "process",
            zone_id,
            zone_label,
        )
    if family == "hardware":
        host = point.host_ref or str(point.provenance.get("host_ref", "")) or point.component_id
        return (
            f"{zone_id}:hardware@{host}",
            f"{name} · {host.removeprefix('host:')}",
            "hardware",
            zone_id,
            zone_label,
        )
    component = point.component_id or point.source_class or "component:unknown"
    return (f"{zone_id}:component@{component}", name, family, zone_id, zone_label)


def _unit_hash(value: str) -> tuple[float, float]:
    digest = hashlib.sha256(value.encode("utf-8")).digest()
    angle = int.from_bytes(digest[:8], "big") / float(2**64 - 1) * math.tau
    radius = math.sqrt(int.from_bytes(digest[8:16], "big") / float(2**64 - 1))
    return angle, radius


def cluster_cell_points(
    points: Iterable[CellRenderPoint],
) -> tuple[tuple[CellRenderPoint, ...], tuple[CellCluster, ...]]:
    """Arrange cells around stable component anchors and retain declared zones."""
    materialized = tuple(points)
    component_identities = {
        point.component_id: _identity(point)
        for point in materialized
        if point.component_id and point.activity_type != "process"
    }
    buckets: dict[str, list[CellRenderPoint]] = {}
    metadata: dict[str, tuple[str, str, str, str]] = {}
    for point in materialized:
        key, label, family, zone_id, zone_label = _group_key(point, component_identities)
        buckets.setdefault(key, []).append(point)
        metadata[key] = (label, family, zone_id, zone_label)

    placed: list[CellRenderPoint] = []
    clusters: list[CellCluster] = []
    for key in sorted(buckets):
        label, family, zone_id, zone_label = metadata[key]
        zone_angle, zone_radial = _unit_hash(zone_id)
        zone_distance = 7.0 + zone_radial * 2.0
        zone_x = math.cos(zone_angle) * zone_distance
        zone_y = math.sin(zone_angle) * zone_distance
        local_angle, local_radial = _unit_hash(key)
        local_distance = 0.8 + local_radial * 1.8
        center_x = zone_x + math.cos(local_angle) * local_distance
        center_y = zone_y + math.sin(local_angle) * local_distance
        members = sorted(buckets[key], key=lambda item: item.cell_id)
        radius = min(0.52, max(0.16, 0.075 * math.sqrt(len(members))))
        positioned: list[CellRenderPoint] = []
        for point in members:
            local_angle, local_radius = _unit_hash(point.cell_id)
            spread = radius * local_radius
            moved = replace(
                point,
                x=round(center_x + math.cos(local_angle) * spread, 6),
                y=round(center_y + math.sin(local_angle) * spread, 6),
            )
            positioned.append(moved)
            placed.append(moved)
        statuses = Counter(
            point.status for point in members
            if point.status in {"degraded", "stale", "late", "failed", "error"}
        )
        activities = tuple(sorted({point.activity_type for point in members if point.activity_type}))
        clusters.append(
            CellCluster(
                key=key,
                label=label,
                family=family,
                zone_id=zone_id,
                zone_label=zone_label,
                center_x=center_x,
                center_y=center_y,
                radius=radius,
                cell_count=len(members),
                degraded_count=sum(statuses.values()),
                activity_types=activities,
                points=tuple(positioned),
            )
        )
    return tuple(placed), tuple(clusters)
