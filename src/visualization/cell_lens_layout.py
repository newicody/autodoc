from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
import hashlib
import math
from typing import Iterable

from visualization.cell_lens_projection import CellRenderPoint


@dataclass(frozen=True, slots=True)
class CellCluster:
    key: str
    label: str
    family: str
    center_x: float
    center_y: float
    radius: float
    cell_count: int
    degraded_count: int
    activity_types: tuple[str, ...]
    points: tuple[CellRenderPoint, ...]


def _group_key(point: CellRenderPoint) -> tuple[str, str, str]:
    if point.source_class == "process" or point.activity_type == "process":
        binding = str(point.provenance.get("component_binding", "")).strip()
        if binding:
            return (f"component@{binding}", binding.removeprefix("component:"), "component")
        host = point.host_ref or str(point.provenance.get("host_ref", "")) or "host:unknown"
        process_name = str(point.activity.get("name", "processus")).strip().lower()
        family = process_name.split()[0][:24] or "processus"
        return (
            f"process-family@{host}:{family}",
            f"{family} · {host.removeprefix('host:')}",
            "process",
        )
    if point.source_class == "hardware" or point.activity_type.startswith("hardware."):
        host = point.host_ref or str(point.provenance.get("host_ref", "")) or point.component_id
        return (f"hardware@{host}", f"Ressources · {host.removeprefix('host:')}", "hardware")
    component = point.component_id or point.source_class or "component:unknown"
    family = point.source_class or "component"
    return (f"component@{component}", component.removeprefix("component:"), family)


def _unit_hash(value: str) -> tuple[float, float]:
    digest = hashlib.sha256(value.encode("utf-8")).digest()
    angle = int.from_bytes(digest[:8], "big") / float(2**64 - 1) * math.tau
    radius = math.sqrt(int.from_bytes(digest[8:16], "big") / float(2**64 - 1))
    return angle, radius


def cluster_cell_points(
    points: Iterable[CellRenderPoint],
) -> tuple[tuple[CellRenderPoint, ...], tuple[CellCluster, ...]]:
    """Arrange cells around semantic component/host anchors, deterministically."""
    buckets: dict[str, list[CellRenderPoint]] = {}
    metadata: dict[str, tuple[str, str]] = {}
    for point in points:
        key, label, family = _group_key(point)
        buckets.setdefault(key, []).append(point)
        metadata[key] = (label, family)

    ordered_keys = sorted(buckets)
    count = len(ordered_keys)
    placed: list[CellRenderPoint] = []
    clusters: list[CellCluster] = []
    golden_angle = math.pi * (3.0 - math.sqrt(5.0))
    ring_radius = max(1.8, 0.72 * math.sqrt(max(count, 1)))
    for index, key in enumerate(ordered_keys):
        label, family = metadata[key]
        angle = index * golden_angle
        center_x = math.cos(angle) * ring_radius
        center_y = math.sin(angle) * ring_radius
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
