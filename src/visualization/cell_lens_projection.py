from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import math
from typing import Iterable, Mapping

from context.cell_snapshot import CellSnapshot
from contracts.cell import CellState
from visualization.cell_lens_health import CellHealth, estimate_cell_health


CELL_LENS_PROJECTION_SCHEMA = "missipy.cell_lens_projection.v1"
CellRecord = CellSnapshot | CellState


@dataclass(frozen=True, slots=True)
class CellRenderPoint:
    """Renderer-neutral point derived from an observed cell record."""

    cell_id: str
    source_class: str
    lifecycle_state: str
    x: float
    y: float
    z: float
    size: float
    health_score: float
    status: str
    age: float
    cost: float
    schema: str = CELL_LENS_PROJECTION_SCHEMA
    component_id: str = ""
    activity_type: str = ""
    load: Mapping[str, object] = field(default_factory=dict)
    interactions: tuple[Mapping[str, object], ...] = ()
    observed_at: str = ""

    def to_json_dict(self) -> dict[str, object]:
        return {
            "activity_type": self.activity_type,
            "age": self.age,
            "cell_id": self.cell_id,
            "component_id": self.component_id,
            "cost": self.cost,
            "health_score": self.health_score,
            "interactions": [dict(item) for item in self.interactions],
            "lifecycle_state": self.lifecycle_state,
            "load": dict(self.load),
            "observed_at": self.observed_at,
            "schema": self.schema,
            "size": self.size,
            "source_class": self.source_class,
            "status": self.status,
            "x": self.x,
            "y": self.y,
            "z": self.z,
        }


def latest_snapshot_by_cell(snapshots: Iterable[CellRecord]) -> dict[str, CellRecord]:
    latest: dict[str, CellRecord] = {}
    for snapshot in snapshots:
        latest[snapshot.cell_id] = snapshot
    return latest


def project_cell_snapshot(
    snapshot: CellRecord,
    *,
    health: CellHealth | None = None,
    expected_lifetimes: Mapping[str, float] | None = None,
) -> CellRenderPoint:
    if isinstance(snapshot, CellState):
        x, y = _stable_unit_position(
            snapshot.cell_id,
            snapshot.source_class or snapshot.component_id,
        )
        active_jobs = _nonnegative_number(snapshot.load.get("active_jobs"))
        queue_depth = _nonnegative_number(snapshot.load.get("queue_depth"))
        visible_load = active_jobs + queue_depth
        size = _size_from_load(visible_load)
        freshness_status = str(snapshot.freshness.get("status", "unknown"))
        age = _nonnegative_number(snapshot.freshness.get("age_seconds")) or 0.0
        return CellRenderPoint(
            cell_id=snapshot.cell_id,
            source_class=snapshot.source_class or snapshot.component_id,
            lifecycle_state="observed",
            x=x,
            y=y,
            z=0.2,
            size=size,
            health_score=0.0,
            status=freshness_status,
            age=age,
            cost=0.0,
            component_id=snapshot.component_id,
            activity_type=snapshot.activity_type,
            load=dict(snapshot.load),
            interactions=tuple(dict(item) for item in snapshot.interactions),
            observed_at=snapshot.observed_at,
        )

    current_health = health or estimate_cell_health(
        snapshot, expected_lifetimes=expected_lifetimes
    )
    x, y = _stable_unit_position(snapshot.cell_id, snapshot.source_class)
    z = _lifecycle_z(snapshot.lifecycle_state)
    size = _size_from_cost(snapshot.cost)

    return CellRenderPoint(
        cell_id=snapshot.cell_id,
        source_class=snapshot.source_class,
        lifecycle_state=snapshot.lifecycle_state,
        x=x,
        y=y,
        z=z,
        size=size,
        health_score=current_health.health_score,
        status=current_health.status,
        age=snapshot.age,
        cost=snapshot.cost,
        component_id=snapshot.source_component_id,
        activity_type=snapshot.activity_type,
        load=dict(snapshot.load),
        interactions=tuple(dict(item) for item in snapshot.interactions),
        observed_at=snapshot.observed_at,
    )


def project_cell_snapshots(
    snapshots: Iterable[CellRecord],
    *,
    expected_lifetimes: Mapping[str, float] | None = None,
    latest_only: bool = True,
) -> tuple[CellRenderPoint, ...]:
    materialized: Iterable[CellRecord]
    if latest_only:
        materialized = latest_snapshot_by_cell(snapshots).values()
    else:
        materialized = snapshots

    return tuple(
        project_cell_snapshot(snapshot, expected_lifetimes=expected_lifetimes)
        for snapshot in materialized
    )


def _nonnegative_number(value: object) -> float:
    if isinstance(value, bool):
        return 0.0
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    return number if math.isfinite(number) and number >= 0 else 0.0


def _stable_unit_position(cell_id: str, source_class: str) -> tuple[float, float]:
    """Place cells in stable source-class clusters, not physical coordinates."""
    group_digest = hashlib.sha256(source_class.encode("utf-8")).digest()
    cell_digest = hashlib.sha256(f"{source_class}:{cell_id}".encode("utf-8")).digest()
    group_angle = int.from_bytes(group_digest[:8], "big") / float(2**64 - 1) * math.tau
    group_radius = 0.58 + (int.from_bytes(group_digest[8:16], "big") / float(2**64 - 1)) * 0.18
    local_angle = int.from_bytes(cell_digest[:8], "big") / float(2**64 - 1) * math.tau
    local_radius = math.sqrt(int.from_bytes(cell_digest[8:16], "big") / float(2**64 - 1)) * 0.12
    x = math.cos(group_angle) * group_radius + math.cos(local_angle) * local_radius
    y = math.sin(group_angle) * group_radius + math.sin(local_angle) * local_radius
    return (round(x, 6), round(y, 6))

def _stable_unit_position(cell_id: str, source_class: str) -> tuple[float, float]:
    digest = hashlib.sha256(f"{source_class}:{cell_id}".encode("utf-8")).digest()
    angle_raw = int.from_bytes(digest[0:8], "big") / float(2**64 - 1)
    radius_raw = int.from_bytes(digest[8:16], "big") / float(2**64 - 1)
    angle = angle_raw * math.tau
    radius = math.sqrt(radius_raw)
    return (round(math.cos(angle) * radius, 6), round(math.sin(angle) * radius, 6))


def _lifecycle_z(lifecycle_state: str) -> float:
    order = {
        "created": 0.0,
        "queued": 0.1,
        "running": 0.2,
        "waiting": 0.3,
        "completed": 0.4,
        "failed": 0.5,
        "cancelled": 0.5,
        "dropped": 0.5,
    }
    return order.get(lifecycle_state, 0.0)


def _size_from_cost(cost: float) -> float:
    return round(4.0 + min(16.0, math.sqrt(max(cost, 0.0)) * 1.6), 6)


def _size_from_load(load: float) -> float:
    return round(4.0 + min(16.0, math.sqrt(max(load, 0.0)) * 1.6), 6)
