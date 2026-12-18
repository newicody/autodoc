"""Process-local binding between route-generation references and memfd blocks.

This is a consumer-side lifetime adapter, not a manager or transport. It
registers one generation reference, duplicates the supplied producer blocks,
and closes those duplicates before releasing the logical generation reference.
The DataHandle metadata can accompany an Event; the descriptors themselves
remain explicit in-process objects. Releasing the last reference to a draining
generation lets RouteRuntimeManager close its lease and clean the route files.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Self

from contracts.data_handle import DataHandle
from runtime.memfd_data_block import MemfdDataBlock
from runtime.route_generation_lifecycle import validate_route_generation_consumer_id
from runtime.route_generation_process_identity import (
    RouteGenerationProcessIdentityError,
    capture_route_generation_consumer_process_identity,
)
from runtime.route_runtime_manager import RouteRuntimeManager


class RouteGenerationMemfdConsumerError(RuntimeError):
    """Invalid or failed process-local route/memfd consumer binding."""


@dataclass(slots=True)
class RouteGenerationMemfdConsumer:
    """One consumer's duplicated memfd references for one route generation."""

    manager: RouteRuntimeManager
    route_id: str
    generation: int
    consumer_id: str
    _blocks: tuple[MemfdDataBlock, ...]
    _released: bool = False
    _descriptors_closed: bool = False

    @classmethod
    def acquire(
        cls,
        *,
        manager: RouteRuntimeManager,
        route_id: str,
        generation: int,
        consumer_id: str,
        blocks: Iterable[MemfdDataBlock],
    ) -> RouteGenerationMemfdConsumer:
        """Acquire the generation first, then duplicate every supplied block."""
        producers = tuple(blocks)
        if not producers:
            raise RouteGenerationMemfdConsumerError("at least one memfd block is required")
        if any(not isinstance(block, MemfdDataBlock) for block in producers):
            raise RouteGenerationMemfdConsumerError(
                "all consumer items must be MemfdDataBlock instances"
            )
        handles = tuple(block.handle for block in producers)
        if any(not isinstance(handle, DataHandle) or handle.storage != "memfd" for handle in handles):
            raise RouteGenerationMemfdConsumerError("all blocks must expose memfd DataHandles")
        handle_ids = tuple(handle.handle_id for handle in handles)
        if len(handle_ids) != len(set(handle_ids)):
            raise RouteGenerationMemfdConsumerError("memfd handle ids must be unique within one consumer lease")

        validate_route_generation_consumer_id(consumer_id)
        try:
            process_identity = capture_route_generation_consumer_process_identity(
                consumer_id
            )
        except RouteGenerationProcessIdentityError as exc:
            raise RouteGenerationMemfdConsumerError(
                "could not capture the consumer process identity"
            ) from exc
        manager.acquire_consumer(
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
            process_identity=process_identity,
        )
        duplicated: list[MemfdDataBlock] = []
        try:
            for block in producers:
                duplicated.append(block.duplicate())
        except BaseException as primary_error:
            for duplicate in duplicated:
                try:
                    duplicate.close()
                except BaseException as cleanup_error:  # noqa: BLE001 - preserve duplication failure
                    primary_error.add_note(
                        f"memfd duplicate rollback cleanup also failed: {cleanup_error!r}"
                    )
            try:
                manager.release_consumer(
                    route_id=route_id,
                    generation=generation,
                    consumer_id=consumer_id,
                )
            except BaseException as cleanup_error:  # noqa: BLE001 - preserve duplication failure
                recovery = cls(
                    manager=manager,
                    route_id=route_id,
                    generation=generation,
                    consumer_id=consumer_id,
                    _blocks=(),
                    _descriptors_closed=True,
                )
                primary_error.__dict__["_route_generation_memfd_recovery"] = recovery
                primary_error.add_note(
                    "generation reference rollback also failed; "
                    "recover it with RouteGenerationMemfdConsumer.recovery_from(error)"
                )
                primary_error.add_note(
                    f"generation reference rollback also failed: {cleanup_error!r}"
                )
            raise
        return cls(
            manager=manager,
            route_id=route_id,
            generation=generation,
            consumer_id=consumer_id,
            _blocks=tuple(duplicated),
        )

    @classmethod
    def recovery_from(
        cls,
        error: BaseException,
    ) -> RouteGenerationMemfdConsumer | None:
        """Return the pending lease attached after a failed acquisition rollback."""
        recovery = getattr(error, "_route_generation_memfd_recovery", None)
        if isinstance(recovery, cls):
            return recovery
        return None

    @property
    def blocks(self) -> tuple[MemfdDataBlock, ...]:
        """Return this consumer's independently owned descriptor references."""
        if self._released:
            raise RouteGenerationMemfdConsumerError("consumer lease has been released")
        return self._blocks

    @property
    def data_handles(self) -> tuple[DataHandle, ...]:
        """Return compact metadata suitable for Event.data_handles."""
        return tuple(block.handle for block in self.blocks)

    @property
    def closed(self) -> bool:
        return self._released

    def close(self) -> None:
        """Close owned FDs once, then release and reconcile the generation reference.

        When this is the last consumer of a draining generation, the manager
        closes its lease, marks the generation closed and removes its runtime
        route directory.
        """
        if self._released:
            return
        close_errors: list[BaseException] = []
        if not self._descriptors_closed:
            blocks = self._blocks
            self._blocks = ()
            self._descriptors_closed = True
            for block in blocks:
                try:
                    block.close()
                except BaseException as exc:  # noqa: BLE001 - close every owned FD before releasing the lease
                    close_errors.append(exc)
        try:
            self.manager.release_consumer(
                route_id=self.route_id,
                generation=self.generation,
                consumer_id=self.consumer_id,
            )
        except BaseException as release_error:
            for close_error in close_errors:
                release_error.add_note(
                    f"memfd descriptor close also failed: {close_error!r}"
                )
            raise
        self._released = True
        if close_errors:
            raise RouteGenerationMemfdConsumerError(
                f"one or more memfd descriptors reported close failures ({len(close_errors)})"
            ) from BaseExceptionGroup("memfd descriptor close failures", close_errors)

    def __enter__(self) -> Self:
        if self._released:
            raise RouteGenerationMemfdConsumerError("consumer lease has been released")
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            self.close()
        except BaseException as cleanup_error:
            if exc is None:
                raise
            exc.add_note(f"route-generation memfd consumer cleanup also failed: {cleanup_error!r}")