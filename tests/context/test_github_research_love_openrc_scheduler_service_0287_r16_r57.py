from __future__ import annotations

import asyncio

import pytest

from context.github_research_love_openrc_scheduler_service_0287 import (
    GitHubResearchLoveOpenRcSchedulerService,
    GitHubResearchLoveOpenRcSchedulerServiceError,
    OpenRcSchedulerServiceSettings,
)


class Scheduler:
    def __init__(self) -> None:
        self._running = False
        self._finished = asyncio.Event()
        self.run_calls = 0
        self.shutdown_calls = 0
        self.context_interval: float | None = None

    @property
    def running(self) -> bool:
        return self._running

    def configure_context_interval(self, interval: float) -> None:
        self.context_interval = interval

    async def run(self) -> None:
        self.run_calls += 1
        self._running = True
        await self._finished.wait()
        self._running = False

    async def shutdown(self) -> None:
        self.shutdown_calls += 1
        self._finished.set()


class Runtime:
    def __init__(self) -> None:
        self.started = False
        self.stopped = False
        self._tick_counts = (0, 0, 0)

    @property
    def tick_counts(self) -> tuple[int, int, int]:
        return self._tick_counts

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.stopped = True


async def _wait_until_running(scheduler: Scheduler) -> None:
    for _ in range(128):
        if scheduler.running:
            return
        await asyncio.sleep(0)
    raise AssertionError("Scheduler did not start")


@pytest.mark.asyncio
async def test_service_owns_scheduler_lifecycle_without_a_second_tick_loop() -> None:
    stop = asyncio.Event()
    scheduler = Scheduler()
    runtime = Runtime()
    service = GitHubResearchLoveOpenRcSchedulerService(
        scheduler=scheduler,
        runtime=runtime,
        settings=OpenRcSchedulerServiceSettings(
            poll_interval_seconds=0.05,
            max_task_steps=10,
        ),
        clock=lambda: "2026-07-20T06:00:00Z",
    )
    assert service.settings.to_mapping()["max_admissions_per_cycle"] == 1

    service_task = asyncio.create_task(service.run(stop))
    await _wait_until_running(scheduler)
    runtime._tick_counts = (2, 1, 1)
    stop.set()
    receipt = await asyncio.wait_for(service_task, timeout=1)

    assert scheduler.run_calls == 1
    assert scheduler.shutdown_calls == 1
    assert scheduler.running is False
    assert scheduler.context_interval == 0.05
    assert receipt.tick_count == 2
    assert receipt.idle_tick_count == 1
    assert receipt.executed_tick_count == 1
    assert receipt.scheduler_task_joined is True
    assert receipt.boundaries["new_scheduler_created"] is False
    assert receipt.boundaries["scheduler_clock_drives_love_ticks"] is True
    assert receipt.boundaries["postgresql_remains_durable_authority"] is True


def test_service_settings_reject_multiple_cycle_admissions() -> None:
    with pytest.raises(
        GitHubResearchLoveOpenRcSchedulerServiceError,
        match="une seule admission",
    ):
        OpenRcSchedulerServiceSettings(max_admissions_per_cycle=2)


@pytest.mark.asyncio
async def test_service_refuses_scheduler_already_owned_elsewhere() -> None:
    stop = asyncio.Event()
    scheduler = Scheduler()
    scheduler._running = True
    service = GitHubResearchLoveOpenRcSchedulerService(
        scheduler=scheduler,
        runtime=Runtime(),
        settings=OpenRcSchedulerServiceSettings(),
    )

    with pytest.raises(
        GitHubResearchLoveOpenRcSchedulerServiceError,
        match="déjà actif",
    ):
        await service.run(stop)


@pytest.mark.asyncio
async def test_runtime_lifecycle_is_bracketed_by_main_service() -> None:
    stop = asyncio.Event()
    scheduler = Scheduler()
    runtime = Runtime()
    service = GitHubResearchLoveOpenRcSchedulerService(
        scheduler=scheduler,
        runtime=runtime,
        settings=OpenRcSchedulerServiceSettings(poll_interval_seconds=0.05),
    )

    service_task = asyncio.create_task(service.run(stop))
    await _wait_until_running(scheduler)
    stop.set()
    await asyncio.wait_for(service_task, timeout=1)

    assert runtime.started is True
    assert runtime.stopped is True
    assert scheduler.run_calls == 1
    assert scheduler.shutdown_calls == 1
