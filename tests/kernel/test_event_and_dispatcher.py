from __future__ import annotations

import asyncio

import pytest

from contracts.event import Event, EventType, Request
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue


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
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:a",
        dest="broadcast",
        payload={"kind": "load"},
    )

    await bus.publish(event)

    assert first.empty()
    assert await second.get() == event
    assert await observer.get() == event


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
