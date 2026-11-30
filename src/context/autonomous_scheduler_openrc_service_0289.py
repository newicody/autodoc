"""Autonomous OpenRC lifecycle for the MissiPy Scheduler core.

The Scheduler starts without constructing or waiting for managed services.
This core-only mode is intended for process/lifecycle validation; managed
services are not fabricated and no task execution runtime is implied.
"""
from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from observability.git_operational_report_publisher import GitOperationalReportPublisher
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


def build_autonomous_scheduler(
    *, environment: Mapping[str, str] | None = None,
) -> Scheduler:
    """Build the canonical core and optionally wire its existing Git publisher.

    Git publication is opt-in and uses the deployment's existing worktree,
    remote, branch and credentials. It does not create another Git checkout.
    """
    env = os.environ if environment is None else environment
    enabled = str(env.get("AUTODOC_OPERATIONAL_REPORT_GIT_ENABLED", "false")).strip().lower()
    publisher = None
    if enabled in {"1", "true", "yes", "on"}:
        repository = Path(
            env.get("AUTODOC_OPERATIONAL_REPORT_GIT_REPOSITORY", str(Path.cwd()))
        )
        publisher = GitOperationalReportPublisher(
            repository,
            branch=env.get("AUTODOC_OPERATIONAL_REPORT_GIT_BRANCH", "docs/unification-027x"),
            remote=env.get("AUTODOC_OPERATIONAL_REPORT_GIT_REMOTE", "origin"),
            relative_path=env.get(
                "AUTODOC_OPERATIONAL_REPORT_GIT_PATH",
                "autodoc/operational/server-report.json",
            ),
        )
    interval = float(env.get("AUTODOC_OPERATIONAL_INTERVAL_SECONDS", "300"))
    cell_interval = float(env.get("AUTODOC_CELL_PRODUCER_INTERVAL_SECONDS", "5"))
    event_bus = EventBus()
    dispatcher = Dispatcher(event_bus)
    return Scheduler(
        queue=PriorityQueue(),
        dispatcher=dispatcher,
        event_bus=event_bus,
        registry=Registry(),
        operational_interval=interval,
        cell_producer_interval=cell_interval,
        hardware_collector=LinuxHardwareCollector(),
        operational_publisher=publisher,
    )


@dataclass(slots=True)
class AutonomousSchedulerOpenRcService:
    scheduler: Scheduler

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

            stop_task = asyncio.create_task(stop_event.wait())
            done, _pending = await asyncio.wait(
                (scheduler_task, stop_task),
                return_when=asyncio.FIRST_COMPLETED,
            )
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
                "operational_report_git_publication_optional": True,
            }),
        )
