from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator
from typing import Any

import pytest

from contracts.component import Component
from contracts.event import Event, EventType, Request
from contracts.execution import ExecutionFrame
from contracts.lifecycle import ComponentState
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.lifecycle import LifecycleManager
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from runtime.component import ComponentProxy
from runtime.component_proxy_base import ComponentProxyBase


class OneShotComponent(Component):
    name = "component:one-shot"

    def __init__(self) -> None:
        self.result: Any = None

    async def tick(self) -> AsyncGenerator[Event, Any]:
        self.result = yield Event(EventType.TICK, source=self.name, payload="ping")

    async def context(self) -> dict[str, Any]:
        return {"result": self.result}


class UnknownEventComponent(Component):
    name = "component:unknown-event"

    def __init__(self) -> None:
        self.result: Any = None

    async def tick(self) -> AsyncGenerator[Event, Any]:
        self.result = yield Event(
            EventType.INFERENCE_RESULT,
            source=self.name,
            payload="future",
        )

    async def context(self) -> dict[str, Any]:
        return {"result": self.result}


class FailingComponent(Component):
    name = "component:failing"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        raise RuntimeError("boom")
        yield Event(EventType.TICK, source=self.name)  # pragma: no cover

    async def context(self) -> dict[str, Any]:
        return {"status": "broken"}


def build_kernel() -> tuple[Scheduler, Registry, LifecycleManager, EventBus]:
    registry = Registry()
    bus = EventBus()
    dispatcher = Dispatcher(bus)
    lifecycle = LifecycleManager()
    lifecycle.register_handlers(dispatcher)
    scheduler = Scheduler(
        PriorityQueue(),
        dispatcher,
        bus,
        registry,
        context_interval=60.0,
    )
    return scheduler, registry, lifecycle, bus


def test_component_proxy_inherits_shared_proxy_base() -> None:
    scheduler, _registry, _lifecycle, bus = build_kernel()
    component = OneShotComponent()
    proxy = ComponentProxy(component, scheduler)

    assert isinstance(proxy, ComponentProxyBase)
    assert proxy._real is component
    assert proxy.scheduler is scheduler
    assert ComponentProxy.wait is ComponentProxyBase.wait
    assert ComponentProxy._start_cell_inbox is ComponentProxyBase._start_cell_inbox
    assert ComponentProxy._stop_cell_inbox is ComponentProxyBase._stop_cell_inbox
    assert ComponentProxy.emit_event is ComponentProxyBase.emit_event
    assert ComponentProxy.reply_to is ComponentProxyBase.reply_to

    bus.close()


def test_component_without_memfd_capability_gets_no_direct_block_access() -> None:
    scheduler, _registry, _lifecycle, _bus = build_kernel()
    component = OneShotComponent()
    ComponentProxy(component, scheduler)

    assert not hasattr(component, "data_blocks")
    assert not hasattr(component, "_data_blocks_access")


@pytest.mark.asyncio
async def test_component_proxy_tick_roundtrip() -> None:
    scheduler, registry, lifecycle, _bus = build_kernel()
    component = OneShotComponent()
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    await proxy.start()
    await proxy.wait()
    await scheduler.shutdown()
    await scheduler_task

    assert component.result["ok"] is True
    assert component.result["handled"] == "TICK"
    assert proxy.state is ComponentState.STOPPED
    assert lifecycle.state_of("component:one-shot") is ComponentState.STOPPED
    tick_observations = [
        item for item in proxy._execution_recorder.snapshot()
        if item.function_ref and item.function_ref.endswith("OneShotComponent.tick")
    ]
    assert [
        item.kind for item in tick_observations
        if item.kind.startswith("coroutine.")
    ] == ["coroutine.enter", "coroutine.suspend", "coroutine.resume"]
    usage = (await proxy.context())["usage_statistics"]
    assert usage["dispatches_started"] == 1
    assert usage["dispatches_succeeded"] == 1
    assert usage["dispatches_failed"] == 0
    assert usage["dispatches_in_flight"] == 0


@pytest.mark.asyncio
async def test_unknown_event_returns_explicit_unhandled_result() -> None:
    scheduler, registry, _lifecycle, _bus = build_kernel()
    component = UnknownEventComponent()
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    await proxy.start()
    await proxy.wait()
    await scheduler.shutdown()
    await scheduler_task

    assert component.result["ok"] is True
    assert component.result["handled"] is False
    assert component.result["event"] == "INFERENCE_RESULT"
    assert proxy.state is ComponentState.STOPPED


@pytest.mark.asyncio
async def test_failing_component_emits_error_and_does_not_block_kernel() -> None:
    scheduler, registry, lifecycle, bus = build_kernel()
    observed_errors = bus.subscribe(EventType.ERROR)
    component = FailingComponent()
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    await proxy.start()
    await proxy.wait()
    error_event = await observed_errors.get()
    await scheduler.shutdown()
    await scheduler_task

    assert error_event.source == "component:failing"
    assert "boom" in error_event.payload["error"]
    assert proxy.state is ComponentState.ERROR
    assert lifecycle.errors["component:failing"]["class"] == "RuntimeError"


class MemfdAccessOptIn:
    def bind_data_blocks_access(self, access: Any) -> None:
        self._data_blocks_access = access

    @property
    def data_blocks(self) -> Any:
        return self._data_blocks_access


class ContextTargetComponent(Component):
    name = "component:context-target"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        while True:
            await asyncio.sleep(60)
            yield Event(EventType.TICK, source=self.name)

    async def context(self) -> dict[str, Any]:
        return {"availability": "available", "needs": ["service:postgresql"]}


@pytest.mark.asyncio
async def test_component_proxy_answers_correlated_cellular_context_request() -> None:
    scheduler, registry, _lifecycle, bus = build_kernel()
    component = ContextTargetComponent()
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    await proxy.start()
    response = await bus.request(
        source="component:context-requester",
        dest=proxy.name,
        payload={"kind": "component.context.request"},
        timeout=1.0,
    )

    assert response.source == proxy.name
    assert response.dest == "component:context-requester"
    assert response.payload["ok"] is True
    assert response.payload["context"]["component"] == {
        "availability": "available",
        "needs": ["service:postgresql"],
    }

    await proxy.stop()
    await scheduler.shutdown()
    await scheduler_task
    assert proxy.name not in scheduler.event_bus._cells


@pytest.mark.asyncio
async def test_component_request_reply_uses_scheduler_and_memfd_in_both_directions() -> None:
    scheduler, registry, _lifecycle, bus = build_kernel()

    class RequesterComponent(ContextTargetComponent):
        name = "component:context-requester"

    requester = ComponentProxy(RequesterComponent(), scheduler)
    responder = ComponentProxy(ContextTargetComponent(), scheduler)
    registry.register(requester.name, requester)
    registry.register(responder.name, responder)
    scheduler_task = asyncio.create_task(scheduler.run())

    try:
        loop = asyncio.get_running_loop()
        reply: asyncio.Future[Event] = loop.create_future()
        request_handles = await requester.emit_event(
            Event(
                EventType.CELL_MESSAGE,
                source=requester.name,
                dest=responder.name,
                payload={"kind": "component.context.request"},
                correlation_id="component-request-reply-memfd",
                request=Request(reply=reply, timeout=2.0),
            )
        )

        response = await asyncio.wait_for(reply, timeout=2.0)
        decoded = requester.decode_cell_message(response)
        for handle in request_handles:
            requester.release_data_block(handle.handle_id)

        assert decoded.source == responder.name
        assert decoded.dest == requester.name
        assert decoded.correlation_id == "component-request-reply-memfd"
        assert decoded.payload["ok"] is True
        assert decoded.payload["context"]["component"] == {
            "availability": "available",
            "needs": ["service:postgresql"],
        }
        assert decoded.data_handles == ()
        assert all(
            handle.content_schema != "missipy.message.json.v1"
            for handle in requester.active_data_handles
        )
        assert all(
            handle.content_schema != "missipy.message.json.v1"
            for handle in responder.active_data_handles
        )
        assert bus._memfd_deliveries == {}
    finally:
        await scheduler.shutdown()
        await scheduler_task


@pytest.mark.asyncio
async def test_component_proxy_retains_received_binary_memfd_until_explicit_release() -> None:
    scheduler, registry, _lifecycle, bus = build_kernel()
    source = ComponentProxy(ContextTargetComponent(), scheduler)
    target_component = CellMessageTargetComponent()
    target = ComponentProxy(target_component, scheduler)
    registry.register(source.name, source)
    registry.register(target.name, target)
    scheduler_task = asyncio.create_task(scheduler.run())

    await source.start()
    await target.start()
    handle = source.create_data_block(
        b"\x00\x01\x02\x03binary-payload",
        content_schema="missipy.test.binary.v1",
        zone="test",
    )

    published: tuple[Any, ...] = ()
    try:
        published = await source.emit_event(
            Event(
                EventType.CELL_MESSAGE,
                source=source.name,
                dest=target.name,
                payload={
                    "kind": "test.binary.transfer",
                    "dtype": "uint8",
                    "shape": [18],
                },
                data_handles=(handle,),
            )
        )
        received = await asyncio.wait_for(
            target_component.received.get(),
            timeout=1.0,
        )

        assert len(published) == 2
        assert received.payload == {
            "kind": "test.binary.transfer",
            "dtype": "uint8",
            "shape": [18],
        }
        assert received.data_handles == (handle,)
        assert target.get_data_handle(handle.handle_id) == handle
        expected_data = b"\x00\x01\x02\x03binary-payload"
        assert target.read_data_block(handle.handle_id) == expected_data
        assert source.read_data_block(handle.handle_id) == expected_data

        target.release_data_block(handle.handle_id)
        with pytest.raises(KeyError, match="no active data block"):
            target.get_data_handle(handle.handle_id)
        assert source.read_data_block(handle.handle_id) == expected_data
        assert bus._memfd_deliveries == {}
    finally:
        for published_handle in published:
            if published_handle.handle_id in target._received_data_blocks:
                target.release_data_block(published_handle.handle_id)
        for published_handle in published:
            if published_handle.handle_id in source._owned_data_blocks:
                source.release_data_block(published_handle.handle_id)
        if handle.handle_id in source._owned_data_blocks:
            source.release_data_block(handle.handle_id)
        await source.stop()
        await target.stop()
        await scheduler.shutdown()
        await scheduler_task


class UnavailableDependencyComponent(Component):
    name = "component:unavailable-dependency"

    def __init__(self) -> None:
        self.tick_started = False

    async def initialize(self) -> None:
        raise RuntimeError("required OpenRC service is stopped")

    async def tick(self) -> AsyncGenerator[Event, Any]:
        self.tick_started = True
        yield Event(EventType.TICK, source=self.name)

    async def context(self) -> dict[str, Any]:
        return {"dependency_check": "failed"}


@pytest.mark.asyncio
async def test_component_initialization_failure_is_local_and_remains_queryable() -> None:
    scheduler, registry, _lifecycle, bus = build_kernel()
    observed_errors = bus.subscribe(EventType.ERROR)
    component = UnavailableDependencyComponent()
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    await proxy.start()
    error = await asyncio.wait_for(observed_errors.get(), timeout=1.0)
    response = await bus.request(
        source="Scheduler",
        dest=proxy.name,
        payload={"kind": "component.context.request"},
        timeout=1.0,
    )

    assert error.source == proxy.name
    assert error.payload["phase"] == "initialize"
    assert proxy.state is ComponentState.ERROR
    assert component.tick_started is False
    assert response.payload["ok"] is True
    assert response.payload["context"]["proxy_state"] == "ERROR"
    assert response.payload["context"]["last_error"]["type"] == "RuntimeError"

    await proxy.stop()
    await scheduler.shutdown()
    await scheduler_task


class CellMessageTargetComponent(Component):
    name = "component:cell-message-target"

    def __init__(self) -> None:
        self.received: asyncio.Queue[Event] = asyncio.Queue()

    async def tick(self) -> AsyncGenerator[Event, Any]:
        await asyncio.Event().wait()
        yield Event(EventType.TICK, source=self.name)

    async def on_cell_message(self, event: Event) -> dict[str, Any]:
        await asyncio.sleep(0)
        await self.received.put(event)
        return {"accepted": True, "source": self.name}

    async def context(self) -> dict[str, Any]:
        return {"status": "ready"}


@pytest.mark.asyncio
async def test_component_proxy_delivers_broadcast_cell_messages_to_component() -> None:
    scheduler, registry, _lifecycle, bus = build_kernel()
    component = CellMessageTargetComponent()
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    await proxy.start()
    message = Event(
        EventType.CELL_MESSAGE,
        source="PeerComponent",
        dest="*",
        payload={"kind": "dependency.state", "status": "available"},
    )
    await bus.publish(message)
    received = await asyncio.wait_for(component.received.get(), timeout=1.0)

    assert received.id == message.id
    assert received.payload == {"kind": "dependency.state", "status": "available"}
    handler_observations = [
        item for item in proxy._execution_recorder.snapshot()
        if item.function_ref
        and item.function_ref.endswith(".on_cell_message")
    ]
    assert [item.kind for item in handler_observations if item.kind.startswith("coroutine.")] == [
        "coroutine.enter",
        "coroutine.suspend",
        "coroutine.resume",
    ]

    await proxy.stop()
    await scheduler.shutdown()
    await scheduler_task


class BroadcastObservationCollectorComponent(Component):
    name = "component:broadcast-observation-collector"

    def __init__(self) -> None:
        self.received: asyncio.Queue[Event] = asyncio.Queue()

    async def tick(self) -> AsyncGenerator[Event, Any]:
        await asyncio.Event().wait()
        yield Event(EventType.TICK, source=self.name)

    async def on_cell_message(self, event: Event) -> dict[str, Any]:
        await self.received.put(event)
        return {"ok": True, "accepted": True}

    async def context(self) -> dict[str, Any]:
        return {"status": "ready"}


@pytest.mark.asyncio
async def test_component_proxy_answers_broadcast_observation_request_individually() -> None:
    scheduler, registry, _lifecycle, _bus = build_kernel()
    producer = ComponentProxy(ContextTargetComponent(), scheduler)
    collector_component = BroadcastObservationCollectorComponent()
    collector = ComponentProxy(collector_component, scheduler)
    registry.register(producer.name, producer)
    registry.register(collector.name, collector)
    scheduler_task = asyncio.create_task(scheduler.run())

    await producer.start()
    await collector.start()
    frame = ExecutionFrame(
        component_ref=producer.name,
        execution_ref="execution:broadcast-collection",
        function_ref="broadcast-collection-probe",
    )
    for _ in range(3):
        producer._execution_recorder.record(kind="execution.enter", frame=frame)

    request = Event(
        EventType.CELL_MESSAGE,
        source=collector.name,
        dest="broadcast",
        payload={
            "kind": "python.execution.observations.request",
            "limit": 2,
            "pending_only": True,
            "max_bytes": 4096,
        },
        correlation_id="collection:hourly:001",
    )
    await scheduler.emit(request)
    response = await asyncio.wait_for(collector_component.received.get(), timeout=1.0)

    assert response.source == producer.name
    assert response.dest == collector.name
    assert response.correlation_id == request.correlation_id
    assert response.metadata["in_reply_to"] == request.id
    assert response.payload["kind"] == "python.execution.observations.selection"
    assert response.payload["collection_id"] == request.correlation_id
    assert response.payload["component_ref"] == producer.name
    assert response.payload["selected_count"] == 2
    assert len(response.payload["observation_refs"]) == 2
    assert response.payload["selected_bytes"] <= 4096
    retained_probe_refs = {
        observation.observation_ref
        for observation in producer._execution_recorder.select(
            limit=producer._execution_recorder.capacity,
            pending_only=True,
        )
        if observation.execution_ref == "execution:broadcast-collection"
    }
    assert len(retained_probe_refs) == 3

    oversized_request = Event(
        EventType.CELL_MESSAGE,
        source=collector.name,
        dest="broadcast",
        payload={
            "kind": "python.execution.observations.request",
            "limit": 1,
            "pending_only": True,
            "max_bytes": 1,
        },
        correlation_id="collection:hourly:002",
    )
    await scheduler.emit(oversized_request)
    oversized_response = await asyncio.wait_for(
        collector_component.received.get(),
        timeout=1.0,
    )
    assert oversized_response.correlation_id == oversized_request.correlation_id
    assert oversized_response.payload["ok"] is False
    assert oversized_response.payload["error"] == "observation_exceeds_transmission_budget"
    retained_probe_refs_after_refusal = {
        observation.observation_ref
        for observation in producer._execution_recorder.select(
            limit=producer._execution_recorder.capacity,
            pending_only=True,
        )
        if observation.execution_ref == "execution:broadcast-collection"
    }
    assert retained_probe_refs_after_refusal == retained_probe_refs

    await producer.stop()
    await collector.stop()
    await scheduler.shutdown()
    await scheduler_task


@pytest.mark.asyncio
async def test_python_observation_selection_enforces_byte_budget_on_complete_payload() -> None:
    scheduler, registry, _lifecycle, bus = build_kernel()
    component = ContextTargetComponent()
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    await proxy.start()
    baseline_pending = proxy._execution_recorder.pending_count
    baseline_acknowledged = proxy._execution_recorder.acknowledged_count
    frame = ExecutionFrame(
        component_ref=proxy.name,
        execution_ref="execution:selection-budget",
        function_ref="selection-budget-probe",
    )
    for _ in range(4):
        proxy._execution_recorder.record(
            kind="execution.enter",
            frame=frame,
        )

    max_bytes = 800
    response = await bus.request(
        source="component:selection-requester",
        dest=proxy.name,
        payload={
            "kind": "python.execution.observations.request",
            "limit": 4,
            "pending_only": True,
            "max_bytes": max_bytes,
        },
        timeout=1.0,
    )

    assert response.payload["ok"] is True
    assert 0 < response.payload["selected_count"] < 4
    assert response.payload["selected_bytes"] <= max_bytes
    assert response.payload["selected_bytes"] == len(
        json.dumps(
            response.payload,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
    )
    assert proxy._execution_recorder.pending_count >= baseline_pending + 4
    assert proxy._execution_recorder.acknowledged_count == baseline_acknowledged

    await proxy.stop()
    await scheduler.shutdown()
    await scheduler_task


class NonAcceptingCellMessageComponent(Component):
    name = "component:non-accepting-cell-message"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        await asyncio.Event().wait()
        yield Event(EventType.TICK, source=self.name)

    async def on_cell_message(self, event: Event) -> dict[str, Any]:
        return {"ok": True, "handled": False}

    async def context(self) -> dict[str, Any]:
        return {"status": "ready"}


@pytest.mark.asyncio
async def test_component_proxy_does_not_acknowledge_unaccepted_observations() -> None:
    scheduler, registry, _lifecycle, _bus = build_kernel()
    source = ComponentProxy(ContextTargetComponent(), scheduler)
    recipient = ComponentProxy(NonAcceptingCellMessageComponent(), scheduler)
    registry.register(source.name, source)
    registry.register(recipient.name, recipient)
    scheduler_task = asyncio.create_task(scheduler.run())

    await source.start()
    await recipient.start()
    baseline_pending = source._execution_recorder.pending_count
    baseline_acknowledged = source._execution_recorder.acknowledged_count
    source._execution_recorder.record(
        kind="execution.enter",
        frame=ExecutionFrame(
            component_ref=source.name,
            execution_ref="execution:unaccepted-batch",
            function_ref="unaccepted-batch-probe",
        ),
    )

    result = await source.transmit_execution_observations(
        recipient.name,
        limit=10,
        max_bytes=4096,
    )

    assert result["ok"] is False
    assert source._execution_recorder.pending_count >= baseline_pending + 1
    assert source._execution_recorder.acknowledged_count == baseline_acknowledged

    await source.stop()
    await recipient.stop()
    await scheduler.shutdown()
    await scheduler_task



@pytest.mark.asyncio
async def test_component_uses_proxy_facade_to_create_share_and_release_memfd() -> None:
    scheduler, registry, _lifecycle, bus = build_kernel()
    source_component = type(
        "MemfdSourceComponent",
        (MemfdAccessOptIn, ContextTargetComponent),
        {},
    )()
    target_component = type(
        "MemfdTargetComponent",
        (MemfdAccessOptIn, CellMessageTargetComponent),
        {},
    )()
    source = ComponentProxy(source_component, scheduler)
    target = ComponentProxy(target_component, scheduler)
    registry.register(source.name, source)
    registry.register(target.name, target)
    scheduler_task = asyncio.create_task(scheduler.run())

    try:
        await source.start()
        await target.start()
        handle = source_component.data_blocks.create(
            b"component-owned-binary",
            content_schema="missipy.component.binary.v1",
        )
        assert source_component.data_blocks.get(handle.handle_id) == handle
        assert source_component.data_blocks.read(handle.handle_id) == (
            b"component-owned-binary"
        )
        assert source_component.data_blocks.reference(handle.handle_id) == handle

        await source.emit_event(
            Event(
                EventType.CELL_MESSAGE,
                source=source.name,
                dest=target.name,
                payload={"kind": "component.binary.transfer"},
                data_handles=(
                    source_component.data_blocks.reference(handle.handle_id),
                ),
            )
        )
        received = await asyncio.wait_for(target_component.received.get(), timeout=1.0)
        received_handle = received.data_handles[0]

        assert target_component.data_blocks.get(received_handle.handle_id) == handle
        assert target_component.data_blocks.read(received_handle.handle_id) == (
            b"component-owned-binary"
        )
        assert source_component.data_blocks.read(handle.handle_id) == b"component-owned-binary"

        target_component.data_blocks.release(received_handle.handle_id)
        assert source_component.data_blocks.read(handle.handle_id) == b"component-owned-binary"
        source_component.data_blocks.release(handle.handle_id)
        with pytest.raises(KeyError, match="no active data block"):
            source_component.data_blocks.get(handle.handle_id)
    finally:
        for component in (source_component, target_component):
            for active in component.data_blocks.active:
                component.data_blocks.release(active.handle_id)
        await source.stop()
        await target.stop()
        await scheduler.shutdown()
        await scheduler_task
        assert bus._memfd_deliveries == {}


@pytest.mark.asyncio
async def test_component_proxy_transfers_json_cell_body_through_memfd() -> None:
    scheduler, registry, _lifecycle, bus = build_kernel()
    component = CellMessageTargetComponent()
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)
    scheduler_task = asyncio.create_task(scheduler.run())
    await proxy.start()

    payload = {
        "kind": "dependency.state",
        "status": "available",
        "details": {"services": ["postgresql", "qdrant"]},
    }
    handles = await proxy.emit_event(
        Event(
            EventType.CELL_MESSAGE,
            source=proxy.name,
            dest=proxy.name,
            payload=payload,
        )
    )
    received = await asyncio.wait_for(component.received.get(), timeout=1.0)

    assert received.payload == payload
    assert received.data_handles == ()
    assert received.id != ""
    assert bus._memfd_deliveries == {}
    assert len(handles) == 1
    assert proxy.get_data_handle(handles[0].handle_id) == handles[0]
    assert proxy._owned_data_blocks[handles[0].handle_id].read_bytes()
    proxy.release_data_block(handles[0].handle_id)
    assert handles[0].handle_id not in proxy._owned_data_blocks

    await proxy.stop()
    await scheduler.shutdown()
    await scheduler_task


class FailingCellMessageComponent(Component):
    name = "component:failing-cell-message"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        await asyncio.Event().wait()
        yield Event(EventType.TICK, source=self.name)

    async def on_cell_message(self, event: Event) -> dict[str, Any]:
        raise RuntimeError("database cursor is closed")

    async def context(self) -> dict[str, Any]:
        return {"status": "ready"}


@pytest.mark.asyncio
async def test_component_proxy_logs_cell_message_handler_exception(caplog) -> None:
    scheduler, registry, _lifecycle, bus = build_kernel()
    component = FailingCellMessageComponent()
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    try:
        await proxy.start()
        with caplog.at_level("ERROR", logger="runtime.component"):
            response = await bus.request(
                source="CellMessageRequester",
                dest=proxy.name,
                payload={
                    "kind": "postgresql.command",
                    "operation": "context.revision.list",
                },
                timeout=1.0,
            )

        assert response.payload == {
            "ok": False,
            "error": "component_cell_message_failed",
            "error_type": "RuntimeError",
        }
        assert "Échec du traitement cellulaire" in caplog.text
        assert "database cursor is closed" in caplog.text
        assert "context.revision.list" in caplog.text
    finally:
        await proxy.stop()
        await scheduler.shutdown()
        await scheduler_task
        bus.close()


class CellAccessSourceComponent(Component):
    name = "component:cell-access-source"

    def __init__(self) -> None:
        self.cell_access = None

    def bind_cell_access(self, cell_access: Any) -> None:
        self.cell_access = cell_access

    async def tick(self) -> AsyncGenerator[Event, Any]:
        await asyncio.Event().wait()
        yield Event(EventType.TICK, source=self.name)

    async def context(self) -> dict[str, Any]:
        return {"status": "ready"}


@pytest.mark.asyncio
async def test_cell_access_separates_scheduler_dispatch_from_passive_observation() -> None:
    scheduler, registry, _lifecycle, bus = build_kernel()
    source_component = CellAccessSourceComponent()
    target_component = CellMessageTargetComponent()
    source = ComponentProxy(source_component, scheduler)
    target = ComponentProxy(target_component, scheduler)
    registry.register(source.name, source)
    registry.register(target.name, target)
    observations = bus.subscribe(EventType.OPERATIONAL_REPORT)
    scheduler_task = asyncio.create_task(scheduler.run())

    try:
        await source.start()
        await target.start()
        access = source_component.cell_access
        assert access is not None

        command = Event(
            EventType.CELL_MESSAGE,
            source=source.name,
            dest=target.name,
            payload={"kind": "test.standard.cell.command"},
        )
        await access.emit_event(command)
        received = await asyncio.wait_for(target_component.received.get(), timeout=1.0)
        assert received.id == command.id
        assert received.payload == command.payload

        observation = Event(
            EventType.OPERATIONAL_REPORT,
            source=source.name,
            dest="git:test",
            payload={"schema": "missipy.test.observation.v1"},
        )
        await access.publish_observation(observation)
        observed = await asyncio.wait_for(observations.get(), timeout=1.0)
        assert observed.id == observation.id

        with pytest.raises(ValueError, match="Cell Lens observer"):
            await access.publish_observation(Event(
                EventType.CELL_MESSAGE,
                source=source.name,
                dest=target.name,
                payload={"kind": "must.not.become.command"},
            ))
        with pytest.raises(ValueError, match="source must match"):
            await access.publish_observation(Event(
                EventType.OPERATIONAL_REPORT,
                source="component:forged",
                dest="git:test",
                payload={"schema": "missipy.test.observation.v1"},
            ))
    finally:
        bus.unsubscribe(observations, EventType.OPERATIONAL_REPORT)
        await source.stop()
        await target.stop()
        await scheduler.shutdown()
        await scheduler_task
