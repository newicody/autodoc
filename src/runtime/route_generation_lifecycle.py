"""ControlProxy route generation drain/closed lifecycle helpers.

This module implements phase 0092. It consumes the route_id ->
current_generation table introduced in 0091-r2 and adds explicit lifecycle
transitions for durable route-generation metadata:

    candidate -> active -> draining -> closed -> cleanup closed generation

The cleanup path removes a legacy runtime directory only for closed
generations, when one exists. New generations do not create a mmap ring. It
never closes an active generation implicitly, and never
starts a resident loop. The caller is responsible for invoking these functions
after Scheduler/policy/zone have authorized the lifecycle action.

Boundaries deliberately kept out of this module:
- No CLI.
- No OpenRC service and no resident daemon.
- No watcher or inotify loop.
- No Scheduler.run() modification.
- No PriorityQueue, Dispatcher or Component tick contract modification.
- No policy/zone/scope decision in ControlProxy.
- ControlProxy does not decide security.
- Scheduler/policy/zone remain the authority.
- No live mmap resize.
- Mutations use the shared per-route generation lock.
- Cleanup is limited to closed generations only.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Literal

from contracts.report_io import JsonReportWritePolicy, write_json_report_atomic
from runtime.controlfs_manifest import normalize_route_id
from runtime.route_generation_lock import acquire_route_generation_lock
from runtime.route_generation_process_identity import (
    RouteGenerationConsumerProcessIdentity,
    route_generation_process_identity_is_alive,
)
from runtime.route_generation_table import (
    GenerationState,
    RouteGenerationRecord,
    RouteGenerationTable,
    RouteGenerationTableError,
    load_route_generation_table,
    route_generation_status_path,
    write_route_generation_table,
)
from runtime.route_paths import route_dir_for_handle

ROUTE_GENERATION_CLEANUP_SCHEMA = "missipy.controlproxy.route_generation_cleanup.v1"

LifecycleAction = Literal["activate", "draining", "closed", "cleanup_closed", "consumer_acquired", "consumer_released"]


class RouteGenerationLifecycleError(RouteGenerationTableError):
    """Raised when a route generation lifecycle transition is invalid."""


@dataclass(frozen=True, slots=True)
class RouteGenerationLifecycleResult:
    """Stable result for a route generation lifecycle transition."""

    action: LifecycleAction
    table: RouteGenerationTable
    record: RouteGenerationRecord
    previous_state: GenerationState

    def to_mapping(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "previous_state": self.previous_state,
            "record": self.record.to_mapping(),
            "table": self.table.to_mapping(),
        }


@dataclass(frozen=True, slots=True)
class ClosedRouteGenerationCleanupResult:
    """Stable result for closed generation runtime cleanup."""

    schema: str
    route_id: str
    generation: int
    route_handle: str
    runtime_route_dir: str
    cleanup_status_path: str
    removed_runtime_route_dir: bool
    cleaned_at: str

    def to_mapping(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "route_id": self.route_id,
            "generation": self.generation,
            "route_handle": self.route_handle,
            "runtime_route_dir": self.runtime_route_dir,
            "cleanup_status_path": self.cleanup_status_path,
            "removed_runtime_route_dir": self.removed_runtime_route_dir,
            "cleaned_at": self.cleaned_at,
        }


@dataclass(frozen=True, slots=True)
class RouteGenerationConsumerReconciliationResult:
    """Proof-based removal of references owned by vanished process incarnations."""

    table: RouteGenerationTable
    removed_consumer_refs: tuple[str, ...]
    unverified_consumer_refs: tuple[str, ...]


@dataclass(frozen=True)
class RouteGenerationSwitchResult:
    """Atomic active-generation handoff preserving the previous generation."""

    table: RouteGenerationTable
    previous_record: RouteGenerationRecord
    active_record: RouteGenerationRecord

    def to_mapping(self) -> dict[str, Any]:
        return {
            "table": self.table.to_mapping(),
            "previous_record": self.previous_record.to_mapping(),
            "active_record": self.active_record.to_mapping(),
        }


def route_generation_cleanup_path(controlfs_root: Path | str, route_id: str, generation: int) -> Path:
    """Return active/routes/<route_id>/generations/gN/cleanup.json."""

    gen = _validate_generation(generation)
    return (
        Path(controlfs_root)
        / "active"
        / "routes"
        / normalize_route_id(route_id)
        / "generations"
        / f"g{gen}"
        / "cleanup.json"
    )


def reconcile_route_generation_status_projections(
    *,
    controlfs_root: Path | str,
    route_id: str,
) -> tuple[Path, ...]:
    """Repair per-generation status projections from the canonical table.

    generation_state.json is the commit point. A crash may leave one or more
    generations/gN/status.json files ahead of that table; the table wins on replay.
    """

    repaired: list[Path] = []
    with acquire_route_generation_lock(controlfs_root=controlfs_root, route_id=route_id):
        table = load_route_generation_table(controlfs_root, route_id)
        for record in table.generations:
            path = route_generation_status_path(controlfs_root, route_id, record.generation)
            root = Path(controlfs_root)
            for parent in path.parents:
                if parent.is_symlink():
                    raise RouteGenerationLifecycleError(
                        "generation status projection path must not traverse symlinks"
                    )
                if parent == root:
                    break
            if path.is_symlink():
                raise RouteGenerationLifecycleError(
                    "generation status projection path must not be a symlink"
                )
            if path.exists() and not path.is_file():
                raise RouteGenerationLifecycleError(
                    "generation status projection must be a regular file"
                )
            try:
                current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
            except (json.JSONDecodeError, UnicodeDecodeError):
                current = None
            if current != record.to_mapping():
                _write_generation_record(controlfs_root, record)
                repaired.append(path)
    return tuple(repaired)


def activate_route_generation(
    *,
    controlfs_root: Path | str,
    route_id: str,
    generation: int,
) -> RouteGenerationLifecycleResult:
    """Mark one candidate route generation as active.

    This is an explicit lifecycle transition. It does not select policy and it
    does not drain an existing active generation implicitly.
    """

    with acquire_route_generation_lock(controlfs_root=controlfs_root, route_id=route_id):
        table = load_route_generation_table(controlfs_root, route_id)
        record = _record_for_generation(table, generation)
        active = _active_record(table)
        if record.state != "candidate":
            raise RouteGenerationLifecycleError("only candidate generations can become active")
        if active is not None and active.generation != record.generation:
            raise RouteGenerationLifecycleError("another active generation must be drained first")
        return _transition_generation(
            controlfs_root=controlfs_root,
            table=table,
            record=record,
            next_state="active",
            active_generation=record.generation,
            action="activate",
        )


def switch_active_route_generation(
    *,
    controlfs_root: Path | str,
    route_id: str,
    previous_generation: int,
    next_generation: int,
) -> RouteGenerationSwitchResult:
    """Atomically switch the route's active pointer and drain its former target.

    Existing consumers remain attached to the previous generation. New consumers
    can only acquire the new active generation after this transition commits.
    Both generation records and the authoritative table are updated while the
    shared per-route generation lock is held.
    """
    if previous_generation == next_generation:
        raise RouteGenerationLifecycleError("generation switch requires two distinct generations")

    with acquire_route_generation_lock(controlfs_root=controlfs_root, route_id=route_id):
        table = load_route_generation_table(controlfs_root, route_id)
        previous = _record_for_generation(table, previous_generation)
        candidate = _record_for_generation(table, next_generation)
        if (
            next_generation == previous_generation + 1
            and table.active_generation == next_generation
            and candidate.state == "active"
            and previous.state in {"draining", "closed"}
        ):
            active = _active_record(table)
            if active is not None and active.generation == next_generation:
                return RouteGenerationSwitchResult(
                    table=table,
                    previous_record=previous,
                    active_record=candidate,
                )
        if table.active_generation != previous_generation:
            raise RouteGenerationLifecycleError(
                "previous generation is not the route's active generation"
            )
        active_records = [
            record for record in table.generations if record.state == "active"
        ]
        if len(active_records) != 1 or active_records[0].generation != previous_generation:
            raise RouteGenerationLifecycleError(
                "route generation table must contain exactly the expected active generation"
            )
        if previous.state != "active":
            raise RouteGenerationLifecycleError("previous generation must be active")
        if candidate.state != "candidate":
            raise RouteGenerationLifecycleError("next generation must be a candidate")

        draining = replace(previous, state="draining")
        active = replace(candidate, state="active")
        next_table = _replace_record(
            table,
            draining,
            active_generation=None,
        )
        next_table = _replace_record(
            next_table,
            active,
            active_generation=active.generation,
        )
        _write_generation_record(controlfs_root, draining)
        _write_generation_record(controlfs_root, active)
        write_route_generation_table(controlfs_root, next_table)
        return RouteGenerationSwitchResult(
            table=next_table,
            previous_record=draining,
            active_record=active,
        )


def mark_route_generation_draining(
    *,
    controlfs_root: Path | str,
    route_id: str,
    generation: int,
) -> RouteGenerationLifecycleResult:
    """Mark an active generation as draining."""

    with acquire_route_generation_lock(controlfs_root=controlfs_root, route_id=route_id):
        table = load_route_generation_table(controlfs_root, route_id)
        record = _record_for_generation(table, generation)
        if record.state != "active":
            raise RouteGenerationLifecycleError("only active generations can become draining")
        return _transition_generation(
            controlfs_root=controlfs_root,
            table=table,
            record=record,
            next_state="draining",
            active_generation=None if table.active_generation == record.generation else table.active_generation,
            action="draining",
        )


def mark_route_generation_closed(
    *,
    controlfs_root: Path | str,
    route_id: str,
    generation: int,
) -> RouteGenerationLifecycleResult:
    """Mark a draining generation as closed."""

    with acquire_route_generation_lock(controlfs_root=controlfs_root, route_id=route_id):
        table = load_route_generation_table(controlfs_root, route_id)
        record = _record_for_generation(table, generation)
        if record.active_consumers:
            raise RouteGenerationLifecycleError(
                "generation cannot close while consumers still hold references"
            )
        if record.state == "closed":
            return RouteGenerationLifecycleResult(
                action="closed",
                table=table,
                record=record,
                previous_state="closed",
            )
        if record.state != "draining":
            raise RouteGenerationLifecycleError("only draining generations can become closed")
        return _transition_generation(
            controlfs_root=controlfs_root,
            table=table,
            record=record,
            next_state="closed",
            active_generation=None if table.active_generation == record.generation else table.active_generation,
            action="closed",
        )




def reconcile_abandoned_route_generation_consumers(
    *,
    controlfs_root: Path | str,
    route_id: str,
) -> RouteGenerationConsumerReconciliationResult:
    """Remove only consumer references proven dead by Linux process identity.

    Legacy references without a process identity and references whose procfs
    evidence is unavailable remain retained. A Scheduler restart by itself is
    never used as evidence that a consumer disappeared.
    """

    removed: list[str] = []
    unverified: list[str] = []
    with acquire_route_generation_lock(controlfs_root=controlfs_root, route_id=route_id):
        table = load_route_generation_table(controlfs_root, route_id)
        for record in table.generations:
            identities = {
                identity.consumer_id: identity
                for identity in record.consumer_process_identities
            }
            if not set(identities).issubset(record.active_consumers):
                raise RouteGenerationLifecycleError(
                    "consumer process identity references an inactive consumer"
                )
            stale: set[str] = set()
            for consumer_id in record.active_consumers:
                identity = identities.get(consumer_id)
                if identity is None:
                    unverified.append(f"{record.route_handle}:{consumer_id}")
                    continue
                alive = route_generation_process_identity_is_alive(identity)
                if alive is False:
                    stale.add(consumer_id)
                elif alive is None:
                    unverified.append(f"{record.route_handle}:{consumer_id}")

            if not stale:
                continue
            updated = replace(
                record,
                active_consumers=tuple(
                    consumer_id
                    for consumer_id in record.active_consumers
                    if consumer_id not in stale
                ),
                consumer_process_identities=tuple(
                    identity
                    for identity in record.consumer_process_identities
                    if identity.consumer_id not in stale
                ),
            )
            table = _replace_record(
                table,
                updated,
                active_generation=table.active_generation,
            )
            _write_generation_record(controlfs_root, updated)
            write_route_generation_table(controlfs_root, table)
            removed.extend(
                f"{record.route_handle}:{consumer_id}"
                for consumer_id in sorted(stale)
            )

    return RouteGenerationConsumerReconciliationResult(
        table=table,
        removed_consumer_refs=tuple(removed),
        unverified_consumer_refs=tuple(unverified),
    )


def acquire_route_generation_consumer(
    *,
    controlfs_root: Path | str,
    route_id: str,
    generation: int,
    consumer_id: str,
    process_identity: RouteGenerationConsumerProcessIdentity | None = None,
) -> RouteGenerationLifecycleResult:
    """Register one consumer while a generation is active; draining blocks new use."""
    with acquire_route_generation_lock(controlfs_root=controlfs_root, route_id=route_id):
        table = load_route_generation_table(controlfs_root, route_id)
        record = _record_for_generation(table, generation)
        if record.state != "active":
            raise RouteGenerationLifecycleError("consumer acquisition requires an active generation")
        validate_route_generation_consumer_id(consumer_id)
        if consumer_id in record.active_consumers:
            raise RouteGenerationLifecycleError("consumer already holds a generation reference")
        identities = record.consumer_process_identities
        if process_identity is not None:
            if not isinstance(
                process_identity,
                RouteGenerationConsumerProcessIdentity,
            ):
                raise TypeError(
                    "process_identity must be RouteGenerationConsumerProcessIdentity"
                )
            if process_identity.consumer_id != consumer_id:
                raise RouteGenerationLifecycleError(
                    "consumer process identity must match consumer_id"
                )
            if any(item.consumer_id == consumer_id for item in identities):
                raise RouteGenerationLifecycleError(
                    "consumer already has a process identity"
                )
            identities = tuple(
                sorted((*identities, process_identity), key=lambda item: item.consumer_id)
            )
        updated = replace(
            record,
            active_consumers=tuple(sorted((*record.active_consumers, consumer_id))),
            consumer_process_identities=identities,
        )
        next_table = _replace_record(table, updated, active_generation=table.active_generation)
        _write_generation_record(controlfs_root, updated)
        write_route_generation_table(controlfs_root, next_table)
        return RouteGenerationLifecycleResult("consumer_acquired", next_table, updated, record.state)


def release_route_generation_consumer(
    *,
    controlfs_root: Path | str,
    route_id: str,
    generation: int,
    consumer_id: str,
) -> RouteGenerationLifecycleResult:
    """Release one consumer reference; permitted during draining, never after close."""
    with acquire_route_generation_lock(controlfs_root=controlfs_root, route_id=route_id):
        table = load_route_generation_table(controlfs_root, route_id)
        record = _record_for_generation(table, generation)
        if record.state not in {"active", "draining"}:
            raise RouteGenerationLifecycleError("consumer release requires an active or draining generation")
        validate_route_generation_consumer_id(consumer_id)
        if consumer_id not in record.active_consumers:
            raise RouteGenerationLifecycleError("consumer does not hold a generation reference")
        remaining = tuple(item for item in record.active_consumers if item != consumer_id)
        remaining_identities = tuple(
            item
            for item in record.consumer_process_identities
            if item.consumer_id != consumer_id
        )
        updated = replace(
            record,
            active_consumers=remaining,
            consumer_process_identities=remaining_identities,
        )
        next_table = _replace_record(table, updated, active_generation=table.active_generation)
        _write_generation_record(controlfs_root, updated)
        write_route_generation_table(controlfs_root, next_table)
        return RouteGenerationLifecycleResult("consumer_released", next_table, updated, record.state)


def validate_route_generation_consumer_id(value: str) -> None:
    if not isinstance(value, str) or not value or len(value) > 128:
        raise RouteGenerationLifecycleError("consumer_id must be a non-empty identifier of at most 128 characters")
    if any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-" for char in value):
        raise RouteGenerationLifecycleError("consumer_id contains invalid characters")


def cleanup_closed_route_generation(
    *,
    controlfs_root: Path | str,
    runtime_root: Path | str,
    route_id: str,
    generation: int,
    cleaned_at: str = "2026-07-05T00:00:00Z",
) -> ClosedRouteGenerationCleanupResult:
    """Remove runtime files for one closed generation and write cleanup status.

    The function refuses to remove candidate, active or draining generations. It
    also verifies that the persisted runtime route directory matches the expected
    runtime_root/routes/<route_handle> directory before deletion.
    """

    with acquire_route_generation_lock(controlfs_root=controlfs_root, route_id=route_id):
        table = load_route_generation_table(controlfs_root, route_id)
        record = _record_for_generation(table, generation)
        if record.state != "closed":
            raise RouteGenerationLifecycleError("cleanup is allowed for closed generations only")
        if record.active_consumers:
            raise RouteGenerationLifecycleError("cleanup is blocked while consumers still hold references")
        runtime_route_dir = _validated_runtime_route_dir(runtime_root, record)
        removed = False
        if runtime_route_dir.exists():
            try:
                shutil.rmtree(runtime_route_dir)
                removed = True
            except FileNotFoundError:
                # A concurrent cleanup already removed the validated directory.
                removed = False
        result = ClosedRouteGenerationCleanupResult(
            schema=ROUTE_GENERATION_CLEANUP_SCHEMA,
            route_id=record.route_id,
            generation=record.generation,
            route_handle=record.route_handle,
            runtime_route_dir=str(runtime_route_dir),
            cleanup_status_path=str(route_generation_cleanup_path(controlfs_root, record.route_id, record.generation)),
            removed_runtime_route_dir=removed,
            cleaned_at=_validate_timestamp(cleaned_at),
        )
        _write_cleanup_result(result)
        return result


def _transition_generation(
    *,
    controlfs_root: Path | str,
    table: RouteGenerationTable,
    record: RouteGenerationRecord,
    next_state: GenerationState,
    active_generation: int | None,
    action: LifecycleAction,
) -> RouteGenerationLifecycleResult:
    updated = replace(record, state=next_state)
    next_table = _replace_record(table, updated, active_generation=active_generation)
    _write_generation_record(controlfs_root, updated)
    write_route_generation_table(controlfs_root, next_table)
    return RouteGenerationLifecycleResult(
        action=action,
        table=next_table,
        record=updated,
        previous_state=record.state,
    )


def _replace_record(
    table: RouteGenerationTable,
    record: RouteGenerationRecord,
    *,
    active_generation: int | None,
) -> RouteGenerationTable:
    generations = []
    replaced = False
    for item in table.generations:
        if item.generation == record.generation:
            generations.append(record)
            replaced = True
        else:
            generations.append(item)
    if not replaced:
        raise RouteGenerationLifecycleError("generation record not found")
    candidate = RouteGenerationTable(
        schema=table.schema,
        route_id=table.route_id,
        active_generation=active_generation,
        next_generation=table.next_generation,
        generations=tuple(generations),
    )
    return RouteGenerationTable.from_mapping(candidate.to_mapping())


def _record_for_generation(table: RouteGenerationTable, generation: int) -> RouteGenerationRecord:
    gen = _validate_generation(generation)
    for record in table.generations:
        if record.generation == gen:
            return record
    raise RouteGenerationLifecycleError("generation record not found")


def _active_record(table: RouteGenerationTable) -> RouteGenerationRecord | None:
    active_records = [record for record in table.generations if record.state == "active"]
    if len(active_records) > 1:
        raise RouteGenerationLifecycleError("route generation table has multiple active generations")
    if table.active_generation is not None:
        record = _record_for_generation(table, table.active_generation)
        if record.state != "active":
            raise RouteGenerationLifecycleError("active_generation does not reference an active generation")
        return record
    return active_records[0] if active_records else None


def _write_generation_record(controlfs_root: Path | str, record: RouteGenerationRecord) -> None:
    path = route_generation_status_path(controlfs_root, record.route_id, record.generation)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json_report_atomic(JsonReportWritePolicy(path=path, durable=True), record.to_mapping())


def _write_cleanup_result(result: ClosedRouteGenerationCleanupResult) -> None:
    path = Path(result.cleanup_status_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json_report_atomic(JsonReportWritePolicy(path=path, durable=True), result.to_mapping())


def _validated_runtime_route_dir(runtime_root: Path | str, record: RouteGenerationRecord) -> Path:
    expected = route_dir_for_handle(runtime_root, record.route_handle)
    actual = Path(record.runtime_route_dir)
    if actual.resolve(strict=False) != expected.resolve(strict=False):
        raise RouteGenerationLifecycleError("runtime route dir does not match runtime_root/route_handle")
    return expected


def _validate_generation(value: int | None) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise RouteGenerationLifecycleError("generation must be a positive integer")
    return value


def _validate_timestamp(value: str) -> str:
    if not isinstance(value, str) or "T" not in value or "Z" not in value:
        raise RouteGenerationLifecycleError("cleaned_at must look like an UTC timestamp")
    return value
