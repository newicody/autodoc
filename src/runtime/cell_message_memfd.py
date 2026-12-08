"""Process-local attachment of memfd blocks referenced by a cellular Event.

The EventBus transports compact DataHandle references and makes per-recipient
process-local block duplicates available to the receiving component. This
adapter validates those references and duplicates each descriptor again so
the consumer owns an independent lifetime. It is not a registry, bus, or
inter-process descriptor transport.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Self

from contracts.data_handle import DataHandle
from contracts.event import Event, EventType
from runtime.memfd_data_block import MemfdDataBlock


class CellMessageMemfdConsumerError(RuntimeError):
    """Invalid or failed process-local cellular memfd attachment."""


@dataclass(slots=True)
class CellMessageMemfdConsumer:
    """One receiver's independently owned descriptors for a CELL_MESSAGE."""

    event_id: str
    consumer_id: str
    _blocks: tuple[MemfdDataBlock, ...]
    _closed: bool = False

    @classmethod
    def acquire(
        cls,
        *,
        event: Event,
        consumer_id: str,
        blocks: Iterable[MemfdDataBlock],
    ) -> CellMessageMemfdConsumer:
        """Validate the event references, then duplicate the matching blocks.

        The caller supplies block objects obtained from its existing
        process-local composition. The adapter deliberately does not discover
        blocks by URI, create a registry, or reopen a DataHandle.
        """
        if not isinstance(event, Event) or event.type is not EventType.CELL_MESSAGE:
            raise CellMessageMemfdConsumerError("a CELL_MESSAGE Event is required")
        if not isinstance(consumer_id, str) or not consumer_id.strip():
            raise CellMessageMemfdConsumerError("consumer_id must be non-empty")

        expected = tuple(event.data_handles)
        supplied = tuple(blocks)
        if not expected:
            raise CellMessageMemfdConsumerError("CELL_MESSAGE has no DataHandle references")
        if len(expected) != len(supplied):
            raise CellMessageMemfdConsumerError(
                "the supplied memfd blocks must match every Event.data_handles reference"
            )
        if any(not isinstance(handle, DataHandle) or handle.storage != "memfd" for handle in expected):
            raise CellMessageMemfdConsumerError("all Event.data_handles must reference memfd storage")
        if any(not isinstance(block, MemfdDataBlock) for block in supplied):
            raise CellMessageMemfdConsumerError("all supplied blocks must be MemfdDataBlock instances")

        expected_by_id = {handle.handle_id: handle for handle in expected}
        supplied_by_id = {block.handle.handle_id: block for block in supplied}
        if len(expected_by_id) != len(expected) or len(supplied_by_id) != len(supplied):
            raise CellMessageMemfdConsumerError("memfd handle ids must be unique")
        if expected_by_id != {key: block.handle for key, block in supplied_by_id.items()}:
            raise CellMessageMemfdConsumerError(
                "supplied memfd blocks do not match the Event.data_handles references"
            )

        duplicated: list[MemfdDataBlock] = []
        try:
            for handle in expected:
                duplicated.append(supplied_by_id[handle.handle_id].duplicate())
        except Exception as primary_error:
            failed_cleanup: list[MemfdDataBlock] = []
            for block in duplicated:
                try:
                    block.close()
                except Exception as cleanup_error:  # noqa: BLE001 - rollback must continue after any close failure
                    failed_cleanup.append(block)
                    primary_error.add_note(
                        f"memfd rollback cleanup also failed: {cleanup_error!r}"
                    )
            if failed_cleanup:
                # No consumer instance is returned on acquisition failure.
                # Attach ownership to the primary exception so its caller can
                # retry closing these descriptors without a global registry.
                primary_error.__dict__["_missipy_pending_memfd_blocks"] = tuple(
                    failed_cleanup
                )
            raise

        return cls(
            event_id=event.id,
            consumer_id=consumer_id,
            _blocks=tuple(duplicated),
        )

    @property
    def blocks(self) -> tuple[MemfdDataBlock, ...]:
        """Return the receiver-owned descriptor references."""
        if self._closed:
            raise CellMessageMemfdConsumerError("cellular memfd consumer is closed")
        return self._blocks

    @property
    def data_handles(self) -> tuple[DataHandle, ...]:
        """Return the compact references associated with this delivery."""
        return tuple(block.handle for block in self.blocks)

    @property
    def closed(self) -> bool:
        return self._closed

    def close(self) -> None:
        """Close all receiver-owned descriptors; producer descriptors stay open."""
        if self._closed:
            return
        errors: list[Exception] = []
        failed_blocks: list[MemfdDataBlock] = []
        for block in self._blocks:
            try:
                block.close()
            except Exception as exc:  # noqa: BLE001 - retain failed descriptors for retry
                errors.append(exc)
                failed_blocks.append(block)
        if errors:
            # Successful closes are no longer owned; only failed descriptors
            # remain available for a subsequent close() attempt.
            self._blocks = tuple(failed_blocks)
            cleanup_errors = ExceptionGroup(
                "received memfd descriptor cleanup failures",
                errors,
            )
            raise CellMessageMemfdConsumerError(
                f"could not close every received memfd descriptor ({len(errors)} failure(s))"
            ) from cleanup_errors
        self._blocks = ()
        self._closed = True

    def __enter__(self) -> Self:
        if self._closed:
            raise CellMessageMemfdConsumerError("cellular memfd consumer is closed")
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc is None:
            self.close()
            return
        try:
            self.close()
        except Exception as cleanup_error:  # noqa: BLE001 - preserve the body exception
            exc.add_note(
                f"cellular memfd consumer context cleanup also failed: {cleanup_error!r}"
            )
