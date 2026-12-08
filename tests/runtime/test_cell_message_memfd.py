from __future__ import annotations

import pytest

from contracts.event import Event, EventType
from runtime.cell_message_memfd import (
    CellMessageMemfdConsumer,
    CellMessageMemfdConsumerError,
)
from runtime.memfd_data_block import (
    MemfdDataBlock,
    MemfdDataBlockError,
    memfd_available,
)

pytestmark = pytest.mark.skipif(
    not memfd_available(),
    reason="Linux sealable memfd support is unavailable",
)


def _block(handle_id: str = "block:cell-001") -> MemfdDataBlock:
    return MemfdDataBlock.create(
        b"cellular shared payload\x00binary",
        handle_id=handle_id,
        content_schema="missipy.test.payload.v1",
        producer="component:producer",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
    )


def _event(*blocks: MemfdDataBlock) -> Event:
    return Event(
        type=EventType.CELL_MESSAGE,
        source="component:producer",
        dest="component:consumer",
        payload={"kind": "shared-data"},
        data_handles=tuple(block.handle for block in blocks),
    )


def test_cell_message_consumer_duplicates_matching_memfd_blocks() -> None:
    producer = _block()
    try:
        event = _event(producer)
        with CellMessageMemfdConsumer.acquire(
            event=event,
            consumer_id="component:consumer",
            blocks=(producer,),
        ) as consumer:
            received = consumer.blocks[0]
            assert consumer.event_id == event.id
            assert consumer.data_handles == event.data_handles
            assert received.fd != producer.fd
            assert received.read_bytes() == b"cellular shared payload\x00binary"
            assert producer.read_bytes() == received.read_bytes()
        assert consumer.closed
        assert producer.read_bytes() == b"cellular shared payload\x00binary"
    finally:
        producer.close()


def test_cell_message_consumer_closes_only_its_own_descriptor() -> None:
    producer = _block()
    consumer = CellMessageMemfdConsumer.acquire(
        event=_event(producer),
        consumer_id="component:consumer",
        blocks=(producer,),
    )
    received = consumer.blocks[0]
    consumer.close()
    with pytest.raises(MemfdDataBlockError, match="closed"):
        _ = received.fd
    assert producer.read_bytes() == b"cellular shared payload\x00binary"
    consumer.close()
    producer.close()


def test_cell_message_consumer_rejects_non_cellular_event() -> None:
    producer = _block()
    try:
        event = Event(
            type=EventType.TICK,
            source="component:producer",
            data_handles=(producer.handle,),
        )
        with pytest.raises(CellMessageMemfdConsumerError, match="CELL_MESSAGE"):
            CellMessageMemfdConsumer.acquire(
                event=event,
                consumer_id="component:consumer",
                blocks=(producer,),
            )
    finally:
        producer.close()


def test_cell_message_consumer_rejects_missing_or_mismatched_blocks() -> None:
    producer = _block("block:expected")
    other = _block("block:other")
    try:
        event = _event(producer)
        with pytest.raises(CellMessageMemfdConsumerError, match="match every"):
            CellMessageMemfdConsumer.acquire(
                event=event,
                consumer_id="component:consumer",
                blocks=(),
            )
        with pytest.raises(CellMessageMemfdConsumerError, match="do not match"):
            CellMessageMemfdConsumer.acquire(
                event=event,
                consumer_id="component:consumer",
                blocks=(other,),
            )
    finally:
        producer.close()
        other.close()


def test_cell_message_consumer_rejects_duplicate_handle_ids() -> None:
    first = _block("block:duplicate")
    second = _block("block:duplicate")
    try:
        event = Event(
            type=EventType.CELL_MESSAGE,
            source="component:producer",
            dest="component:consumer",
            data_handles=(first.handle, second.handle),
        )
        with pytest.raises(CellMessageMemfdConsumerError, match="unique"):
            CellMessageMemfdConsumer.acquire(
                event=event,
                consumer_id="component:consumer",
                blocks=(first, second),
            )
    finally:
        first.close()
        second.close()


def test_cell_message_consumer_rolls_back_partial_duplication() -> None:
    producer = _block("block:open")
    closed = _block("block:closed")
    closed.close()
    event = Event(
        type=EventType.CELL_MESSAGE,
        source="component:producer",
        dest="component:consumer",
        data_handles=(producer.handle, closed.handle),
    )
    try:
        with pytest.raises(MemfdDataBlockError, match="closed"):
            CellMessageMemfdConsumer.acquire(
                event=event,
                consumer_id="component:consumer",
                blocks=(producer, closed),
            )
        assert producer.read_bytes() == b"cellular shared payload\x00binary"
    finally:
        producer.close()

def test_cell_message_consumer_rollback_preserves_primary_error_and_closes_all(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    producers = (
        _block("block:rollback-1"),
        _block("block:rollback-2"),
        _block("block:rollback-3"),
    )
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    duplicates: list[MemfdDataBlock] = []
    close_attempts: list[MemfdDataBlock] = []
    primary_error = MemfdDataBlockError("primary duplicate failure")
    duplicate_calls = 0

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        nonlocal duplicate_calls
        duplicate_calls += 1
        if duplicate_calls == 3:
            raise primary_error
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        close_attempts.append(block)
        original_close(block)
        if block is duplicates[0]:
            raise OSError("rollback close reported post-close failure")

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    monkeypatch.setattr(MemfdDataBlock, "close", close)
    try:
        with pytest.raises(MemfdDataBlockError, match="primary duplicate failure") as raised:
            CellMessageMemfdConsumer.acquire(
                event=_event(*producers),
                consumer_id="component:consumer",
                blocks=producers,
            )

        assert raised.value is primary_error
        assert close_attempts == duplicates
        assert len(duplicates) == 2
        assert "_missipy_pending_memfd_blocks" not in primary_error.__dict__
        assert any(
            "rollback close reported post-close failure" in note
            for note in primary_error.__notes__
        )
        for block in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = block.fd
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        for block in duplicates:
            original_close(block)
        for block in producers:
            original_close(block)


def test_cell_message_consumer_rollback_does_not_retain_failed_close_reference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    producers = (
        _block("block:rollback-retry-1"),
        _block("block:rollback-retry-2"),
        _block("block:rollback-retry-3"),
    )
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    duplicates: list[MemfdDataBlock] = []
    close_attempts: list[MemfdDataBlock] = []
    primary_error = MemfdDataBlockError("primary duplicate failure")
    duplicate_calls = 0

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        nonlocal duplicate_calls
        duplicate_calls += 1
        if duplicate_calls == 3:
            raise primary_error
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close(block: MemfdDataBlock) -> None:
        close_attempts.append(block)
        original_close(block)
        if block is duplicates[0]:
            raise OSError("rollback close reported post-close failure")

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    monkeypatch.setattr(MemfdDataBlock, "close", close)
    try:
        with pytest.raises(MemfdDataBlockError, match="primary duplicate failure") as raised:
            CellMessageMemfdConsumer.acquire(
                event=_event(*producers),
                consumer_id="component:consumer",
                blocks=producers,
            )

        assert raised.value is primary_error
        assert close_attempts == duplicates
        assert "_missipy_pending_memfd_blocks" not in primary_error.__dict__
        assert any(
            "rollback close reported post-close failure" in note
            for note in primary_error.__notes__
        )
        for block in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = block.fd
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        for block in duplicates:
            original_close(block)
        for block in producers:
            original_close(block)


def test_cell_message_consumer_close_relinquishes_all_descriptors_after_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    producers = (
        _block("block:consumer-close-1"),
        _block("block:consumer-close-2"),
    )
    consumer = CellMessageMemfdConsumer.acquire(
        event=_event(*producers),
        consumer_id="component:consumer",
        blocks=producers,
    )
    received = consumer.blocks
    original_close = MemfdDataBlock.close
    close_attempts: list[MemfdDataBlock] = []

    def close(block: MemfdDataBlock) -> None:
        close_attempts.append(block)
        original_close(block)
        if block is received[1]:
            raise OSError("injected post-close consumer failure")

    monkeypatch.setattr(MemfdDataBlock, "close", close)
    try:
        with pytest.raises(
            CellMessageMemfdConsumerError,
            match="could not close every received",
        ):
            consumer.close()

        assert close_attempts == list(received)
        assert consumer.closed is True
        assert consumer._blocks == ()
        with pytest.raises(CellMessageMemfdConsumerError, match="closed"):
            _ = consumer.blocks
        for block in received:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = block.fd
        assert producers[0].read_bytes() == b"cellular shared payload\\x00binary"
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        consumer.close()
        for block in producers:
            original_close(block)


def test_cell_message_consumer_context_preserves_body_error_on_close_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    producer = _block("block:consumer-context-cleanup")
    consumer = CellMessageMemfdConsumer.acquire(
        event=_event(producer),
        consumer_id="component:consumer",
        blocks=(producer,),
    )
    received = consumer.blocks[0]
    original_close = MemfdDataBlock.close
    primary_error = RuntimeError("consumer body failed")

    def fail_close(block: MemfdDataBlock) -> None:
        original_close(block)
        if block is received:
            raise OSError("injected post-close context failure")

    monkeypatch.setattr(MemfdDataBlock, "close", fail_close)
    try:
        with pytest.raises(RuntimeError, match="consumer body failed") as raised, consumer:
            raise primary_error

        assert raised.value is primary_error
        assert any(
            "consumer context cleanup also failed" in note
            for note in primary_error.__notes__
        )
        assert consumer.closed is True
        with pytest.raises(CellMessageMemfdConsumerError, match="closed"):
            _ = consumer.blocks
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = received.fd
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        consumer.close()
        producer.close()


def test_cell_message_consumer_close_reports_every_failed_descriptor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    producers = (
        _block("block:consumer-close-errors-1"),
        _block("block:consumer-close-errors-2"),
    )
    consumer = CellMessageMemfdConsumer.acquire(
        event=_event(*producers),
        consumer_id="component:consumer",
        blocks=producers,
    )
    received = consumer.blocks
    original_close = MemfdDataBlock.close
    failures = (
        OSError("first consumer close post-close failure"),
        OSError("second consumer close post-close failure"),
    )
    attempts: list[MemfdDataBlock] = []

    def fail_both(block: MemfdDataBlock) -> None:
        attempts.append(block)
        original_close(block)
        raise failures[received.index(block)]

    monkeypatch.setattr(MemfdDataBlock, "close", fail_both)
    try:
        with pytest.raises(
            CellMessageMemfdConsumerError,
            match="2 failure",
        ) as raised:
            consumer.close()

        assert attempts == list(received)
        assert consumer.closed is True
        assert consumer._blocks == ()
        assert isinstance(raised.value.__cause__, ExceptionGroup)
        assert raised.value.__cause__.exceptions == failures
        for block in received:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = block.fd
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        consumer.close()
        for block in producers:
            original_close(block)


