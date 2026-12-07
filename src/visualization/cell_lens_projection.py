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


def _json_value(value: object) -> object:
    if isinstance(value, Mapping):
        return {
            str(key): _json_value(item)
            for key, item in value.items()
        }
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    return value


def _json_mapping(value: Mapping[str, object]) -> dict[str, object]:
    return {str(key): _json_value(item) for key, item in value.items()}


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
    health_score: float | None
    status: str
    age: float | None
    cost: float | None
    schema: str = CELL_LENS_PROJECTION_SCHEMA
    component_id: str = ""
    task_id: str = ""
    activity_type: str = ""
    load: Mapping[str, object] = field(default_factory=dict)
    interactions: tuple[Mapping[str, object], ...] = ()
    observed_at: str = ""
    host_ref: str = ""
    process_ref: str = ""
    resource_ref: str = ""
    activity: Mapping[str, object] = field(default_factory=dict)
    provenance: Mapping[str, object] = field(default_factory=dict)
    capabilities: tuple[str, ...] = ()
    needs: tuple[str, ...] = ()
    freshness: Mapping[str, object] = field(default_factory=dict)

    def to_json_dict(self) -> dict[str, object]:
        return {
            "activity_type": self.activity_type,
            "age": self.age,
            "cell_id": self.cell_id,
            "component_id": self.component_id,
            "task_id": self.task_id,
            "cost": self.cost,
            "health_score": self.health_score,
            "host_ref": self.host_ref,
            "process_ref": self.process_ref,
            "resource_ref": self.resource_ref,
            "activity": _json_mapping(self.activity),
            "provenance": _json_mapping(self.provenance),
            "capabilities": list(self.capabilities),
            "needs": list(self.needs),
            "freshness": _json_mapping(self.freshness),
            "interactions": [_json_mapping(item) for item in self.interactions],
            "lifecycle_state": self.lifecycle_state,
            "load": _json_mapping(self.load),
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
        size = _size_from_observed_state(snapshot)
        freshness_status = str(
            snapshot.freshness.get("status", snapshot.freshness.get("state", "unknown"))
        )
        age = _optional_nonnegative_number(snapshot.freshness.get("age_seconds"))
        host_ref = str(snapshot.provenance.get("host_ref", ""))
        process_ref = str(snapshot.provenance.get("process_ref", ""))
        resource_ref = str(snapshot.provenance.get("resource_ref", ""))
        return CellRenderPoint(
            cell_id=snapshot.cell_id,
            source_class=snapshot.source_class or snapshot.component_id,
            lifecycle_state=_observed_lifecycle(snapshot.activity),
            x=x,
            y=y,
            z=0.2,
            size=size,
            health_score=None,
            status=freshness_status,
            age=age,
            cost=None,
            component_id=snapshot.component_id,
            task_id=snapshot.task_id,
            activity_type=snapshot.activity_type,
            load=_json_mapping(snapshot.load),
            interactions=tuple(_json_mapping(item) for item in snapshot.interactions),
            observed_at=snapshot.observed_at,
            host_ref=host_ref,
            process_ref=process_ref,
            resource_ref=resource_ref,
            activity=_json_mapping(snapshot.activity),
            provenance=_json_mapping(snapshot.provenance),
            capabilities=tuple(snapshot.capabilities),
            needs=tuple(snapshot.needs),
            freshness=_json_mapping(snapshot.freshness),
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
        task_id=snapshot.source_task_id,
        activity_type=snapshot.activity_type,
        load=_json_mapping(snapshot.load),
        interactions=tuple(_json_mapping(item) for item in snapshot.interactions),
        observed_at=snapshot.observed_at,
        activity=_json_mapping(snapshot.activity),
        provenance=_json_mapping(snapshot.provenance),
        host_ref=str(snapshot.provenance.get("host_ref", "")),
        process_ref=str(snapshot.provenance.get("process_ref", "")),
        resource_ref=str(snapshot.provenance.get("resource_ref", "")),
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


def _optional_nonnegative_number(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and number >= 0 else None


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


def _size_from_observed_state(snapshot: CellState) -> float:
    if snapshot.activity_type.startswith("hardware."):
        metrics = snapshot.activity.get("metrics", ())
        percentages = []
        if isinstance(metrics, (tuple, list)):
            for metric in metrics:
                if not isinstance(metric, Mapping):
                    continue
                if metric.get("metric") not in {"cpu.utilization", "memory.utilization"}:
                    continue
                value = _optional_nonnegative_number(metric.get("value"))
                if value is not None:
                    percentages.append(value)
        return _size_from_percent(max(percentages)) if percentages else 6.0

    if snapshot.activity_type == "process":
        cpu = _optional_nonnegative_number(snapshot.load.get("cpu.utilization"))
        rss = _optional_nonnegative_number(snapshot.load.get("memory.rss_bytes"))
        cpu_weight = math.sqrt(min(cpu, 400.0)) * 0.8 if cpu is not None else 0.0
        memory_weight = math.log2(1.0 + rss / (1024.0 * 1024.0)) * 0.5 if rss is not None else 0.0
        if cpu is None and rss is None:
            return 6.0
        return round(4.0 + min(16.0, cpu_weight + memory_weight), 6)

    known_loads = (
        _optional_nonnegative_number(snapshot.load.get("active_jobs")),
        _optional_nonnegative_number(snapshot.load.get("queue_depth")),
    )
    visible_loads = tuple(value for value in known_loads if value is not None)
    if not visible_loads:
        return 6.0
    return round(4.0 + min(16.0, math.sqrt(sum(visible_loads)) * 1.6), 6)


def _size_from_percent(value: float) -> float:
    return round(4.0 + min(16.0, math.sqrt(min(value, 400.0)) * 0.8), 6)


def _observed_lifecycle(activity: Mapping[str, object]) -> str:
    """Normalize producer lifecycle vocabulary without guessing from age."""
    raw = str(activity.get("lifecycle_state") or activity.get("status") or "").strip().lower()
    aliases = {
        "new": "created", "created": "created", "declared": "created",
        "queued": "queued", "pending": "queued",
        "running": "running", "active": "running", "started": "running",
        "dispatching": "running", "stopping": "running",
        "waiting": "waiting", "suspended": "waiting", "paused": "waiting",
        "completed": "completed", "complete": "completed",
        "success": "completed", "succeeded": "completed",
        "stopped": "cancelled", "cancelled": "cancelled",
        "canceled": "cancelled", "terminated": "cancelled", "closed": "cancelled",
        "failed": "failed", "error": "failed", "dropped": "dropped",
    }
    return aliases.get(raw, "observed")
