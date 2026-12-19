"""Bind an authorized Scheduler route request to explicit ControlProxy roots.

This module is the concrete one-argument adapter expected by
``runtime.controlproxy_scheduler_handler``.  It does not decide admission or
security policy: ``SchedulerRouteRequest`` has already been authorized by the
canonical Scheduler path.  Its narrow responsibilities are:

* require an explicit ControlFS root;
* prepare the existing explicit ``/dev/shm`` route runtime root;
* persist one idempotent desired-route manifest on the temporary ControlFS
  declarative surface;
* delegate generation allocation and lifecycle effects to the existing
  RouteRuntimeManager;
* retain one RouteLease record per generation.

No Scheduler, Dispatcher, PriorityQueue, EventBus, daemon, thread, process,
SQL store, Qdrant client or durable JSON queue is created here.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from contracts.report_io import JsonReportWritePolicy, write_json_report_atomic
from runtime.controlfs_manifest import (
    ROUTE_MANIFEST_SCHEMA,
    RouteManifest,
    load_desired_route_manifest,
    route_manifest_path,
)
from runtime.controlproxy_prepare import (
    ROUTE_PREPARE_REQUEST_SCHEMA,
    RoutePrepareDecision,
    RoutePrepareRequest,
    decide_route_prepare,
)
from runtime.controlproxy_route_lease import (
    acquire_route_generation_lease,
    load_route_generation_lease,
    route_generation_lease_path,
    transition_route_generation_lease,
)
from runtime.route_dev_shm_runtime import prepare_dev_shm_route_runtime_root
from runtime.route_generation_lock import acquire_route_generation_lock
from runtime.route_generation_table import (
    RouteGenerationRecord,
    RouteGenerationTable,
    RouteGenerationTableError,
    load_route_generation_table,
    route_handle_for_generation,
)
from runtime.route_paths import route_dir_for_handle
from runtime.route_runtime_manager import RouteRuntimeManager
from runtime.scheduler_route_adapter import (
    SCHEDULER_ROUTE_REPLY_SCHEMA,
    SchedulerRouteReply,
    SchedulerRouteRequest,
)
from runtime.shm_runtime_schema import ROUTE_MESSAGE_SCHEMA

_CONTROL_ROUTE_ZONE = "scheduler"
_CONTROL_ROUTE_PRODUCER = "scheduler"
_CONTROL_ROUTE_CONSUMER = "love_laboratory"
_CONTROL_ROUTE_MIN_FRAME_BYTES = 4096
_CONTROLFS_REPLAY_VOLATILE_FIELDS = frozenset({"created_at"})


class ControlProxySchedulerAdapterError(RuntimeError):
    """Raised when the explicit Scheduler-to-ControlProxy binding is invalid."""


def handle_scheduler_route_request(
    request: object,
    *,
    controlfs_root: str | Path | None = None,
) -> SchedulerRouteReply:
    """Handle an authorized Scheduler request through the generation runtime.

    The canonical Scheduler supplies the authorization decision. This adapter
    persists the declarative route, asks the single RouteRuntimeManager to
    materialize/switch generations, and keeps one lease file per generation.
    It does not invoke the legacy pump or create another orchestration path.
    """
    parsed = _parse_authorized_request(request)
    controlfs_root = _explicit_controlfs_root(controlfs_root)
    runtime_binding = prepare_dev_shm_route_runtime_root()
    manager = RouteRuntimeManager.from_roots(
        controlfs_root=controlfs_root,
        runtime_root=runtime_binding.runtime_root,
    )
    manager.reconcile_generation_status_projections(route_id=parsed.route_id)
    manager.reconcile_abandoned_consumers(
        route_id=parsed.route_id,
        transitioned_at=parsed.requested_at,
    )
    manifest = ensure_desired_scheduler_route_manifest(
        controlfs_root=controlfs_root,
        request=parsed,
    )
    _prepare_request, base_decision = _prepare_request_and_decision_from_request(parsed)

    record, previous_active = _resolve_scheduler_route_generation(
        manager=manager,
        request=parsed,
        manifest=manifest,
        base_decision=base_decision,
    )
    _validate_generation_runtime_binding(manager, record)

    if record.state == "candidate" and parsed.activate:
        if previous_active is None:
            manager.activate_generation(
                route_id=parsed.route_id,
                generation=record.generation,
            )
        elif previous_active.generation != record.generation:
            manager.switch_generation(
                route_id=parsed.route_id,
                previous_generation=previous_active.generation,
                next_generation=record.generation,
                transitioned_at=parsed.requested_at,
            )
        table = load_route_generation_table(controlfs_root, parsed.route_id)
        record = _generation_record(table, record.generation)

    # Retry finalization after a process interruption between generation
    # switch, lease transition, final consumer release and runtime cleanup.
    table = load_route_generation_table(controlfs_root, parsed.route_id)
    for generation_record in table.generations:
        if generation_record.state in {"draining", "closed"}:
            manager.reconcile_draining_generation(
                route_id=parsed.route_id,
                generation=generation_record.generation,
                transitioned_at=parsed.requested_at,
            )

    lease, reused_lease = acquire_route_generation_lease(
        controlfs_root=controlfs_root,
        route_id=parsed.route_id,
        generation=record.generation,
        holder=parsed.holder,
        scope=parsed.scope,
        task_id=parsed.task_id,
        ttl_seconds=parsed.ttl_seconds,
        acquired_at=parsed.requested_at,
    )
    if record.state == "active" and lease.state == "leased":
        transition_route_generation_lease(
            controlfs_root=controlfs_root,
            route_id=parsed.route_id,
            generation=record.generation,
            next_state="active",
            transitioned_at=parsed.requested_at,
            reason="Scheduler activated the route generation",
        )
        lease = load_route_generation_lease(
            controlfs_root,
            parsed.route_id,
            record.generation,
        )

    lease_path = route_generation_lease_path(
        controlfs_root,
        parsed.route_id,
        record.generation,
    )
    return SchedulerRouteReply(
        schema=SCHEDULER_ROUTE_REPLY_SCHEMA,
        request_id=parsed.request_id,
        status="ready",
        route_id=parsed.route_id,
        route_handle=record.route_handle,
        task_id=record.task_id,
        holder=parsed.holder,
        scope=parsed.scope,
        lease_id=lease.lease_id,
        lease_state=lease.state,
        policy_decision_id=parsed.policy_decision_id,
        ring_path=record.ring_path,
        mmap_status_path=record.mmap_status_path,
        active_status_path=record.controlfs_generation_status_path,
        lease_path=str(lease_path),
        reused_existing_lease=reused_lease,
        bus_event_count=0,
        bus_context_count=0,
        replied_at=parsed.requested_at,
    )


def _resolve_scheduler_route_generation(
    *,
    manager: RouteRuntimeManager,
    request: SchedulerRouteRequest,
    manifest: RouteManifest,
    base_decision: RoutePrepareDecision,
) -> tuple[RouteGenerationRecord, RouteGenerationRecord | None]:
    """Reuse an exact replay/adequate active generation or materialize its successor."""
    table = load_route_generation_table(manager.controlfs_root, request.route_id)
    active = (
        _generation_record(table, table.active_generation)
        if table.active_generation is not None
        else None
    )
    candidates = [record for record in table.generations if record.state == "candidate"]
    matching = [
        record
        for record in table.generations
        if record.source_request_id == base_decision.request_id
    ]
    if len(matching) > 1:
        raise ControlProxySchedulerAdapterError(
            "Scheduler route replay matches more than one generation"
        )
    if matching:
        record = matching[0]
        if record.state not in {"candidate", "active"}:
            raise ControlProxySchedulerAdapterError(
                "Scheduler route replay refers to a generation that is no longer usable"
            )
        _ensure_generation_matches_manifest(record, manifest, request)
        if record.state == "active" and (
            active is None or active.generation != record.generation
        ):
            raise ControlProxySchedulerAdapterError(
                "Scheduler route replay does not identify the active generation"
            )
        if any(item.generation != record.generation for item in candidates):
            raise ControlProxySchedulerAdapterError(
                "another route generation candidate is already awaiting activation"
            )
        return record, active

    if candidates:
        raise ControlProxySchedulerAdapterError(
            "a different route generation candidate is awaiting activation"
        )

    if active is not None:
        if active.task_id != request.task_id:
            raise ControlProxySchedulerAdapterError(
                "active route generation belongs to another task"
            )
        _validate_generation_runtime_binding(manager, active)
        if active.max_frame_bytes >= base_decision.required_frame_bytes:
            reuse_decision = replace(
                base_decision,
                route_handle=active.route_handle,
                current_generation=active.generation,
                next_generation=active.generation,
                current_slot_size=active.slot_size,
                slot_size=active.slot_size,
                slot_count=active.slot_count,
                max_frame_bytes=active.max_frame_bytes,
                action="reuse_active",
                reason="active route generation satisfies the Scheduler request",
            )
            manager.handle_prepare_decision(reuse_decision)
            return active, active

    generation = table.next_generation
    decision = replace(
        base_decision,
        route_handle=route_handle_for_generation(request.route_id, generation),
        current_generation=active.generation if active is not None else None,
        next_generation=generation,
        current_slot_size=active.slot_size if active is not None else None,
        action="create_next_generation" if active is not None else "create_route_generation",
        reason=(
            "materialize a successor generation before switching the active route"
            if active is not None
            else "materialize the first generation for the authorized Scheduler route"
        ),
    )
    try:
        manager.materialize_generation(decision)
    except RouteGenerationTableError:
        # Another identical Scheduler replay may have won the generation lock
        # and persisted this exact request while this caller waited for it.
        replay_table = load_route_generation_table(
            manager.controlfs_root,
            request.route_id,
        )
        replay_matches = [
            item
            for item in replay_table.generations
            if item.source_request_id == decision.request_id
        ]
        if len(replay_matches) != 1 or replay_matches[0].state not in {
            "candidate",
            "active",
        }:
            raise
        replayed = replay_matches[0]
        if replayed.generation != generation:
            raise ControlProxySchedulerAdapterError(
                "concurrent Scheduler replay resolved to an unexpected generation"
            )
        _ensure_generation_matches_manifest(replayed, manifest, request)
        replay_active = (
            _generation_record(replay_table, replay_table.active_generation)
            if replay_table.active_generation is not None
            else None
        )
        return replayed, replay_active

    updated_table = load_route_generation_table(manager.controlfs_root, request.route_id)
    record = _generation_record(updated_table, generation)
    _ensure_generation_matches_manifest(record, manifest, request)
    return record, active


def _validate_generation_runtime_binding(
    manager: RouteRuntimeManager,
    record: RouteGenerationRecord,
) -> None:
    """Validate metadata paths without requiring a data-plane ring to exist.

    New generation records have no mmap paths. Older committed records may
    retain both legacy paths; those paths must remain canonical and non-symlink,
    but their file presence is not a replay precondition.
    """
    expected_handle = route_handle_for_generation(record.route_id, record.generation)
    if record.route_handle != expected_handle:
        raise ControlProxySchedulerAdapterError(
            "route generation handle does not match its committed identity"
        )

    expected_dir = route_dir_for_handle(manager.runtime_root, expected_handle)
    if Path(record.runtime_route_dir) != expected_dir:
        raise ControlProxySchedulerAdapterError(
            "committed route generation runtime path does not match the configured root"
        )
    if (
        manager.runtime_root.is_symlink()
        or expected_dir.parent.is_symlink()
        or expected_dir.is_symlink()
    ):
        raise ControlProxySchedulerAdapterError(
            "committed route generation runtime directory is unsafe"
        )
    if expected_dir.exists() and not expected_dir.is_dir():
        raise ControlProxySchedulerAdapterError(
            "committed route generation runtime path is not a directory"
        )

    legacy_paths = (
        (record.ring_path, expected_dir / "ring.bin"),
        (record.mmap_status_path, expected_dir / "status.json"),
    )
    for configured, expected in legacy_paths:
        if configured is None:
            continue
        if Path(configured) != expected:
            raise ControlProxySchedulerAdapterError(
                "legacy mmap path does not match the committed generation identity"
            )
        if expected.is_symlink():
            raise ControlProxySchedulerAdapterError(
                "legacy mmap path must not be a symlink"
            )
        if expected.exists() and not expected.is_file():
            raise ControlProxySchedulerAdapterError(
                "legacy mmap artifact path is not a regular file"
            )


def _generation_record(
    table: RouteGenerationTable,
    generation: int,
) -> RouteGenerationRecord:
    records = [
        record for record in table.generations
        if record.generation == generation
    ]
    if len(records) != 1:
        raise ControlProxySchedulerAdapterError(
            "route generation table does not contain exactly one requested generation"
        )
    return records[0]


def _ensure_generation_matches_manifest(
    record: RouteGenerationRecord,
    manifest: RouteManifest,
    request: SchedulerRouteRequest,
) -> None:
    expected = (
        ("route_id", request.route_id),
        ("task_id", request.task_id),
        ("zone", manifest.zone),
        ("slot_size", manifest.slot_size),
        ("slot_count", manifest.slot_count),
        ("max_frame_bytes", manifest.max_frame_bytes),
    )
    for field_name, value in expected:
        if getattr(record, field_name) != value:
            raise ControlProxySchedulerAdapterError(
                f"route generation {field_name} does not match the accepted manifest"
            )


def ensure_desired_scheduler_route_manifest(
    *,
    controlfs_root: Path | str,
    request: SchedulerRouteRequest | Mapping[str, Any],
) -> RouteManifest:
    """Create, replay, or advance the desired sizing for a new route generation.

    Identity, task, scope and TTL changes remain conflicts. A sizing-only update
    is accepted only for a new request while an existing generation is active
    and no other candidate is pending. Replays of older generations cannot
    roll the desired manifest backwards.
    """
    parsed = (
        request
        if isinstance(request, SchedulerRouteRequest)
        else SchedulerRouteRequest.from_mapping(request)
    )
    root = _validated_controlfs_root(controlfs_root)
    expected = _desired_manifest_from_request(parsed)
    path = route_manifest_path(root, parsed.route_id)

    existing = _load_existing_manifest(path, root=root, route_id=parsed.route_id)
    if existing is None:
        _write_manifest_create_only(path, expected)
        stored = load_desired_route_manifest(root, parsed.route_id)
        _ensure_same_manifest(stored, expected)
        return stored

    legacy_transport_upgrade = _is_legacy_mmap_manifest_for_eventbus(
        existing,
        expected,
    )
    if legacy_transport_upgrade:
        existing = replace(
            existing,
            transport=expected.transport,
            notify=None,
            overflow_policy=None,
        )

    actual_replay = _manifest_replay_mapping(existing)
    expected_replay = _manifest_replay_mapping(expected)
    if actual_replay == expected_replay:
        if not legacy_transport_upgrade:
            return existing
        with acquire_route_generation_lock(
            controlfs_root=root,
            route_id=parsed.route_id,
        ):
            current = _load_existing_manifest(path, root=root, route_id=parsed.route_id)
            if current is None:
                raise ControlProxySchedulerAdapterError(
                    "ControlFS desired manifest disappeared during transport migration"
                )
            if _is_legacy_mmap_manifest_for_eventbus(current, expected):
                current = replace(
                    current,
                    transport=expected.transport,
                    notify=None,
                    overflow_policy=None,
                )
            elif _manifest_replay_mapping(current) != expected_replay:
                _ensure_same_manifest(current, expected)
                return current
            _write_manifest_replace(path, current)
        stored = load_desired_route_manifest(root, parsed.route_id)
        _ensure_same_manifest(stored, expected)
        return stored

    differing_fields = {
        key
        for key in set(actual_replay) | set(expected_replay)
        if actual_replay.get(key) != expected_replay.get(key)
    }
    sizing_fields = {
        "slot_size",
        "slot_count",
        "max_frame_bytes",
        "observed_frame_bytes",
    }
    if not differing_fields or not differing_fields.issubset(sizing_fields):
        _ensure_same_manifest(existing, expected)

    request_source_id = f"prep:{parsed.request_id}"
    with acquire_route_generation_lock(
        controlfs_root=root,
        route_id=parsed.route_id,
    ):
        table = load_route_generation_table(root, parsed.route_id)
        matching = [
            record for record in table.generations
            if record.source_request_id == request_source_id
        ]
        if matching:
            state = matching[0].state
            reason = (
                "older or already allocated request cannot change its generation sizing"
                if state in {"draining", "closed"}
                else "request replay cannot change the allocated generation sizing"
            )
            raise ControlProxySchedulerAdapterError(reason)

        if table.active_generation is None:
            _ensure_same_manifest(existing, expected)
            raise ControlProxySchedulerAdapterError(
                "sizing changes require an active route generation"
            )

        active = _generation_record(table, table.active_generation)
        if any(record.state == "candidate" for record in table.generations):
            raise ControlProxySchedulerAdapterError(
                "a route generation candidate is already awaiting activation"
            )
        _ensure_generation_matches_manifest(active, existing, parsed)
        if active.source_request_id == request_source_id:
            raise ControlProxySchedulerAdapterError(
                "an allocated route request cannot change its generation sizing"
            )
        # Keep the existing desired manifest when its active generation
        # metadata already satisfies the actual frame size; sizing headroom
        # alone is not a reason to publish a larger desired generation.
        if active.max_frame_bytes >= int(expected.observed_frame_bytes or 0):
            if legacy_transport_upgrade:
                _write_manifest_replace(path, existing)
            return existing
        _write_manifest_replace(path, expected)

    stored = load_desired_route_manifest(root, parsed.route_id)
    _ensure_same_manifest(stored, expected)
    return stored


def _parse_authorized_request(request: object) -> SchedulerRouteRequest:
    if isinstance(request, SchedulerRouteRequest):
        return request
    if not isinstance(request, Mapping):
        raise ControlProxySchedulerAdapterError(
            "Scheduler route request must be a mapping or SchedulerRouteRequest"
        )
    try:
        return SchedulerRouteRequest.from_mapping(request)
    except (TypeError, ValueError, RuntimeError) as exc:
        raise ControlProxySchedulerAdapterError(str(exc)) from exc


def _explicit_controlfs_root(value: str | Path | None) -> Path:
    if value is None or not str(value).strip():
        raise ControlProxySchedulerAdapterError(
            "controlfs_root must be provided by the loaded application paths"
        )
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise ControlProxySchedulerAdapterError(
            "configured ControlFS root must be an absolute path"
        )
    return _validated_controlfs_root(path)


def _validated_controlfs_root(value: Path | str) -> Path:
    root = Path(value)
    if not root.is_absolute():
        raise ControlProxySchedulerAdapterError(
            "ControlFS root must be an absolute path"
        )
    if root.is_symlink():
        raise ControlProxySchedulerAdapterError(
            "ControlFS root must not be a symlink"
        )
    root.mkdir(parents=True, exist_ok=True)
    if root.is_symlink() or not root.is_dir():
        raise ControlProxySchedulerAdapterError(
            "ControlFS root must be a real directory"
        )
    return root


def _prepare_request_and_decision_from_request(
    request: SchedulerRouteRequest,
) -> tuple[RoutePrepareRequest, RoutePrepareDecision]:
    canonical_request = json.dumps(
        request.to_mapping(),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    required_frame_bytes = max(
        _CONTROL_ROUTE_MIN_FRAME_BYTES,
        len(canonical_request) + 1024,
    )
    prepare_request = RoutePrepareRequest.from_mapping(
        {
            "schema": ROUTE_PREPARE_REQUEST_SCHEMA,
            "request_id": f"prep:{request.request_id}",
            "route_id": request.route_id,
            "task_id": request.task_id,
            "zone": _CONTROL_ROUTE_ZONE,
            "scope": request.scope,
            "producer": _CONTROL_ROUTE_PRODUCER,
            "consumer": _CONTROL_ROUTE_CONSUMER,
            "required_frame_bytes": required_frame_bytes,
            "message_schema": ROUTE_MESSAGE_SCHEMA,
            "payload_kind": "scheduler_route_refs",
            "ttl_seconds": request.ttl_seconds,
            "requested_by": "scheduler",
            "requested_at": request.requested_at,
        }
    )
    decision = decide_route_prepare(
        prepare_request,
        decided_at=request.requested_at,
    )
    if decision.status != "ready":
        raise ControlProxySchedulerAdapterError(
            "ControlProxy sizing denied the Scheduler route: " + decision.reason
        )
    required_values = {
        "slot_size": decision.slot_size,
        "slot_count": decision.slot_count,
        "max_frame_bytes": decision.max_frame_bytes,
    }
    missing = sorted(name for name, value in required_values.items() if value is None)
    if missing:
        raise ControlProxySchedulerAdapterError(
            "ControlProxy sizing result is incomplete: " + ", ".join(missing)
        )
    return prepare_request, decision


def _desired_manifest_from_request(request: SchedulerRouteRequest) -> RouteManifest:
    prepare_request, decision = _prepare_request_and_decision_from_request(request)
    return RouteManifest.from_mapping(
        {
            "schema": ROUTE_MANIFEST_SCHEMA,
            "route_id": request.route_id,
            "task_id": request.task_id,
            "zone": _CONTROL_ROUTE_ZONE,
            "scope": request.scope,
            "producer": _CONTROL_ROUTE_PRODUCER,
            "consumer": _CONTROL_ROUTE_CONSUMER,
            "ttl_seconds": request.ttl_seconds,
            "mode": "rw",
            "message_schema": ROUTE_MESSAGE_SCHEMA,
            "created_by": "scheduler",
            "created_at": request.requested_at,
            "transport": "eventbus.memfd",
            "slot_size": decision.slot_size,
            "slot_count": decision.slot_count,
            "max_frame_bytes": decision.max_frame_bytes,
            "sizing_source": "scheduler.route_request.refs_only",
            "observed_frame_bytes": prepare_request.required_frame_bytes,
        }
    )


def _is_legacy_mmap_manifest_for_eventbus(
    actual: RouteManifest,
    expected: RouteManifest,
) -> bool:
    """Recognize only the metadata-only upgrade from the former mmap manifest."""
    if (
        actual.transport != "mmap.fixed_slot"
        or expected.transport != "eventbus.memfd"
        or actual.notify is None
        or actual.overflow_policy is None
        or expected.notify is not None
        or expected.overflow_policy is not None
    ):
        return False
    actual_mapping = _manifest_replay_mapping(actual)
    expected_mapping = _manifest_replay_mapping(expected)
    for field_name in (
        "transport",
        "notify",
        "overflow_policy",
        "slot_size",
        "slot_count",
        "max_frame_bytes",
        "observed_frame_bytes",
    ):
        actual_mapping.pop(field_name, None)
        expected_mapping.pop(field_name, None)
    return actual_mapping == expected_mapping


def _load_existing_manifest(
    path: Path,
    *,
    root: Path,
    route_id: str,
) -> RouteManifest | None:
    route_dir = path.parent
    if route_dir.is_symlink():
        raise ControlProxySchedulerAdapterError(
            "ControlFS desired route directory must not be a symlink"
        )
    if not path.exists():
        return None
    if path.is_symlink():
        raise ControlProxySchedulerAdapterError(
            "ControlFS desired manifest must not be a symlink"
        )
    try:
        return load_desired_route_manifest(root, route_id)
    except (OSError, TypeError, ValueError) as exc:
        raise ControlProxySchedulerAdapterError(
            f"existing ControlFS desired manifest is invalid: {exc}"
        ) from exc


def _ensure_same_manifest(actual: RouteManifest, expected: RouteManifest) -> None:
    actual_replay = _manifest_replay_mapping(actual)
    expected_replay = _manifest_replay_mapping(expected)
    if actual_replay != expected_replay:
        differing_fields = sorted(
            key
            for key in set(actual_replay) | set(expected_replay)
            if actual_replay.get(key) != expected_replay.get(key)
        )
        suffix = (
            ": " + ", ".join(differing_fields)
            if differing_fields
            else ""
        )
        raise ControlProxySchedulerAdapterError(
            "existing ControlFS desired manifest conflicts with authorized request"
            + suffix
        )


def _manifest_replay_mapping(manifest: RouteManifest) -> dict[str, Any]:
    """Return the stable route declaration used for replay comparison.

    ``created_at`` records the first successful materialization of the route.
    A later authorized replay may carry a new request timestamp without
    changing route identity, capacity or policy-relevant declarations.
    """

    payload = manifest.to_mapping()
    for field in _CONTROLFS_REPLAY_VOLATILE_FIELDS:
        payload.pop(field, None)
    return payload


def _write_manifest_replace(path: Path, manifest: RouteManifest) -> None:
    """Atomically advance the desired sizing after validating the active generation."""
    if path.parent.is_symlink():
        raise ControlProxySchedulerAdapterError(
            "ControlFS desired route directory must not be a symlink"
        )
    if path.is_symlink():
        raise ControlProxySchedulerAdapterError(
            "ControlFS desired manifest must not be a symlink"
        )
    write_json_report_atomic(
        JsonReportWritePolicy(path=path, durable=True),
        manifest.to_mapping(),
    )


def _write_manifest_create_only(path: Path, manifest: RouteManifest) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink():
        raise ControlProxySchedulerAdapterError(
            "ControlFS desired route directory must not be a symlink"
        )
    payload = json.dumps(
        manifest.to_mapping(),
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
    ) + "\n"
    temporary: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=".manifest.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            return
        directory_fd = os.open(
            path.parent,
            os.O_RDONLY | getattr(os, "O_DIRECTORY", 0),
        )
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


__all__ = (
    "ControlProxySchedulerAdapterError",
    "ensure_desired_scheduler_route_manifest",
    "handle_scheduler_route_request",
)
