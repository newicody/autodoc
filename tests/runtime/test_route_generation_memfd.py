from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import replace
from pathlib import Path
from typing import cast

import pytest

from runtime.controlproxy_prepare import (
    ROUTE_PREPARE_STATUS_SCHEMA,
    RoutePrepareDecision,
)
from runtime.memfd_data_block import (
    MemfdDataBlock,
    MemfdDataBlockError,
    memfd_available,
)
from runtime.route_generation_lifecycle import RouteGenerationLifecycleError
from runtime.route_generation_memfd import (
    RouteGenerationMemfdConsumer,
    RouteGenerationMemfdConsumerError,
)
from runtime.route_generation_process_identity import (
    RouteGenerationConsumerProcessIdentity,
)
from runtime.route_runtime_manager import RouteRuntimeManager

pytestmark = pytest.mark.skipif(not memfd_available(), reason="Linux sealable memfd support is unavailable")


def _decision() -> RoutePrepareDecision:
    return RoutePrepareDecision(
        schema=ROUTE_PREPARE_STATUS_SCHEMA,
        request_id="prep:route-a:g1",
        route_id="route-a",
        route_handle="route-a@g1",
        task_id="task-a",
        zone="workers",
        status="ready",
        action="create_route_generation",
        reason="memfd consumer integration",
        required_frame_bytes=128,
        current_generation=None,
        next_generation=1,
        current_slot_size=None,
        slot_size=512,
        slot_count=2,
        max_frame_bytes=512,
        max_ring_bytes=8192,
        max_prepare_ms=25,
        drain_timeout_ms=100,
        lease_switch_timeout_ms=10,
        notify="eventfd",
        overflow_policy="reject",
        decided_at="2026-12-01T00:00:00Z",
    )


def _block(handle_id: str = "block:one") -> MemfdDataBlock:
    return MemfdDataBlock.create(
        b"payload for consumer",
        handle_id=handle_id,
        content_schema="missipy.test.raw_bytes.v1",
        producer="component:producer",
        zone="workers",
        created_at="2026-12-01T00:00:00Z",
    )


def _active_manager(tmp_path: Path) -> RouteRuntimeManager:
    manager = RouteRuntimeManager.from_roots(
        controlfs_root=tmp_path / "controlfs",
        runtime_root=tmp_path / "runtime",
    )
    manager.materialize_generation(_decision())
    manager.activate_generation(route_id="route-a", generation=1)
    return manager


def test_memfd_consumer_closes_duplicates_before_releasing_generation(tmp_path: Path) -> None:
    manager = _active_manager(tmp_path)
    producer = _block()
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-lease-1",
        blocks=(producer,),
    )
    consumer_block = consumer.blocks[0]
    assert consumer.data_handles == (producer.handle,)
    assert consumer_block.fd != producer.fd
    assert consumer_block.read_bytes() == b"payload for consumer"
    active_record = manager.load_table("route-a").payload["generations"][0]
    assert active_record["active_consumers"] == ["component:reader-lease-1"]
    assert active_record["consumer_process_identities"][0]["consumer_id"] == (
        "component:reader-lease-1"
    )
    assert active_record["consumer_process_identities"][0]["pid"] > 0
    assert active_record["consumer_process_identities"][0]["start_time_ticks"] > 0

    manager.mark_draining(route_id="route-a", generation=1)
    with pytest.raises(RouteGenerationLifecycleError, match="consumers still hold"):
        manager.mark_closed(route_id="route-a", generation=1)

    runtime_route_dir = Path(
        manager.load_table("route-a").payload["generations"][0]["runtime_route_dir"]
    )
    consumer.close()
    assert consumer.closed is True
    with pytest.raises(MemfdDataBlockError, match="closed"):
        _ = consumer_block.fd
    assert producer.read_bytes() == b"payload for consumer"
    generation = manager.load_table("route-a").payload["generations"][0]
    assert generation["state"] == "closed"
    assert generation["active_consumers"] == []
    assert generation["consumer_process_identities"] == []
    assert not runtime_route_dir.exists()
    producer.close()


def test_memfd_consumer_rolls_back_generation_reference_if_duplication_fails(tmp_path: Path) -> None:
    manager = _active_manager(tmp_path)
    producer = _block()
    producer.close()
    with pytest.raises(MemfdDataBlockError, match="closed"):
        RouteGenerationMemfdConsumer.acquire(
            manager=manager,
            route_id="route-a",
            generation=1,
            consumer_id="component:failed-lease",
            blocks=(producer,),
        )
    assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []


def test_memfd_consumer_rejects_duplicate_handle_ids_before_acquiring(tmp_path: Path) -> None:
    manager = _active_manager(tmp_path)
    first = _block("block:duplicate")
    second = _block("block:duplicate")
    try:
        with pytest.raises(RouteGenerationMemfdConsumerError, match="unique"):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:duplicate-lease",
                blocks=(first, second),
            )
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        first.close()
        second.close()



def test_memfd_consumer_close_releases_generation_after_post_close_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producers = (_block("block:first"), _block("block:second"))
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:close-error",
        blocks=producers,
    )
    duplicates = consumer.blocks
    original_close = MemfdDataBlock.close
    close_attempts: list[MemfdDataBlock] = []

    def close_then_fail(block: MemfdDataBlock) -> None:
        original_close(block)
        if block in duplicates:
            close_attempts.append(block)
            raise OSError("injected post-close failure")

    monkeypatch.setattr(MemfdDataBlock, "close", close_then_fail)
    try:
        with pytest.raises(
            RouteGenerationMemfdConsumerError,
            match="reported close failures",
        ):
            consumer.close()

        assert consumer.closed is True
        assert consumer._blocks == ()
        assert close_attempts == list(duplicates)
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
        for duplicate in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = duplicate.fd

        consumer.close()
        assert close_attempts == list(duplicates)
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        for block in producers:
            block.close()


def test_memfd_consumer_rollback_preserves_duplication_error_when_close_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    first = _block("block:rollback-first")
    second = _block("block:rollback-second")
    second.close()
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    duplicates: list[MemfdDataBlock] = []

    def duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        received = original_duplicate(block)
        duplicates.append(received)
        return received

    def close_then_fail(block: MemfdDataBlock) -> None:
        original_close(block)
        if block in duplicates:
            raise OSError("injected rollback post-close failure")

    monkeypatch.setattr(MemfdDataBlock, "duplicate", duplicate)
    monkeypatch.setattr(MemfdDataBlock, "close", close_then_fail)
    try:
        with pytest.raises(MemfdDataBlockError, match="closed") as raised:
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:rollback-close-error",
                blocks=(first, second),
            )

        assert len(duplicates) == 1
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[0].fd
        assert any(
            "memfd duplicate rollback cleanup also failed" in note
            for note in raised.value.__notes__
        )
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        first.close()



def test_memfd_consumer_context_preserves_body_error_when_close_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:context-close-error")
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:context-close-error",
        blocks=(producer,),
    )
    duplicate = consumer.blocks[0]
    original_close = MemfdDataBlock.close

    def close_then_fail(block: MemfdDataBlock) -> None:
        original_close(block)
        if block is duplicate:
            raise OSError("injected context post-close failure")

    monkeypatch.setattr(MemfdDataBlock, "close", close_then_fail)
    body_error = RuntimeError("primary context failure")
    try:
        with (
            pytest.raises(RuntimeError, match="primary context failure") as raised,
            consumer,
        ):
            raise body_error

        assert raised.value is body_error
        assert any(
            "route-generation memfd consumer cleanup also failed" in note
            for note in body_error.__notes__
        )
        assert consumer.closed is True
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicate.fd
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        producer.close()


def test_memfd_consumer_retries_logical_release_without_reclosing_descriptors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:release-retry")
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:release-retry",
        blocks=(producer,),
    )
    duplicate = consumer.blocks[0]
    original_close = MemfdDataBlock.close
    original_release = RouteRuntimeManager.release_consumer
    close_attempts: list[MemfdDataBlock] = []
    release_attempts = 0

    def close_and_count(block: MemfdDataBlock) -> None:
        if block is duplicate:
            close_attempts.append(block)
        original_close(block)

    def fail_once_then_release(
        self: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ):
        nonlocal release_attempts
        release_attempts += 1
        if release_attempts == 1:
            raise OSError("injected transient generation release failure")
        return original_release(
            self,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    monkeypatch.setattr(MemfdDataBlock, "close", close_and_count)
    monkeypatch.setattr(RouteRuntimeManager, "release_consumer", fail_once_then_release)
    try:
        with pytest.raises(OSError, match="transient generation release failure"):
            consumer.close()

        assert consumer.closed is False
        assert consumer._blocks == ()
        assert consumer._descriptors_closed is True
        assert close_attempts == [duplicate]
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == [
            "component:release-retry"
        ]
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicate.fd

        consumer.close()
        assert consumer.closed is True
        assert close_attempts == [duplicate]
        assert release_attempts == 2
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []

        consumer.close()
        assert close_attempts == [duplicate]
        assert release_attempts == 2
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        producer.close()

 
def test_memfd_consumer_exposes_recovery_when_acquisition_rollback_release_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    first = _block("block:rollback-recovery-first")
    second = _block("block:rollback-recovery-second")
    second.close()
    original_release = RouteRuntimeManager.release_consumer
    original_duplicate = MemfdDataBlock.duplicate
    duplicate_attempts = 0
    release_attempts = 0

    def fail_second_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        nonlocal duplicate_attempts
        duplicate_attempts += 1
        if duplicate_attempts == 2:
            raise MemfdDataBlockError("injected duplication failure")
        return original_duplicate(block)

    def fail_rollback_release(
        self: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ):
        nonlocal release_attempts
        release_attempts += 1
        if release_attempts == 1:
            raise OSError("injected rollback release failure")
        return original_release(
            self,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    monkeypatch.setattr(MemfdDataBlock, "duplicate", fail_second_duplicate)
    monkeypatch.setattr(RouteRuntimeManager, "release_consumer", fail_rollback_release)
    try:
        with pytest.raises(MemfdDataBlockError, match="duplication failure") as raised:
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:rollback-recovery",
                blocks=(first, second),
            )

        recovery = RouteGenerationMemfdConsumer.recovery_from(raised.value)
        assert recovery is not None
        assert recovery.closed is False
        assert recovery.blocks == ()
        assert recovery._descriptors_closed is True
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == [
            "component:rollback-recovery"
        ]
        assert any(
            "RouteGenerationMemfdConsumer.recovery_from(error)" in note
            for note in raised.value.__notes__
        )

        recovery.close()
        assert recovery.closed is True
        assert release_attempts == 2
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
        recovery.close()
        assert release_attempts == 2
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        first.close()





def test_memfd_consumer_close_continues_after_base_exception_from_descriptor(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producers = (_block("block:base-close-first"), _block("block:base-close-second"))
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:base-close",
        blocks=producers,
    )
    duplicates = consumer.blocks
    original_close = MemfdDataBlock.close
    close_attempts: list[MemfdDataBlock] = []
    original_release = RouteRuntimeManager.release_consumer
    release_attempts = 0

    def interrupt_first_close(block: MemfdDataBlock) -> None:
        original_close(block)
        if block in duplicates:
            close_attempts.append(block)
            if block is duplicates[0]:
                raise KeyboardInterrupt("injected descriptor close interruption")

    def count_release(
        self: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ):
        nonlocal release_attempts
        release_attempts += 1
        return original_release(
            self,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    monkeypatch.setattr(MemfdDataBlock, "close", interrupt_first_close)
    monkeypatch.setattr(RouteRuntimeManager, "release_consumer", count_release)
    try:
        with pytest.raises(
            RouteGenerationMemfdConsumerError,
            match="reported close failures",
        ) as raised:
            consumer.close()

        assert consumer.closed is True
        assert consumer._blocks == ()
        assert close_attempts == list(duplicates)
        assert release_attempts == 1
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
        assert isinstance(raised.value.__cause__, BaseExceptionGroup)
        assert any(
            isinstance(error, KeyboardInterrupt)
            for error in raised.value.__cause__.exceptions
        )
        for duplicate in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = duplicate.fd
        consumer.close()
        assert close_attempts == list(duplicates)
        assert release_attempts == 1
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        for producer in producers:
            producer.close()


def test_memfd_consumer_close_preserves_release_interruption_and_retries_only_release(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producers = (_block("block:base-release-first"), _block("block:base-release-second"))
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:base-release",
        blocks=producers,
    )
    duplicates = consumer.blocks
    original_close = MemfdDataBlock.close
    original_release = RouteRuntimeManager.release_consumer
    close_attempts: list[MemfdDataBlock] = []
    release_attempts = 0

    def interrupt_first_close(block: MemfdDataBlock) -> None:
        original_close(block)
        if block in duplicates:
            close_attempts.append(block)
            if block is duplicates[0]:
                raise KeyboardInterrupt("injected descriptor close interruption")

    def interrupt_first_release(
        self: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ):
        nonlocal release_attempts
        release_attempts += 1
        if release_attempts == 1:
            raise KeyboardInterrupt("injected generation release interruption")
        return original_release(
            self,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    monkeypatch.setattr(MemfdDataBlock, "close", interrupt_first_close)
    monkeypatch.setattr(RouteRuntimeManager, "release_consumer", interrupt_first_release)
    try:
        with pytest.raises(KeyboardInterrupt, match="generation release interruption") as raised:
            consumer.close()

        assert consumer.closed is False
        assert consumer._blocks == ()
        assert consumer._descriptors_closed is True
        assert close_attempts == list(duplicates)
        assert any(
            "memfd descriptor close also failed" in note
            and "KeyboardInterrupt" in note
            for note in raised.value.__notes__
        )
        assert release_attempts == 1
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == [
            "component:base-release"
        ]
        for duplicate in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = duplicate.fd

        consumer.close()
        assert consumer.closed is True
        assert close_attempts == list(duplicates)
        assert release_attempts == 2
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        for producer in producers:
            producer.close()

def test_memfd_consumer_context_preserves_body_error_when_cleanup_raises_base_exception(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:context-base-exception")
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:context-base-exception",
        blocks=(producer,),
    )
    duplicate = consumer.blocks[0]
    original_release = RouteRuntimeManager.release_consumer

    def interrupt_release(
        self: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ):
        raise KeyboardInterrupt("injected cleanup interruption")

    monkeypatch.setattr(RouteRuntimeManager, "release_consumer", interrupt_release)
    body_error = RuntimeError("primary context failure")
    try:
        with (
            pytest.raises(RuntimeError, match="primary context failure") as raised,
            consumer,
        ):
            raise body_error

        assert raised.value is body_error
        assert any(
            "route-generation memfd consumer cleanup also failed" in note
            and "KeyboardInterrupt" in note
            for note in body_error.__notes__
        )
        assert consumer.closed is False
        assert consumer._descriptors_closed is True
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicate.fd
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == [
            "component:context-base-exception"
        ]

        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        consumer.close()
        assert consumer.closed is True
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        producer.close()



def test_memfd_consumer_acquire_preserves_primary_error_across_base_exception_rollback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    first = _block("block:rollback-base-first")
    second = _block("block:rollback-base-second")
    second.close()
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    original_release = RouteRuntimeManager.release_consumer
    duplicate_attempts = 0
    release_attempts = 0
    duplicated: list[MemfdDataBlock] = []

    def fail_second_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        nonlocal duplicate_attempts
        duplicate_attempts += 1
        if duplicate_attempts == 2:
            raise MemfdDataBlockError("primary duplication failure")
        result = original_duplicate(block)
        duplicated.append(result)
        return result

    def interrupt_duplicate_cleanup(block: MemfdDataBlock) -> None:
        original_close(block)
        if block in duplicated:
            raise KeyboardInterrupt("injected duplicate cleanup interruption")

    def interrupt_first_release(
        self: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ):
        nonlocal release_attempts
        release_attempts += 1
        if release_attempts == 1:
            raise KeyboardInterrupt("injected rollback release interruption")
        return original_release(
            self,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    monkeypatch.setattr(MemfdDataBlock, "duplicate", fail_second_duplicate)
    monkeypatch.setattr(MemfdDataBlock, "close", interrupt_duplicate_cleanup)
    monkeypatch.setattr(RouteRuntimeManager, "release_consumer", interrupt_first_release)
    try:
        with pytest.raises(MemfdDataBlockError, match="primary duplication failure") as raised:
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:rollback-base-exception",
                blocks=(first, second),
            )

        assert len(duplicated) == 1
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicated[0].fd
        notes = raised.value.__notes__
        assert any("duplicate rollback cleanup also failed" in note for note in notes)
        assert any("KeyboardInterrupt" in note for note in notes)
        recovery = RouteGenerationMemfdConsumer.recovery_from(raised.value)
        assert recovery is not None
        assert recovery.blocks == ()
        assert recovery._descriptors_closed is True
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == [
            "component:rollback-base-exception"
        ]

        recovery.close()
        assert recovery.closed is True
        assert release_attempts == 2
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        first.close()



def test_memfd_consumer_acquire_rolls_back_after_duplication_interruption(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    first = _block("block:rollback-interruption-first")
    second = _block("block:rollback-interruption-second")
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    original_release = RouteRuntimeManager.release_consumer
    duplicate_attempts = 0
    release_attempts = 0
    duplicates: list[MemfdDataBlock] = []
    interruption = KeyboardInterrupt("primary duplication interruption")
    close_attempts: list[MemfdDataBlock] = []

    def interrupt_second_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        nonlocal duplicate_attempts
        duplicate_attempts += 1
        if duplicate_attempts == 2:
            raise interruption
        duplicate = original_duplicate(block)
        duplicates.append(duplicate)
        return duplicate

    def close_and_count(block: MemfdDataBlock) -> None:
        if block in duplicates:
            close_attempts.append(block)
        original_close(block)

    def release_and_count(
        self: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ):
        nonlocal release_attempts
        release_attempts += 1
        return original_release(
            self,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    monkeypatch.setattr(MemfdDataBlock, "duplicate", interrupt_second_duplicate)
    monkeypatch.setattr(MemfdDataBlock, "close", close_and_count)
    monkeypatch.setattr(RouteRuntimeManager, "release_consumer", release_and_count)
    try:
        with pytest.raises(KeyboardInterrupt, match="primary duplication interruption") as raised:
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:rollback-interruption",
                blocks=(first, second),
            )

        assert raised.value is interruption
        assert len(duplicates) == 1
        assert close_attempts == duplicates
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[0].fd
        assert release_attempts == 1
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        first.close()
        second.close()


def test_memfd_consumer_acquire_recovers_reference_after_interrupted_rollback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    first = _block("block:rollback-interruption-recovery-first")
    second = _block("block:rollback-interruption-recovery-second")
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    original_release = RouteRuntimeManager.release_consumer
    duplicate_attempts = 0
    release_attempts = 0
    duplicates: list[MemfdDataBlock] = []
    close_attempts: list[MemfdDataBlock] = []
    primary_interruption = KeyboardInterrupt("primary duplication interruption")
    close_interruption = KeyboardInterrupt("partial duplicate close interruption")
    release_interruption = KeyboardInterrupt("generation rollback release interruption")

    def interrupt_second_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        nonlocal duplicate_attempts
        duplicate_attempts += 1
        if duplicate_attempts == 2:
            raise primary_interruption
        duplicate = original_duplicate(block)
        duplicates.append(duplicate)
        return duplicate

    def close_then_interrupt(block: MemfdDataBlock) -> None:
        original_close(block)
        if block in duplicates:
            close_attempts.append(block)
            raise close_interruption

    def interrupt_first_release(
        self: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ):
        nonlocal release_attempts
        release_attempts += 1
        if release_attempts == 1:
            raise release_interruption
        return original_release(
            self,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    monkeypatch.setattr(MemfdDataBlock, "duplicate", interrupt_second_duplicate)
    monkeypatch.setattr(MemfdDataBlock, "close", close_then_interrupt)
    monkeypatch.setattr(RouteRuntimeManager, "release_consumer", interrupt_first_release)
    try:
        with pytest.raises(KeyboardInterrupt, match="primary duplication interruption") as raised:
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:rollback-interruption-recovery",
                blocks=(first, second),
            )

        assert raised.value is primary_interruption
        assert len(duplicates) == 1
        assert close_attempts == duplicates
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicates[0].fd
        assert any(
            "duplicate rollback cleanup also failed" in note
            and "partial duplicate close interruption" in note
            for note in raised.value.__notes__
        )
        recovery = RouteGenerationMemfdConsumer.recovery_from(raised.value)
        assert recovery is not None
        assert recovery.blocks == ()
        assert recovery._descriptors_closed is True
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == [
            "component:rollback-interruption-recovery"
        ]

        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        recovery.close()
        assert recovery.closed is True
        assert release_attempts == 2
        assert close_attempts == duplicates
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
        recovery.close()
        assert release_attempts == 2
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        first.close()
        second.close()



def test_memfd_consumer_acquire_continues_rollback_after_partial_close_interruption(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producers = (
        _block("block:rollback-multiple-first"),
        _block("block:rollback-multiple-second"),
        _block("block:rollback-multiple-third"),
    )
    original_duplicate = MemfdDataBlock.duplicate
    original_close = MemfdDataBlock.close
    original_release = RouteRuntimeManager.release_consumer
    duplicates: list[MemfdDataBlock] = []
    duplicate_attempts = 0
    close_attempts: list[MemfdDataBlock] = []
    release_attempts = 0
    primary_interruption = KeyboardInterrupt("primary third duplication interruption")
    close_interruption = KeyboardInterrupt("first partial close interruption")

    def interrupt_third_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        nonlocal duplicate_attempts
        duplicate_attempts += 1
        if duplicate_attempts == 3:
            raise primary_interruption
        duplicate = original_duplicate(block)
        duplicates.append(duplicate)
        return duplicate

    def close_first_then_interrupt(block: MemfdDataBlock) -> None:
        if block in duplicates:
            close_attempts.append(block)
        original_close(block)
        if block is duplicates[0]:
            raise close_interruption

    def release_and_count(
        self: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ):
        nonlocal release_attempts
        release_attempts += 1
        return original_release(
            self,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    monkeypatch.setattr(MemfdDataBlock, "duplicate", interrupt_third_duplicate)
    monkeypatch.setattr(MemfdDataBlock, "close", close_first_then_interrupt)
    monkeypatch.setattr(RouteRuntimeManager, "release_consumer", release_and_count)
    try:
        with pytest.raises(
            KeyboardInterrupt,
            match="primary third duplication interruption",
        ) as raised:
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:rollback-multiple-partials",
                blocks=producers,
            )

        assert raised.value is primary_interruption
        assert len(duplicates) == 2
        assert close_attempts == duplicates
        assert release_attempts == 1
        assert any(
            "duplicate rollback cleanup also failed" in note
            and "first partial close interruption" in note
            for note in raised.value.__notes__
        )
        for duplicate in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = duplicate.fd
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        for producer in producers:
            producer.close()



def test_memfd_consumer_is_idempotently_closed_and_unavailable_after_release(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block()
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:reader-lease-idempotent",
        blocks=(producer,),
    )
    duplicate = consumer.blocks[0]
    release_consumer = RouteRuntimeManager.release_consumer
    release_calls = 0

    def tracked_release(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ):
        nonlocal release_calls
        release_calls += 1
        return release_consumer(
            runtime_manager,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    monkeypatch.setattr(RouteRuntimeManager, "release_consumer", tracked_release)

    try:
        consumer.close()
        consumer.close()

        assert consumer.closed is True
        assert release_calls == 1
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicate.fd
        with pytest.raises(RouteGenerationMemfdConsumerError, match="released"):
            _ = consumer.blocks
        with pytest.raises(RouteGenerationMemfdConsumerError, match="released"):
            _ = consumer.data_handles
        with pytest.raises(RouteGenerationMemfdConsumerError, match="released"):
            consumer.__enter__()
    finally:
        producer.close()



def test_memfd_consumer_context_exit_preserves_body_error_when_cleanup_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:context-exit-body-error")
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:context-exit-body-error",
        blocks=(producer,),
    )
    original_release = RouteRuntimeManager.release_consumer
    body_error = ValueError("primary context body failure")
    cleanup_error = RuntimeError("context cleanup release failure")

    def fail_release(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ) -> None:
        raise cleanup_error

    monkeypatch.setattr(RouteRuntimeManager, "release_consumer", fail_release)
    try:
        with pytest.raises(ValueError, match="primary context body failure") as raised, consumer:
            raise body_error

        assert raised.value is body_error
        assert any(
            "route-generation memfd consumer cleanup also failed" in note
            and "context cleanup release failure" in note
            for note in body_error.__notes__
        )
        assert consumer.closed is False
        assert consumer._descriptors_closed is True
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == [
            "component:context-exit-body-error"
        ]

        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        consumer.close()
        assert consumer.closed is True
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        producer.close()


def test_memfd_consumer_context_exit_propagates_cleanup_error_without_body_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:context-exit-cleanup-error")
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:context-exit-cleanup-error",
        blocks=(producer,),
    )
    original_release = RouteRuntimeManager.release_consumer
    cleanup_error = RuntimeError("context cleanup release failure")

    def fail_release(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ) -> None:
        raise cleanup_error

    monkeypatch.setattr(RouteRuntimeManager, "release_consumer", fail_release)
    try:
        with pytest.raises(RuntimeError, match="context cleanup release failure") as raised, consumer:
            pass

        assert raised.value is cleanup_error
        assert consumer.closed is False
        assert consumer._descriptors_closed is True
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == [
            "component:context-exit-cleanup-error"
        ]

        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        consumer.close()
        assert consumer.closed is True
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        producer.close()



def test_memfd_consumer_close_attempts_all_descriptors_and_releases_after_close_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producers = (
        _block("block:consumer-close-error-first"),
        _block("block:consumer-close-error-second"),
    )
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:consumer-close-errors",
        blocks=producers,
    )
    duplicates = consumer.blocks
    original_close = MemfdDataBlock.close
    close_attempts: list[MemfdDataBlock] = []
    first_close_error = OSError("first descriptor close failure")

    def close_first_with_error(block: MemfdDataBlock) -> None:
        if block in duplicates:
            close_attempts.append(block)
        original_close(block)
        if block is duplicates[0]:
            raise first_close_error

    monkeypatch.setattr(MemfdDataBlock, "close", close_first_with_error)
    try:
        with pytest.raises(
            RouteGenerationMemfdConsumerError,
            match="one or more memfd descriptors reported close failures",
        ) as raised:
            consumer.close()

        assert close_attempts == list(duplicates)
        assert consumer.closed is True
        assert consumer._descriptors_closed is True
        assert isinstance(raised.value.__cause__, BaseExceptionGroup)
        assert raised.value.__cause__.exceptions == (first_close_error,)
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
        for duplicate in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = duplicate.fd

        consumer.close()
        assert close_attempts == list(duplicates)
        with pytest.raises(RouteGenerationMemfdConsumerError, match="released"):
            _ = consumer.blocks
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        for producer in producers:
            producer.close()


def test_memfd_consumer_close_preserves_descriptor_errors_when_release_fails_and_retries(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producers = (
        _block("block:consumer-close-release-failure-first"),
        _block("block:consumer-close-release-failure-second"),
    )
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:consumer-close-release-failure",
        blocks=producers,
    )
    duplicates = consumer.blocks
    original_close = MemfdDataBlock.close
    original_release = RouteRuntimeManager.release_consumer
    close_attempts: list[MemfdDataBlock] = []
    release_attempts = 0
    close_error = OSError("descriptor close failed before release")
    release_error = RuntimeError("generation release failed")

    def close_first_with_error(block: MemfdDataBlock) -> None:
        if block in duplicates:
            close_attempts.append(block)
        original_close(block)
        if block is duplicates[0]:
            raise close_error

    def fail_first_release(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ):
        nonlocal release_attempts
        release_attempts += 1
        if release_attempts == 1:
            raise release_error
        return original_release(
            runtime_manager,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    monkeypatch.setattr(MemfdDataBlock, "close", close_first_with_error)
    monkeypatch.setattr(RouteRuntimeManager, "release_consumer", fail_first_release)
    try:
        with pytest.raises(RuntimeError, match="generation release failed") as raised:
            consumer.close()

        assert raised.value is release_error
        assert any(
            "memfd descriptor close also failed" in note
            and "descriptor close failed before release" in note
            for note in release_error.__notes__
        )
        assert close_attempts == list(duplicates)
        assert consumer.closed is False
        assert consumer._descriptors_closed is True
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == [
            "component:consumer-close-release-failure"
        ]
        for duplicate in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = duplicate.fd

        consumer.close()
        assert consumer.closed is True
        assert close_attempts == list(duplicates)
        assert release_attempts == 2
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        monkeypatch.setattr(RouteRuntimeManager, "release_consumer", original_release)
        for producer in producers:
            producer.close()


def test_memfd_consumer_close_aggregates_multiple_descriptor_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producers = (
        _block("block:consumer-multiple-close-errors-first"),
        _block("block:consumer-multiple-close-errors-second"),
        _block("block:consumer-multiple-close-errors-third"),
    )
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:consumer-multiple-close-errors",
        blocks=producers,
    )
    duplicates = consumer.blocks
    original_close = MemfdDataBlock.close
    close_attempts: list[MemfdDataBlock] = []
    first_error = OSError("first descriptor close failure")
    third_error = RuntimeError("third descriptor close failure")

    def close_with_two_failures(block: MemfdDataBlock) -> None:
        if block in duplicates:
            close_attempts.append(block)
        original_close(block)
        if block is duplicates[0]:
            raise first_error
        if block is duplicates[2]:
            raise third_error

    monkeypatch.setattr(MemfdDataBlock, "close", close_with_two_failures)
    try:
        with pytest.raises(
            RouteGenerationMemfdConsumerError,
            match="one or more memfd descriptors reported close failures",
        ) as raised:
            consumer.close()

        assert close_attempts == list(duplicates)
        assert consumer.closed is True
        assert consumer._descriptors_closed is True
        assert isinstance(raised.value.__cause__, BaseExceptionGroup)
        assert raised.value.__cause__.exceptions == (first_error, third_error)
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
        for duplicate in duplicates:
            with pytest.raises(MemfdDataBlockError, match="closed"):
                _ = duplicate.fd

        consumer.close()
        assert close_attempts == list(duplicates)
    finally:
        monkeypatch.setattr(MemfdDataBlock, "close", original_close)
        for producer in producers:
            producer.close()



def test_memfd_consumer_duplicate_survives_producer_close(tmp_path: Path) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:producer-lifetime")
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:independent-lease",
        blocks=(producer,),
    )
    duplicate = consumer.blocks[0]

    try:
        assert duplicate.fd != producer.fd
        producer.close()

        # The consumer owns an independent descriptor, not the producer's FD.
        assert duplicate.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == [
            "component:independent-lease"
        ]

        consumer.close()
        assert consumer.closed is True
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        consumer.close()
        producer.close()



def test_memfd_consumer_preserves_block_and_handle_order(tmp_path: Path) -> None:
    manager = _active_manager(tmp_path)
    producers = (
        _block("block:ordered-first"),
        MemfdDataBlock.create(
            b"second payload",
            handle_id="block:ordered-second",
            content_schema="missipy.test.raw_bytes.v1",
            producer="component:producer",
            zone="workers",
            created_at="2026-12-01T00:00:01Z",
        ),
        MemfdDataBlock.create(
            b"third payload",
            handle_id="block:ordered-third",
            content_schema="missipy.test.raw_bytes.v1",
            producer="component:producer",
            zone="workers",
            created_at="2026-12-01T00:00:02Z",
        ),
    )
    consumer = RouteGenerationMemfdConsumer.acquire(
        manager=manager,
        route_id="route-a",
        generation=1,
        consumer_id="component:ordered-lease",
        blocks=producers,
    )

    try:
        assert consumer.data_handles == tuple(block.handle for block in producers)
        assert tuple(handle.handle_id for handle in consumer.data_handles) == (
            "block:ordered-first",
            "block:ordered-second",
            "block:ordered-third",
        )
        assert tuple(block.read_bytes() for block in consumer.blocks) == (
            b"payload for consumer",
            b"second payload",
            b"third payload",
        )
        assert all(
            duplicate.fd != producer.fd
            for duplicate, producer in zip(consumer.blocks, producers, strict=True)
        )
    finally:
        consumer.close()
        for producer in producers:
            producer.close()



def test_memfd_consumer_materializes_iterable_before_acquiring_lease(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:iterable-interruption")
    duplicate_calls: list[MemfdDataBlock] = []
    original_duplicate = MemfdDataBlock.duplicate

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    def interrupted_blocks():
        yield producer
        raise RuntimeError("injected iterable materialization failure")

    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(RuntimeError, match="iterable materialization failure"):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:interrupted-iterable",
                blocks=interrupted_blocks(),
            )

        assert duplicate_calls == []
        assert producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        producer.close()



def test_memfd_consumer_does_not_duplicate_when_lease_acquisition_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:lease-acquisition-failure")
    original_acquire = RouteRuntimeManager.acquire_consumer
    original_duplicate = MemfdDataBlock.duplicate
    acquire_error = RuntimeError("injected generation lease acquisition failure")
    acquire_calls: list[tuple[str, int, str]] = []
    duplicate_calls: list[MemfdDataBlock] = []

    def fail_acquire(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
        process_identity: RouteGenerationConsumerProcessIdentity | None = None,
    ) -> None:
        acquire_calls.append((route_id, generation, consumer_id))
        raise acquire_error

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", fail_acquire)
    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(RuntimeError, match="generation lease acquisition failure") as raised:
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:lease-acquisition-failure",
                blocks=(producer,),
            )

        assert raised.value is acquire_error
        assert acquire_calls == [
            ("route-a", 1, "component:lease-acquisition-failure")
        ]
        assert duplicate_calls == []
        assert producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", original_acquire)
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        producer.close()



def test_memfd_consumer_rejects_empty_iterable_before_acquiring_lease(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    original_acquire = RouteRuntimeManager.acquire_consumer
    original_duplicate = MemfdDataBlock.duplicate
    acquire_calls: list[tuple[str, int, str]] = []
    duplicate_calls: list[MemfdDataBlock] = []

    def track_acquire(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
        process_identity: RouteGenerationConsumerProcessIdentity | None = None,
    ) -> object:
        acquire_calls.append((route_id, generation, consumer_id))
        return original_acquire(
            runtime_manager,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", track_acquire)
    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    with pytest.raises(RouteGenerationMemfdConsumerError, match="at least one memfd block"):
        RouteGenerationMemfdConsumer.acquire(
            manager=manager,
            route_id="route-a",
            generation=1,
            consumer_id="component:empty-iterable",
            blocks=iter(()),
        )

    assert acquire_calls == []
    assert duplicate_calls == []
    assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []


def test_memfd_consumer_accepts_generator_and_preserves_block_order(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producers = (
        MemfdDataBlock.create(
            b"first generated payload",
            handle_id="block:generated-first",
            content_schema="missipy.test.raw_bytes.v1",
            producer="component:producer",
            zone="workers",
            created_at="2026-12-01T00:00:00Z",
        ),
        MemfdDataBlock.create(
            b"second generated payload",
            handle_id="block:generated-second",
            content_schema="missipy.test.raw_bytes.v1",
            producer="component:producer",
            zone="workers",
            created_at="2026-12-01T00:00:00Z",
        ),
    )
    original_duplicate = MemfdDataBlock.duplicate
    duplicate_calls: list[MemfdDataBlock] = []

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    consumer: RouteGenerationMemfdConsumer | None = None
    try:
        consumer = RouteGenerationMemfdConsumer.acquire(
            manager=manager,
            route_id="route-a",
            generation=1,
            consumer_id="component:generated-lease",
            blocks=(block for block in producers),
        )

        assert duplicate_calls == list(producers)
        assert consumer.data_handles == tuple(block.handle for block in producers)
        assert tuple(block.handle.handle_id for block in consumer.blocks) == (
            "block:generated-first",
            "block:generated-second",
        )
        assert tuple(block.read_bytes() for block in consumer.blocks) == (
            b"first generated payload",
            b"second generated payload",
        )
        assert all(
            duplicate.fd != producer.fd
            for duplicate, producer in zip(consumer.blocks, producers, strict=True)
        )
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == [
            "component:generated-lease"
        ]

        consumer.close()
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        if consumer is not None and not consumer.closed:
            consumer.close()
        for producer in producers:
            producer.close()


def test_memfd_consumer_materializes_single_pass_iterable_before_lease(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producers = (_block("block:single-pass-first"), _block("block:single-pass-second"))
    events: list[str] = []
    iteration_count = 0
    original_acquire = RouteRuntimeManager.acquire_consumer
    original_duplicate = MemfdDataBlock.duplicate

    class SinglePassBlocks:
        def __iter__(self) -> Iterator[MemfdDataBlock]:
            nonlocal iteration_count
            iteration_count += 1
            events.append("iteration-start")
            yield producers[0]
            events.append("yielded-first")
            yield producers[1]
            events.append("yielded-second")
            events.append("iteration-complete")

    def track_acquire(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
        process_identity: RouteGenerationConsumerProcessIdentity | None = None,
    ) -> None:
        events.append("lease-acquire")
        original_acquire(
            runtime_manager,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
            process_identity=process_identity,
        )

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        events.append(f"duplicate:{block.handle.handle_id}")
        return original_duplicate(block)

    monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", track_acquire)
    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    consumer: RouteGenerationMemfdConsumer | None = None
    try:
        consumer = RouteGenerationMemfdConsumer.acquire(
            manager=manager,
            route_id="route-a",
            generation=1,
            consumer_id="component:single-pass-lease",
            blocks=SinglePassBlocks(),
        )

        assert iteration_count == 1
        assert events == [
            "iteration-start",
            "yielded-first",
            "yielded-second",
            "iteration-complete",
            "lease-acquire",
            "duplicate:block:single-pass-first",
            "duplicate:block:single-pass-second",
        ]
        assert consumer.data_handles == tuple(block.handle for block in producers)
        assert tuple(block.read_bytes() for block in consumer.blocks) == (
            b"payload for consumer",
            b"payload for consumer",
        )
        consumer.close()
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        if consumer is not None and not consumer.closed:
            consumer.close()
        for producer in producers:
            producer.close()


def test_memfd_consumer_rejects_repeated_block_from_generator_before_lease(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:repeated-generator-item")
    original_acquire = RouteRuntimeManager.acquire_consumer
    original_duplicate = MemfdDataBlock.duplicate
    acquire_calls: list[tuple[str, int, str]] = []
    duplicate_calls: list[MemfdDataBlock] = []

    def track_acquire(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ) -> None:
        acquire_calls.append((route_id, generation, consumer_id))
        original_acquire(
            runtime_manager,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", track_acquire)
    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(RouteGenerationMemfdConsumerError, match="unique"):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:repeated-generator-item",
                blocks=(block for block in (producer, producer)),
            )

        assert acquire_calls == []
        assert duplicate_calls == []
        assert producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", original_acquire)
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        producer.close()


def test_memfd_consumer_preserves_iterable_setup_error_before_lease(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:iterable-setup-error")
    original_acquire = RouteRuntimeManager.acquire_consumer
    original_duplicate = MemfdDataBlock.duplicate
    iteration_error = RuntimeError("injected iterable setup failure")
    acquire_calls: list[tuple[str, int, str]] = []
    duplicate_calls: list[MemfdDataBlock] = []

    class FailingIterable:
        def __iter__(self) -> Iterator[MemfdDataBlock]:
            raise iteration_error

    def track_acquire(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ) -> None:
        acquire_calls.append((route_id, generation, consumer_id))
        original_acquire(
            runtime_manager,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", track_acquire)
    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(RuntimeError, match="iterable setup failure") as raised:
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:iterable-setup-error",
                blocks=FailingIterable(),
            )

        assert raised.value is iteration_error
        assert acquire_calls == []
        assert duplicate_calls == []
        assert producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", original_acquire)
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        producer.close()


def test_memfd_consumer_preserves_base_exception_during_iterable_materialization(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:iterable-interruption")
    original_acquire = RouteRuntimeManager.acquire_consumer
    original_duplicate = MemfdDataBlock.duplicate
    iteration_error = KeyboardInterrupt("injected iterable interruption")
    acquire_calls: list[tuple[str, int, str]] = []
    duplicate_calls: list[MemfdDataBlock] = []

    def interrupted_blocks() -> Iterator[MemfdDataBlock]:
        yield producer
        raise iteration_error

    def track_acquire(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ) -> None:
        acquire_calls.append((route_id, generation, consumer_id))
        original_acquire(
            runtime_manager,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", track_acquire)
    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(KeyboardInterrupt, match="iterable interruption") as raised:
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:iterable-interruption",
                blocks=interrupted_blocks(),
            )

        assert raised.value is iteration_error
        assert acquire_calls == []
        assert duplicate_calls == []
        assert producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", original_acquire)
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        producer.close()


def test_memfd_consumer_rejects_non_memfd_handle_in_generator_before_lease(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    valid_producer = _block("block:valid-before-invalid")
    invalid_producer = _block("block:non-memfd-metadata")
    invalid_producer.handle = replace(invalid_producer.handle, storage="shm")
    original_acquire = RouteRuntimeManager.acquire_consumer
    original_duplicate = MemfdDataBlock.duplicate
    acquire_calls: list[tuple[str, int, str]] = []
    duplicate_calls: list[MemfdDataBlock] = []

    def track_acquire(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ) -> None:
        acquire_calls.append((route_id, generation, consumer_id))
        original_acquire(
            runtime_manager,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", track_acquire)
    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(RouteGenerationMemfdConsumerError, match="memfd DataHandles"):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:non-memfd-metadata",
                blocks=(block for block in (valid_producer, invalid_producer)),
            )

        assert acquire_calls == []
        assert duplicate_calls == []
        assert valid_producer.read_bytes() == b"payload for consumer"
        assert invalid_producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", original_acquire)
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        valid_producer.close()
        invalid_producer.close()


def test_memfd_consumer_rejects_distinct_blocks_with_same_handle_id_before_lease(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    first_producer = _block("block:shared-handle-id")
    second_producer = _block("block:shared-handle-id")
    original_acquire = RouteRuntimeManager.acquire_consumer
    original_duplicate = MemfdDataBlock.duplicate
    acquire_calls: list[tuple[str, int, str]] = []
    duplicate_calls: list[MemfdDataBlock] = []

    def track_acquire(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ) -> None:
        acquire_calls.append((route_id, generation, consumer_id))
        original_acquire(
            runtime_manager,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", track_acquire)
    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        assert first_producer is not second_producer
        assert first_producer.handle == second_producer.handle
        with pytest.raises(RouteGenerationMemfdConsumerError, match="unique"):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:distinct-duplicate-handles",
                blocks=(block for block in (first_producer, second_producer)),
            )

        assert acquire_calls == []
        assert duplicate_calls == []
        assert first_producer.read_bytes() == b"payload for consumer"
        assert second_producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", original_acquire)
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        first_producer.close()
        second_producer.close()


def test_memfd_consumer_rejects_non_data_handle_metadata_before_lease(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    valid_producer = _block("block:valid-before-invalid-handle")
    invalid_producer = _block("block:invalid-handle-type")
    original_handle = invalid_producer.handle
    original_acquire = RouteRuntimeManager.acquire_consumer
    original_duplicate = MemfdDataBlock.duplicate
    acquire_calls: list[tuple[str, int, str]] = []
    duplicate_calls: list[MemfdDataBlock] = []

    def track_acquire(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ) -> None:
        acquire_calls.append((route_id, generation, consumer_id))
        original_acquire(
            runtime_manager,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", track_acquire)
    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        invalid_producer.handle = object()
        with pytest.raises(RouteGenerationMemfdConsumerError, match="memfd DataHandles"):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:invalid-handle-type",
                blocks=(block for block in (valid_producer, invalid_producer)),
            )

        assert acquire_calls == []
        assert duplicate_calls == []
        assert valid_producer.read_bytes() == b"payload for consumer"
        invalid_producer.handle = original_handle
        assert invalid_producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        invalid_producer.handle = original_handle
        monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", original_acquire)
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        valid_producer.close()
        invalid_producer.close()




def test_memfd_consumer_rejects_non_block_items_before_lease(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    valid_producer = _block("block:valid-before-invalid-item")
    invalid_item = object()
    original_acquire = RouteRuntimeManager.acquire_consumer
    original_duplicate = MemfdDataBlock.duplicate
    acquire_calls: list[tuple[str, int, str]] = []
    duplicate_calls: list[MemfdDataBlock] = []

    def track_acquire(
        runtime_manager: RouteRuntimeManager,
        *,
        route_id: str,
        generation: int,
        consumer_id: str,
    ) -> None:
        acquire_calls.append((route_id, generation, consumer_id))
        original_acquire(
            runtime_manager,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
        )

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", track_acquire)
    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(RouteGenerationMemfdConsumerError, match="MemfdDataBlock"):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:invalid-block-item",
                blocks=cast(
                    Iterable[MemfdDataBlock],
                    (block for block in (valid_producer, invalid_item)),
                ),
            )

        assert acquire_calls == []
        assert duplicate_calls == []
        assert valid_producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(RouteRuntimeManager, "acquire_consumer", original_acquire)
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        valid_producer.close()

def test_memfd_consumer_rolls_back_partial_duplication_when_producer_is_closed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    valid_producer = _block("block:valid-before-closed")
    closed_producer = _block("block:already-closed")
    closed_producer.close()
    original_duplicate = MemfdDataBlock.duplicate
    duplicated: list[MemfdDataBlock] = []

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate = original_duplicate(block)
        duplicated.append(duplicate)
        return duplicate

    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(MemfdDataBlockError, match="data block is closed"):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:closed-producer-rollback",
                blocks=(block for block in (valid_producer, closed_producer)),
            )

        assert len(duplicated) == 1
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = duplicated[0].fd
        assert valid_producer.read_bytes() == b"payload for consumer"
        with pytest.raises(MemfdDataBlockError, match="closed"):
            _ = closed_producer.fd
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        valid_producer.close()
        closed_producer.close()


def test_memfd_consumer_does_not_release_preexisting_lease_for_duplicate_consumer_id(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:preexisting-consumer-lease")
    consumer_id = "component:already-active"
    manager.acquire_consumer(
        route_id="route-a",
        generation=1,
        consumer_id=consumer_id,
    )
    original_duplicate = MemfdDataBlock.duplicate
    duplicate_calls: list[MemfdDataBlock] = []

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(RouteGenerationLifecycleError):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id=consumer_id,
                blocks=(producer,),
            )

        assert duplicate_calls == []
        assert producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == [
            consumer_id
        ]
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        manager.release_consumer(
            route_id="route-a",
            generation=1,
            consumer_id=consumer_id,
        )
        producer.close()

def test_memfd_consumer_rejects_draining_generation_before_duplication(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:draining-generation")
    manager.mark_draining(route_id="route-a", generation=1)
    original_duplicate = MemfdDataBlock.duplicate
    duplicate_calls: list[MemfdDataBlock] = []

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(RouteGenerationLifecycleError, match="active generation"):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:late-draining-reader",
                blocks=(producer,),
            )

        assert duplicate_calls == []
        assert producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        producer.close()

def test_memfd_consumer_rejects_candidate_generation_before_duplication(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = RouteRuntimeManager.from_roots(
        controlfs_root=tmp_path / "controlfs",
        runtime_root=tmp_path / "runtime",
    )
    manager.materialize_generation(_decision())
    producer = _block("block:candidate-generation")
    original_duplicate = MemfdDataBlock.duplicate
    duplicate_calls: list[MemfdDataBlock] = []

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(RouteGenerationLifecycleError, match="active generation"):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:premature-candidate-reader",
                blocks=(producer,),
            )

        assert duplicate_calls == []
        assert producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        producer.close()

def test_memfd_consumer_rejects_invalid_consumer_id_before_duplication(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:invalid-consumer-id")
    original_duplicate = MemfdDataBlock.duplicate
    duplicate_calls: list[MemfdDataBlock] = []

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(RouteGenerationLifecycleError, match="invalid characters"):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="component:reader/invalid",
                blocks=(producer,),
            )

        assert duplicate_calls == []
        assert producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        producer.close()



def test_memfd_consumer_rejects_overlong_consumer_id_before_duplication(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:overlong-consumer-id")
    original_duplicate = MemfdDataBlock.duplicate
    duplicate_calls: list[MemfdDataBlock] = []

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(
            RouteGenerationLifecycleError,
            match="at most 128 characters",
        ):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="c" * 129,
                blocks=(producer,),
            )

        assert duplicate_calls == []
        assert producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        producer.close()


def test_memfd_consumer_rejects_empty_consumer_id_before_duplication(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _active_manager(tmp_path)
    producer = _block("block:empty-consumer-id")
    original_duplicate = MemfdDataBlock.duplicate
    duplicate_calls: list[MemfdDataBlock] = []

    def track_duplicate(block: MemfdDataBlock) -> MemfdDataBlock:
        duplicate_calls.append(block)
        return original_duplicate(block)

    monkeypatch.setattr(MemfdDataBlock, "duplicate", track_duplicate)
    try:
        with pytest.raises(
            RouteGenerationLifecycleError,
            match="non-empty identifier",
        ):
            RouteGenerationMemfdConsumer.acquire(
                manager=manager,
                route_id="route-a",
                generation=1,
                consumer_id="",
                blocks=(producer,),
            )

        assert duplicate_calls == []
        assert producer.read_bytes() == b"payload for consumer"
        assert manager.load_table("route-a").payload["generations"][0]["active_consumers"] == []
    finally:
        monkeypatch.setattr(MemfdDataBlock, "duplicate", original_duplicate)
        producer.close()
