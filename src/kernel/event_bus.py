from __future__ import annotations

import asyncio
import uuid
from collections import defaultdict
from typing import DefaultDict

from contracts.event import Event, EventType, Request
from contracts.data_handle import DataHandle


_BROADCAST_DESTINATIONS = frozenset({"*", "all", "broadcast"})


class EventBus:
    """Transport cellulaire local et surface d'observation.

    Les abonnements d'observation reçoivent une copie des événements.
    Les abonnements cellulaires reçoivent les messages adressés à leur
    composant ou diffusés. Le bus ne décide ni de l'admission ni de l'exécution.
    """

    def __init__(self) -> None:
        self._observers: DefaultDict[EventType | None, list[asyncio.Queue[Event]]] = (
            defaultdict(list)
        )
        self._cells: dict[str, asyncio.Queue[Event]] = {}

    def subscribe(self, event_type: EventType | None = None) -> asyncio.Queue[Event]:
        """Abonne un observateur aux événements, sans participer au transport."""

        queue: asyncio.Queue[Event] = asyncio.Queue()
        self._observers[event_type].append(queue)
        return queue

    def unsubscribe(
        self,
        queue: asyncio.Queue[Event],
        event_type: EventType | None = None,
    ) -> None:
        """Retire un abonnement d'observation sans toucher aux cellules."""

        subscribers = self._observers.get(event_type)
        if subscribers is None:
            return
        try:
            subscribers.remove(queue)
        except ValueError:
            return
        if not subscribers:
            self._observers.pop(event_type, None)

    def subscribe_component(self, component_ref: str) -> asyncio.Queue[Event]:
        """Enregistre la boîte de réception d'une cellule/composant."""

        if not component_ref or component_ref in _BROADCAST_DESTINATIONS:
            raise ValueError("component_ref must be a non-empty component identity")
        if component_ref in self._cells:
            raise ValueError(f"component already subscribed: {component_ref}")
        queue: asyncio.Queue[Event] = asyncio.Queue()
        self._cells[component_ref] = queue
        return queue

    def unsubscribe_component(self, component_ref: str) -> None:
        """Retire la boîte de réception d'un composant."""

        self._cells.pop(component_ref, None)

    async def publish(self, event: Event) -> None:
        """Diffuse une observation et remet les messages cellulaires ciblés."""

        for queue in tuple(self._observers.get(None, ())):
            await queue.put(event)
        for queue in tuple(self._observers.get(event.type, ())):
            await queue.put(event)

        if event.type is not EventType.CELL_MESSAGE:
            return

        if event.dest in _BROADCAST_DESTINATIONS:
            recipients = (
                queue for identity, queue in tuple(self._cells.items())
                if identity != event.source
            )
        else:
            target = self._cells.get(event.dest)
            recipients = () if target is None else (target,)
        for queue in recipients:
            await queue.put(event)

    async def request(
        self,
        *,
        source: str,
        dest: str,
        payload: object,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> Event:
        """Envoie une demande cellulaire et attend sa réponse corrélée."""

        if timeout <= 0:
            raise ValueError("timeout must be positive")
        loop = asyncio.get_running_loop()
        future: asyncio.Future[Event] = loop.create_future()
        event = Event(
            type=EventType.CELL_MESSAGE,
            source=source,
            dest=dest,
            payload=payload,
            correlation_id=uuid.uuid4().hex,
            request=Request(reply=future, timeout=timeout),
            metadata=metadata or {},
            data_handles=data_handles,
        )
        await self.publish(event)
        try:
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError:
            if not future.done():
                future.cancel()
            raise

    async def reply(
        self,
        request: Event,
        *,
        source: str,
        payload: object,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> Event:
        """Publie la réponse aux observateurs et au destinataire, puis résout la demande."""

        if request.request is None or request.request.reply is None:
            raise ValueError("event has no reply channel")
        future = request.request.reply
        if future.done():
            raise RuntimeError("request reply channel is already resolved")
        response = Event(
            type=EventType.CELL_MESSAGE,
            source=source,
            dest=request.source,
            payload=payload,
            correlation_id=request.correlation_id,
            metadata={"in_reply_to": request.id},
            data_handles=data_handles,
        )
        await self.publish(response)
        if not future.done():
            future.set_result(response)
        return response
