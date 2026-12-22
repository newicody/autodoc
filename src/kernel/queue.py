from __future__ import annotations

import asyncio
import itertools
from collections.abc import Iterator

from contracts.event import Event
from runtime.memfd_data_block import MemfdDataBlock


class PriorityQueue:
    """File de priorité déterministe.

    Deux événements de même priorité gardent leur ordre d'insertion grâce au
    compteur monotone interne.
    """

    def __init__(self) -> None:
        self._seq: Iterator[int] = itertools.count()
        self._queue: asyncio.PriorityQueue[
            tuple[int, int, Event, tuple[MemfdDataBlock, ...]]
        ] = asyncio.PriorityQueue()

    async def put(
        self,
        priority: int,
        event: Event,
        *,
        data_blocks: tuple[MemfdDataBlock, ...] = (),
    ) -> None:
        """Queue an event and retain its process-local data-block attachments."""
        await self._queue.put((priority, next(self._seq), event, tuple(data_blocks)))

    async def get(self) -> tuple[int, Event]:
        """Get an event while preserving the legacy queue API."""
        priority, _seq, event, data_blocks = await self._queue.get()
        if data_blocks:
            self._queue.task_done()
            errors: list[Exception] = []
            for block in data_blocks:
                try:
                    block.close()
                except Exception as exc:  # noqa: BLE001 - close every queued descriptor
                    errors.append(exc)
            error = RuntimeError(
                "get_with_data() is required when a queued event owns memfd attachments"
            )
            if errors:
                error.add_note(
                    f"{len(errors)} queued memfd descriptor(s) also failed to close"
                )
            raise error
        return priority, event

    async def get_with_data(
        self,
    ) -> tuple[int, Event, tuple[MemfdDataBlock, ...]]:
        """Get an admitted event together with its memfd attachments."""
        priority, _seq, event, data_blocks = await self._queue.get()
        return priority, event, data_blocks

    def task_done(self) -> None:
        self._queue.task_done()

    def qsize(self) -> int:
        """Nombre courant d'événements en attente."""

        return self._queue.qsize()

    async def join(self) -> None:
        await self._queue.join()
