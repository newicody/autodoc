from __future__ import annotations

import asyncio

import pytest

from context.autonomous_scheduler_openrc_service_0289 import (
    AutonomousSchedulerOpenRcService,
    build_autonomous_scheduler,
)


@pytest.mark.asyncio
async def test_autonomous_scheduler_starts_without_managed_services_and_stops_cleanly() -> None:
    scheduler = build_autonomous_scheduler()
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    service_task = asyncio.create_task(service.run(stop_event))

    for _ in range(256):
        if scheduler.running:
            break
        await asyncio.sleep(0)
    assert scheduler.running

    stop_event.set()
    receipt = await asyncio.wait_for(service_task, timeout=2)

    assert receipt.scheduler_started
    assert receipt.scheduler_stopped
    assert receipt.scheduler_task_joined
    assert not receipt.running_after
    assert not receipt.managed_services_required
    assert not receipt.service_runtime_started
    assert scheduler.dispatcher is not None
    assert scheduler.event_bus is not None


@pytest.mark.asyncio
async def test_autonomous_scheduler_service_rejects_noncanonical_scheduler() -> None:
    service = AutonomousSchedulerOpenRcService(scheduler=object())  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="Scheduler canonique"):
        await service.run(asyncio.Event())


def test_autonomous_scheduler_can_wire_existing_git_report_publisher(tmp_path) -> None:
    from observability.git_operational_report_publisher import GitOperationalReportPublisher

    scheduler = build_autonomous_scheduler(environment={
        "AUTODOC_OPERATIONAL_REPORT_GIT_ENABLED": "true",
        "AUTODOC_OPERATIONAL_REPORT_GIT_REPOSITORY": str(tmp_path),
        "AUTODOC_OPERATIONAL_REPORT_GIT_BRANCH": "docs/unification-027x",
        "AUTODOC_OPERATIONAL_REPORT_GIT_REMOTE": "origin",
        "AUTODOC_OPERATIONAL_REPORT_GIT_PATH": "autodoc/operational/server-report.json",
        "AUTODOC_OPERATIONAL_INTERVAL_SECONDS": "300",
        "AUTODOC_CELL_PRODUCER_INTERVAL_SECONDS": "5",
    })

    assert isinstance(scheduler.operational_publisher, GitOperationalReportPublisher)
    assert scheduler.operational_interval == 300
    assert scheduler.cell_producer_interval == 5
