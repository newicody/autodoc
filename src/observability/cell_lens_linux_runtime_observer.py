from __future__ import annotations

import asyncio
from collections.abc import Mapping
from contextlib import suppress
from typing import Protocol

from contracts.cell import CellState
from contracts.event import Event, EventType
from observability.linux_hardware_collector import LinuxHardwareCollector
from observability.linux_process_collector import LinuxProcessCollector


class _EventBusObserverPort(Protocol):
    def subscribe(self, event_type: EventType | None = None) -> asyncio.Queue[Event]: ...

    def unsubscribe(
        self,
        queue: asyncio.Queue[Event],
        event_type: EventType | None = None,
    ) -> None: ...

    async def publish(self, event: Event) -> None: ...


class CellLensLinuxRuntimeObserver:
    """Publish read-only host/process cells on startup and real cellular activity.

    The observer is application-runtime owned. It does not create a timer,
    poll while idle, control processes, or infer Scheduler capacity from host
    utilization. Its own hardware/process messages never trigger another scan.
    """

    def __init__(
        self,
        event_bus: _EventBusObserverPort,
        *,
        hardware_collector: LinuxHardwareCollector | None = None,
        process_collector: LinuxProcessCollector | None = None,
    ) -> None:
        self._event_bus = event_bus
        self._hardware = hardware_collector or LinuxHardwareCollector()
        self._processes = process_collector or LinuxProcessCollector()
        self._queue: asyncio.Queue[Event] | None = None
        self._task: asyncio.Task[None] | None = None
        self._snapshot_count = 0
        self._published_cell_count = 0
        self._errors: list[str] = []

    @property
    def snapshot_count(self) -> int:
        return self._snapshot_count

    @property
    def published_cell_count(self) -> int:
        return self._published_cell_count

    @property
    def errors(self) -> tuple[str, ...]:
        return tuple(self._errors)

    async def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        self._queue = self._event_bus.subscribe(EventType.CELL_MESSAGE)
        self._task = asyncio.create_task(
            self._consume(),
            name="missipy-cell-lens-linux-runtime-observer",
        )
        await self._publish_snapshot()

    async def stop(self) -> None:
        task = self._task
        if task is None:
            return
        queue = self._queue
        if queue is not None:
            self._event_bus.unsubscribe(queue, EventType.CELL_MESSAGE)
            await queue.join()
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        self._task = None
        self._queue = None

    async def _consume(self) -> None:
        queue = self._queue
        if queue is None:
            raise RuntimeError("runtime observer queue is not initialized")
        while True:
            event = await queue.get()
            try:
                if self._is_observer_output(event) or not self._is_component_state(event):
                    continue
                await self._publish_snapshot()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 — isolate observer failures from the EventBus consumer.
                self._errors.append(f"{type(exc).__name__}: {exc}")
            finally:
                queue.task_done()

    @staticmethod
    def _is_component_state(event: Event) -> bool:
        payload = event.payload
        if isinstance(payload, CellState):
            source_class = payload.source_class
            activity = payload.activity
        elif isinstance(payload, Mapping):
            if payload.get("schema") != "missipy.cell_state.v1":
                return False
            source_class = str(payload.get("source_class", ""))
            activity = payload.get("activity", {})
            if not isinstance(activity, Mapping):
                activity = {}
        else:
            return False

        if source_class in {
            "process", "hardware", "scheduler", "scheduler-handler", "persistence"
        }:
            return False
        # Sample host/process usage once after an operation, not both when it
        # starts and when it completes. The operation's own cells remain live.
        return not (
            source_class in {"openvino", "inference", "qdrant"}
            and activity.get("status") == "running"
        )

    @staticmethod
    def _is_observer_output(event: Event) -> bool:
        if event.type is not EventType.CELL_MESSAGE:
            return False
        if event.source.startswith(("process:", "resource:")):
            return True
        payload = event.payload
        if isinstance(payload, CellState):
            return payload.source_class in {"process", "hardware"}
        if isinstance(payload, dict):
            return payload.get("source_class") in {"process", "hardware"}
        return False

    async def _publish_snapshot(self) -> None:
        try:
            process_states = await asyncio.to_thread(self._processes.collect)
        except Exception as exc:  # noqa: BLE001 — collector failures must not stop the other collector.
            process_states = ()
            self._errors.append(f"process collection {type(exc).__name__}: {exc}")
        try:
            await asyncio.to_thread(self._hardware.collect)
            hardware_states = self._hardware.to_cell_states()
        except Exception as exc:  # noqa: BLE001 — collector failures must not stop publication.
            hardware_states = ()
            self._errors.append(f"hardware collection {type(exc).__name__}: {exc}")
        states = (*process_states, *hardware_states)
        for state in states:
            await self._event_bus.publish(
                Event(
                    type=EventType.CELL_MESSAGE,
                    source=state.component_id,
                    dest="*",
                    payload=state,
                )
            )
            self._published_cell_count += 1
        self._snapshot_count += 1


__all__ = ("CellLensLinuxRuntimeObserver",)
