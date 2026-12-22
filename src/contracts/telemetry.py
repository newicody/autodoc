from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Protocol

from contracts.event import Event
from contracts.policy import Decision


@dataclass(frozen=True, slots=True)
class KernelTelemetryStatusRequest:
    """Typed request for the eBPF gateway status."""


@dataclass(frozen=True, slots=True)
class KernelProcessSnapshotRequest:
    """Typed request for the processes currently tracked from eBPF events."""


@dataclass(frozen=True, slots=True)
class KernelTelemetrySelectionRequest:
    """Request a bounded, score-ranked selection of retained kernel event cells."""

    limit: int = 100
    minimum_interest_score: float = 0.0
    pending_only: bool = True
    after_ref: str | None = None
    since_monotonic_ns: int | None = None
    period_seconds: float | None = None
    max_bytes: int = 1_048_576

    def __post_init__(self) -> None:
        if isinstance(self.limit, bool) or not isinstance(self.limit, int):
            raise TypeError("limit must be an integer")
        if not 1 <= self.limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        if (
            isinstance(self.minimum_interest_score, bool)
            or not isinstance(self.minimum_interest_score, (int, float))
            or not 0.0 <= self.minimum_interest_score <= 1.0
        ):
            raise ValueError("minimum_interest_score must be between 0 and 1")
        if not isinstance(self.pending_only, bool):
            raise TypeError("pending_only must be a boolean")
        if self.after_ref is not None and not isinstance(self.after_ref, str):
            raise TypeError("after_ref must be a string or None")
        if self.since_monotonic_ns is not None and (
            isinstance(self.since_monotonic_ns, bool)
            or not isinstance(self.since_monotonic_ns, int)
            or self.since_monotonic_ns < 0
        ):
            raise ValueError("since_monotonic_ns must be a non-negative integer or None")
        if self.period_seconds is not None and (
            isinstance(self.period_seconds, bool)
            or not isinstance(self.period_seconds, (int, float))
            or not math.isfinite(float(self.period_seconds))
            or self.period_seconds <= 0
        ):
            raise ValueError("period_seconds must be positive or None")
        if isinstance(self.max_bytes, bool) or not isinstance(self.max_bytes, int) or self.max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")


@dataclass(frozen=True, slots=True)
class KernelTelemetryAcknowledgement:
    """Explicit acknowledgement of kernel event references transmitted successfully."""

    event_refs: tuple[str, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.event_refs, tuple) or any(
            not isinstance(ref, str) or not ref for ref in self.event_refs
        ):
            raise TypeError("event_refs must be a tuple of non-empty strings")


@dataclass(frozen=True, slots=True)
class TelemetrySnapshot:
    """Snapshot immuable des compteurs internes du Scheduler."""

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

    @property
    def average_queue_latency_ns(self) -> int:
        if self.events_dispatched == 0:
            return 0
        return self.total_queue_latency_ns // self.events_dispatched

    @property
    def average_dispatch_latency_ns(self) -> int:
        if self.events_dispatched == 0:
            return 0
        return self.total_dispatch_latency_ns // self.events_dispatched


class CellularProducer(Protocol):
    """Contrat commun de cycle de vie des producteurs cellulaires."""

    async def start(self, event_bus: Any, *, interval_seconds: float = 30.0) -> None: ...

    async def stop(self) -> None: ...


class TelemetryRecorder(CellularProducer, Protocol):
    def record_enqueue(self, event: Event, queue_size: int) -> None: ...

    def record_dequeue(self, event: Event, queue_size: int) -> None: ...

    def record_dispatch_success(
        self,
        event: Event,
        queue_latency_ns: int,
        dispatch_latency_ns: int,
        queue_size: int,
    ) -> None: ...

    def record_dispatch_error(
        self,
        event: Event,
        queue_latency_ns: int,
        dispatch_latency_ns: int,
        queue_size: int,
    ) -> None: ...

    def record_policy_denied(
        self,
        event: Event,
        decision: Decision,
        queue_size: int,
    ) -> None: ...

    def record_context_tick(self, queue_size: int) -> None: ...

    def snapshot(self, queue_size: int | None = None) -> TelemetrySnapshot: ...


class NullTelemetry:
    async def start(self, event_bus: Any, *, interval_seconds: float = 30.0) -> None:
        return None

    async def stop(self) -> None:
        return None

    def record_enqueue(self, event: Event, queue_size: int) -> None:
        return None

    def record_dequeue(self, event: Event, queue_size: int) -> None:
        return None

    def record_dispatch_success(
        self,
        event: Event,
        queue_latency_ns: int,
        dispatch_latency_ns: int,
        queue_size: int,
    ) -> None:
        return None

    def record_dispatch_error(
        self,
        event: Event,
        queue_latency_ns: int,
        dispatch_latency_ns: int,
        queue_size: int,
    ) -> None:
        return None

    def record_policy_denied(
        self,
        event: Event,
        decision: Decision,
        queue_size: int,
    ) -> None:
        return None

    def record_context_tick(self, queue_size: int) -> None:
        return None

    def snapshot(self, queue_size: int | None = None) -> TelemetrySnapshot:
        return TelemetrySnapshot(current_queue_size=queue_size or 0)
