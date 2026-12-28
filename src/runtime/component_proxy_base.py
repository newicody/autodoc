from __future__ import annotations

import asyncio
import json
import re
import uuid
from abc import ABC, abstractmethod
from collections.abc import Iterable, Iterator
from contextlib import suppress
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from contracts.component import Component
from contracts.component_hierarchy import ComponentHierarchy
from contracts.data_handle import DataHandle
from contracts.event import Event, EventType, Request
from contracts.execution import ExecutionRecorder, current_execution_frame
from contracts.lifecycle import ComponentState
from runtime.memfd_data_block import MemfdDataBlock

JSON_MESSAGE_SCHEMA = "missipy.message.json.v1"
JSON_MESSAGE_ENVELOPE = "missipy.memfd.json.v1"

if TYPE_CHECKING:
    from kernel.scheduler import Scheduler


class ComponentDataBlockAccess:
    """Component-facing facade for its proxy-owned persistent memfd blocks."""

    def __init__(self, proxy: ComponentProxyBase) -> None:
        self._proxy = proxy

    @property
    def active(self) -> tuple[DataHandle, ...]:
        return self._proxy.active_data_handles

    def create(
        self,
        data: bytes | bytearray | memoryview,
        *,
        content_schema: str,
        zone: str = "component",
        handle_id: str | None = None,
    ) -> DataHandle:
        return self._proxy.create_data_block(
            data,
            content_schema=content_schema,
            zone=zone,
            handle_id=handle_id,
        )

    def create_from_chunks(
        self,
        chunks: Iterable[bytes | bytearray | memoryview],
        *,
        content_schema: str,
        zone: str = "component",
        handle_id: str | None = None,
    ) -> DataHandle:
        return self._proxy.create_data_block_from_chunks(
            chunks,
            content_schema=content_schema,
            zone=zone,
            handle_id=handle_id,
        )

    def iter_chunks(
        self,
        handle_id: str,
        *,
        chunk_size: int = 1024 * 1024,
    ) -> Iterator[bytes]:
        return self._proxy.iter_data_block_chunks(
            handle_id,
            chunk_size=chunk_size,
        )

    def get(self, handle_id: str) -> DataHandle:
        return self._proxy.get_data_handle(handle_id)

    def reference(self, handle_id: str) -> DataHandle:
        """Return the DataHandle to attach to an Event.data_handles tuple."""
        return self.get(handle_id)

    def read(self, handle_id: str) -> bytes:
        return self._proxy.read_data_block(handle_id)

    def duplicate(self, handle_id: str) -> MemfdDataBlock:
        return self._proxy.duplicate_data_block(handle_id)

    def release(self, handle_id: str) -> None:
        self._proxy.release_data_block(handle_id)


class ComponentCellAccess:
    """Component-facing requests, Scheduler events, passive observations
    and memfd data.
    """

    def __init__(self, proxy: ComponentProxyBase) -> None:
        self._proxy = proxy
        self.data_blocks = ComponentDataBlockAccess(proxy)

    @property
    def component_ref(self) -> str:
        """Return the identity enforced by this component's owning proxy."""
        return self._proxy.name

    @property
    def component_hierarchy(self) -> ComponentHierarchy:
        """Expose the Registry's validated topology as read-only identity context."""
        return self._proxy.scheduler.registry.hierarchy

    def specialist_ref_for(self, component_ref: str) -> str | None:
        """Read a registered component's declared portable specialist identity."""
        try:
            proxy = self._proxy.scheduler.registry.get(component_ref)
        except KeyError:
            return None
        specialist_ref = proxy.portable_specialist_ref
        return specialist_ref

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> Event:
        """Call another component through the canonical correlated cell path."""
        return await self._proxy.request_cell(
            destination,
            payload,
            timeout=timeout,
            metadata=metadata,
            data_handles=data_handles,
        )

    async def emit_event(
        self,
        event: Event,
        *,
        data_blocks: tuple[MemfdDataBlock, ...] = (),
    ) -> tuple[DataHandle, ...]:
        """Emit a Scheduler-managed event through this component's owning proxy."""
        return await self._proxy.emit_event(event, data_blocks=data_blocks)

    async def publish_observation(self, event: Event) -> None:
        """Publish a passive EventBus observation without creating a command path."""
        if event.request is not None or event.data_handles:
            raise ValueError(
                "passive observations cannot carry reply or data handles"
            )
        if event.source != self.component_ref:
            raise ValueError(
                "passive observation source must match the owning component"
            )
        if event.type is EventType.CELL_MESSAGE:
            if event.dest != "observer:cell-lens":
                raise ValueError(
                    "cell observations must target the Cell Lens observer"
                )
        elif event.type is not EventType.OPERATIONAL_REPORT:
            raise ValueError(
                "only passive CELL_MESSAGE or OPERATIONAL_REPORT events may be observed"
            )
        await self._proxy.scheduler.event_bus.publish(event)


class ComponentProxyBase(ABC):
    """Mécanismes communs aux proxies cellulaires propres à chaque composant.

    La classe racine porte l'identité, les ressources d'exécution, l'inbox,
    les compteurs communs et les points de passage du transport. Elle ne
    connaît aucun schéma métier et ne collecte pas les données du composant.
    """

    def __init__(self, real: Component, scheduler: Scheduler) -> None:
        self._real = real
        self.name = getattr(real, "name", real.__class__.__name__)
        bind_data_blocks = getattr(real, "bind_data_blocks_access", None)
        if callable(bind_data_blocks):
            bind_data_blocks(ComponentDataBlockAccess(self))
        bind_cell_access = getattr(real, "bind_cell_access", None)
        if callable(bind_cell_access):
            bind_cell_access(ComponentCellAccess(self))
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
        # The proxy owns these persistent blocks until explicit release.
        self._owned_data_blocks: dict[str, MemfdDataBlock] = {}
        self._received_data_blocks: dict[str, MemfdDataBlock] = {}

    @property
    def portable_specialist_descriptor(self) -> dict[str, object] | None:
        """Return the specialist's declared profile as a serializable mapping."""
        for descriptor_name in (
            "descriptor",
            "portable_specialist_descriptor",
            "specialist_descriptor",
        ):
            descriptor = getattr(self._real, descriptor_name, None)
            to_mapping = getattr(descriptor, "to_mapping", None)
            if callable(to_mapping):
                mapping = to_mapping()
                if isinstance(mapping, dict):
                    return mapping
        return None

    @property
    def portable_specialist_ref(self) -> str | None:
        """Return only the declared portable specialist identity, if present."""
        specialist_ref = getattr(self._real, "specialist_ref", None)
        if specialist_ref is None:
            descriptor = self.portable_specialist_descriptor
            if descriptor is not None:
                specialist_ref = descriptor.get("specialist_ref")
        if (
            not isinstance(specialist_ref, str)
            or not specialist_ref.startswith("specialist:")
            or not specialist_ref.removeprefix("specialist:").strip()
            or any(character.isspace() for character in specialist_ref)
        ):
            return None
        return specialist_ref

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


    def release_all_data_blocks(self) -> None:
        """Release every descriptor still owned by this component proxy."""
        errors: list[Exception] = []
        for collection in (self._owned_data_blocks, self._received_data_blocks):
            for handle_id, block in tuple(collection.items()):
                collection.pop(handle_id, None)
                try:
                    block.close()
                except Exception as exc:  # noqa: BLE001 - attempt every descriptor
                    errors.append(exc)
        if errors:
            raise ExceptionGroup(
                "component proxy could not release every memfd descriptor",
                errors,
            )

    def create_data_block(
        self,
        data: bytes | bytearray | memoryview,
        *,
        content_schema: str,
        zone: str = "component",
        handle_id: str | None = None,
    ) -> DataHandle:
        """Create a persistent component-owned memfd resource."""
        identity = handle_id or f"block:{uuid.uuid4().hex}"
        if (
            identity in self._owned_data_blocks
            or identity in self._received_data_blocks
        ):
            raise ValueError(f"data block already exists: {identity}")
        producer = re.sub(r"[^a-z0-9_.:-]", "-", self.name.lower())
        producer = producer.strip("-") or "component"
        block = MemfdDataBlock.create(
            data,
            handle_id=identity,
            content_schema=content_schema,
            producer=producer,
            zone=zone,
        )
        self._owned_data_blocks[identity] = block
        return block.handle

    def create_data_block_from_chunks(
        self,
        chunks: Iterable[bytes | bytearray | memoryview],
        *,
        content_schema: str,
        zone: str = "component",
        handle_id: str | None = None,
    ) -> DataHandle:
        """Create a sealed component-owned block from a streaming source."""
        identity = handle_id or f"block:{uuid.uuid4().hex}"
        if (
            identity in self._owned_data_blocks
            or identity in self._received_data_blocks
        ):
            raise ValueError(f"data block already exists: {identity}")
        producer = re.sub(r"[^a-z0-9_.:-]", "-", self.name.lower())
        producer = producer.strip("-") or "component"
        block = MemfdDataBlock.create_from_chunks(
            chunks,
            handle_id=identity,
            content_schema=content_schema,
            producer=producer,
            zone=zone,
        )
        self._owned_data_blocks[identity] = block
        return block.handle

    def iter_data_block_chunks(
        self,
        handle_id: str,
        *,
        chunk_size: int = 1024 * 1024,
    ) -> Iterator[bytes]:
        """Read a component-owned block incrementally and verify its digest."""
        block = self._owned_data_blocks.get(handle_id)
        if block is None:
            block = self._received_data_blocks.get(handle_id)
        if block is None:
            raise KeyError(f"component has no active data block: {handle_id}")
        return block.iter_chunks(chunk_size)

    @property
    def active_data_handles(self) -> tuple[DataHandle, ...]:
        """List every block reference currently held by this component proxy."""
        blocks = (*self._owned_data_blocks.values(), *self._received_data_blocks.values())
        return tuple(block.handle for block in blocks)

    def get_data_handle(self, handle_id: str) -> DataHandle:
        """Return metadata for a block currently held by this component."""
        block = self._owned_data_blocks.get(handle_id)
        if block is None:
            block = self._received_data_blocks.get(handle_id)
        if block is None:
            raise KeyError(f"component has no active data block: {handle_id}")
        return block.handle

    def duplicate_data_block(self, handle_id: str) -> MemfdDataBlock:
        """Return an independently owned descriptor for an active data block."""
        block = self._owned_data_blocks.get(handle_id)
        if block is None:
            block = self._received_data_blocks.get(handle_id)
        if block is None:
            raise KeyError(f"component has no active data block: {handle_id}")
        return block.duplicate()

    def read_data_block(self, handle_id: str) -> bytes:
        """Read and verify an active block without releasing its descriptor."""
        block = self._owned_data_blocks.get(handle_id)
        if block is None:
            block = self._received_data_blocks.get(handle_id)
        if block is None:
            raise KeyError(f"component has no active data block: {handle_id}")
        return block.read_bytes()

    def release_data_block(self, handle_id: str) -> None:
        """Explicitly release one locally held block reference."""
        block = self._owned_data_blocks.pop(handle_id, None)
        if block is None:
            block = self._received_data_blocks.pop(handle_id, None)
        if block is None:
            raise KeyError(f"component has no active data block: {handle_id}")
        block.close()

    def _retain_received_blocks(self, event: Event) -> tuple[MemfdDataBlock, ...]:
        """Retain receiver-owned descriptor references for the event's blocks."""
        consumer = self.scheduler.event_bus.acquire_data_blocks(
            event,
            consumer_id=self.name,
        )
        detached = consumer.detach_blocks()
        retained: list[MemfdDataBlock] = []
        try:
            for block in detached:
                handle_id = block.handle.handle_id
                if handle_id in self._owned_data_blocks:
                    if self._owned_data_blocks[handle_id].handle != block.handle:
                        raise ValueError(
                            f"received block id conflicts with an owned resource: {handle_id}"
                        )
                    block.close()
                    continue
                existing = self._received_data_blocks.get(handle_id)
                if existing is not None:
                    if existing.handle != block.handle:
                        raise ValueError(
                            f"received block id conflicts with an active resource: {handle_id}"
                        )
                    block.close()
                    continue
                self._received_data_blocks[handle_id] = block
                retained.append(block)
            return tuple(retained)
        except Exception as primary_error:
            for block in detached:
                if self._received_data_blocks.get(block.handle.handle_id) is block:
                    self._received_data_blocks.pop(block.handle.handle_id, None)
                try:
                    block.close()
                except Exception as cleanup_error:  # noqa: BLE001 - preserve acquisition failure
                    primary_error.add_note(
                        f"received block rollback also failed: {cleanup_error!r}"
                    )
            raise

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> Event:
        """Request a component using EventBus correlation and memfd envelopes.

        The JSON command is a small envelope block. Optional bulk data remains
        in separate DataHandle-referenced memfd blocks and is never embedded in
        the JSON body. The returned Event has its JSON envelope decoded; any
        binary response blocks remain owned by this proxy until release().
        """
        if not isinstance(destination, str) or not destination:
            raise ValueError("destination must be a non-empty component reference")
        if not isinstance(payload, dict):
            raise TypeError("cell request payload must be a JSON object")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        request_metadata = dict(metadata or {})
        if destination == "component:local-process":
            frame = current_execution_frame()
            if frame is None or frame.component_ref != self.name:
                raise PermissionError(
                    "local-process requests require the caller component execution scope"
                )
            # The target owns the caller allowlist. Component hierarchy records
            # lifecycle/resource ownership and must not restrict shared services.
            reserved = {"caller_component_ref", "caller_execution_ref"}
            if reserved.intersection(request_metadata):
                raise ValueError("local-process caller metadata is reserved by the proxy")
            request_metadata.update({
                "caller_component_ref": frame.component_ref,
                "caller_execution_ref": frame.execution_ref,
            })
        if self._cell_message_queue is None:
            raise RuntimeError("component cellular inbox is not started")
        supplied_handles = tuple(data_handles)
        if len({item.handle_id for item in supplied_handles}) != len(supplied_handles):
            raise ValueError("cell request DataHandle references must be unique")
        supplied_blocks: list[MemfdDataBlock] = []
        for handle in supplied_handles:
            block = self._owned_data_blocks.get(handle.handle_id)
            if block is None or block.handle != handle:
                raise ValueError(
                    f"component does not own request data block: {handle.handle_id}"
                )
            supplied_blocks.append(block)

        encoded = json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
        json_handle = self.create_data_block(
            encoded,
            content_schema=JSON_MESSAGE_SCHEMA,
            zone="cell-request",
        )
        json_block = self._owned_data_blocks[json_handle.handle_id]
        request_id = uuid.uuid4().hex
        loop = asyncio.get_running_loop()
        future: asyncio.Future[Event] = loop.create_future()
        event = Event(
            type=EventType.CELL_MESSAGE,
            source=self.name,
            dest=destination,
            payload={"kind": JSON_MESSAGE_ENVELOPE},
            correlation_id=request_id,
            request=Request(reply=future, timeout=timeout),
            metadata=request_metadata,
            data_handles=(json_handle, *supplied_handles),
        )
        try:
            decision = self.scheduler.policy_engine.decide(
                event,
                self.scheduler.registry.all().keys(),
            )
            if not decision.allowed:
                raise PermissionError(
                    f"component denied cellular request: {decision}"
                )
        except BaseException:
            self.release_data_block(json_handle.handle_id)
            raise

        try:
            await self.scheduler.event_bus.publish(
                event,
                data_blocks=(json_block, *supplied_blocks),
            )
        except BaseException as primary_error:
            try:
                self.scheduler.event_bus.cancel_data_delivery(
                    event,
                    consumer_id=destination,
                )
            except Exception as cleanup_error:  # noqa: BLE001 - preserve publication failure
                primary_error.add_note(
                    f"cell request publication cleanup also failed: {cleanup_error!r}"
                )
            self.release_data_block(json_handle.handle_id)
            raise
        self.release_data_block(json_handle.handle_id)

        try:
            response = await asyncio.wait_for(future, timeout=timeout)
        except TimeoutError as primary_error:
            if not future.done():
                future.cancel()
            try:
                self.scheduler.event_bus.cancel_data_delivery(
                    event,
                    consumer_id=destination,
                )
            except Exception as cleanup_error:  # noqa: BLE001 - preserve timeout
                primary_error.add_note(
                    f"cell request cleanup after timeout failed: {cleanup_error!r}"
                )
            raise
        except asyncio.CancelledError as primary_error:
            if not future.done():
                future.cancel()
            try:
                self.scheduler.event_bus.cancel_data_delivery(
                    event,
                    consumer_id=destination,
                )
            except Exception as cleanup_error:  # noqa: BLE001 - preserve cancellation
                primary_error.add_note(
                    f"cell request cleanup after cancellation failed: {cleanup_error!r}"
                )
            raise

        if (
            response.type is not EventType.CELL_MESSAGE
            or response.source != destination
            or response.dest != self.name
            or response.correlation_id != request_id
            or response.metadata.get("in_reply_to") != event.id
            or not response.data_handles
        ):
            try:
                self.scheduler.event_bus.cancel_data_delivery(
                    response,
                    consumer_id=self.name,
                )
            except Exception as cleanup_error:
                raise ValueError(
                    "cell response is invalid and its memfd delivery could not be released"
                ) from cleanup_error
            raise ValueError("cell service response correlation or memfd data is invalid")
        try:
            decoded = self.decode_cell_message(response)
        except BaseException:
            for handle in response.data_handles:
                try:
                    self.release_data_block(handle.handle_id)
                except KeyError:
                    pass
            raise
        if not isinstance(decoded.payload, dict):
            for handle in decoded.data_handles:
                try:
                    self.release_data_block(handle.handle_id)
                except KeyError:
                    pass
            raise TypeError("cell service response payload must be a JSON object")
        return decoded

    async def emit_event(
        self,
        event: Event,
        *,
        data_blocks: tuple[MemfdDataBlock, ...] = (),
    ) -> tuple[DataHandle, ...]:
        """Send through Scheduler; owned memfd resources survive message delivery."""
        supplied = tuple(data_blocks)
        if event.type is not EventType.CELL_MESSAGE:
            if event.data_handles and not supplied:
                try:
                    supplied = tuple(
                        self._owned_data_blocks[handle.handle_id]
                        for handle in event.data_handles
                    )
                except KeyError as exc:
                    raise ValueError(
                        f"component does not own referenced data block: {exc.args[0]}"
                    ) from exc
            await self.scheduler.emit(event, data_blocks=supplied)
            return event.data_handles
        if event.payload is None:
            message_payload: dict[str, Any] = {}
        elif isinstance(event.payload, dict):
            message_payload = event.payload
        else:
            raise TypeError("CELL_MESSAGE payloads must be JSON objects")
        if event.data_handles and supplied:
            if tuple(block.handle for block in supplied) != event.data_handles:
                raise ValueError("CELL_MESSAGE DataHandles do not match supplied blocks")
        elif event.data_handles:
            try:
                supplied = tuple(
                    self._owned_data_blocks[handle.handle_id]
                    for handle in event.data_handles
                )
            except KeyError as exc:
                raise ValueError(
                    f"component does not own referenced data block: {exc.args[0]}"
                ) from exc
        if event.data_handles and (
            tuple(block.handle for block in supplied) != event.data_handles
        ):
            raise ValueError("CELL_MESSAGE DataHandles do not match owned blocks")
        if supplied:
            if len({block.handle.handle_id for block in supplied}) != len(supplied):
                raise ValueError("CELL_MESSAGE data block references must be unique")
            for block in supplied:
                owned = self._owned_data_blocks.get(block.handle.handle_id)
                if owned is None or owned.handle != block.handle:
                    raise ValueError(
                        f"component does not own referenced data block: {block.handle.handle_id}"
                    )
        encoded = json.dumps(
            message_payload,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
        json_handle = self.create_data_block(
            encoded,
            content_schema=JSON_MESSAGE_SCHEMA,
        )
        handles = (json_handle, *(block.handle for block in supplied))
        envelope = replace(
            event,
            payload={"kind": JSON_MESSAGE_ENVELOPE},
            data_handles=handles,
        )
        await self.scheduler.emit(
            envelope,
            data_blocks=(self._owned_data_blocks[json_handle.handle_id], *supplied),
        )
        # The generated JSON handle is returned to the caller as part of the
        # public emit_event() result. Keep the producer-owned block alive until
        # that caller explicitly releases it, just like other component blocks.
        return handles

    def decode_cell_message(self, event: Event) -> Event:
        """Acquire and decode a JSON memfd body into this component's inbox Event."""
        if not event.data_handles:
            return event
        self._retain_received_blocks(event)
        if (
            not isinstance(event.payload, dict)
            or event.payload.get("kind") != JSON_MESSAGE_ENVELOPE
        ):
            raise ValueError("CELL_MESSAGE memfd envelope is invalid")
        json_blocks = tuple(
            self._received_data_blocks.get(
                handle.handle_id,
                self._owned_data_blocks.get(handle.handle_id),
            )
            for handle in event.data_handles
            if handle.content_schema == JSON_MESSAGE_SCHEMA
        )
        if any(block is None for block in json_blocks):
            raise KeyError("JSON CELL_MESSAGE block is not held by this component")
        if len(json_blocks) != 1:
            raise ValueError("JSON CELL_MESSAGE requires exactly one JSON memfd block")
        json_block = json_blocks[0]
        if json_block is None:
            raise KeyError("JSON CELL_MESSAGE block is not held by this component")
        try:
            payload = json.loads(json_block.read_bytes().decode("utf-8"))
            if not isinstance(payload, dict):
                raise TypeError("JSON CELL_MESSAGE body must decode to an object")
        finally:
            # The decoded Python payload no longer needs its received JSON FD.
            # Binary handles remain attached to the component until explicit
            # release; a same-component loopback keeps its original owned FD.
            received_json_block = self._received_data_blocks.pop(
                json_block.handle.handle_id,
                None,
            )
            if received_json_block is not None:
                received_json_block.close()
        binary_handles = tuple(
            handle
            for handle in event.data_handles
            if handle.content_schema != JSON_MESSAGE_SCHEMA
        )
        return replace(event, payload=payload, data_handles=binary_handles)

    async def reply_to(
        self,
        event: Event,
        *,
        payload: Any,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> tuple[DataHandle, ...]:
        """Reply through Scheduler admission and return its persistent blocks."""
        if event.request is None or event.request.reply is None:
            raise ValueError("event has no reply channel")
        # Scheduler and other non-Registry cellular endpoints use the
        # EventBus correlated reply path directly. Their response body still
        # follows the same JSON-memfd envelope as component-to-component
        # messages; EventBus owns recipient duplication and correlation.
        if event.source not in self.scheduler.registry.all():
            if not isinstance(payload, dict):
                raise TypeError("CELL_MESSAGE reply payloads must be JSON objects")
            supplied: tuple[MemfdDataBlock, ...] = ()
            if data_handles:
                try:
                    supplied = tuple(
                        self._owned_data_blocks[handle.handle_id]
                        for handle in data_handles
                    )
                except KeyError as exc:
                    raise ValueError(
                        f"component does not own reply block: {exc.args[0]}"
                    ) from exc
                if tuple(block.handle for block in supplied) != data_handles:
                    raise ValueError("reply DataHandles do not match owned blocks")
            encoded = json.dumps(
                payload,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ).encode("utf-8")
            json_block = MemfdDataBlock.create(
                encoded,
                handle_id=f"block:{uuid.uuid4().hex}",
                content_schema=JSON_MESSAGE_SCHEMA,
                producer=re.sub(r"[^a-z0-9_.:-]", "-", self.name.lower()),
                zone="component",
            )
            try:
                handles = (json_block.handle, *data_handles)
                await self.scheduler.event_bus.reply(
                    event,
                    source=self.name,
                    payload={"kind": JSON_MESSAGE_ENVELOPE},
                    data_handles=handles,
                    data_blocks=(json_block, *supplied),
                )
            finally:
                json_block.close()
            # The inbox loop releases component-owned result blocks once the
            # EventBus has duplicated them for the Scheduler recipient.
            return data_handles
        response = Event(
            type=EventType.CELL_MESSAGE,
            source=self.name,
            dest=event.source,
            payload=payload,
            correlation_id=event.correlation_id,
            request=event.request,
            metadata={"in_reply_to": event.id},
            data_handles=data_handles,
        )
        return await self.emit_event(response)
