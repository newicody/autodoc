from __future__ import annotations

import asyncio

import pytest

from contracts.data_handle import DATA_HANDLE_SCHEMA, DataHandle
from contracts.event import Event, EventType, Request
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from runtime.memfd_data_block import (
    MemfdDataBlock,
    MemfdDataBlockError,
    memfd_available,
)


@pytest.mark.asyncio
async def test_event_ids_are_unique() -> None:
    ids = {Event(EventType.TICK, source="test").id for _ in range(1000)}
    assert len(ids) == 1000


@pytest.mark.asyncio
async def test_dispatcher_resolves_unhandled_event_without_blocking() -> None:
    bus = EventBus()
    observed = bus.subscribe(None)
    dispatcher = Dispatcher(bus)
    loop = asyncio.get_running_loop()
    future: asyncio.Future[object] = loop.create_future()
    event = Event(
        EventType.INFERENCE_REQUEST,
        source="test",
        request=Request(reply=future),
    )

    result = await dispatcher.dispatch(event)

    assert result["ok"] is True
    assert result["handled"] is False
    assert result["event"] == "INFERENCE_REQUEST"
    assert future.result() == result
    assert (await observed.get()).id == event.id


def _data_handle() -> DataHandle:
    return DataHandle(
        schema=DATA_HANDLE_SCHEMA,
        handle_id="block:shared-001",
        storage="memfd",
        uri="memfd://block:shared-001",
        content_schema="missipy.test.payload.v1",
        size_bytes=128,
        hash="sha256:abc123",
        producer="component:a",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )


@pytest.mark.asyncio
async def test_cell_message_preserves_data_handle_references() -> None:
    bus = EventBus()
    receiver = bus.subscribe_component("component:b")
    observer = bus.subscribe(EventType.CELL_MESSAGE)
    handle = _data_handle()
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="component:b",
        payload={"kind": "embedding-result"},
        data_handles=(handle,),
    )

    await bus.publish(event)

    delivered = await receiver.get()
    observed = await observer.get()
    assert delivered.data_handles == (handle,)
    assert observed.data_handles == (handle,)
    assert delivered.id == event.id


@pytest.mark.asyncio
async def test_cell_request_reply_can_carry_data_handle_references() -> None:
    bus = EventBus()
    inbox = bus.subscribe_component("component:b")
    handle = _data_handle()

    async def responder() -> None:
        request = await inbox.get()
        assert request.data_handles == (handle,)
        await bus.reply(
            request,
            source="component:b",
            payload={"accepted": True},
            data_handles=(handle,),
        )

    task = asyncio.create_task(responder())
    response = await bus.request(
        source="component:a",
        dest="component:b",
        payload={"question": "return-result-block"},
        data_handles=(handle,),
        timeout=1.0,
    )
    await task

    assert response.data_handles == (handle,)


@pytest.mark.asyncio
async def test_cell_message_is_delivered_to_one_component_and_observed() -> None:
    bus = EventBus()
    receiver = bus.subscribe_component("component:b")
    observer = bus.subscribe(EventType.CELL_MESSAGE)
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="component:b",
        payload={"activity": "embedding"},
    )

    await bus.publish(event)

    assert await receiver.get() == event
    assert await observer.get() == event


@pytest.mark.asyncio
async def test_cell_broadcast_reaches_all_except_source() -> None:
    bus = EventBus()
    first = bus.subscribe_component("component:a")
    second = bus.subscribe_component("component:b")
    observer = bus.subscribe(None)
    handle = _data_handle()
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="broadcast",
        payload={"kind": "load"},
        data_handles=(handle,),
    )

    await bus.publish(event)

    assert first.empty()
    delivered = await second.get()
    observed = await observer.get()
    assert delivered == event
    assert observed == event
    assert delivered.data_handles == (handle,)
    assert observed.data_handles == (handle,)


@pytest.mark.asyncio
async def test_cell_request_reply_is_correlated_without_scheduler() -> None:
    bus = EventBus()
    inbox = bus.subscribe_component("component:b")
    observer = bus.subscribe(EventType.CELL_MESSAGE)

    async def responder() -> None:
        request = await inbox.get()
        response = await bus.reply(
            request,
            source="component:b",
            payload={"accepted": True},
        )
        assert response.correlation_id == request.correlation_id

    task = asyncio.create_task(responder())
    response = await bus.request(
        source="component:a",
        dest="component:b",
        payload={"question": "status"},
        timeout=1.0,
    )
    await task

    assert (await observer.get()).payload == {"question": "status"}
    assert (await observer.get()).payload == {"accepted": True}
    assert response.source == "component:b"
    assert response.dest == "component:a"
    assert response.payload == {"accepted": True}


@pytest.mark.asyncio
async def test_scheduler_preserves_cell_request_until_component_reply() -> None:
    from kernel.registry import Registry
    from kernel.scheduler import Scheduler
    from policy.engine import PolicyConfig, PolicyEngine

    bus = EventBus()
    inbox_b = bus.subscribe_component("component:b")
    observer = bus.subscribe(EventType.CELL_MESSAGE)

    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(bus),
        bus,
        Registry(),
        policy_engine=PolicyEngine(
            PolicyConfig(
                allowed_destinations=frozenset({"scheduler", "component:b"})
            )
        ),
        context_interval=60.0,
    )
    running = asyncio.create_task(scheduler.run())

    try:
        loop = asyncio.get_running_loop()
        reply = loop.create_future()
        request = Event(
            type=EventType.CELL_MESSAGE,
            source="component:a",
            dest="component:b",
            payload={"question": "status"},
            correlation_id="scheduler-cell-test-001",
            request=Request(reply=reply, timeout=2.0),
        )

        await scheduler.emit(request)
        received = await asyncio.wait_for(inbox_b.get(), timeout=2.0)

        assert received.id == request.id
        assert received.correlation_id == request.correlation_id
        assert not reply.done()

        response = await bus.reply(
            received,
            source="component:b",
            payload={"accepted": True},
        )
        result = await asyncio.wait_for(reply, timeout=2.0)

        assert result == response
        assert result.source == "component:b"
        assert result.dest == "component:a"
        assert result.correlation_id == request.correlation_id
        assert result.payload == {"accepted": True}

        observed_request = False
        observed_response = False
        while not observed_response:
            observed = await asyncio.wait_for(observer.get(), timeout=2.0)
            if observed.id == request.id:
                observed_request = True
            elif observed.id == response.id:
                observed_response = True

        assert observed_request is True
        assert observed_response is True
    finally:
        await scheduler.shutdown()
        await running


@pytest.mark.asyncio
async def test_scheduler_cell_requests_keep_concurrent_correlations() -> None:
    from kernel.registry import Registry
    from kernel.scheduler import Scheduler
    from policy.engine import PolicyConfig, PolicyEngine

    bus = EventBus()
    inbox_b = bus.subscribe_component("component:b")
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(bus),
        bus,
        Registry(),
        policy_engine=PolicyEngine(
            PolicyConfig(
                allowed_destinations=frozenset({"scheduler", "component:b"})
            )
        ),
        context_interval=60.0,
    )
    running = asyncio.create_task(scheduler.run())

    try:
        loop = asyncio.get_running_loop()
        replies = [loop.create_future(), loop.create_future()]
        requests = [
            Event(
                EventType.CELL_MESSAGE,
                source="component:a",
                dest="component:b",
                payload={"sequence": index},
                correlation_id=f"scheduler-concurrent-{index}",
                request=Request(reply=replies[index], timeout=2.0),
            )
            for index in range(2)
        ]

        for request in requests:
            await scheduler.emit(request)

        received = [
            await asyncio.wait_for(inbox_b.get(), timeout=2.0)
            for _ in range(2)
        ]
        assert {event.correlation_id for event in received} == {
            event.correlation_id for event in requests
        }
        assert all(not future.done() for future in replies)

        # Reply in reverse order to prove that correlation, not arrival order,
        # selects the waiting caller.
        responses = {}
        for request in reversed(received):
            responses[request.correlation_id] = await bus.reply(
                request,
                source="component:b",
                payload={"reply_to": request.payload["sequence"]},
            )

        for index, request in enumerate(requests):
            result = await asyncio.wait_for(replies[index], timeout=2.0)
            assert result == responses[request.correlation_id]
            assert result.correlation_id == request.correlation_id
            assert result.payload == {"reply_to": index}
    finally:
        await scheduler.shutdown()
        await running


@pytest.mark.asyncio
async def test_scheduler_cell_broadcast_reaches_all_other_components() -> None:
    from kernel.registry import Registry
    from kernel.scheduler import Scheduler
    from policy.engine import PolicyConfig, PolicyEngine

    bus = EventBus()
    source_inbox = bus.subscribe_component("component:a")
    receiver_b = bus.subscribe_component("component:b")
    receiver_c = bus.subscribe_component("component:c")
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(bus),
        bus,
        Registry(),
        policy_engine=PolicyEngine(
            PolicyConfig(
                allowed_destinations=frozenset({"scheduler", "broadcast"})
            )
        ),
        context_interval=60.0,
    )
    running = asyncio.create_task(scheduler.run())

    try:
        event = Event(
            EventType.CELL_MESSAGE,
            source="component:a",
            dest="broadcast",
            payload={"activity": "load-report"},
        )
        await scheduler.emit(event)

        assert source_inbox.empty()
        assert await asyncio.wait_for(receiver_b.get(), timeout=2.0) == event
        assert await asyncio.wait_for(receiver_c.get(), timeout=2.0) == event
    finally:
        await scheduler.shutdown()
        await running


@pytest.mark.asyncio
async def test_scheduler_cell_request_remains_pending_until_caller_timeout() -> None:
    from kernel.registry import Registry
    from kernel.scheduler import Scheduler
    from policy.engine import PolicyConfig, PolicyEngine

    bus = EventBus()
    inbox_b = bus.subscribe_component("component:b")
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(bus),
        bus,
        Registry(),
        policy_engine=PolicyEngine(
            PolicyConfig(
                allowed_destinations=frozenset({"scheduler", "component:b"})
            )
        ),
        context_interval=60.0,
    )
    running = asyncio.create_task(scheduler.run())

    try:
        loop = asyncio.get_running_loop()
        reply = loop.create_future()
        request = Event(
            EventType.CELL_MESSAGE,
            source="component:a",
            dest="component:b",
            payload={"question": "no-response"},
            correlation_id="scheduler-timeout-test",
            request=Request(reply=reply, timeout=0.05),
        )
        await scheduler.emit(request)

        received = await asyncio.wait_for(inbox_b.get(), timeout=2.0)
        assert received.id == request.id
        assert not reply.done()

        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(reply, timeout=request.request.timeout)

        assert reply.cancelled()
    finally:
        await scheduler.shutdown()
        await running



@pytest.mark.asyncio
@pytest.mark.skipif(not memfd_available(), reason="Linux sealable memfd support is unavailable")
async def test_event_bus_delivers_local_memfd_block_to_target_component() -> None:
    bus = EventBus()
    receiver = bus.subscribe_component("component:b")
    producer = MemfdDataBlock.create(
        b"targeted cellular payload",
        handle_id="block:eventbus-target",
        content_schema="missipy.test.payload.v1",
        producer="component:a",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="component:b",
        payload={"kind": "payload"},
        data_handles=(producer.handle,),
    )
    try:
        await bus.publish(event, data_blocks=(producer,))
        received = await receiver.get()
        assert received == event
        with bus.acquire_data_blocks(received, consumer_id="component:b") as consumer:
            assert consumer.blocks[0].fd != producer.fd
            assert consumer.blocks[0].read_bytes() == b"targeted cellular payload"
        assert producer.read_bytes() == b"targeted cellular payload"
    finally:
        bus.close()
        producer.close()


@pytest.mark.asyncio
@pytest.mark.skipif(not memfd_available(), reason="Linux sealable memfd support is unavailable")
async def test_event_bus_duplicates_memfd_for_each_broadcast_recipient() -> None:
    bus = EventBus()
    bus.subscribe_component("component:a")
    inbox_b = bus.subscribe_component("component:b")
    inbox_c = bus.subscribe_component("component:c")
    producer = MemfdDataBlock.create(
        b"broadcast cellular payload",
        handle_id="block:eventbus-broadcast",
        content_schema="missipy.test.payload.v1",
        producer="component:a",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="broadcast",
        payload={"kind": "shared-payload"},
        data_handles=(producer.handle,),
    )
    try:
        await bus.publish(event, data_blocks=(producer,))
        received_b = await inbox_b.get()
        received_c = await inbox_c.get()
        with (
            bus.acquire_data_blocks(received_b, consumer_id="component:b") as consumer_b,
            bus.acquire_data_blocks(received_c, consumer_id="component:c") as consumer_c,
        ):
            assert consumer_b.blocks[0].fd != consumer_c.blocks[0].fd
            assert consumer_b.blocks[0].read_bytes() == b"broadcast cellular payload"
            assert consumer_c.blocks[0].read_bytes() == b"broadcast cellular payload"
        assert producer.read_bytes() == b"broadcast cellular payload"
    finally:
        bus.close()
        producer.close()


@pytest.mark.asyncio
@pytest.mark.skipif(not memfd_available(), reason="Linux sealable memfd support is unavailable")
async def test_event_bus_cleans_unclaimed_memfd_delivery_on_unsubscribe() -> None:
    bus = EventBus()
    bus.subscribe_component("component:b")
    producer = MemfdDataBlock.create(
        b"pending payload",
        handle_id="block:eventbus-cancel",
        content_schema="missipy.test.payload.v1",
        producer="component:a",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="component:b",
        payload={"kind": "payload"},
        data_handles=(producer.handle,),
    )
    try:
        await bus.publish(event, data_blocks=(producer,))
        bus.unsubscribe_component("component:b")
        with pytest.raises(KeyError, match="no pending memfd delivery"):
            bus.acquire_data_blocks(event, consumer_id="component:b")
        assert producer.read_bytes() == b"pending payload"
    finally:
        bus.close()
        producer.close()



@pytest.mark.asyncio
@pytest.mark.skipif(not memfd_available(), reason="Linux sealable memfd support is unavailable")
async def test_event_bus_request_reply_transfers_local_memfd_blocks() -> None:
    bus = EventBus()
    inbox_a = bus.subscribe_component("component:a")
    inbox_b = bus.subscribe_component("component:b")
    producer = MemfdDataBlock.create(
        b"request and reply payload",
        handle_id="block:eventbus-request-reply",
        content_schema="missipy.test.payload.v1",
        producer="component:a",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )

    async def responder() -> None:
        request = await inbox_b.get()
        with bus.acquire_data_blocks(request, consumer_id="component:b") as incoming:
            assert incoming.blocks[0].read_bytes() == b"request and reply payload"
        await bus.reply(
            request,
            source="component:b",
            payload={"accepted": True},
            data_handles=(producer.handle,),
            data_blocks=(producer,),
        )

    task = asyncio.create_task(responder())
    try:
        response = await bus.request(
            source="component:a",
            dest="component:b",
            payload={"question": "process-block"},
            data_handles=(producer.handle,),
            data_blocks=(producer,),
            timeout=1.0,
        )
        received_response = await inbox_a.get()
        assert received_response.id == response.id
        with bus.acquire_data_blocks(response, consumer_id="component:a") as returned:
            assert returned.blocks[0].read_bytes() == b"request and reply payload"
        await task
        assert producer.read_bytes() == b"request and reply payload"
    finally:
        if not task.done():
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        bus.close()
        producer.close()



@pytest.mark.asyncio
@pytest.mark.skipif(not memfd_available(), reason="Linux sealable memfd support is unavailable")
async def test_event_bus_request_timeout_releases_unclaimed_memfd_delivery() -> None:
    bus = EventBus()
    inbox_b = bus.subscribe_component("component:b")
    producer = MemfdDataBlock.create(
        b"timeout payload",
        handle_id="block:eventbus-timeout",
        content_schema="missipy.test.payload.v1",
        producer="component:a",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )
    request_task = asyncio.create_task(
        bus.request(
            source="component:a",
            dest="component:b",
            payload={"question": "timeout"},
            data_handles=(producer.handle,),
            data_blocks=(producer,),
            timeout=0.02,
        )
    )
    try:
        request = await inbox_b.get()
        with pytest.raises(asyncio.TimeoutError):
            await request_task
        with pytest.raises(KeyError, match="no pending memfd delivery"):
            bus.acquire_data_blocks(request, consumer_id="component:b")
        assert producer.read_bytes() == b"timeout payload"
    finally:
        if not request_task.done():
            request_task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await request_task
        bus.close()
        producer.close()

@pytest.mark.asyncio
@pytest.mark.skipif(
    not memfd_available(),
    reason="Linux sealable memfd support is unavailable",
)
async def test_event_bus_memfd_rollback_preserves_primary_error_and_closes_all(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = EventBus()
    bus.subscribe_component("component:a")
    bus.subscribe_component("component:b")
    bus.subscribe_component("component:c")
    producers = (
        MemfdDataBlock.create(
            b"first payload",
            handle_id="block:eventbus-rollback-1",
            content_schema="missipy.test.payload.v1",
            producer="component:a",
            zone="workers",
            created_at="2026-12-01T12:00:00Z",
        ),
        MemfdDataBlock.create(
            b"second payload",
            handle_id="block:eventbus-rollback-2",
            content_schema="missipy.test.payload.v1",
            producer="component:a",
            zone="workers",
            created_at="2026-12-01T12:00:00Z",
        ),
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="broadcast",
        payload={"kind": "rollback"},
        data_handles=tuple(block.handle for block in producers),
    )
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    duplicates: list[MemfdDataBlock] = []
    close_attempts: list[MemfdDataBlock] = []
    primary_error = MemfdDataBlockError("primary recipient duplication failure")
    duplicate_calls = 0

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        nonlocal duplicate_calls
        duplicate_calls += 1
        if duplicate_calls == 4:
            raise primary_error
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        close_attempts.append(block)
        if block is duplicates[2]:
            raise MemfdDataBlockError("recipient rollback close failure")
        original_close(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    monkeypatch.setattr(MemfdDataBlock, "close", close)
    try:
        with pytest.raises(
            MemfdDataBlockError,
            match="primary recipient duplication failure",
        ) as raised:
            await bus.publish(event, data_blocks=producers)

        assert raised.value is primary_error
        assert close_attempts == [duplicates[2], duplicates[0], duplicates[1]]
        assert any(
            "recipient rollback close failure" in note
            for note in getattr(primary_error, "__notes__", [])
        )
        for block in duplicates[:2]:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = block.fd
        assert duplicates[2].fd >= 0
        assert bus._memfd_deliveries[event.id] == {
            "component:c": (duplicates[2],)
        }

        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        bus.close()
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[2].fd
        assert bus._memfd_deliveries == {}
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        bus.close()
        for block in duplicates:
            original_close(block)
        for block in producers:
            original_close(block)

@pytest.mark.asyncio
@pytest.mark.skipif(
    not memfd_available(),
    reason="Linux sealable memfd support is unavailable",
)
async def test_event_bus_close_attempts_every_pending_memfd_descriptor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = EventBus()
    bus.subscribe_component("component:a")
    bus.subscribe_component("component:b")
    bus.subscribe_component("component:c")
    producers = (
        MemfdDataBlock.create(
            b"first close payload",
            handle_id="block:eventbus-close-1",
            content_schema="missipy.test.payload.v1",
            producer="component:a",
            zone="workers",
            created_at="2026-12-01T12:00:00Z",
        ),
        MemfdDataBlock.create(
            b"second close payload",
            handle_id="block:eventbus-close-2",
            content_schema="missipy.test.payload.v1",
            producer="component:a",
            zone="workers",
            created_at="2026-12-01T12:00:00Z",
        ),
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="broadcast",
        payload={"kind": "close"},
        data_handles=tuple(block.handle for block in producers),
    )
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    duplicates: list[MemfdDataBlock] = []
    close_attempts: list[MemfdDataBlock] = []
    retry_attempts: list[MemfdDataBlock] = []

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        close_attempts.append(block)
        if block is duplicates[1]:
            raise MemfdDataBlockError("injected pending close failure")
        original_close(block)

    def retry_close(block: MemfdDataBlock) -> None:
        retry_attempts.append(block)
        original_close(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    await bus.publish(event, data_blocks=producers)

    monkeypatch.setattr(MemfdDataBlock, "close", close)
    try:
        with pytest.raises(ExceptionGroup, match="pending EventBus memfd"):
            bus.close()

        assert close_attempts == duplicates
        assert len(close_attempts) == 4
        for block in (duplicates[0], *duplicates[2:]):
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = block.fd
        assert duplicates[1].fd >= 0
        # Successful closes are removed; the failed descriptor remains owned.
        assert event.id in bus._memfd_deliveries
        assert bus._memfd_deliveries[event.id]["component:b"] == (duplicates[1],)

        monkeypatch.setattr(MemfdDataBlock, "close", retry_close)
        bus.close()
        assert retry_attempts == [duplicates[1]]
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[1].fd
        assert bus._memfd_deliveries == {}
    finally:
        for block in duplicates:
            original_close(block)
        for block in producers:
            original_close(block)



@pytest.mark.asyncio
@pytest.mark.skipif(
    not memfd_available(),
    reason="Linux sealable memfd support is unavailable",
)
async def test_event_bus_unsubscribe_closes_all_pending_deliveries_after_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = EventBus()
    bus.subscribe_component("component:a")
    bus.subscribe_component("component:b")
    bus.subscribe_component("component:c")
    producers = (
        MemfdDataBlock.create(
            b"first unsubscribe payload",
            handle_id="block:eventbus-unsubscribe-1",
            content_schema="missipy.test.payload.v1",
            producer="component:a",
            zone="workers",
            created_at="2026-12-01T12:00:00Z",
        ),
        MemfdDataBlock.create(
            b"second unsubscribe payload",
            handle_id="block:eventbus-unsubscribe-2",
            content_schema="missipy.test.payload.v1",
            producer="component:a",
            zone="workers",
            created_at="2026-12-01T12:00:00Z",
        ),
    )
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    duplicates: list[MemfdDataBlock] = []
    close_attempts: list[MemfdDataBlock] = []
    events: list[Event] = []

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        close_attempts.append(block)
        if block is duplicates[0]:
            raise MemfdDataBlockError("injected unsubscribe close failure")
        original_close(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    try:
        for index, producer in enumerate(producers):
            event = Event(
                EventType.CELL_MESSAGE,
                source="component:a",
                dest="broadcast",
                payload={"sequence": index},
                data_handles=(producer.handle,),
            )
            events.append(event)
            await bus.publish(event, data_blocks=(producer,))

        monkeypatch.setattr(MemfdDataBlock, "close", close)
        with pytest.raises(ExceptionGroup, match="pending EventBus memfd"):
            bus.unsubscribe_component("component:b")

        assert close_attempts == [duplicates[0], duplicates[2]]
        assert duplicates[0].fd >= 0
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[2].fd
        assert "component:b" not in bus._cells
        assert bus._memfd_deliveries[events[0].id]["component:b"] == (
            duplicates[0],
        )
        assert "component:b" not in bus._memfd_deliveries[events[1].id]
        assert bus._memfd_deliveries[events[1].id]["component:c"] == (
            duplicates[3],
        )
        assert all(
            "component:c" in deliveries
            for deliveries in bus._memfd_deliveries.values()
        )

        retry_attempts: list[MemfdDataBlock] = []

        def retry_close(block: MemfdDataBlock) -> None:
            retry_attempts.append(block)
            original_close(block)

        monkeypatch.setattr(MemfdDataBlock, "close", retry_close)
        bus.close()
        assert retry_attempts == [duplicates[0], duplicates[1], duplicates[3]]
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[0].fd
        assert bus._memfd_deliveries == {}
    finally:
        for block in duplicates:
            original_close(block)
        for block in producers:
            original_close(block)



@pytest.mark.asyncio
@pytest.mark.skipif(
    not memfd_available(),
    reason="Linux sealable memfd support is unavailable",
)
async def test_event_bus_acquire_releases_consumer_copy_when_bus_cleanup_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = EventBus()
    bus.subscribe_component("component:b")
    producer = MemfdDataBlock.create(
        b"acquisition cleanup payload",
        handle_id="block:eventbus-acquire-cleanup",
        content_schema="missipy.test.payload.v1",
        producer="component:a",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="component:b",
        payload={"kind": "acquire-cleanup"},
        data_handles=(producer.handle,),
    )
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    duplicates: list[MemfdDataBlock] = []
    close_attempts: list[MemfdDataBlock] = []

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        close_attempts.append(block)
        if block is duplicates[0]:
            raise MemfdDataBlockError("injected EventBus acquisition close failure")
        original_close(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    try:
        await bus.publish(event, data_blocks=(producer,))
        monkeypatch.setattr(MemfdDataBlock, "close", close)

        with pytest.raises(ExceptionGroup, match="pending EventBus memfd"):
            bus.acquire_data_blocks(event, consumer_id="component:b")

        assert len(duplicates) == 2
        assert close_attempts == [duplicates[0], duplicates[1]]
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[1].fd
        assert duplicates[0].fd >= 0
        assert event.id in bus._memfd_deliveries
        assert "component:b" in bus._memfd_deliveries[event.id]

        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        bus.close()
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[0].fd
        assert producer.read_bytes() == b"acquisition cleanup payload"
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        bus.close()
        for block in duplicates:
            original_close(block)
        producer.close()


@pytest.mark.asyncio
@pytest.mark.skipif(
    not memfd_available(),
    reason="Linux sealable memfd support is unavailable",
)
async def test_event_bus_acquire_preserves_consumer_when_rollback_close_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = EventBus()
    bus.subscribe_component("component:b")
    producer = MemfdDataBlock.create(
        b"acquisition double cleanup failure",
        handle_id="block:eventbus-acquire-double-cleanup",
        content_schema="missipy.test.payload.v1",
        producer="component:a",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="component:b",
        payload={"kind": "acquire-double-cleanup"},
        data_handles=(producer.handle,),
    )
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    duplicates: list[MemfdDataBlock] = []
    close_attempts: list[MemfdDataBlock] = []

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        close_attempts.append(block)
        if block in duplicates[:2]:
            raise MemfdDataBlockError("injected acquisition rollback close failure")
        original_close(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    try:
        await bus.publish(event, data_blocks=(producer,))
        monkeypatch.setattr(MemfdDataBlock, "close", close)

        with pytest.raises(ExceptionGroup, match="pending EventBus memfd") as raised:
            bus.acquire_data_blocks(event, consumer_id="component:b")

        assert len(duplicates) == 2
        assert close_attempts == duplicates
        assert all(block.fd >= 0 for block in duplicates)
        assert any(
            "consumer descriptor cleanup also failed" in note
            for note in raised.value.__notes__
        )
        consumer = raised.value.__dict__["_missipy_pending_memfd_consumer"]
        assert consumer.blocks == (duplicates[1],)
        assert bus._memfd_deliveries[event.id]["component:b"] == (duplicates[0],)

        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        consumer.close()
        bus.close()
        for block in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = block.fd
        assert producer.read_bytes() == b"acquisition double cleanup failure"
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        bus.close()
        for block in duplicates:
            original_close(block)
        producer.close()


@pytest.mark.asyncio
@pytest.mark.skipif(
    not memfd_available(),
    reason="Linux sealable memfd support is unavailable",
)
async def test_event_bus_rejects_duplicate_id_while_memfd_delivery_is_pending() -> None:
    bus = EventBus()
    receiver = bus.subscribe_component("component:b")
    producer = MemfdDataBlock.create(
        b"first publication payload",
        handle_id="block:eventbus-duplicate-id",
        content_schema="missipy.test.payload.v1",
        producer="component:a",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="component:b",
        payload={"sequence": 1},
        data_handles=(producer.handle,),
    )
    duplicate = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="component:b",
        payload={"sequence": 2},
        id=event.id,
        data_handles=(producer.handle,),
    )

    try:
        await bus.publish(event, data_blocks=(producer,))
        with pytest.raises(ValueError, match="already has pending memfd deliveries"):
            await bus.publish(duplicate, data_blocks=(producer,))

        assert await receiver.get() == event
        with bus.acquire_data_blocks(event, consumer_id="component:b") as consumer:
            assert consumer.blocks[0].read_bytes() == b"first publication payload"
        assert producer.read_bytes() == b"first publication payload"
        assert event.id not in bus._memfd_deliveries
    finally:
        bus.close()
        producer.close()


@pytest.mark.asyncio
@pytest.mark.skipif(
    not memfd_available(),
    reason="Linux sealable memfd support is unavailable",
)
async def test_event_bus_cancel_retains_delivery_when_descriptor_close_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = EventBus()
    bus.subscribe_component("component:b")
    producers = (
        MemfdDataBlock.create(
            b"first cancellation payload",
            handle_id="block:eventbus-cancel-1",
            content_schema="missipy.test.payload.v1",
            producer="component:a",
            zone="workers",
            created_at="2026-12-01T12:00:00Z",
        ),
        MemfdDataBlock.create(
            b"second cancellation payload",
            handle_id="block:eventbus-cancel-2",
            content_schema="missipy.test.payload.v1",
            producer="component:a",
            zone="workers",
            created_at="2026-12-01T12:00:00Z",
        ),
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="component:b",
        payload={"kind": "cancel-cleanup"},
        data_handles=tuple(block.handle for block in producers),
    )
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    duplicates: list[MemfdDataBlock] = []
    close_attempts: list[MemfdDataBlock] = []

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        close_attempts.append(block)
        if block is duplicates[0]:
            raise MemfdDataBlockError("injected cancellation close failure")
        original_close(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    try:
        await bus.publish(event, data_blocks=producers)
        monkeypatch.setattr(MemfdDataBlock, "close", close)

        with pytest.raises(ExceptionGroup, match="pending EventBus memfd"):
            bus.cancel_data_delivery(event, consumer_id="component:b")

        assert close_attempts == duplicates
        assert event.id in bus._memfd_deliveries
        assert bus._memfd_deliveries[event.id]["component:b"] == tuple(duplicates)
        assert duplicates[0].fd >= 0
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[1].fd

        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        bus.cancel_data_delivery(event, consumer_id="component:b")
        assert event.id not in bus._memfd_deliveries
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[0].fd
        assert producers[0].read_bytes() == b"first cancellation payload"
        assert producers[1].read_bytes() == b"second cancellation payload"
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        bus.close()
        for block in duplicates:
            original_close(block)
        for block in producers:
            original_close(block)


@pytest.mark.asyncio
@pytest.mark.skipif(
    not memfd_available(),
    reason="Linux sealable memfd support is unavailable",
)
@pytest.mark.parametrize("termination", ["timeout", "cancel"])
async def test_event_bus_request_preserves_termination_when_memfd_cleanup_fails(
    monkeypatch: pytest.MonkeyPatch,
    termination: str,
) -> None:
    bus = EventBus()
    inbox = bus.subscribe_component("component:b")
    producer = MemfdDataBlock.create(
        b"request termination payload",
        handle_id=f"block:eventbus-request-{termination}-cleanup",
        content_schema="missipy.test.payload.v1",
        producer="component:a",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    duplicates: list[MemfdDataBlock] = []

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        if block in duplicates:
            raise MemfdDataBlockError("injected request cleanup failure")
        original_close(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    task = asyncio.create_task(
        bus.request(
            source="component:a",
            dest="component:b",
            payload={"kind": "termination-cleanup"},
            data_handles=(producer.handle,),
            data_blocks=(producer,),
            timeout=0.02 if termination == "timeout" else 5.0,
        )
    )
    try:
        await inbox.get()
        monkeypatch.setattr(MemfdDataBlock, "close", close)
        if termination == "cancel":
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        else:
            with pytest.raises(TimeoutError):
                await task

        assert len(duplicates) == 1
        assert duplicates[0].fd >= 0
        assert producer.read_bytes() == b"request termination payload"
        if termination == "timeout":
            timeout_error = task.exception()
            assert isinstance(timeout_error, TimeoutError)
            assert any(
                "request cleanup failure" in note
                for note in timeout_error.__notes__
            )
        else:
            assert task.cancelled()
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        bus.close()
        for block in duplicates:
            original_close(block)
        producer.close()



@pytest.mark.asyncio
@pytest.mark.skipif(
    not memfd_available(),
    reason="Linux sealable memfd support is unavailable",
)
@pytest.mark.parametrize("operation", ["acquire", "cancel"])
async def test_event_bus_partial_delivery_close_retains_only_open_descriptors(
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    bus = EventBus()
    bus.subscribe_component("component:b")
    producers = (
        MemfdDataBlock.create(
            b"first partial close payload",
            handle_id=f"block:eventbus-partial-close-{operation}-1",
            content_schema="missipy.test.payload.v1",
            producer="component:a",
            zone="workers",
            created_at="2026-12-01T12:00:00Z",
        ),
        MemfdDataBlock.create(
            b"second partial close payload",
            handle_id=f"block:eventbus-partial-close-{operation}-2",
            content_schema="missipy.test.payload.v1",
            producer="component:a",
            zone="workers",
            created_at="2026-12-01T12:00:00Z",
        ),
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="component:b",
        payload={"kind": "partial-close"},
        data_handles=tuple(block.handle for block in producers),
    )
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    duplicates: list[MemfdDataBlock] = []

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        if block is duplicates[1]:
            raise MemfdDataBlockError("injected partial delivery close failure")
        original_close(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    try:
        await bus.publish(event, data_blocks=producers)
        assert len(duplicates) == 2
        monkeypatch.setattr(MemfdDataBlock, "close", close)

        if operation == "acquire":
            with pytest.raises(ExceptionGroup, match="pending EventBus memfd"):
                bus.acquire_data_blocks(event, consumer_id="component:b")
            assert len(duplicates) == 4
            # The first EventBus-owned FD closed; the second remains retryable.
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = duplicates[0].fd
            assert duplicates[1].fd >= 0
            # Consumer-owned copies were independently closed during rollback.
            for block in duplicates[2:]:
                with pytest.raises(MemfdDataBlockError, match="closed"):
                    _ = block.fd
        else:
            with pytest.raises(ExceptionGroup, match="pending EventBus memfd"):
                bus.cancel_data_delivery(event, consumer_id="component:b")
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = duplicates[0].fd
            assert duplicates[1].fd >= 0

        assert bus._memfd_deliveries[event.id]["component:b"] == (duplicates[1],)
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        bus.close()
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[1].fd
        assert bus._memfd_deliveries == {}
        assert all(
            producer.read_bytes() in {
                b"first partial close payload",
                b"second partial close payload",
            }
            for producer in producers
        )
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        bus.close()
        for block in duplicates:
            original_close(block)
        for block in producers:
            original_close(block)
