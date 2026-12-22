from __future__ import annotations

import asyncio
import math
from collections.abc import Callable, Mapping
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from context.cell_observation_event import CellObservationEvent
from context.cell_snapshot import CELL_LIFECYCLE_STATES
from context.cell_snapshot_journal import CellSnapshotJournalWriter
from context.cell_transport_event import CellTransportEvent, CellTransportJournalWriter
from contracts.cell import CellState
from contracts.event import Event, EventType

Clock = Callable[[], str]


class EventBusSubscriber(Protocol):
    def subscribe(self, event_type: EventType | None = None) -> asyncio.Queue[Event]: ...

    def unsubscribe(
        self,
        queue: asyncio.Queue[Event],
        event_type: EventType | None = None,
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class EventBusCellLensLiveBridgeStats:
    """Passive bridge counters exposed for diagnostics and tests."""

    observed_count: int
    written_count: int
    dropped_count: int
    transport_written_count: int
    errors: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.errors and self.dropped_count == 0


def utc_now_text() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _metadata(event: Event) -> Mapping[str, Any]:
    metadata = event.metadata
    return metadata if isinstance(metadata, Mapping) else {}


def _text(metadata: Mapping[str, Any], *names: str) -> str:
    for name in names:
        value = metadata.get(name)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _safe_event_metadata_text(
    metadata: Mapping[str, Any],
    name: str,
) -> str:
    """Return only explicit text metadata suitable for passive observation."""
    value = metadata.get(name)
    return value.strip() if isinstance(value, str) else ""


def _number(metadata: Mapping[str, Any], name: str, default: float) -> float:
    value = metadata.get(name, default)
    if isinstance(value, bool):
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) else default


def event_lifecycle_state(event: Event) -> str:
    metadata = _metadata(event)
    explicit = _text(metadata, "lifecycle_state", "state")
    if explicit in CELL_LIFECYCLE_STATES:
        return explicit

    if event.type in {EventType.ERROR, EventType.POLICY_DENIED}:
        return "failed"
    if event.type is EventType.SHUTDOWN:
        return "cancelled"
    if event.type is EventType.LOAD:
        return "created"
    if event.type in {
        EventType.CONTEXT_REQUEST,
        EventType.INFERENCE_REQUEST,
        EventType.SOURCE_CANDIDATE_INTAKE,
        EventType.SOURCE_CANDIDATE_REVIEW,
        EventType.SOURCE_CANDIDATE_DECISION,
    }:
        return "queued"
    if event.type in {EventType.START, EventType.TICK}:
        return "running"
    return "completed"


def event_to_cell_observation_event(event: Event, *, observed_at: str) -> CellObservationEvent:
    """Project one EventBus event into the existing immutable Cell Lens contract."""

    metadata = _metadata(event)
    lifecycle_state = event_lifecycle_state(event)
    source_task_id = _text(metadata, "source_task_id", "task_id") or str(
        event.correlation_id or ""
    )
    source_component_id = _text(metadata, "source_component_id", "component_id") or str(
        event.source
    )
    portable_ref = _text(
        metadata,
        "cell_id",
        "specialist_ref",
        "laboratory_ref",
        "visit_ref",
        "route_ref",
        "sql_ref",
        "qdrant_ref",
    )
    cell_id = portable_ref or (
        f"task:{source_task_id}" if source_task_id else f"component:{source_component_id}"
    )
    source_class = _text(metadata, "source_class", "cell_kind") or str(event.source)

    return CellObservationEvent(
        event_id=str(event.id),
        event_type=f"task.{lifecycle_state}",
        source_class=source_class,
        observed_at=observed_at,
        score=_number(metadata, "score", float(event.priority)),
        age=max(0.0, _number(metadata, "age", 0.0)),
        cost=max(0.0, _number(metadata, "cost", 0.0)),
        cell_id=cell_id,
        source_task_id=source_task_id,
        source_component_id=source_component_id,
        lifecycle_state=lifecycle_state,
    )


class EventBusCellLensLiveBridge:
    """Observe the real EventBus and append Cell Lens snapshots without control effects."""

    def __init__(
        self,
        event_bus: EventBusSubscriber,
        journal_path: Path,
        *,
        clock: Clock = utc_now_text,
        transport_journal_path: Path,
    ) -> None:
        self._event_bus = event_bus
        self._writer = CellSnapshotJournalWriter(Path(journal_path))
        self._transport_writer = CellTransportJournalWriter(
            Path(transport_journal_path)
        )
        self._clock = clock
        self._queue: asyncio.Queue[Event] | None = None
        self._task: asyncio.Task[None] | None = None
        self._observed_count = 0
        self._written_count = 0
        self._transport_written_count = 0
        self._dropped_count = 0
        self._errors: list[str] = []

    @property
    def journal_path(self) -> Path:
        return self._writer.path

    @property
    def stats(self) -> EventBusCellLensLiveBridgeStats:
        return EventBusCellLensLiveBridgeStats(
            observed_count=self._observed_count,
            written_count=self._written_count,
            dropped_count=self._dropped_count,
            transport_written_count=self._transport_written_count,
            errors=tuple(self._errors),
        )

    async def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        self._queue = self._event_bus.subscribe(None)
        self._task = asyncio.create_task(
            self._consume(),
            name="missipy-eventbus-cell-lens-live-bridge",
        )

    async def flush(self) -> None:
        if self._queue is not None:
            await self._queue.join()

    async def stop(self) -> None:
        task = self._task
        if task is None:
            return
        if self._queue is not None:
            self._event_bus.unsubscribe(self._queue, None)
        await self.flush()
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        self._task = None
        self._queue = None

    async def _consume(self) -> None:
        if self._queue is None:
            raise RuntimeError("bridge queue is not initialized")
        while True:
            event = await self._queue.get()
            self._observed_count += 1
            try:
                observed_at = self._clock()
                handles = tuple(event.data_handles)
                known_sizes = [handle.size_bytes for handle in handles]
                data_bytes = (
                    sum(known_sizes)
                    if all(isinstance(size, int) and not isinstance(size, bool) for size in known_sizes)
                    else None
                )
                # The Scheduler publishes operational events with their real
                # source/destination. Subscribe to the complete EventBus stream
                # so these dispatches are visible too, not only CELL_MESSAGE.
                # Host/process snapshots remain cell publications, not traffic.
                payload = event.payload
                is_cell_state_publication = (
                    event.type is EventType.CELL_MESSAGE
                    and (
                        isinstance(payload, CellState)
                        or (
                            isinstance(payload, Mapping)
                            and payload.get("schema") == "missipy.cell_state.v1"
                        )
                    )
                )
                # CellState is component data, not a transport edge.
                if not is_cell_state_publication:
                    try:
                        await asyncio.to_thread(
                            self._transport_writer.append,
                            CellTransportEvent(
                                event_id=str(event.id),
                                source=str(event.source),
                                destination=str(event.dest),
                                observed_at=observed_at,
                                timestamp_ns=int(event.timestamp_ns),
                                correlation_id=str(event.correlation_id or ""),
                                event_type=event.type.name,
                                observation_kind=(
                                    str(_metadata(event).get("source_class", ""))
                                    if event.type is EventType.OPERATIONAL_REPORT else ""
                                ),
                                stage=_text(_metadata(event), "stage"),
                                repository=_text(_metadata(event), "repository"),
                                issue_number=(
                                    int(_metadata(event)["issue_number"])
                                    if str(_metadata(event).get("issue_number", "")).isdigit() else None
                                ),
                                cycle_ordinal=(
                                    int(_metadata(event)["cycle_ordinal"])
                                    if str(_metadata(event).get("cycle_ordinal", "")).isdigit() else None
                                ),
                                artifact_ref=_text(_metadata(event), "artifact_ref"),
                                issue_title=_text(_metadata(event), "issue_title", "title"),
                                component_refs=tuple(
                                    str(ref) for ref in _metadata(event).get("component_refs", ())
                                    if isinstance(ref, str) and ref.startswith("component:")
                                ),
                                data_handle_ids=tuple(handle.handle_id for handle in handles),
                                data_handle_count=len(handles),
                                data_bytes=data_bytes,
                                data_handle_content_schemas=tuple(
                                    handle.content_schema for handle in handles
                                ),
                                data_handle_zones=tuple(
                                    handle.zone for handle in handles
                                ),
                                data_handle_storages=tuple(
                                    handle.storage for handle in handles
                                ),
                                data_operation=_safe_event_metadata_text(
                                    _metadata(event), "data_operation"
                                ),
                                query_ref=_safe_event_metadata_text(
                                    _metadata(event), "query_ref"
                                ),
                                embedding_ref=_safe_event_metadata_text(
                                    _metadata(event), "embedding_ref"
                                ),
                                memory_space_ref=_safe_event_metadata_text(
                                    _metadata(event), "memory_space_ref"
                                ),
                                memory_scope=_safe_event_metadata_text(
                                    _metadata(event), "memory_scope"
                                ),
                                profile_ref=_safe_event_metadata_text(
                                    _metadata(event), "profile_ref"
                                ),
                                specialist_ref=_safe_event_metadata_text(
                                    _metadata(event), "specialist_ref"
                                ),
                                memory_type=_safe_event_metadata_text(
                                    _metadata(event), "memory_type"
                                ),
                                embedding_space_ref=_safe_event_metadata_text(
                                    _metadata(event), "embedding_space_ref"
                                ),
                                project_ref=_safe_event_metadata_text(
                                    _metadata(event), "project_ref"
                                ),
                                scientist_ref=_safe_event_metadata_text(
                                    _metadata(event), "scientist_ref"
                                ),
                            ),
                        )
                        self._transport_written_count += 1
                    except Exception as exc:  # noqa: BLE001 - passive journal failures must not affect EventBus producers
                        self._dropped_count += 1
                        self._errors.append(f"transport journal {type(exc).__name__}: {exc}")

                records: list[CellState] = []
                if event.type is EventType.CELL_MESSAGE:
                    payload = event.payload
                    if isinstance(payload, CellState) or (
                        isinstance(payload, Mapping)
                        and payload.get("schema") == "missipy.cell_state.v1"
                    ):
                        state = CellState.from_payload(payload)
                        if state.component_id != event.source:
                            raise ValueError(
                                "cell state component_id must match the Event source"
                            )
                        records.append(state)
                    elif (
                        isinstance(payload, Mapping)
                        and payload.get("kind") == "python.execution.observations.selection"
                        and isinstance(payload.get("observations"), (tuple, list))
                    ):
                        # Python observations remain in their producer's
                        # recorder until an explicit selection request. Only
                        # this correlated selection response becomes Cell Lens
                        # cells; merely recording observations never publishes.
                        for observation in payload["observations"]:
                            if not isinstance(observation, Mapping):
                                raise TypeError(
                                    "selected Python observations must be mappings"
                                )
                            component_ref = observation.get("component_ref")
                            observation_ref = observation.get("observation_ref")
                            kind = observation.get("kind")
                            if not all(
                                isinstance(value, str) and value
                                for value in (component_ref, observation_ref, kind)
                            ):
                                raise ValueError(
                                    "selected Python observations require component, "
                                    "observation and kind references"
                                )
                            assert isinstance(component_ref, str)
                            assert isinstance(observation_ref, str)
                            assert isinstance(kind, str)
                            records.append(
                                CellState(
                                    cell_id=f"cell:python-execution:{observation_ref}",
                                    component_id=component_ref,
                                    activity_type="python.execution",
                                    observed_at=self._clock(),
                                    activity={
                                        "event": kind,
                                        "execution_ref": observation.get("execution_ref"),
                                        "parent_execution_ref": observation.get(
                                            "parent_execution_ref"
                                        ),
                                        "function_ref": observation.get("function_ref"),
                                        "outcome": observation.get("outcome"),
                                        "duration_ns": observation.get("duration_ns", 0),
                                    },
                                    load={},
                                    freshness={
                                        "observed_at_ns": observation.get("observed_at_ns")
                                    },
                                    provenance={
                                        "publisher_ref": event.source,
                                        "selection": "explicit",
                                        "observation_ref": observation_ref,
                                    },
                                    source_class="python.execution",
                                )
                            )
                    elif (
                            isinstance(payload, Mapping)
                            and payload.get("kind") == "kernel.process.events"
                            and isinstance(payload.get("events"), (tuple, list))
                        ):
                            # Kernel process cells are materialized only from an
                            # explicitly selected telemetry response.
                            for selected_cell in payload["events"]:
                                if not isinstance(selected_cell, Mapping):
                                    raise TypeError(
                                        "selected kernel telemetry cells must be mappings"
                                    )
                                state = CellState.from_payload(selected_cell)
                                if state.provenance.get("publisher_ref") != event.source:
                                    raise ValueError(
                                        "selected telemetry cell publisher must match "
                                        "the response Event source"
                                    )
                                records.append(state)
                for record in records:
                    result = await asyncio.to_thread(self._writer.append, record)
                    self._written_count += result.written_count
                    self._dropped_count += result.dropped_count
                    self._errors.extend(result.errors)
            except Exception as exc:  # noqa: BLE001 - passive observer must not affect the producer
                self._dropped_count += 1
                self._errors.append(f"{type(exc).__name__}: {exc}")
            finally:
                self._queue.task_done()
