from __future__ import annotations

import asyncio
from collections.abc import Sequence
from contextlib import suppress
from types import MappingProxyType
from typing import Any

from contracts.event import Event
from contracts.replay import EventLogSnapshot, EventRecord
from kernel.event_bus import EventBus


class EventRecorderCapacityError(RuntimeError):
    """Raised rather than evicting retained event records silently."""


class EventRecorder:
    """Enregistreur passif d'événements pour audit et futur replay.

    Le recorder s'abonne à l'EventBus. Il ne publie rien, ne modifie aucune
    queue d'exécution et ne commande jamais le Scheduler. Il produit seulement
    des copies immuables des événements observés.
    """

    def __init__(self, event_bus: EventBus, max_records: int = 10_000) -> None:
        if isinstance(max_records, bool) or not isinstance(max_records, int) or max_records <= 0:
            raise ValueError("max_records must be a positive integer")

        self._event_bus = event_bus
        self._queue = event_bus.subscribe(None)
        self._subscribed = True
        self._capacity_error: EventRecorderCapacityError | None = None
        self._max_records = max_records
        self._records: list[EventRecord] = []
        self._acknowledged_ids: set[str] = set()
        self._task: asyncio.Task[None] | None = None
        self._changed = asyncio.Event()

    @property
    def running(self) -> bool:
        """Indique si la tâche de collecte est active."""

        return self._task is not None and not self._task.done()

    @property
    def saturated(self) -> bool:
        """Indique que la capacité est atteinte et l'observation suspendue."""

        return self._capacity_error is not None

    async def start(self) -> None:
        """Démarre la tâche passive de collecte."""

        if self.running:
            return
        if self._capacity_error is not None:
            raise self._capacity_error
        if not self._subscribed:
            self._queue = self._event_bus.subscribe(None)
            self._subscribed = True

        self._task = asyncio.create_task(
            self._run(),
            name="missipy-event-recorder",
        )

    async def stop(self) -> None:
        """Arrête proprement la tâche de collecte."""

        if self._task is None:
            return

        self._task.cancel()
        with suppress(asyncio.CancelledError):
            await self._task
        self._task = None
        self._unsubscribe()

    async def wait_for_count(self, count: int, timeout: float = 1.0) -> None:
        """Attend qu'au moins ``count`` événements soient capturés."""

        if count < 0:
            raise ValueError("count must be non-negative")

        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while len(self._records) < count:
            if self._capacity_error is not None:
                raise self._capacity_error
            remaining = deadline - loop.time()
            if remaining <= 0:
                raise TimeoutError(f"expected {count} records, got {len(self._records)}")
            self._changed.clear()
            await asyncio.wait_for(self._changed.wait(), timeout=remaining)

    def snapshot(self) -> EventLogSnapshot:
        """Retourne une image immuable du journal courant."""

        return EventLogSnapshot(records=tuple(self._records))

    def records(self) -> Sequence[EventRecord]:
        """Vue séquentielle en lecture seule des événements capturés."""

        return self.snapshot().records

    def select(
        self,
        *,
        limit: int = 100,
        pending_only: bool = True,
        after_ref: str | None = None,
        newest_first: bool = False,
    ) -> tuple[EventRecord, ...]:
        """Select retained event records without consuming them."""
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            raise ValueError("limit must be a non-negative integer")
        if limit == 0:
            return ()
        items: Sequence[EventRecord] = tuple(self._records)
        if newest_first:
            items = tuple(reversed(items))
        if after_ref is not None and not any(item.id == after_ref for item in items):
            return ()
        selected: list[EventRecord] = []
        after_reached = after_ref is None
        for item in items:
            if not after_reached:
                if item.id == after_ref:
                    after_reached = True
                continue
            if pending_only and item.id in self._acknowledged_ids:
                continue
            selected.append(item)
            if len(selected) >= limit:
                break
        return tuple(selected)

    def acknowledge(self, event_refs: Sequence[str]) -> int:
        """Acknowledge transmitted event references without deleting records."""
        retained = {item.id for item in self._records}
        accepted = {ref for ref in event_refs if ref in retained}
        before = len(self._acknowledged_ids)
        self._acknowledged_ids.update(accepted)
        return len(self._acknowledged_ids) - before

    def release(self, event_refs: Sequence[str]) -> int:
        """Release retained records only after explicit acknowledgement.

        The operation is atomic: unknown, duplicate, or unacknowledged
        references reject the whole request without changing retained data.
        """
        if not isinstance(event_refs, Sequence) or isinstance(event_refs, (str, bytes)):
            raise TypeError("event_refs must be a sequence of event IDs")
        if not event_refs or any(not isinstance(ref, str) or not ref for ref in event_refs):
            raise ValueError("event_refs must contain non-empty event IDs")
        if len(set(event_refs)) != len(event_refs):
            raise ValueError("event_refs must be unique")

        retained = {record.id for record in self._records}
        requested = set(event_refs)
        if not requested.issubset(retained) or not requested.issubset(
            self._acknowledged_ids
        ):
            raise ValueError("only retained, acknowledged event records can be released")

        self._records = [
            record for record in self._records if record.id not in requested
        ]
        self._acknowledged_ids.difference_update(requested)
        if len(self._records) < self._max_records:
            self._capacity_error = None
        return len(requested)

    async def _run(self) -> None:
        while True:
            event = await self._queue.get()
            try:
                self._append(event)
            except EventRecorderCapacityError as exc:
                self._capacity_error = exc
                self._changed.set()
                self._unsubscribe()
                return
            finally:
                self._queue.task_done()
            self._changed.set()

    def _unsubscribe(self) -> None:
        if not self._subscribed:
            return
        self._event_bus.unsubscribe(self._queue)
        self._subscribed = False

    def _append(self, event: Event) -> None:
        if len(self._records) >= self._max_records:
            raise EventRecorderCapacityError(
                f"event recorder is full ({self._max_records} records)"
            )
        self._records.append(self._to_record(event))

    @staticmethod
    def _to_record(event: Event) -> EventRecord:
        metadata: dict[str, Any] = dict(event.metadata)
        return EventRecord(
            id=event.id,
            type=event.type.name,
            source=event.source,
            dest=event.dest,
            priority=event.priority,
            timestamp_ns=event.timestamp_ns,
            correlation_id=event.correlation_id,
            payload_repr=repr(event.payload),
            metadata=MappingProxyType(metadata),
        )
