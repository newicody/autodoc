from __future__ import annotations

import asyncio
from typing import cast

import pytest

from context.autonomous_scheduler_openrc_service_0289 import (
    AutonomousSchedulerOpenRcService,
    build_autonomous_scheduler,
)
from kernel.scheduler import Scheduler


async def _wait_for_components_running(scheduler: Scheduler) -> None:
    """Wait until every registered component has attached its cellular inbox."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 10.0
    while loop.time() < deadline:
        states = {
            name: proxy.state.name
            for name, proxy in scheduler.registry.all().items()
        }
        failed = {
            name: proxy.last_error
            for name, proxy in scheduler.registry.all().items()
            if proxy.state.name == "ERROR"
        }
        if failed:
            raise AssertionError(f"components failed during startup: {failed}")
        if states and all(state == "RUNNING" for state in states.values()):
            return
        await asyncio.sleep(0.01)
    raise AssertionError(f"components did not become ready: {states}")


@pytest.mark.asyncio
async def test_autonomous_scheduler_starts_without_managed_services_and_stops_cleanly():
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
    assert receipt.scheduler_started and receipt.scheduler_stopped
    assert receipt.scheduler_task_joined and not receipt.running_after
    assert not receipt.managed_services_required
    assert not receipt.service_runtime_started
    assert scheduler.dispatcher is not None and scheduler.event_bus is not None
    assert receipt.boundaries["git_exchange_artifact_watcher_owned"] is False


@pytest.mark.asyncio
async def test_autonomous_scheduler_service_rejects_noncanonical_scheduler():
    service = AutonomousSchedulerOpenRcService(scheduler=cast(Scheduler, object()))
    with pytest.raises(TypeError, match="Scheduler canonique"):
        await service.run(asyncio.Event())


@pytest.mark.asyncio
async def test_autonomous_scheduler_registers_hardware_and_ebpf_as_components():
    scheduler = build_autonomous_scheduler()
    components = scheduler.registry.all()
    assert set(components) == {
        "component:kernel-telemetry",
        "component:linux-hardware-collector",
        "component:laboratory-mechanical-analytical",
        "component:laboratory-physics",
        "component:laboratory-technical-drawing",
        "component:laboratory-mathematics",
        "component:laboratory-rendering-production",
        "component:laboratory-drawing",
        "component:laboratory-video",
        "component:laboratory-schematics",
        "component:laboratory-music",
    }
    assert all(type(proxy).__name__ == "ComponentProxy" for proxy in components.values())
    assert not hasattr(scheduler, "hardware_collector")

    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    task = asyncio.create_task(service.run(stop_event))
    try:
        await _wait_for_components_running(scheduler)
        history = None
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 3.0
        while loop.time() < deadline:
            try:
                payload = await scheduler.request_cell(
                    "component:linux-hardware-collector",
                    {
                        "kind": "hardware.history.request",
                        "limit": 1,
                        "pending_only": True,
                        "order": "newest",
                        "max_bytes": 65_536,
                    },
                    timeout=0.75,
                )
            except TimeoutError:
                await asyncio.sleep(0.01)
                continue
            if payload.get("ok") and payload.get("selected_count", 0):
                history = payload
                break
            await asyncio.sleep(0.01)

        assert history is not None, "hardware collector did not retain a sample"
        assert history["selected_count"] == 1
        samples = history["samples"]
        assert len(samples) == 1
        metric_names = {metric["metric"] for metric in samples[0]["metrics"]}
        assert {"cpu.logical_count", "memory.total"} <= metric_names
        assert history["pending_count"] >= 1
    finally:
        stop_event.set()
        await asyncio.wait_for(task, timeout=3)
    assert not scheduler.running


@pytest.mark.asyncio
async def test_configured_laboratory_answers_through_the_canonical_cell_bus():
    scheduler = build_autonomous_scheduler()
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    task = asyncio.create_task(service.run(stop_event))
    try:
        await _wait_for_components_running(scheduler)
        response = await scheduler.request_cell(
            "component:laboratory-mathematics",
            {"kind": "laboratory.context.request"},
            timeout=1.5,
        )
        assert response["ok"] is True
        assert response["context"]["laboratory_ref"] == "laboratory:mathematics"
    finally:
        stop_event.set()
        await asyncio.wait_for(task, timeout=3)



@pytest.mark.asyncio
async def test_git_exchange_is_registered_as_a_scheduler_component():
    from context.git_exchange_component_0289 import GitExchangeComponent

    scheduler = build_autonomous_scheduler(
        git_exchange_repository="newicody/projects",
        git_exchange_branch="master",
        git_exchange_interval_seconds=12.0,
    )
    proxy = scheduler.registry.get("component:git-exchange")
    assert proxy is not None
    assert type(proxy).__name__ == "ComponentProxy"
    assert proxy.name == GitExchangeComponent.name
    context = await proxy.context()
    assert context["component"]["schema"] == "missipy.git_exchange_component_context.v1"
    assert context["component"]["interval_seconds"] == 12.0



def test_github_webhook_ingress_requires_postgresql_and_git_exchange() -> None:
    with pytest.raises(ValueError, match="PostgreSQL authority component"):
        build_autonomous_scheduler(
            git_exchange_repository="newicody/projects",
            git_exchange_branch="master",
            git_exchange_webhook_port=8765,
            git_exchange_webhook_secret="test-secret",
        )


def test_github_webhook_ingress_requires_port_and_secret_together() -> None:
    with pytest.raises(ValueError, match="fournis ensemble"):
        build_autonomous_scheduler(
            git_exchange_repository="newicody/projects",
            git_exchange_branch="master",
            git_exchange_webhook_port=8765,
        )



def test_project_v2_control_requires_an_explicit_status_strategy_map() -> None:
    with pytest.raises(ValueError, match="configured together"):
        build_autonomous_scheduler(
            git_exchange_repository="newicody/projects",
            git_exchange_branch="master",
            git_exchange_project_v2_id="PVT_control",
        )
