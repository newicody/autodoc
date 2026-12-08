from __future__ import annotations

import asyncio
import uuid
from collections import defaultdict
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

        Les références dont la fermeture échoue restent détenues par le bus
        afin qu'un appel ultérieur à close() puisse retenter leur libération.
        """

        self._cells.pop(component_ref, None)
        errors: list[Exception] = []
        for event_id, deliveries in tuple(self._memfd_deliveries.items()):
            blocks = deliveries.get(component_ref)
            if blocks is None:
                continue
            failed_blocks: list[MemfdDataBlock] = []
            for block in blocks:
                try:
                    block.close()
                except Exception as exc:  # noqa: BLE001 - retain ownership and continue closing
                    errors.append(exc)
                    failed_blocks.append(block)
            if failed_blocks:
                deliveries[component_ref] = tuple(failed_blocks)
            else:
                deliveries.pop(component_ref, None)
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
        for queue in recipients:
            await queue.put(event)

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
        try:
            failed_blocks, close_errors = self._close_blocks(blocks)
            if close_errors:
                # Keep only descriptors whose close actually failed. Successfully
                # closed descriptors must not be retried as if still owned.
                deliveries[consumer_id] = failed_blocks
                raise ExceptionGroup(
                    "one or more pending EventBus memfd descriptors could not be closed",
                    list(close_errors),
                )
        except Exception as primary_error:
            try:
                consumer.close()
            except Exception as cleanup_error:  # noqa: BLE001 - preserve the bus-owned close failure
                primary_error.add_note(
                    f"consumer descriptor cleanup also failed: {cleanup_error!r}"
                )
                # The consumer is not returned on this path. Preserve its
                # ownership on the primary error so the caller can retry close.
                primary_error.__dict__["_missipy_pending_memfd_consumer"] = consumer
            raise
        deliveries.pop(consumer_id, None)
        if not deliveries:
            self._memfd_deliveries.pop(event.id, None)
        return consumer

    def cancel_data_delivery(self, event: Event, *, consumer_id: str) -> None:
        """Discard an unclaimed delivery when a component declines the message."""
        deliveries = self._memfd_deliveries.get(event.id)
        if deliveries is None:
            return
        blocks = deliveries.get(consumer_id)
        if blocks is None:
            return
        failed_blocks, close_errors = self._close_blocks(blocks)
        if close_errors:
            deliveries[consumer_id] = failed_blocks
            raise ExceptionGroup(
                "one or more pending EventBus memfd descriptors could not be closed",
                list(close_errors),
            )
        deliveries.pop(consumer_id)
        if not deliveries:
            self._memfd_deliveries.pop(event.id, None)

    def close(self) -> None:
        """Close pending descriptors and retain failed closes for a later retry."""
        remaining: dict[str, dict[str, tuple[MemfdDataBlock, ...]]] = {}
        errors: list[Exception] = []
        for event_id, deliveries in self._memfd_deliveries.items():
            failed_deliveries: dict[str, tuple[MemfdDataBlock, ...]] = {}
            for consumer_id, blocks in deliveries.items():
                failed_blocks: list[MemfdDataBlock] = []
                for block in blocks:
                    try:
                        block.close()
                    except Exception as exc:  # noqa: BLE001 - retain ownership and continue closing
                        errors.append(exc)
                        failed_blocks.append(block)
                if failed_blocks:
                    failed_deliveries[consumer_id] = tuple(failed_blocks)
            if failed_deliveries:
                remaining[event_id] = failed_deliveries
        self._memfd_deliveries = remaining
        if errors:
            raise ExceptionGroup(
                "one or more pending EventBus memfd descriptors could not be closed",
                errors,
            )

    @staticmethod
    def _close_blocks(
        blocks: tuple[MemfdDataBlock, ...],
    ) -> tuple[tuple[MemfdDataBlock, ...], tuple[Exception, ...]]:
        failed_blocks: list[MemfdDataBlock] = []
        errors: list[Exception] = []
        for block in blocks:
            try:
                block.close()
            except Exception as exc:  # noqa: BLE001 - attempt every owned descriptor close
                errors.append(exc)
                failed_blocks.append(block)
        return tuple(failed_blocks), tuple(errors)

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
        retained: dict[str, tuple[MemfdDataBlock, ...]] = {}
        try:
            for recipient in recipients:
                duplicated: list[MemfdDataBlock] = []
                try:
                    for block in supplied:
                        duplicated.append(block.duplicate())
                except Exception as primary_error:
                    failed = self._rollback_memfd_blocks(
                        tuple(duplicated), primary_error
                    )
                    if failed:
                        retained[recipient] = failed
                    raise
                result[recipient] = tuple(duplicated)
        except Exception as primary_error:
            for recipient, blocks in result.items():
                failed = self._rollback_memfd_blocks(blocks, primary_error)
                if failed:
                    retained[recipient] = failed
            if retained:
                # The event was not published, but the bus still owns every FD
                # whose rollback close failed and can retry from close().
                self._memfd_deliveries[event.id] = retained
            raise
        return result

    @staticmethod
    def _rollback_memfd_blocks(
        blocks: tuple[MemfdDataBlock, ...],
        primary_error: Exception,
    ) -> tuple[MemfdDataBlock, ...]:
        """Attempt every rollback close and return descriptors still owned."""
        failed: list[MemfdDataBlock] = []
        for block in blocks:
            try:
                block.close()
            except Exception as cleanup_error:  # noqa: BLE001 - rollback must continue after any close failure
                failed.append(block)
                primary_error.add_note(
                    f"memfd delivery rollback cleanup also failed: {cleanup_error!r}"
                )
        return tuple(failed)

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
        await self.publish(event, data_blocks=data_blocks)
        try:
            return await asyncio.wait_for(future, timeout=timeout)
        except TimeoutError as primary_error:
            if not future.done():
                future.cancel()
            try:
                self.cancel_data_delivery(event, consumer_id=dest)
            except Exception as cleanup_error:  # noqa: BLE001 - preserve the request timeout
                primary_error.add_note(
                    f"memfd delivery cleanup after request timeout also failed: {cleanup_error!r}"
                )
            raise
        except asyncio.CancelledError as primary_error:
            if not future.done():
                future.cancel()
            try:
                self.cancel_data_delivery(event, consumer_id=dest)
            except Exception as cleanup_error:  # noqa: BLE001 - preserve task cancellation
                primary_error.add_note(
                    f"memfd delivery cleanup after request cancellation also failed: {cleanup_error!r}"
                )
            raise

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
            metadata={"in_reply_to": request.id},
            data_handles=data_handles,
        )
        await self.publish(response, data_blocks=data_blocks)
        if not future.done():
            future.set_result(response)
        return response
