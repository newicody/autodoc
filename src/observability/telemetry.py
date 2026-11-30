from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol

from contracts.cell import CellState
from contracts.event import Event, EventType
from contracts.policy import Decision
from contracts.telemetry import TelemetrySnapshot


class CellEventPublisher(Protocol):
    async def publish(self, event: Event) -> None: ...


@dataclass(slots=True)
class KernelTelemetry:
    """Mesures du noyau et producteur autonome de son état cellulaire.

    Les compteurs décrivent exclusivement la queue et le dispatch du Scheduler.
    Ils ne représentent ni les métriques physiques ni la capacité logique disponible.
    """

    COMPONENT_ID = "kernel-telemetry"
    CELL_ID = "cell:kernel-telemetry"

    events_enqueued: int = 0
    events_dequeued: int = 0
    events_dispatched: int = 0
    events_failed: int = 0
    events_denied: int = 0
    context_ticks: int = 0
    max_queue_size: int = 0
    current_queue_size: int = 0
    total_queue_latency_ns: int = 0
    total_dispatch_latency_ns: int = 0
    last_event_type: str | None = None
    last_denial_rule: str | None = None
    _publisher_task: asyncio.Task[None] | None = None
    _publication_errors: list[str] | None = None

    def record_enqueue(self, event: Event, queue_size: int) -> None:
        self.events_enqueued += 1
        self._record_event(event)
        self._record_queue_size(queue_size)

    def record_dequeue(self, event: Event, queue_size: int) -> None:
        self.events_dequeued += 1
        self._record_event(event)
        self._record_queue_size(queue_size)

    def record_dispatch_success(
        self, event: Event, queue_latency_ns: int, dispatch_latency_ns: int, queue_size: int,
    ) -> None:
        self.events_dispatched += 1
        self.total_queue_latency_ns += max(0, queue_latency_ns)
        self.total_dispatch_latency_ns += max(0, dispatch_latency_ns)
        self._record_event(event)
        self._record_queue_size(queue_size)

    def record_dispatch_error(
        self, event: Event, queue_latency_ns: int, dispatch_latency_ns: int, queue_size: int,
    ) -> None:
        self.events_failed += 1
        self.total_queue_latency_ns += max(0, queue_latency_ns)
        self.total_dispatch_latency_ns += max(0, dispatch_latency_ns)
        self._record_event(event)
        self._record_queue_size(queue_size)

    def record_policy_denied(self, event: Event, decision: Decision, queue_size: int) -> None:
        self.events_denied += 1
        self.last_denial_rule = decision.rule
        self._record_event(event)
        self._record_queue_size(queue_size)

    def record_context_tick(self, queue_size: int) -> None:
        self.context_ticks += 1
        self._record_queue_size(queue_size)

    def snapshot(self, queue_size: int | None = None) -> TelemetrySnapshot:
        if queue_size is not None:
            self._record_queue_size(queue_size)
        return TelemetrySnapshot(
            events_enqueued=self.events_enqueued,
            events_dequeued=self.events_dequeued,
            events_dispatched=self.events_dispatched,
            events_failed=self.events_failed,
            events_denied=self.events_denied,
            context_ticks=self.context_ticks,
            max_queue_size=self.max_queue_size,
            current_queue_size=self.current_queue_size,
            total_queue_latency_ns=self.total_queue_latency_ns,
            total_dispatch_latency_ns=self.total_dispatch_latency_ns,
            last_event_type=self.last_event_type,
            last_denial_rule=self.last_denial_rule,
        )

    def to_cell_state(self, *, observed_at: str | None = None, interval_seconds: float = 30.0) -> CellState:
        timestamp = observed_at or _utc_now()
        snapshot = self.snapshot()
        return CellState(
            cell_id=self.CELL_ID,
            component_id=self.COMPONENT_ID,
            activity_type="kernel.event_processing",
            observed_at=timestamp,
            activity={
                "events_enqueued": snapshot.events_enqueued,
                "events_dequeued": snapshot.events_dequeued,
                "events_dispatched": snapshot.events_dispatched,
                "events_failed": snapshot.events_failed,
                "events_denied": snapshot.events_denied,
                "context_ticks": snapshot.context_ticks,
                "last_event_type": snapshot.last_event_type,
                "last_denial_rule": snapshot.last_denial_rule,
                "average_queue_latency_ns": snapshot.average_queue_latency_ns,
                "average_dispatch_latency_ns": snapshot.average_dispatch_latency_ns,
            },
            load={
                "queue_depth": snapshot.current_queue_size,
                "queue_depth_peak": snapshot.max_queue_size,
            },
            capabilities=("kernel.event_telemetry",),
            freshness={"state": "fresh", "sample_interval_seconds": interval_seconds},
            provenance={
                "source_ref": "component:kernel-telemetry",
                "scope": "scheduler_queue_and_dispatch",
            },
            source_class="kernel",
        )

    async def start(self, event_bus: CellEventPublisher, *, interval_seconds: float = 30.0) -> None:
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        if self._publisher_task is not None and not self._publisher_task.done():
            return
        self._publication_errors = []
        self._publisher_task = asyncio.create_task(
            self._publish_loop(event_bus, interval_seconds),
            name="missipy-kernel-telemetry-cell-publisher",
        )

    async def stop(self) -> None:
        task = self._publisher_task
        if task is None:
            return
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        self._publisher_task = None

    async def publish_cell_state(self, event_bus: CellEventPublisher, *, interval_seconds: float = 30.0) -> None:
        state = self.to_cell_state(interval_seconds=interval_seconds)
        await event_bus.publish(Event(
            type=EventType.CELL_MESSAGE,
            source=self.COMPONENT_ID,
            dest="*",
            payload=state,
        ))

    async def _publish_loop(self, event_bus: CellEventPublisher, interval_seconds: float) -> None:
        while True:
            try:
                await self.publish_cell_state(event_bus, interval_seconds=interval_seconds)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if self._publication_errors is not None:
                    self._publication_errors.append(f"{type(exc).__name__}: {exc}")
            await asyncio.sleep(interval_seconds)

    @property
    def publication_errors(self) -> tuple[str, ...]:
        return tuple(self._publication_errors or ())

    def _record_event(self, event: Event) -> None:
        self.last_event_type = event.type.name

    def _record_queue_size(self, queue_size: int) -> None:
        self.current_queue_size = queue_size
        if queue_size > self.max_queue_size:
            self.max_queue_size = queue_size


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
