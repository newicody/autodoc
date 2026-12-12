from __future__ import annotations

import pytest

from contracts.event import Event, EventType
from kernel.queue import PriorityQueue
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
