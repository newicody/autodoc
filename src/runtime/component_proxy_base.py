from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from contextlib import suppress
from typing import TYPE_CHECKING, Any

from contracts.component import Component
from contracts.event import Event
from contracts.execution import ExecutionRecorder
from contracts.lifecycle import ComponentState

if TYPE_CHECKING:
    from kernel.scheduler import Scheduler


class ComponentProxyBase(ABC):
    """Mécanismes communs aux proxies cellulaires propres à chaque composant.

    La classe racine porte l'identité, les ressources d'exécution, l'inbox,
    les compteurs communs et les points de passage du transport. Elle ne
    connaît aucun schéma métier et ne collecte pas les données du composant.
    """

    def __init__(self, real: Component, scheduler: Scheduler) -> None:
        self._real = real
        self.name = getattr(real, "name", real.__class__.__name__)
        self.scheduler = scheduler
        self._tick_task: asyncio.Task[None] | None = None
        self._cell_message_task: asyncio.Task[None] | None = None
        self._cell_message_queue: asyncio.Queue[Event] | None = None
        self._started = False
        self._stopped = False
        self.state = ComponentState.CREATED
        self.last_error: BaseException | None = None
        self._dispatches_started = 0
        self._dispatches_succeeded = 0
        self._dispatches_failed = 0
        self._dispatches_cancelled = 0
        self._dispatches_in_flight = 0
        self._total_dispatch_duration_ns = 0
        self._last_dispatch_duration_ns = 0
        self._max_dispatch_duration_ns = 0
        self._execution_recorder = ExecutionRecorder(capacity=4096)

    def _start_cell_inbox(self) -> None:
        """Attach this proxy's inbox to the canonical EventBus exactly once."""
        if self._cell_message_queue is not None:
            return
        self._cell_message_queue = self.scheduler.event_bus.subscribe_component(
            self.name
        )
        self._cell_message_task = asyncio.create_task(
            self._cell_message_loop(),
            name=f"component-cell-inbox:{self.name}",
        )

    @abstractmethod
    async def _cell_message_loop(self) -> None:
        """Consume this component's inbox using its specialized message contract."""

    async def _stop_cell_inbox(self) -> None:
        """Cancel the inbox consumer and release its EventBus subscription."""
        task = self._cell_message_task
        self._cell_message_task = None
        if task is not None and not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        if self._cell_message_queue is not None:
            self.scheduler.event_bus.unsubscribe_component(self.name)
            self._cell_message_queue = None

    async def wait(self) -> None:
        """Wait for the component's cooperative execution task to finish."""
        if self._tick_task is not None:
            await self._tick_task

    async def emit_event(self, event: Event) -> None:
        """Send an event through the Scheduler's canonical admission path."""
        await self.scheduler.emit(event)

    async def reply_to(self, event: Event, *, payload: Any) -> None:
        """Reply through the canonical EventBus request/reply transport."""
        await self.scheduler.event_bus.reply(
            event,
            source=self.name,
            payload=payload,
        )
