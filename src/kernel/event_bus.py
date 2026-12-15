from __future__ import annotations

import asyncio
import json
import re
import uuid
from collections import defaultdict
from dataclasses import replace
from typing import TYPE_CHECKING

from contracts.data_handle import DataHandle
from contracts.event import Event, EventType, Request

if TYPE_CHECKING:
    from runtime.cell_message_memfd import CellMessageMemfdConsumer
    from runtime.memfd_data_block import MemfdDataBlock


_BROADCAST_DESTINATIONS = frozenset({"*", "all", "broadcast"})


class EventBus:
    """Transport cellulaire local et surface d'observation.

    Les abonnements d'observation reçoivent une copie des événements.
    Les abonnements cellulaires reçoivent les messages adressés à leur
    composant ou diffusés. Le bus ne décide ni de l'admission ni de l'exécution.
    """

    def __init__(self) -> None:
        self._observers: defaultdict[EventType | None, list[asyncio.Queue[Event]]] = (
            defaultdict(list)
        )
        self._cells: dict[str, asyncio.Queue[Event]] = {}
        # Per-recipient owned duplicates keep a published block alive until
        # that component attaches it or explicitly cancels its delivery.
        self._memfd_deliveries: dict[str, dict[str, tuple[MemfdDataBlock, ...]]] = {}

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
        """Retire la boîte de réception et libère ses blocs en attente.

        Un close(2) Linux en erreur ne permet pas de conserver le numéro pour
        une nouvelle tentative : toutes les références traitées sont retirées.
        """

        self._cells.pop(component_ref, None)
        errors: list[Exception] = []
        for event_id, deliveries in tuple(self._memfd_deliveries.items()):
            blocks = deliveries.pop(component_ref, None)
            if blocks is None:
                continue
            errors.extend(self._close_blocks(blocks))
            if not deliveries:
                self._memfd_deliveries.pop(event_id, None)
        if errors:
            raise ExceptionGroup(
                "one or more pending EventBus memfd descriptors could not be closed",
                errors,
            )

    async def publish(
        self,
        event: Event,
        *,
        data_blocks: tuple[MemfdDataBlock, ...] = (),
    ) -> None:
        """Diffuse un événement et, si fourni, remet les blocs memfd locaux.

        The Event carries only DataHandle metadata. The optional block objects
        are duplicated per registered recipient and remain owned by this bus
        until that recipient attaches or cancels its delivery.
        """
        request = event.request
        reply = request.reply if request is not None else None
        scheduler_reply = reply is not None and "in_reply_to" in event.metadata
        # A timed-out/cancelled request no longer owns a response channel.
        # Drop a late request or reply before duplicating any memfd descriptors.
        scheduler_request = reply is not None and "in_reply_to" not in event.metadata
        if (scheduler_reply or scheduler_request) and reply is not None and reply.done():
            return

        if event.id in self._memfd_deliveries:
            raise ValueError(
                f"event {event.id!r} already has pending memfd deliveries"
            )
        deliveries = self._prepare_memfd_deliveries(event, data_blocks)
        if deliveries:
            self._memfd_deliveries[event.id] = deliveries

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
        if not scheduler_reply:
            for queue in recipients:
                await queue.put(event)

        # A Scheduler-admitted reply is completed only after the EventBus has
        # accepted its publication. The waiting component receives the Event
        # through its request Future, not a second time through its inbox.
        if scheduler_reply and reply is not None and not reply.done():
            reply.set_result(event)

    def acquire_data_blocks(
        self,
        event: Event,
        *,
        consumer_id: str,
    ) -> CellMessageMemfdConsumer:
        """Attach this component's pending local memfd delivery.

        The returned consumer owns independent FD duplicates. The EventBus
        closes its per-recipient copies after a successful attachment.
        """
        deliveries = self._memfd_deliveries.get(event.id)
        if deliveries is None or consumer_id not in deliveries:
            raise KeyError(
                f"no pending memfd delivery for event {event.id!r} and {consumer_id!r}"
            )
        from runtime.cell_message_memfd import CellMessageMemfdConsumer

        blocks = deliveries[consumer_id]
        consumer = CellMessageMemfdConsumer.acquire(
            event=event,
            consumer_id=consumer_id,
            blocks=blocks,
        )
        close_errors = self._close_blocks(blocks)
        deliveries.pop(consumer_id, None)
        if not deliveries:
            self._memfd_deliveries.pop(event.id, None)
        if close_errors:
            primary_error = ExceptionGroup(
                "one or more pending EventBus memfd descriptors could not be closed",
                list(close_errors),
            )
            try:
                consumer.close()
            except Exception as cleanup_error:  # noqa: BLE001 - preserve the EventBus close failure
                primary_error.add_note(
                    f"consumer descriptor cleanup also failed: {cleanup_error!r}"
                )
            raise primary_error
        return consumer

    def cancel_data_delivery(self, event: Event, *, consumer_id: str) -> None:
        """Discard an unclaimed delivery when a component declines the message."""
        deliveries = self._memfd_deliveries.get(event.id)
        if deliveries is None:
            return
        blocks = deliveries.pop(consumer_id, None)
        if blocks is None:
            return
        if not deliveries:
            self._memfd_deliveries.pop(event.id, None)
        close_errors = self._close_blocks(blocks)
        if close_errors:
            raise ExceptionGroup(
                "one or more pending EventBus memfd descriptors could not be closed",
                list(close_errors),
            )

    def close(self) -> None:
        """Close all pending descriptors and relinquish every local reference."""
        deliveries = self._memfd_deliveries
        self._memfd_deliveries = {}
        errors: list[Exception] = []
        for recipients in deliveries.values():
            for blocks in recipients.values():
                errors.extend(self._close_blocks(blocks))
        if errors:
            raise ExceptionGroup(
                "one or more pending EventBus memfd descriptors could not be closed",
                errors,
            )

    @staticmethod
    def _close_blocks(
        blocks: tuple[MemfdDataBlock, ...],
    ) -> tuple[Exception, ...]:
        errors: list[Exception] = []
        for block in blocks:
            try:
                block.close()
            except Exception as exc:  # noqa: BLE001 - attempt every owned descriptor close
                errors.append(exc)
        return tuple(errors)

    def _prepare_memfd_deliveries(
        self,
        event: Event,
        data_blocks: tuple[MemfdDataBlock, ...],
    ) -> dict[str, tuple[MemfdDataBlock, ...]]:
        from runtime.memfd_data_block import MemfdDataBlock

        supplied = tuple(data_blocks)
        if not supplied:
            return {}
        if event.type is not EventType.CELL_MESSAGE:
            raise ValueError("memfd data blocks can only accompany CELL_MESSAGE events")
        if not event.data_handles:
            raise ValueError("memfd data blocks require Event.data_handles references")
        if any(handle.storage != "memfd" for handle in event.data_handles):
            raise ValueError("local memfd delivery requires memfd-only DataHandle references")
        if len(supplied) != len(event.data_handles):
            raise ValueError("data_blocks must match every Event.data_handles reference")
        if any(not isinstance(block, MemfdDataBlock) for block in supplied):
            raise TypeError("data_blocks must contain MemfdDataBlock instances")
        expected = {handle.handle_id: handle for handle in event.data_handles}
        actual = {block.handle.handle_id: block.handle for block in supplied}
        if len(expected) != len(event.data_handles) or len(actual) != len(supplied):
            raise ValueError("memfd handle ids must be unique")
        if expected != actual:
            raise ValueError("data_blocks do not match Event.data_handles")

        if event.dest in _BROADCAST_DESTINATIONS:
            recipients = tuple(
                identity for identity in self._cells if identity != event.source
            )
        else:
            recipients = (event.dest,) if event.dest in self._cells else ()
        if not recipients:
            raise ValueError("no subscribed cellular recipient for memfd data delivery")

        result: dict[str, tuple[MemfdDataBlock, ...]] = {}
        try:
            for recipient in recipients:
                duplicated: list[MemfdDataBlock] = []
                try:
                    for block in supplied:
                        duplicated.append(block.duplicate())
                except Exception as primary_error:
                    self._rollback_memfd_blocks(tuple(duplicated), primary_error)
                    raise
                result[recipient] = tuple(duplicated)
        except Exception as primary_error:
            for blocks in result.values():
                self._rollback_memfd_blocks(blocks, primary_error)
            raise
        return result

    @staticmethod
    def _rollback_memfd_blocks(
        blocks: tuple[MemfdDataBlock, ...],
        primary_error: Exception,
    ) -> None:
        """Attempt every rollback close without retaining indeterminate FD numbers."""
        for block in blocks:
            try:
                block.close()
            except Exception as cleanup_error:  # noqa: BLE001 - rollback must continue after any close failure
                primary_error.add_note(
                    f"memfd delivery rollback cleanup also failed: {cleanup_error!r}"
                )

    async def request(
        self,
        *,
        source: str,
        dest: str,
        payload: object,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
        data_handles: tuple[DataHandle, ...] = (),
        data_blocks: tuple[MemfdDataBlock, ...] = (),
    ) -> Event:
        """Envoie une requête cellulaire JSON/memfd et attend sa réponse corrélée.

        This low-level convenience API temporarily subscribes an otherwise
        external requester so the correlated JSON reply can use the same
        EventBus memfd delivery path as component-to-component requests.
        Binary response blocks require ComponentCellAccess and are rejected
        here because this API returns an Event rather than an owned consumer.
        """
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        if not isinstance(payload, dict):
            raise TypeError("CELL_MESSAGE request payloads must be JSON objects")
        from runtime.component_proxy_base import (
            JSON_MESSAGE_ENVELOPE,
            JSON_MESSAGE_SCHEMA,
        )
        from runtime.memfd_data_block import MemfdDataBlock

        supplied = tuple(data_blocks)
        if (
            tuple(block.handle for block in supplied) != tuple(data_handles)
            and (data_handles or supplied)
        ):
            raise ValueError("data_blocks must match data_handles")
        encoded = json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
        json_block = MemfdDataBlock.create(
            encoded,
            handle_id=f"block:eventbus-request-{uuid.uuid4().hex}",
            content_schema=JSON_MESSAGE_SCHEMA,
            producer=re.sub(r"[^a-z0-9_.:-]", "-", source.lower()),
            zone="eventbus-request",
        )
        handles = (json_block.handle, *data_handles)
        loop = asyncio.get_running_loop()
        future: asyncio.Future[Event] = loop.create_future()
        event = Event(
            type=EventType.CELL_MESSAGE,
            source=source,
            dest=dest,
            payload={"kind": JSON_MESSAGE_ENVELOPE},
            correlation_id=uuid.uuid4().hex,
            request=Request(reply=future, timeout=timeout),
            metadata=metadata or {},
            data_handles=handles,
        )
        temporary_subscription = source not in self._cells
        if temporary_subscription:
            self.subscribe_component(source)
        try:
            try:
                await self.publish(
                    event,
                    data_blocks=(json_block, *supplied),
                )
            finally:
                json_block.close()
            try:
                response = await asyncio.wait_for(future, timeout=timeout)
            except TimeoutError as primary_error:
                if not future.done():
                    future.cancel()
                try:
                    self.cancel_data_delivery(event, consumer_id=dest)
                except Exception as cleanup_error:  # noqa: BLE001 - preserve the request timeout
                    primary_error.add_note(
                        f"request cleanup failure after timeout: {cleanup_error!r}"
                    )
                raise
            if not response.data_handles:
                return response
            consumer = self.acquire_data_blocks(response, consumer_id=source)
            try:
                json_blocks = tuple(
                    block for block in consumer.blocks
                    if block.handle.content_schema == JSON_MESSAGE_SCHEMA
                )
                binary_blocks = tuple(
                    block for block in consumer.blocks
                    if block.handle.content_schema != JSON_MESSAGE_SCHEMA
                )
                if len(json_blocks) != 1:
                    raise ValueError(
                        "EventBus.request replies require exactly one JSON memfd envelope"
                    )
                if binary_blocks:
                    raise ValueError(
                        "binary replies require ComponentCellAccess to retain their memfd blocks"
                    )
                if (
                    not isinstance(response.payload, dict)
                    or response.payload.get("kind") != JSON_MESSAGE_ENVELOPE
                ):
                    raise ValueError("CELL_MESSAGE reply memfd envelope is invalid")
                decoded = json.loads(json_blocks[0].read_bytes().decode("utf-8"))
                if not isinstance(decoded, dict):
                    raise TypeError("CELL_MESSAGE reply body must decode to an object")
                return replace(response, payload=decoded, data_handles=())
            finally:
                consumer.close()
        finally:
            if temporary_subscription:
                self.unsubscribe_component(source)

    async def reply(
        self,
        request: Event,
        *,
        source: str,
        payload: object,
        data_handles: tuple[DataHandle, ...] = (),
        data_blocks: tuple[MemfdDataBlock, ...] = (),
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
            request=request.request,
            metadata={"in_reply_to": request.id},
            data_handles=data_handles,
        )
        # Carry the original Request channel so publish() recognizes this as
        # the correlated reply: it resolves the Future and does not enqueue a
        # duplicate response into the requester's cellular inbox.
        await self.publish(response, data_blocks=data_blocks)
        return response
