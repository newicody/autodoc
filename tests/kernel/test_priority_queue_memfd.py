from __future__ import annotations

import pytest

from contracts.event import Event, EventType
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from runtime.memfd_data_block import MemfdDataBlock, memfd_available

pytestmark = pytest.mark.skipif(
    not memfd_available(),
    reason="Linux sealable memfd support is unavailable",
)


@pytest.mark.asyncio
async def test_priority_queue_preserves_memfd_attachments_with_event() -> None:
    block = MemfdDataBlock.create(
        b"queued data",
        handle_id="block:queued-data",
        content_schema="missipy.test.payload.v1",
        producer="component:producer",
        zone="workers",
        created_at="2026-12-12T00:00:00Z",
    )
    event = Event(
        type=EventType.CELL_MESSAGE,
        source="component:producer",
        dest="component:consumer",
        data_handles=(block.handle,),
    )
    queue = PriorityQueue()
    try:
        await queue.put(5, event, data_blocks=(block,))
        priority, queued_event, queued_blocks = await queue.get_with_data()

        assert priority == 5
        assert queued_event is event
        assert queued_blocks == (block,)
        assert queued_blocks[0].read_bytes() == b"queued data"
        queue.task_done()
        await queue.join()
    finally:
        block.close()


@pytest.mark.asyncio
async def test_priority_queue_legacy_get_keeps_event_api() -> None:
    event = Event(EventType.TICK, source="kernel")
    queue = PriorityQueue()
    await queue.put(1, event)

    priority, queued_event = await queue.get()

    assert (priority, queued_event) == (1, event)
    queue.task_done()
    await queue.join()



@pytest.mark.asyncio
async def test_scheduler_admission_retains_an_independent_memfd_reference() -> None:
    bus = EventBus()
    queue = PriorityQueue()
    scheduler = Scheduler(
        queue,
        Dispatcher(bus),
        bus,
        Registry(),
        cellular_producers_enabled=False,
    )
    producer_block = MemfdDataBlock.create(
        b"admitted data",
        handle_id="block:admitted-data",
        content_schema="missipy.test.payload.v1",
        producer="component:producer",
        zone="workers",
        created_at="2026-12-12T00:00:00Z",
    )
    event = Event(
        type=EventType.CELL_MESSAGE,
        source="component:producer",
        dest="scheduler",
        data_handles=(producer_block.handle,),
    )
    try:
        await scheduler.emit(event, data_blocks=(producer_block,))
        producer_block.close()

        _priority, queued_event, queued_blocks = await queue.get_with_data()

        assert queued_event is event
        assert len(queued_blocks) == 1
        assert queued_blocks[0].read_bytes() == b"admitted data"
        queued_blocks[0].close()
        queue.task_done()
        await queue.join()
    finally:
        producer_block.close()
        bus.close()
