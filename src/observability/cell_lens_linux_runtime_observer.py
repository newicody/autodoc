from __future__ import annotations

import asyncio
from collections.abc import Mapping
from contextlib import suppress

from contracts.cell import CellState
from contracts.event import Event, EventType
from kernel.event_bus import EventBus


class CellLensLinuxRuntimeObserver:
    """Passive EventBus observer; never performs host or process collection.

    Hardware and process facts are emitted by their owning MissiPy components.
    This adapter only counts already-published states and cannot create a
    second collection path or write directly to the cellular transport.
    """

    def __init__(self, event_bus: EventBus) -> None:
        self._event_bus = event_bus
        self._queue: asyncio.Queue[Event] | None = None
        self._task: asyncio.Task[None] | None = None
        self._observed_cell_count = 0
        self._errors: list[str] = []

    @property
    def snapshot_count(self) -> int:
        """Compatibility alias for the count of observed CellState events."""
        return self._observed_cell_count

    @property
    def observed_cell_count(self) -> int:
        return self._observed_cell_count

    @property
    def published_cell_count(self) -> int:
        """The passive observer never publishes cells."""
        return 0

    @property
    def errors(self) -> tuple[str, ...]:
        return tuple(self._errors)

    async def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        self._queue = self._event_bus.subscribe(EventType.CELL_MESSAGE)
        self._task = asyncio.create_task(
            self._consume(),
            name="missipy-cell-lens-passive-event-observer",
        )

    async def stop(self) -> None:
        task = self._task
        if task is None:
            return
        queue = self._queue
        if queue is not None:
            self._event_bus.unsubscribe(queue, EventType.CELL_MESSAGE)
            await queue.join()
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        self._task = None
        self._queue = None

    async def _consume(self) -> None:
        queue = self._queue
        if queue is None:
            raise RuntimeError("runtime observer queue is not initialized")
        while True:
            event = await queue.get()
            try:
                if self._is_component_state(event):
                    self._observed_cell_count += 1
            except Exception as exc:  # noqa: BLE001 - observer failures stay passive
                self._errors.append(f"{type(exc).__name__}: {exc}")
            finally:
                queue.task_done()

    @staticmethod
    def _is_component_state(event: Event) -> bool:
        if event.type is not EventType.CELL_MESSAGE:
            return False
        payload = event.payload
        if isinstance(payload, CellState):
            return True
        if isinstance(payload, Mapping):
            return payload.get("schema") == "missipy.cell_state.v1"
        return False


__all__ = ("CellLensLinuxRuntimeObserver",)
