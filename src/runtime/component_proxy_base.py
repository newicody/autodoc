from __future__ import annotations

import asyncio
import json
import re
import uuid
from abc import ABC, abstractmethod
from contextlib import suppress
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from contracts.component import Component
from contracts.event import Event, EventType
from contracts.execution import ExecutionRecorder
from contracts.lifecycle import ComponentState
from runtime.cell_message_memfd import CellMessageMemfdConsumer
from runtime.memfd_data_block import MemfdDataBlock

JSON_MESSAGE_SCHEMA = "missipy.message.json.v1"
JSON_MESSAGE_ENVELOPE = "missipy.memfd.json.v1"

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

    async def emit_event(
        self,
        event: Event,
        *,
        data_blocks: tuple[MemfdDataBlock, ...] = (),
    ) -> None:
        """Send events through Scheduler; encode CELL_MESSAGE bodies in memfd."""
        supplied = tuple(data_blocks)
        if event.type is not EventType.CELL_MESSAGE or event.payload is None:
            if event.data_handles and not supplied:
                raise ValueError(
                    "events with DataHandle references require attached memfd blocks"
                )
            await self.scheduler.emit(event, data_blocks=supplied)
            return
        if not isinstance(event.payload, dict):
            raise TypeError("CELL_MESSAGE payloads must be JSON objects")
        if event.data_handles or supplied:
            raise ValueError(
                "ComponentProxyBase owns JSON body encoding; pass an unencoded CELL_MESSAGE"
            )
        encoded = json.dumps(
            event.payload,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
        producer = re.sub(r"[^a-z0-9_.:-]", "-", self.name.lower())
        producer = producer.strip("-") or "component"
        block = MemfdDataBlock.create(
            encoded,
            handle_id=f"block:{uuid.uuid4().hex}",
            content_schema=JSON_MESSAGE_SCHEMA,
            producer=producer,
            zone="component",
        )
        envelope = replace(
            event,
            payload={"kind": JSON_MESSAGE_ENVELOPE},
            data_handles=(block.handle,),
        )
        try:
            await self.scheduler.emit(envelope, data_blocks=(block,))
        finally:
            block.close()

    def decode_cell_message(self, event: Event) -> Event:
        """Acquire and decode a JSON memfd body into this component's inbox Event."""
        if not event.data_handles:
            return event
        consumer: CellMessageMemfdConsumer | None = None
        try:
            consumer = self.scheduler.event_bus.acquire_data_blocks(
                event,
                consumer_id=self.name,
            )
            if len(consumer.blocks) != 1:
                raise ValueError("JSON CELL_MESSAGE requires exactly one memfd block")
            block = consumer.blocks[0]
            if block.handle.content_schema != JSON_MESSAGE_SCHEMA:
                raise ValueError(
                    f"unsupported cellular message schema: {block.handle.content_schema}"
                )
            payload = json.loads(block.read_bytes().decode("utf-8"))
            if not isinstance(payload, dict):
                raise TypeError("JSON CELL_MESSAGE body must decode to an object")
            if (
                not isinstance(event.payload, dict)
                or event.payload.get("kind") != JSON_MESSAGE_ENVELOPE
            ):
                raise ValueError("CELL_MESSAGE memfd envelope is invalid")
            return replace(event, payload=payload, data_handles=())
        finally:
            if consumer is not None:
                consumer.close()

    async def reply_to(self, event: Event, *, payload: Any) -> None:
        """Reply through Scheduler admission and the shared memfd message path."""
        if event.request is None or event.request.reply is None:
            raise ValueError("event has no reply channel")
        # External callers that are not registered cellular components retain
        # the EventBus compatibility RPC path. Component-to-component replies
        # must pass through Scheduler admission and the shared memfd encoder.
        if event.source not in self.scheduler.registry.all():
            await self.scheduler.event_bus.reply(
                event,
                source=self.name,
                payload=payload,
            )
            return
        response = Event(
            type=EventType.CELL_MESSAGE,
            source=self.name,
            dest=event.source,
            payload=payload,
            correlation_id=event.correlation_id,
            request=event.request,
            metadata={"in_reply_to": event.id},
        )
        await self.emit_event(response)
