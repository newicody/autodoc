from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import Any, cast

import pytest

from context.application_configuration_0293 import load_application_configuration
from context.autonomous_scheduler_openrc_service_0289 import (
    AutonomousSchedulerOpenRcService,
    build_autonomous_scheduler,
)
from context.love_postgresql_authority_binding_0287 import (
    LovePostgreSqlAuthorityBinding,
)
from context.love_postgresql_authority_component_0287 import (
    LovePostgreSqlAuthorityComponent,
)
from contracts.component_hierarchy import ComponentResourceBudget
from context.specialist_station_component import SPECIALIST_STATION_COMPONENT_REF
from kernel.scheduler import Scheduler
from runtime.controlproxy_scheduler_handler import (
    ControlProxySchedulerRouteRequestHandler,
)


def _build_scheduler(**kwargs: Any) -> Scheduler:
    return build_autonomous_scheduler(
        application_configuration=load_application_configuration(),
        **kwargs,
    )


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
    scheduler = _build_scheduler()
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
    assert scheduler.context_interval == 1.0
    route_handler = scheduler._scheduler_route_request_handler._delegate.route_request_handler
    assert str(route_handler.keywords["controlfs_root"]) == (
        load_application_configuration().paths["controlfs_root"]
    )
    laboratory = scheduler.registry.all()["component:laboratory-mathematics"]._real
    assert laboratory.config_path == (
        load_application_configuration().config_root / "components.ini"
    )
    assert isinstance(
        scheduler._scheduler_route_request_handler._delegate,
        ControlProxySchedulerRouteRequestHandler,
    )
    assert receipt.boundaries["git_exchange_artifact_watcher_owned"] is False


def test_controlfs_relative_path_is_anchored_to_repository_root(
    tmp_path,
) -> None:
    application_configuration = load_application_configuration()
    repository_root = tmp_path / "repository"
    paths = dict(application_configuration.paths)
    paths["repository_root"] = str(repository_root)
    paths["controlfs_root"] = ".var/state/controlfs"
    relocated_configuration = replace(application_configuration, paths=paths)

    scheduler = build_autonomous_scheduler(
        application_configuration=relocated_configuration,
    )

    route_handler = (
        scheduler._scheduler_route_request_handler._delegate.route_request_handler
    )
    assert route_handler.keywords["controlfs_root"] == (
        repository_root / ".var/state/controlfs"
    ).resolve()


@pytest.mark.asyncio
async def test_autonomous_scheduler_service_rejects_noncanonical_scheduler():
    service = AutonomousSchedulerOpenRcService(scheduler=cast(Scheduler, object()))
    with pytest.raises(TypeError, match="Scheduler canonique"):
        await service.run(asyncio.Event())


@pytest.mark.asyncio
async def test_autonomous_scheduler_registers_hardware_and_ebpf_as_components():
    scheduler = _build_scheduler()
    components = scheduler.registry.all()
    assert set(components) == {
        "component:specialist-love-concept-affect",
        "component:specialist-love-relational-dynamics",
        "component:sdf-research-specialist",
        SPECIALIST_STATION_COMPONENT_REF,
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
    hierarchy = scheduler.registry.hierarchy
    assert {item.component_ref for item in hierarchy.placements} == set(components)
    specialist_refs = {
        "component:specialist-love-concept-affect",
        "component:specialist-love-relational-dynamics",
        "component:sdf-research-specialist",
    }
    assert {item.component_ref for item in hierarchy.roots()} == (
        set(components) - specialist_refs
    )
    assert {
        item.component_ref
        for item in hierarchy.children_of(SPECIALIST_STATION_COMPONENT_REF)
    } == specialist_refs
    assert not hasattr(scheduler, "hardware_collector")

    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    task = asyncio.create_task(service.run(stop_event))
    try:
        await _wait_for_components_running(scheduler)
        sdf_proxy = scheduler.registry.get("component:sdf-research-specialist")
        assert sdf_proxy is not None
        sdf_context = await sdf_proxy.context()
        assert sdf_context["component"]["status"] == "ready"
        assert sdf_context["component"]["sdf_engine"] == "not_started"
        assert sdf_context["component"]["gateway"] == "not_configured"
        station = scheduler.registry.get(SPECIALIST_STATION_COMPONENT_REF)
        station_context = await station.context()
        assert station_context["component"]["status"] == "ready"
        assert station_context["component"]["specialist_count"] == 3
        assert {
            item["component_ref"]
            for item in station_context["component"]["specialists"]
        } == specialist_refs
        assert all(
            item["proxy_ready"] is True
            for item in station_context["component"]["specialists"]
        )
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
    scheduler = _build_scheduler()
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
async def test_git_exchange_is_registered_as_a_scheduler_component(tmp_path):
    from context.git_exchange_component_0289 import GitExchangeComponent

    with pytest.raises(ValueError, match="PostgreSQL authority component"):
        _build_scheduler(
            git_exchange_repository="newicody/projects",
            git_exchange_branch="master",
        )
    scheduler = _build_scheduler(
        postgresql_component=LovePostgreSqlAuthorityComponent(
            lambda: cast(LovePostgreSqlAuthorityBinding, object())
        ),
        git_exchange_repository="newicody/projects",
        git_exchange_branch="master",
        git_exchange_interval_seconds=12.0,
        git_exchange_base_revision_ref="context-revision:love-base-test",
        local_process_allowed_caller_component_refs=(
            "component:laboratory-mathematics",
        ),
        component_resource_budgets={
            "component:git-exchange": ComponentResourceBudget(cpu_share=0.5),
            "component:local-process": ComponentResourceBudget(cpu_share=0.25),
        },
        local_process_cgroup_path="/missipy.autodoc/local-process",
        local_process_cgroup_mount_point=tmp_path,
    )
    proxy = scheduler.registry.get("component:git-exchange")
    assert proxy is not None
    assert type(proxy).__name__ == "ComponentProxy"
    assert proxy.name == GitExchangeComponent.name
    context = await proxy.context()
    assert context["component"]["schema"] == "missipy.git_exchange_component_context.v2"
    assert context["component"]["interval_seconds"] == 12.0
    local_process = scheduler.registry.get("component:local-process")
    assert local_process is not None
    assert type(local_process).__name__ == "ComponentProxy"
    placement = scheduler.registry.hierarchy.placement_for("component:local-process")
    assert placement.parent_component_ref == "component:git-exchange"
    assert set(placement.inherited_attributes) == {
        "project_ref", "correlation_ref", "priority", "policy_refs"
    }

    local_process_context = await local_process.context()
    assert set(local_process_context["component"]["allowed_caller_component_refs"]) == {
        "component:git-exchange",
        "component:laboratory-mathematics",
    }
    assert (
        local_process_context["component"]["cgroup_path"]
        == "/missipy.autodoc/local-process"
    )
    assert local_process_context["component"]["cgroup_placement_configured"] is True
    assert local_process_context["component"]["cgroup_placement_verified"] is False
    effective_budget = scheduler.effective_component_resource_budget(
        "component:local-process"
    )
    assert effective_budget.cpu_share == pytest.approx(0.125)
