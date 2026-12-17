"""Route runtime manager for ControlProxy / ControlFS route primitives.

Phase 0103 introduces a single importable runtime facade around the route
helpers added in the previous phases.  The manager intentionally stays below
Scheduler, PolicyEngine, PriorityQueue, Dispatcher and Handler:

- No CLI.
- No OpenRC service and no resident daemon.
- No watcher or inotify loop.
- No Scheduler.run() modification.
- No PriorityQueue, Dispatcher or Component tick contract modification.
- No global priority management.
- No policy decision and no zone authority in ControlProxy.
- No EventBus creation and no bus duplication.
- Route mmap/eventfd is a data plane, not EventBus.
- EventBus remains the canonical cellular transport owned by Scheduler;
  this manager never creates or duplicates it.
- Dispatcher remains EventType -> Handler only.
- PolicyEngine remains minimal admission before queue.
- Specialist branch owns business logic.

RouteRuntimeManager is not a scheduler-like coordinator.  It receives an
already-decided RoutePrepareDecision and performs only route runtime work:
locked generation materialization, lifecycle transitions, final-consumer
retirement of draining generations, closed-generation cleanup and deterministic
table reads.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any, Literal

from runtime.controlproxy_prepare import RoutePrepareDecision
from runtime.controlproxy_route_lease import (
    load_route_generation_lease,
    route_generation_lease_path,
    transition_route_generation_lease,
)
from runtime.route_generation_lifecycle import (
    ClosedRouteGenerationCleanupResult,
    RouteGenerationLifecycleError,
    RouteGenerationLifecycleResult,
    acquire_route_generation_consumer,
    activate_route_generation,
    cleanup_closed_route_generation,
    mark_route_generation_closed,
    mark_route_generation_draining,
    reconcile_abandoned_route_generation_consumers,
    reconcile_route_generation_status_projections,
    release_route_generation_consumer,
    route_generation_cleanup_path,
    switch_active_route_generation,
)
from runtime.route_generation_locked_materializer import (
    materialize_route_generation_candidate_with_lock,
)
from runtime.route_generation_process_identity import (
    RouteGenerationConsumerProcessIdentity,
)
from runtime.route_generation_table import (
    RouteGenerationCandidateResult,
    load_route_generation_table,
)

ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA = "missipy.controlproxy.route_runtime_manager_result.v1"

RouteRuntimeManagerAction = Literal[
    "denied",
    "reuse_active_route",
    "materialize_generation",
    "activate_generation",
    "switch_generation",
    "mark_draining",
    "mark_closed",
    "cleanup_closed",
    "load_table",
    "acquire_consumer",
    "release_consumer",
    "reconcile_draining_generation",
    "reconcile_status_projections",
    "reconcile_consumers",
]


class RouteRuntimeManagerError(ValueError):
    """Raised when the runtime manager receives an incoherent route request."""


@dataclass(frozen=True, slots=True)
class RouteRuntimeManagerConfig:
    """Explicit roots for ControlFS and route runtime data plane files.

    Placement is intentionally explicit.  The manager does not discover
    /dev/shm, does not select a backend implicitly and does not own a bus.
    Callers pass the runtime_root they want to use.
    """

    controlfs_root: Path | str
    runtime_root: Path | str
    blocking_lock: bool = True

    def __post_init__(self) -> None:
        object.__setattr__(self, "controlfs_root", Path(self.controlfs_root))
        object.__setattr__(self, "runtime_root", Path(self.runtime_root))
        if not isinstance(self.blocking_lock, bool):
            raise RouteRuntimeManagerError("blocking_lock must be a bool")


@dataclass(frozen=True, slots=True)
class RouteRuntimeManagerResult:
    """Stable projection returned by RouteRuntimeManager methods."""

    schema: str
    action: RouteRuntimeManagerAction
    route_id: str
    generation: int | None
    status: str
    payload: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.schema != ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA:
            raise RouteRuntimeManagerError("unsupported route runtime manager result schema")
        if not self.route_id:
            raise RouteRuntimeManagerError("route_id is required")
        if not self.status:
            raise RouteRuntimeManagerError("status is required")
        if self.generation is not None and self.generation < 1:
            raise RouteRuntimeManagerError("generation must be positive when provided")
        object.__setattr__(self, "payload", MappingProxyType(dict(self.payload)))

    def to_mapping(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "action": self.action,
            "route_id": self.route_id,
            "generation": self.generation,
            "status": self.status,
            "payload": dict(self.payload),
        }


@dataclass(frozen=True, slots=True)
class RouteRuntimeManager:
    """Single runtime facade for ControlProxy / ControlFS route operations."""

    config: RouteRuntimeManagerConfig

    @classmethod
    def from_roots(
        cls,
        *,
        controlfs_root: Path | str,
        runtime_root: Path | str,
        blocking_lock: bool = True,
    ) -> RouteRuntimeManager:
        """Build a manager from explicit ControlFS and runtime roots."""

        return cls(
            RouteRuntimeManagerConfig(
                controlfs_root=controlfs_root,
                runtime_root=runtime_root,
                blocking_lock=blocking_lock,
            )
        )

    @property
    def controlfs_root(self) -> Path:
        return Path(self.config.controlfs_root)

    @property
    def runtime_root(self) -> Path:
        return Path(self.config.runtime_root)

    def handle_prepare_decision(
        self,
        decision: RoutePrepareDecision,
        *,
        blocking: bool | None = None,
    ) -> RouteRuntimeManagerResult:
        """Apply the runtime effect described by an already-decided prepare result.

        This method does not authorize work and does not calculate priority.  It
        reads the status/action already carried by the RoutePrepareDecision and
        maps it to one route-runtime operation.
        """

        if decision.status == "denied" or decision.action == "deny":
            return self._denied_result(decision)
        if decision.action == "reuse_active":
            return self._reuse_active_result(decision)
        if decision.action in {"create_route_generation", "create_next_generation"}:
            return self.materialize_generation(decision, blocking=blocking)
        raise RouteRuntimeManagerError(f"unsupported route runtime action: {decision.action}")

    def materialize_generation(
        self,
        decision: RoutePrepareDecision,
        *,
        blocking: bool | None = None,
    ) -> RouteRuntimeManagerResult:
        """Materialize one mmap/shm-like route generation under the route lock."""

        result = materialize_route_generation_candidate_with_lock(
            controlfs_root=self.controlfs_root,
            runtime_root=self.runtime_root,
            decision=decision,
            blocking=self.config.blocking_lock if blocking is None else blocking,
        )
        return _result_from_candidate(result)

    def activate_generation(self, *, route_id: str, generation: int) -> RouteRuntimeManagerResult:
        """Mark a candidate generation active."""

        result = activate_route_generation(
            controlfs_root=self.controlfs_root,
            route_id=route_id,
            generation=generation,
        )
        return _result_from_lifecycle("activate_generation", result)

    def switch_generation(
        self,
        *,
        route_id: str,
        previous_generation: int,
        next_generation: int,
        transitioned_at: str | None = None,
    ) -> RouteRuntimeManagerResult:
        """Switch the active route generation and retain the old one draining."""

        result = switch_active_route_generation(
            controlfs_root=self.controlfs_root,
            route_id=route_id,
            previous_generation=previous_generation,
            next_generation=next_generation,
        )
        retirement = self._reconcile_draining_generation(
            route_id=route_id,
            generation=previous_generation,
            transitioned_at=transitioned_at,
        )
        payload = result.to_mapping()
        if retirement is not None:
            payload["previous_generation_retirement"] = retirement
        return RouteRuntimeManagerResult(
            schema=ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA,
            action="switch_generation",
            route_id=result.active_record.route_id,
            generation=result.active_record.generation,
            status="active",
            payload=payload,
        )

    def reconcile_generation_status_projections(
        self,
        *,
        route_id: str,
    ) -> RouteRuntimeManagerResult:
        """Restore status files from the canonical table after interrupted writes."""
        repaired = reconcile_route_generation_status_projections(
            controlfs_root=self.controlfs_root,
            route_id=route_id,
        )
        table = load_route_generation_table(self.controlfs_root, route_id)
        return RouteRuntimeManagerResult(
            schema=ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA,
            action="reconcile_status_projections",
            route_id=route_id,
            generation=None,
            status="reconciled",
            payload={
                "repaired_status_paths": [str(path) for path in repaired],
                "table": table.to_mapping(),
            },
        )

    def reconcile_abandoned_consumers(
        self,
        *,
        route_id: str,
        transitioned_at: str | None = None,
    ) -> RouteRuntimeManagerResult:
        """Reconcile only references whose owning Linux process is proven gone.

        Unknown legacy references and unavailable procfs evidence remain
        retained. Draining generations are retired only after the reconciled
        table shows that no consumer references remain.
        """
        result = reconcile_abandoned_route_generation_consumers(
            controlfs_root=self.controlfs_root,
            route_id=route_id,
        )
        timestamp = transitioned_at or _utc_now()
        retirements: dict[str, Any] = {}
        for record in result.table.generations:
            if record.state == "draining" and not record.active_consumers:
                retirement = self._reconcile_draining_generation(
                    route_id=route_id,
                    generation=record.generation,
                    transitioned_at=timestamp,
                )
                if retirement is not None:
                    retirements[str(record.generation)] = retirement
        latest_table = load_route_generation_table(self.controlfs_root, route_id)
        return RouteRuntimeManagerResult(
            schema=ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA,
            action="reconcile_consumers",
            route_id=route_id,
            generation=None,
            status="reconciled",
            payload={
                "removed_consumer_refs": list(result.removed_consumer_refs),
                "unverified_consumer_refs": list(result.unverified_consumer_refs),
                "retirements": retirements,
                "table": latest_table.to_mapping(),
            },
        )

    def mark_draining(self, *, route_id: str, generation: int) -> RouteRuntimeManagerResult:
        """Mark an active generation draining."""

        result = mark_route_generation_draining(
            controlfs_root=self.controlfs_root,
            route_id=route_id,
            generation=generation,
        )
        return _result_from_lifecycle("mark_draining", result)

    def mark_closed(self, *, route_id: str, generation: int) -> RouteRuntimeManagerResult:
        """Mark a draining generation closed."""

        result = mark_route_generation_closed(
            controlfs_root=self.controlfs_root,
            route_id=route_id,
            generation=generation,
        )
        return _result_from_lifecycle("mark_closed", result)

    def cleanup_closed(
        self,
        *,
        route_id: str,
        generation: int,
        cleaned_at: str = "2026-07-05T00:00:00Z",
    ) -> RouteRuntimeManagerResult:
        """Remove runtime files for one closed generation."""

        result = cleanup_closed_route_generation(
            controlfs_root=self.controlfs_root,
            runtime_root=self.runtime_root,
            route_id=route_id,
            generation=generation,
            cleaned_at=cleaned_at,
        )
        return _result_from_cleanup(result)

    def acquire_consumer(
        self,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
        process_identity: RouteGenerationConsumerProcessIdentity | None = None,
    ) -> RouteRuntimeManagerResult:
        result = acquire_route_generation_consumer(
            controlfs_root=self.controlfs_root,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
            process_identity=process_identity,
        )
        return _result_from_lifecycle("acquire_consumer", result)

    def release_consumer(
        self,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ) -> RouteRuntimeManagerResult:
        """Release one consumer and retire a drained generation when it is safe.

        A retry after the reference was persisted but retirement failed is
        accepted for an already-draining/closed generation. Active generations
        still reject unknown consumer releases.
        """
        table = load_route_generation_table(self.controlfs_root, route_id)
        record = _record_for_generation(table, generation)
        held = consumer_id in record.active_consumers
        if held:
            try:
                result = release_route_generation_consumer(
                    controlfs_root=self.controlfs_root,
                    route_id=route_id,
                    generation=generation,
                    consumer_id=consumer_id,
                )
            except RouteGenerationLifecycleError:
                # A concurrent close may have released this exact reference.
                refreshed = load_route_generation_table(self.controlfs_root, route_id)
                record = _record_for_generation(refreshed, generation)
                if record.state not in {"draining", "closed"} or consumer_id in record.active_consumers:
                    raise
                result = RouteGenerationLifecycleResult(
                    action="consumer_released",
                    table=refreshed,
                    record=record,
                    previous_state=record.state,
                )
        elif record.state in {"draining", "closed"}:
            if record.state == "closed" and record.active_consumers:
                raise RouteRuntimeManagerError(
                    "closed route generation still has active consumers"
                )
            result = RouteGenerationLifecycleResult(
                action="consumer_released",
                table=table,
                record=record,
                previous_state=record.state,
            )
        else:
            # Preserve the lifecycle helper's precise rejection for unknown IDs.
            result = release_route_generation_consumer(
                controlfs_root=self.controlfs_root,
                route_id=route_id,
                generation=generation,
                consumer_id=consumer_id,
            )

        retirement = self._reconcile_draining_generation(
            route_id=route_id,
            generation=generation,
            transitioned_at=_utc_now(),
        )
        latest_table = load_route_generation_table(self.controlfs_root, route_id)
        latest_record = _record_for_generation(latest_table, generation)
        payload = result.to_mapping()
        if retirement is not None:
            payload["retirement"] = retirement
        payload["record"] = latest_record.to_mapping()
        payload["table"] = latest_table.to_mapping()
        return RouteRuntimeManagerResult(
            schema=ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA,
            action="release_consumer",
            route_id=route_id,
            generation=generation,
            status=latest_record.state,
            payload=payload,
        )

    def reconcile_draining_generation(
        self,
        *,
        route_id: str,
        generation: int,
        transitioned_at: str | None = None,
    ) -> RouteRuntimeManagerResult:
        """Retry the safe close/lease/cleanup sequence for one drained generation."""
        retirement = self._reconcile_draining_generation(
            route_id=route_id,
            generation=generation,
            transitioned_at=transitioned_at,
        )
        table = load_route_generation_table(self.controlfs_root, route_id)
        record = _record_for_generation(table, generation)
        payload: dict[str, Any] = {
            "record": record.to_mapping(),
            "table": table.to_mapping(),
        }
        if retirement is not None:
            payload["retirement"] = retirement
        return RouteRuntimeManagerResult(
            schema=ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA,
            action="reconcile_draining_generation",
            route_id=route_id,
            generation=generation,
            status=record.state,
            payload=payload,
        )

    def _reconcile_draining_generation(
        self,
        *,
        route_id: str,
        generation: int,
        transitioned_at: str | None = None,
    ) -> dict[str, Any] | None:
        """Close leases and remove runtime files only after all references leave."""
        timestamp = transitioned_at or _utc_now()
        table = load_route_generation_table(self.controlfs_root, route_id)
        record = _record_for_generation(table, generation)
        if record.state not in {"draining", "closed"}:
            return None

        self._ensure_generation_lease_draining(
            route_id=route_id,
            generation=generation,
            generation_state=record.state,
            transitioned_at=timestamp,
        )
        if record.state == "draining":
            if record.active_consumers:
                return {
                    "status": "draining",
                    "active_consumers": record.active_consumers,
                }
            try:
                mark_route_generation_closed(
                    controlfs_root=self.controlfs_root,
                    route_id=route_id,
                    generation=generation,
                )
            except RouteGenerationLifecycleError:
                # A concurrent reconciler may already have completed this step.
                refreshed = load_route_generation_table(self.controlfs_root, route_id)
                record = _record_for_generation(refreshed, generation)
                if record.state != "closed":
                    raise
            table = load_route_generation_table(self.controlfs_root, route_id)
            record = _record_for_generation(table, generation)

        if record.state != "closed":
            return None
        if record.active_consumers:
            raise RouteRuntimeManagerError(
                "closed route generation still has active consumers"
            )
        self._ensure_generation_lease_closed(
            route_id=route_id,
            generation=generation,
            transitioned_at=timestamp,
        )
        cleanup_status_path = route_generation_cleanup_path(
            self.controlfs_root,
            route_id,
            generation,
        )
        runtime_route_dir = Path(record.runtime_route_dir)
        if cleanup_status_path.is_file() and not runtime_route_dir.exists():
            return {
                "status": "closed",
                "lease_state": "closed" if route_generation_lease_path(
                    self.controlfs_root, route_id, generation
                ).exists() else None,
                "cleanup": {
                    "cleanup_status_path": str(cleanup_status_path),
                    "removed_runtime_route_dir": False,
                    "already_cleaned": True,
                },
            }
        cleanup = self.cleanup_closed(
            route_id=route_id,
            generation=generation,
            cleaned_at=timestamp,
        )
        return {
            "status": "closed",
            "lease_state": "closed" if route_generation_lease_path(
                self.controlfs_root, route_id, generation
            ).exists() else None,
            "cleanup": dict(cleanup.payload),
        }

    def _ensure_generation_lease_draining(
        self,
        *,
        route_id: str,
        generation: int,
        generation_state: str,
        transitioned_at: str,
    ) -> None:
        path = route_generation_lease_path(
            self.controlfs_root,
            route_id,
            generation,
        )
        if not path.exists():
            return
        lease = load_route_generation_lease(
            self.controlfs_root,
            route_id,
            generation,
        )
        if lease.state in {"leased", "active"}:
            transition_route_generation_lease(
                controlfs_root=self.controlfs_root,
                route_id=route_id,
                generation=generation,
                next_state="draining",
                transitioned_at=transitioned_at,
                reason="route generation is draining",
            )
        elif lease.state == "closed" and generation_state != "closed":
            raise RouteRuntimeManagerError(
                "a draining generation cannot retain a closed route lease"
            )
        elif lease.state != "draining" and lease.state != "closed":
            raise RouteRuntimeManagerError("unsupported route-generation lease state")

    def _ensure_generation_lease_closed(
        self,
        *,
        route_id: str,
        generation: int,
        transitioned_at: str,
    ) -> None:
        path = route_generation_lease_path(
            self.controlfs_root,
            route_id,
            generation,
        )
        if not path.exists():
            return
        lease = load_route_generation_lease(
            self.controlfs_root,
            route_id,
            generation,
        )
        if lease.state == "draining":
            transition_route_generation_lease(
                controlfs_root=self.controlfs_root,
                route_id=route_id,
                generation=generation,
                next_state="closed",
                transitioned_at=transitioned_at,
                reason="all route-generation consumers have released their references",
            )
        elif lease.state != "closed":
            raise RouteRuntimeManagerError(
                "closed route generation has a lease outside draining/closed state"
            )

    def load_table(self, route_id: str) -> RouteRuntimeManagerResult:
        """Return the current persisted route generation table."""

        table = load_route_generation_table(self.controlfs_root, route_id)
        return RouteRuntimeManagerResult(
            schema=ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA,
            action="load_table",
            route_id=table.route_id,
            generation=table.active_generation,
            status="loaded",
            payload=table.to_mapping(),
        )

    def _denied_result(self, decision: RoutePrepareDecision) -> RouteRuntimeManagerResult:
        return RouteRuntimeManagerResult(
            schema=ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA,
            action="denied",
            route_id=decision.route_id,
            generation=decision.next_generation,
            status="no_runtime_effect",
            payload=decision.to_mapping(),
        )

    def _reuse_active_result(self, decision: RoutePrepareDecision) -> RouteRuntimeManagerResult:
        return RouteRuntimeManagerResult(
            schema=ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA,
            action="reuse_active_route",
            route_id=decision.route_id,
            generation=decision.current_generation or decision.next_generation,
            status="no_runtime_effect",
            payload=decision.to_mapping(),
        )


def _record_for_generation(table: Any, generation: int) -> Any:
    records = [
        record for record in table.generations
        if record.generation == generation
    ]
    if len(records) != 1:
        raise RouteRuntimeManagerError(
            "route generation table does not contain exactly one requested generation"
        )
    return records[0]


def _utc_now() -> str:
    return datetime.now(tz=UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _result_from_candidate(result: RouteGenerationCandidateResult) -> RouteRuntimeManagerResult:
    return RouteRuntimeManagerResult(
        schema=ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA,
        action="materialize_generation",
        route_id=result.record.route_id,
        generation=result.record.generation,
        status=result.record.state,
        payload=result.to_mapping(),
    )


def _result_from_lifecycle(
    action: Literal["activate_generation", "mark_draining", "mark_closed", "acquire_consumer", "release_consumer"],
    result: RouteGenerationLifecycleResult,
) -> RouteRuntimeManagerResult:
    return RouteRuntimeManagerResult(
        schema=ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA,
        action=action,
        route_id=result.record.route_id,
        generation=result.record.generation,
        status=result.record.state,
        payload=result.to_mapping(),
    )


def _result_from_cleanup(result: ClosedRouteGenerationCleanupResult) -> RouteRuntimeManagerResult:
    status = "removed" if result.removed_runtime_route_dir else "already_absent"
    return RouteRuntimeManagerResult(
        schema=ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA,
        action="cleanup_closed",
        route_id=result.route_id,
        generation=result.generation,
        status=status,
        payload=result.to_mapping(),
    )


__all__ = (
    "ROUTE_RUNTIME_MANAGER_RESULT_SCHEMA",
    "RouteRuntimeManager",
    "RouteRuntimeManagerAction",
    "RouteRuntimeManagerConfig",
    "RouteRuntimeManagerError",
    "RouteRuntimeManagerResult",
)
