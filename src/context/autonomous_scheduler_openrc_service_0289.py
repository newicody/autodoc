"""Autonomous OpenRC lifecycle for the MissiPy Scheduler core.

The Scheduler starts without constructing or waiting for managed services.
This core-only mode is intended for process/lifecycle validation; managed
services are not fabricated and no task execution runtime is implied.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from observability.linux_hardware_collector import LinuxHardwareCollector

SCHEDULER_CORE_SERVICE_REF = "service:missipy-scheduler-core"
SCHEDULER_CORE_ACTOR_REF = "actor:openrc-scheduler-core"
SCHEDULER_CORE_CAUSE_REF = "cause:openrc-scheduler-core-lifecycle"


class AutonomousSchedulerServiceError(RuntimeError):
    """The autonomous Scheduler process could not start or stop cleanly."""


@dataclass(frozen=True, slots=True)
class AutonomousSchedulerReceipt:
    status: str
    scheduler_started: bool
    scheduler_stopped: bool
    scheduler_task_joined: bool
    running_after: bool
    managed_services_required: bool
    service_runtime_started: bool
    boundaries: Mapping[str, bool]

    def to_mapping(self) -> Mapping[str, object]:
        return MappingProxyType({
            "status": self.status,
            "service_ref": SCHEDULER_CORE_SERVICE_REF,
            "scheduler_ref": "scheduler:main",
            "scheduler_started": self.scheduler_started,
            "scheduler_stopped": self.scheduler_stopped,
            "scheduler_task_joined": self.scheduler_task_joined,
            "running_after": self.running_after,
            "managed_services_required": self.managed_services_required,
            "service_runtime_started": self.service_runtime_started,
            "boundaries": dict(self.boundaries),
        })


def build_autonomous_scheduler() -> Scheduler:
    """Build the canonical core without background polling or Git publication."""
    event_bus = EventBus()
    dispatcher = Dispatcher(event_bus)
    return Scheduler(
        queue=PriorityQueue(),
        dispatcher=dispatcher,
        event_bus=event_bus,
        registry=Registry(),
        hardware_collector=LinuxHardwareCollector(),
    )


@dataclass(slots=True)
class AutonomousSchedulerOpenRcService:
    scheduler: Scheduler
    artifact_watcher: object | None = None

    async def run(self, stop_event: asyncio.Event) -> AutonomousSchedulerReceipt:
        if not isinstance(self.scheduler, Scheduler):
            raise TypeError("scheduler doit être le Scheduler canonique")
        if not isinstance(stop_event, asyncio.Event):
            raise TypeError("stop_event doit être asyncio.Event")
        if self.scheduler.running:
            raise AutonomousSchedulerServiceError("le Scheduler est déjà actif")

        scheduler_task = asyncio.create_task(
            self.scheduler.run(), name="missipy-autonomous-scheduler"
        )
        started = False
        stopped = False
        joined = False
        watcher_task: asyncio.Task[None] | None = None
        try:
            for _ in range(256):
                if self.scheduler.running:
                    started = True
                    break
                if scheduler_task.done():
                    await scheduler_task
                await asyncio.sleep(0)
            if not started:
                raise AutonomousSchedulerServiceError(
                    "le Scheduler canonique ne devient pas actif"
                )

            if self.artifact_watcher is not None:
                run_watcher = getattr(self.artifact_watcher, "run", None)
                if not callable(run_watcher):
                    raise TypeError("artifact_watcher must expose async run(stop_event)")
                watcher_task = asyncio.create_task(
                    run_watcher(stop_event), name="missipy-git-exchange-artifact-watcher"
                )
            stop_task = asyncio.create_task(stop_event.wait())
            wait_tasks = [scheduler_task, stop_task]
            if watcher_task is not None:
                wait_tasks.append(watcher_task)
            done, _pending = await asyncio.wait(wait_tasks, return_when=asyncio.FIRST_COMPLETED)
            if watcher_task is not None and watcher_task in done and not stop_event.is_set():
                await watcher_task
                raise AutonomousSchedulerServiceError("Git exchange artifact watcher stopped unexpectedly")
            if scheduler_task in done and not stop_event.is_set():
                await scheduler_task
                raise AutonomousSchedulerServiceError(
                    "Scheduler.run() s'est terminé sans demande d'arrêt"
                )
            stop_task.cancel()
            try:
                await stop_task
            except asyncio.CancelledError:
                pass
        finally:
            if watcher_task is not None and not watcher_task.done():
                watcher_task.cancel()
                try:
                    await watcher_task
                except asyncio.CancelledError:
                    pass
            if self.scheduler.running:
                await self.scheduler.shutdown()
                stopped = True
            await scheduler_task
            joined = True

        if self.scheduler.running:
            raise AutonomousSchedulerServiceError(
                "le Scheduler reste actif après son arrêt"
            )
        return AutonomousSchedulerReceipt(
            status="stopped",
            scheduler_started=started,
            scheduler_stopped=stopped,
            scheduler_task_joined=joined,
            running_after=self.scheduler.running,
            managed_services_required=False,
            service_runtime_started=False,
            boundaries=MappingProxyType({
                "openrc_owns_process": True,
                "canonical_scheduler_reused": True,
                "new_scheduler_created_by_runtime": False,
                "managed_services_loaded": False,
                "managed_service_runtime_required": False,
                "dispatcher_is_scheduler_owned": True,
                "event_bus_is_scheduler_owned": True,
                "postgresql_authority_replaced": False,
                "qdrant_or_openvino_required_for_core_start": False,
                "background_operational_polling": False,
                "background_cell_polling": False,
                "git_exchange_artifact_watcher_enabled": self.artifact_watcher is not None,
            }),
        )
