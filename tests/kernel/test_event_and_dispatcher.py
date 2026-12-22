from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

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
        request_contract = request.request
        assert request_contract is not None

        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(reply, timeout=request_contract.timeout)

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
        # EventBus.request() returns the correlated response directly.
        # EventBus.publish() intentionally does not enqueue that same reply
        # a second time in the requester's inbox.
        assert inbox_a.empty()
        assert response.dest == "component:a"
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
async def test_event_bus_memfd_rollback_relinquishes_fds_after_post_close_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = EventBus()
    bus.subscribe_component("component:a")
    bus.subscribe_component("component:b")
    bus.subscribe_component("component:c")
    producers = tuple(
        MemfdDataBlock.create(
            f"payload {index}".encode(),
            handle_id=f"block:eventbus-rollback-{index}",
            content_schema="missipy.test.payload.v1",
            producer="component:a",
            zone="workers",
            created_at="2026-12-01T12:00:00Z",
        )
        for index in range(2)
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
        original_close(block)
        if block is duplicates[2]:
            raise OSError("recipient rollback post-close failure")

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
            "recipient rollback post-close failure" in note
            for note in primary_error.__notes__
        )
        assert bus._memfd_deliveries == {}
        for block in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = block.fd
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
async def test_event_bus_close_attempts_every_pending_memfd_descriptor_after_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = EventBus()
    bus.subscribe_component("component:a")
    bus.subscribe_component("component:b")
    bus.subscribe_component("component:c")
    producers = tuple(
        MemfdDataBlock.create(
            f"payload {index}".encode(),
            handle_id=f"block:eventbus-close-{index}",
            content_schema="missipy.test.payload.v1",
            producer="component:a",
            zone="workers",
            created_at="2026-12-01T12:00:00Z",
        )
        for index in range(2)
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
    attempts: list[MemfdDataBlock] = []

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        attempts.append(block)
        original_close(block)
        if block is duplicates[1]:
            raise OSError("injected post-close failure")

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    await bus.publish(event, data_blocks=producers)
    monkeypatch.setattr(MemfdDataBlock, "close", close)
    try:
        with pytest.raises(ExceptionGroup, match="pending EventBus memfd"):
            bus.close()

        assert attempts == duplicates
        assert bus._memfd_deliveries == {}
        for block in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = block.fd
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
async def test_event_bus_unsubscribe_relinquishes_failed_close_references(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = EventBus()
    bus.subscribe_component("component:a")
    bus.subscribe_component("component:b")
    bus.subscribe_component("component:c")
    producer = MemfdDataBlock.create(
        b"unsubscribe payload",
        handle_id="block:eventbus-unsubscribe-post-close",
        content_schema="missipy.test.payload.v1",
        producer="component:a",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="broadcast",
        payload={"kind": "unsubscribe"},
        data_handles=(producer.handle,),
    )
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    duplicates: list[MemfdDataBlock] = []

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        original_close(block)
        if block is duplicates[0]:
            raise OSError("injected unsubscribe post-close failure")

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    try:
        await bus.publish(event, data_blocks=(producer,))
        monkeypatch.setattr(MemfdDataBlock, "close", close)
        with pytest.raises(ExceptionGroup, match="pending EventBus memfd"):
            bus.unsubscribe_component("component:b")

        assert "component:b" not in bus._cells
        assert "component:b" not in bus._memfd_deliveries[event.id]
        assert "component:c" in bus._memfd_deliveries[event.id]
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[0].fd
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
async def test_event_bus_acquire_releases_consumer_copy_after_bus_close_error(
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

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        original_close(block)
        if block is duplicates[0]:
            raise OSError("injected EventBus acquisition post-close failure")

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    try:
        await bus.publish(event, data_blocks=(producer,))
        monkeypatch.setattr(MemfdDataBlock, "close", close)
        with pytest.raises(ExceptionGroup, match="pending EventBus memfd"):
            bus.acquire_data_blocks(event, consumer_id="component:b")

        assert len(duplicates) == 2
        assert bus._memfd_deliveries == {}
        for block in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = block.fd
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
async def test_event_bus_acquire_preserves_error_without_retaining_closed_consumer(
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
        original_close(block)
        if block in duplicates[:2]:
            raise OSError("injected acquisition rollback post-close failure")

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    try:
        await bus.publish(event, data_blocks=(producer,))
        monkeypatch.setattr(MemfdDataBlock, "close", close)
        with pytest.raises(ExceptionGroup, match="pending EventBus memfd") as raised:
            bus.acquire_data_blocks(event, consumer_id="component:b")

        assert len(duplicates) == 2
        assert close_attempts == duplicates
        assert any(
            "consumer descriptor cleanup also failed" in note
            for note in raised.value.__notes__
        )
        assert "_missipy_pending_memfd_consumer" not in raised.value.__dict__
        assert bus._memfd_deliveries == {}
        for block in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = block.fd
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
async def test_event_bus_cancel_relinquishes_delivery_after_post_close_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bus = EventBus()
    bus.subscribe_component("component:b")
    producer = MemfdDataBlock.create(
        b"cancellation payload",
        handle_id="block:eventbus-cancel-post-close",
        content_schema="missipy.test.payload.v1",
        producer="component:a",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="component:b",
        payload={"kind": "cancel-cleanup"},
        data_handles=(producer.handle,),
    )
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    duplicates: list[MemfdDataBlock] = []

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        original_close(block)
        raise OSError("injected cancellation post-close failure")

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    try:
        await bus.publish(event, data_blocks=(producer,))
        monkeypatch.setattr(MemfdDataBlock, "close", close)
        with pytest.raises(ExceptionGroup, match="pending EventBus memfd"):
            bus.cancel_data_delivery(event, consumer_id="component:b")

        assert bus._memfd_deliveries == {}
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[0].fd
        assert producer.read_bytes() == b"cancellation payload"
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
        original_close(block)
        if block in duplicates:
            raise OSError("injected request post-close failure")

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
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[0].fd
        assert bus._memfd_deliveries == {}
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
async def test_event_bus_partial_delivery_close_relinquishes_all_references(
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    bus = EventBus()
    bus.subscribe_component("component:b")
    producers = tuple(
        MemfdDataBlock.create(
            f"payload {index}".encode(),
            handle_id=f"block:eventbus-partial-close-{operation}-{index}",
            content_schema="missipy.test.payload.v1",
            producer="component:a",
            zone="workers",
            created_at="2026-12-01T12:00:00Z",
        )
        for index in range(2)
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
        original_close(block)
        if block in duplicates[:2] and block is duplicates[1]:
            raise OSError("injected partial delivery post-close failure")

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    try:
        await bus.publish(event, data_blocks=producers)
        monkeypatch.setattr(MemfdDataBlock, "close", close)
        if operation == "acquire":
            with pytest.raises(ExceptionGroup, match="pending EventBus memfd"):
                bus.acquire_data_blocks(event, consumer_id="component:b")
            assert len(duplicates) == 4
        else:
            with pytest.raises(ExceptionGroup, match="pending EventBus memfd"):
                bus.cancel_data_delivery(event, consumer_id="component:b")

        assert bus._memfd_deliveries == {}
        for block in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = block.fd
        for producer in producers:
            assert producer.read_bytes().startswith(b"payload ")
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
async def test_scheduler_service_request_uses_memfd_for_request_and_reply() -> None:
    from kernel.registry import Registry
    from kernel.scheduler import Scheduler
    from policy.engine import PolicyConfig, PolicyEngine

    bus = EventBus()
    destination = "component:postgresql"
    inbox = bus.subscribe_component(destination)
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(bus),
        bus,
        Registry(),
        policy_engine=PolicyEngine(
            PolicyConfig(
                allowed_destinations=frozenset({"scheduler", destination})
            )
        ),
    )
    request_payload = {
        "operation": "scheduler.task_context.mutation.apply",
        "mutation_ref": "mutation:test-001",
    }
    expected_response = {"ok": True, "receipt_ref": "receipt:test-001"}

    async def responder() -> None:
        request = await inbox.get()
        assert request.payload == {"kind": "missipy.memfd.json.v1"}
        request_consumer = bus.acquire_data_blocks(
            request,
            consumer_id=destination,
        )
        try:
            request_json = tuple(
                block for block in request_consumer.blocks
                if block.handle.content_schema == "missipy.message.json.v1"
            )
            assert len(request_json) == 1
            assert json.loads(request_json[0].read_bytes()) == request_payload
        finally:
            request_consumer.close()

        response_block = MemfdDataBlock.create(
            json.dumps(expected_response, separators=(",", ":")).encode(),
            handle_id="block:postgresql-service-reply",
            content_schema="missipy.postgresql.result.v1",
            producer=destination,
            zone="component",
        )
        response_envelope = {
            "kind": "postgresql.result",
            "schema": "missipy.postgresql.result-envelope.v1",
            "ok": True,
            "operation": "scheduler.task_context.mutation.apply",
            "result_handle_id": response_block.handle.handle_id,
            "result_content_schema": response_block.handle.content_schema,
            "result_size_bytes": response_block.handle.size_bytes,
            "result_hash": response_block.handle.hash,
        }
        response_json_block = MemfdDataBlock.create(
            json.dumps(
                response_envelope,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ).encode(),
            handle_id="block:postgresql-service-reply-envelope",
            content_schema="missipy.message.json.v1",
            producer=destination,
            zone="component",
        )
        try:
            await bus.reply(
                request,
                source=destination,
                payload={"kind": "missipy.memfd.json.v1"},
                data_handles=(
                    response_json_block.handle,
                    response_block.handle,
                ),
                data_blocks=(response_json_block, response_block),
            )
        finally:
            response_json_block.close()
            response_block.close()

    responder_task = asyncio.create_task(responder())
    try:
        result = await scheduler.request_cell(
            destination,
            request_payload,
            timeout=2.0,
        )
        await responder_task

        assert result["result"] == expected_response
        assert result["kind"] == "postgresql.result"
        assert scheduler._cell_message_queue is not None
        assert scheduler._cell_message_queue.empty()
        assert bus._memfd_deliveries == {}
    finally:
        if not responder_task.done():
            responder_task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await responder_task
        if scheduler._cell_message_queue is not None:
            bus.unsubscribe_component(scheduler._cell_identity)
            scheduler._cell_message_queue = None
        bus.close()


@pytest.mark.asyncio
@pytest.mark.skipif(
    not memfd_available(),
    reason="Linux sealable memfd support is unavailable",
)
async def test_component_proxy_replies_to_scheduler_with_json_memfd() -> None:
    from kernel.registry import Registry
    from kernel.scheduler import Scheduler
    from runtime.component import ComponentProxy

    bus = EventBus()
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(bus),
        bus,
        Registry(),
    )
    scheduler_inbox = bus.subscribe_component("scheduler:main")
    proxy = ComponentProxy(
        SimpleNamespace(name="component:postgresql"),
        scheduler,
    )
    loop = asyncio.get_running_loop()
    future: asyncio.Future[Event] = loop.create_future()
    request = Event(
        EventType.CELL_MESSAGE,
        source="scheduler:main",
        dest="component:postgresql",
        payload={"kind": "missipy.memfd.json.v1"},
        request=Request(reply=future, timeout=2.0),
    )
    result_handle = proxy.create_data_block(
        b"postgresql-result",
        content_schema="missipy.postgresql.result.v1",
    )
    expected = {
        "kind": "postgresql.result",
        "result_handle_id": result_handle.handle_id,
    }

    try:
        reply_handles = await proxy.reply_to(
            request,
            payload=expected,
            data_handles=(result_handle,),
        )
        for handle in reply_handles:
            proxy.release_data_block(handle.handle_id)
        response = await asyncio.wait_for(future, timeout=2.0)

        assert response.payload == {"kind": "missipy.memfd.json.v1"}
        assert len(response.data_handles) == 2
        assert scheduler_inbox.empty()
        consumer = bus.acquire_data_blocks(
            response,
            consumer_id="scheduler:main",
        )
        try:
            json_blocks = tuple(
                block for block in consumer.blocks
                if block.handle.content_schema == "missipy.message.json.v1"
            )
            result_blocks = tuple(
                block for block in consumer.blocks
                if block.handle.content_schema == "missipy.postgresql.result.v1"
            )
            assert len(json_blocks) == 1
            assert len(result_blocks) == 1
            assert json.loads(json_blocks[0].read_bytes()) == expected
            assert result_blocks[0].read_bytes() == b"postgresql-result"
        finally:
            consumer.close()
        assert bus._memfd_deliveries == {}
    finally:
        bus.unsubscribe_component("scheduler:main")
        bus.close()
