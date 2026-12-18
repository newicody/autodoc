"""read-only compatibility observer for the historical ControlProxy pump.

The authorized Scheduler route adapter and the single RouteRuntimeManager own
materialization, generation switches, leases, draining and cleanup. This
observer never writes mmap files and never materializes or publishes routes.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from runtime.controlfs_manifest import RouteManifest
from runtime.controlproxy_active_routes import ActiveRouteRecord
from runtime.controlproxy_prepare import (
    ROUTE_PREPARE_STATUS_SCHEMA,
    RoutePrepareDecision,
)
from runtime.routeproxy_reconciler import build_routeproxy_plan

DEFAULT_TICK_AT = "2026-07-04T20:00:00Z"


class ControlProxyPumpError(RuntimeError):
    """Raised when the read-only ControlProxy observation cannot be built."""


@dataclass(frozen=True)
class PumpActionRecord:
    """One planned route action reported without applying a mutation."""

    route_id: str
    action: str
    status: str
    reason: str
    route_handle: str | None = None

    def to_mapping(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "route_id": self.route_id,
            "action": self.action,
            "status": self.status,
            "reason": self.reason,
        }
        if self.route_handle is not None:
            payload["route_handle"] = self.route_handle
        return payload


@dataclass(frozen=True)
class ControlProxyPumpResult:
    """Compatibility-shaped result of one read-only observation tick."""

    controlfs_root: str
    runtime_root: str
    tick_id: str
    ticked_at: str
    plan_before: dict[str, Any]
    plan_after: dict[str, Any]
    materialized_count: int
    skipped_count: int
    error_count: int
    bus_event_count: int
    bus_context_count: int
    actions: tuple[PumpActionRecord, ...]
    active_records: tuple[ActiveRouteRecord, ...]

    def to_mapping(self) -> dict[str, Any]:
        return {
            "controlfs_root": self.controlfs_root,
            "runtime_root": self.runtime_root,
            "tick_id": self.tick_id,
            "ticked_at": self.ticked_at,
            "plan_before": self.plan_before,
            "plan_after": self.plan_after,
            "materialized_count": self.materialized_count,
            "skipped_count": self.skipped_count,
            "error_count": self.error_count,
            "bus_event_count": self.bus_event_count,
            "bus_context_count": self.bus_context_count,
            "actions": [action.to_mapping() for action in self.actions],
            "active_records": [record.to_mapping() for record in self.active_records],
        }


def tick_controlproxy(
    *,
    controlfs_root: Path | str,
    runtime_root: Path | str,
    tick_id: str = "tick:controlproxy:001",
    ticked_at: str = DEFAULT_TICK_AT,
    publish_bus: bool = True,
) -> ControlProxyPumpResult:
    """Observe desired/active routes without materializing or publishing them.

    publish_bus remains a no-op compatibility argument. Notifications use the
    Scheduler canonical EventBus/CELL_MESSAGE path; this function never
    creates a file-backed event or context journal.
    """

    if not isinstance(publish_bus, bool):
        raise TypeError("publish_bus must be a bool")
    if not isinstance(tick_id, str) or not tick_id.strip():
        raise TypeError("tick_id must be a non-empty string")
    if not isinstance(ticked_at, str) or not ticked_at.strip():
        raise TypeError("ticked_at must be a non-empty string")

    plan_before = build_routeproxy_plan(controlfs_root, include_noop=True)
    actions: list[PumpActionRecord] = []
    for item in plan_before.items:
        if item.action in {"create", "update", "delete"}:
            actions.append(
                PumpActionRecord(
                    route_id=item.route_id,
                    action=item.action,
                    status="skipped",
                    reason=(
                        "route mutation is owned by the authorized SCHEDULER_ROUTE_REQUEST"
                        " adapter and RouteRuntimeManager"
                    ),
                )
            )
        elif item.action == "noop":
            actions.append(
                PumpActionRecord(
                    route_id=item.route_id,
                    action="noop",
                    status="skipped",
                    reason="desired route already matches active route",
                )
            )
        else:
            actions.append(
                PumpActionRecord(
                    route_id=item.route_id,
                    action=str(item.action),
                    status="error",
                    reason=str(item.error or item.reason),
                )
            )

    plan_after = build_routeproxy_plan(controlfs_root, include_noop=True)
    return ControlProxyPumpResult(
        controlfs_root=str(Path(controlfs_root)),
        runtime_root=str(Path(runtime_root)),
        tick_id=tick_id,
        ticked_at=ticked_at,
        plan_before=plan_before.to_mapping(),
        plan_after=plan_after.to_mapping(),
        materialized_count=0,
        skipped_count=sum(1 for action in actions if action.status == "skipped"),
        error_count=sum(1 for action in actions if action.status == "error"),
        bus_event_count=0,
        bus_context_count=0,
        actions=tuple(actions),
        active_records=(),
    )


def route_prepare_decision_from_manifest(
    manifest: RouteManifest,
    *,
    ticked_at: str = DEFAULT_TICK_AT,
    generation: int = 1,
) -> RoutePrepareDecision:
    """Rebuild typed sizing data; never materialize the route."""

    if (
        manifest.slot_size is None
        or manifest.slot_count is None
        or manifest.max_frame_bytes is None
    ):
        raise ControlProxyPumpError(
            "manifest must include slot_size, slot_count and max_frame_bytes"
        )
    if manifest.observed_frame_bytes is None:
        raise ControlProxyPumpError("manifest must include observed_frame_bytes")
    route_handle = f"{manifest.route_id}@g{generation}"
    return RoutePrepareDecision(
        schema=ROUTE_PREPARE_STATUS_SCHEMA,
        request_id=f"prep:{manifest.route_id}:g{generation}",
        route_id=manifest.route_id,
        route_handle=route_handle,
        task_id=manifest.task_id,
        zone=manifest.zone,
        status="ready",
        action="create_route_generation",
        reason="ControlProxy sizing data for the authorized Scheduler flow",
        required_frame_bytes=manifest.observed_frame_bytes,
        current_generation=None,
        next_generation=generation,
        current_slot_size=None,
        slot_size=manifest.slot_size,
        slot_count=manifest.slot_count,
        max_frame_bytes=manifest.max_frame_bytes,
        max_ring_bytes=manifest.slot_size * manifest.slot_count,
        max_prepare_ms=25,
        drain_timeout_ms=100,
        lease_switch_timeout_ms=10,
        notify=manifest.notify,
        overflow_policy=manifest.overflow_policy,
        decided_at=ticked_at,
    )


__all__ = (
    "ControlProxyPumpError",
    "ControlProxyPumpResult",
    "PumpActionRecord",
    "route_prepare_decision_from_manifest",
    "tick_controlproxy",
)
