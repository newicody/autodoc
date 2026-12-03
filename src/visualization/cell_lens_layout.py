from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
import hashlib
import math
import re
from typing import Iterable, Mapping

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

    # Older journals used one process/resource reference as component_id.
    # Preserve their data while placing those cells under their real publisher.
    host = str(point.host_ref or point.provenance.get("host_ref") or "unknown-host")
    host_slug = re.sub(r"[^a-z0-9]+", "-", host.lower()).strip("-") or "unknown-host"
    if point.activity_type == "process" or family == "process":
        if component_id.startswith("process:"):
            component_id = f"component:linux-process-collector:{host_slug}"
        explicit_name = explicit_name or "Collecteur de processus Linux"
    elif point.activity_type.startswith("hardware.") or family == "hardware":
        if component_id.startswith("resource:"):
            component_id = f"component:linux-hardware-collector:{host_slug}"
        explicit_name = explicit_name or "Collecteur matériel Linux"

    label = str(explicit_name or activity.get("name") or activity.get("model") or "").strip()
    if not label:
        label = _humanize(component_id)
    role = str(activity.get("role") or lens.get("role") or "").strip()
    description = str(activity.get("description") or lens.get("description") or "").strip()
    return component_id, label, family, role, description


def _unit_hash(value: str) -> tuple[float, float]:
    digest = hashlib.sha256(value.encode("utf-8")).digest()
    angle = int.from_bytes(digest[:8], "big") / float(2**64 - 1) * math.tau
    radius = math.sqrt(int.from_bytes(digest[8:16], "big") / float(2**64 - 1))
    return angle, radius


_FAMILY_SECTORS = {
    "scheduler": -math.pi / 2,
    "scheduler-component": -math.pi / 2,
    "scheduler-handler": -math.pi / 2 + 0.30,
    "component": -math.pi / 4,
    "hardware": 0.0,
    "process": math.pi / 4,
    "openvino": math.pi / 2,
    "inference": 3 * math.pi / 4,
    "qdrant": math.pi,
    "persistence": -3 * math.pi / 4,
}


_FAMILY_LABELS = {
    "scheduler": "Kernel & Scheduler",
    "scheduler-component": "Composants internes du Scheduler",
    "scheduler-handler": "Handlers du Scheduler",
    "component": "Composants applicatifs",
    "hardware": "Infrastructure matérielle",
    "process": "Processus observés",
    "openvino": "Services OpenVINO",
    "inference": "Inférence",
    "qdrant": "Projection vectorielle",
    "persistence": "Persistance",
}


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
    for component_id in sorted(buckets):
        label, family, role, description = metadata[component_id]
        # Functional families occupy stable sectors; components of the same
        # family stay together instead of being scattered by unrelated hashes.
        zone_family = (
            "scheduler" if family in {"scheduler-component", "scheduler-handler"}
            else family
        )
        family_angle = _FAMILY_SECTORS.get(
            family, _unit_hash("family:" + zone_family)[0]
        )
        local_angle, radial = _unit_hash(component_id)
        angle = family_angle + (local_angle / math.tau - 0.5) * 0.44
        distance = 8.5 + radial * 1.3
        center_x = math.cos(angle) * distance
        center_y = math.sin(angle) * distance
        members = sorted(buckets[component_id], key=lambda item: item.cell_id)
        member_count = len(members)
        # A sphere has a 0.235 world-unit radius in Cell Lens. The previous
        # hash-only scatter could put two centers closer than one diameter,
        # making independent cells look like a single doubled/elliptical mesh.
        # Use a deterministic golden-angle spiral with a minimum 0.52 spacing.
        base_angle = _unit_hash("component-layout:" + component_id)[0]
        golden_angle = math.pi * (3.0 - math.sqrt(5.0))
        outer_spread = 0.52 * math.sqrt(max(0, member_count - 1))
        radius = max(0.42, outer_spread + 0.30)
        positioned: list[CellRenderPoint] = []
        for index, point in enumerate(members):
            spread = 0.52 * math.sqrt(index)
            cell_angle = base_angle + index * golden_angle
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
            zone_id=zone_family,
            zone_label=_FAMILY_LABELS.get(zone_family, _humanize(zone_family)),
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
