"""Lifecycle boundary for the canonical MissiPy Scheduler process.

OpenRC starts and stops this process. Git Exchange is registered as a
cooperative component in the canonical Scheduler B composition.
"""
from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from types import MappingProxyType

from context.application_configuration_0293 import ApplicationConfiguration
from context.configured_laboratory_component_0289 import (
    build_configured_laboratory_components,
)
from context.love_postgresql_authority_component_0287 import (
    LovePostgreSqlAuthorityComponent,
)
from context.specialist_memory_qdrant_component import (
    SpecialistMemoryQdrantComponent,
)
from contracts.component import Component
from contracts.component_hierarchy import ComponentResourceBudget
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from observability.kernel_telemetry import KernelTelemetry
from observability.linux_hardware_collector import LinuxHardwareCollector
from observability.telemetry import SchedulerTelemetry
from runtime.component import ComponentProxy
from runtime.controlproxy_scheduler_adapter import handle_scheduler_route_request
from runtime.controlproxy_scheduler_handler import (
    ControlProxySchedulerRouteRequestHandler,
)

SCHEDULER_CORE_SERVICE_REF = "service:missipy-scheduler-core"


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


def build_specialist_station_components() -> tuple[Component, ...]:
    """Compose the existing non-SDF specialist instances at the Gare.

    This is only the specialist construction point. Scheduler B still wraps
    every returned component in its canonical ComponentProxy and owns startup,
    EventBus dispatch, DataBus/memfd transport, and shutdown. SDF is composed
    separately because its pre-admission lifecycle must not depend on the
    other specialists.
    """
    from context.love_concept_affect_specialist_component_0289 import (
        LoveConceptAffectSpecialistComponent,
    )
    from context.love_relational_dynamics_specialist_component_0290 import (
        LoveRelationalDynamicsSpecialistComponent,
    )

    return (
        LoveConceptAffectSpecialistComponent(),
        LoveRelationalDynamicsSpecialistComponent(),
    )


def build_autonomous_scheduler(
    *,
    postgresql_component: LovePostgreSqlAuthorityComponent | None = None,
    specialist_memory_qdrant_component: SpecialistMemoryQdrantComponent | None = None,
    git_exchange_repository: str | None = None,
    git_exchange_branch: str | None = None,
    git_exchange_interval_seconds: float = 30.0,
    git_exchange_project_v2_id: str | None = None,
    git_exchange_project_v2_status_field_id: str | None = None,
    git_exchange_base_revision_ref: str | None = None,
    local_process_allowed_caller_component_refs: tuple[str, ...] = (),
    local_process_cgroup_path: str | None = None,
    local_process_cgroup_mount_point: str = "/sys/fs/cgroup",
    component_resource_budgets: Mapping[str, ComponentResourceBudget] | None = None,
    application_configuration: ApplicationConfiguration,
) -> Scheduler:
    """Build the canonical core and register explicitly enabled backend components."""
    event_bus = EventBus()
    dispatcher = Dispatcher(event_bus)
    registry = Registry()
    scheduler = Scheduler(
        queue=PriorityQueue(),
        dispatcher=dispatcher,
        event_bus=event_bus,
        registry=registry,
        context_interval=application_configuration.scheduler.poll_interval_seconds,
        telemetry=SchedulerTelemetry(),
    )
    repository_root_value = str(
        application_configuration.paths.get("repository_root", "")
    ).strip()
    if not repository_root_value:
        raise ValueError("repository_root must be configured in paths.ini")
    repository_root = Path(repository_root_value).expanduser()
    if not repository_root.is_absolute():
        repository_root = Path(__file__).resolve().parents[2] / repository_root
    repository_root = repository_root.resolve()

    controlfs_root_value = str(
        application_configuration.paths.get("controlfs_root", "")
    ).strip()
    if not controlfs_root_value:
        raise ValueError("controlfs_root must be configured in paths.ini")
    controlfs_root = Path(controlfs_root_value).expanduser()
    if not controlfs_root.is_absolute():
        controlfs_root = repository_root / controlfs_root
    controlfs_root = controlfs_root.resolve()
    scheduler.bind_route_request_handler(
        ControlProxySchedulerRouteRequestHandler(
            route_request_handler=partial(
                handle_scheduler_route_request,
                controlfs_root=controlfs_root,
            )
        )
    )
    from context.sdf_research_specialist_component_0301 import (
        SDFResearchSpecialistComponent,
    )

    # SDF has its own startup path: it is present and initialized before the
    # other specialists, independently of their availability, Git Exchange,
    # and any intake. The Gare below remains the composition point for the
    # other specialist instances; all are still wrapped by ComponentProxy.
    sdf_component = SDFResearchSpecialistComponent()
    specialist_station = build_specialist_station_components()

    components: list[Component] = [
        KernelTelemetry(),
        LinuxHardwareCollector(),
        sdf_component,
        *specialist_station,
        *build_configured_laboratory_components(
            application_configuration.components,
            config_digest=application_configuration.components_digest,
            config_path=application_configuration.config_root / "components.ini",
        ),
    ]
    if postgresql_component is not None:
        if not isinstance(postgresql_component, LovePostgreSqlAuthorityComponent):
            raise TypeError("postgresql_component doit être LovePostgreSqlAuthorityComponent")
        components.append(postgresql_component)
    if specialist_memory_qdrant_component is not None:
        if not isinstance(
            specialist_memory_qdrant_component,
            SpecialistMemoryQdrantComponent,
        ):
            raise TypeError(
                "specialist_memory_qdrant_component doit être "
                "SpecialistMemoryQdrantComponent"
            )
        components.append(specialist_memory_qdrant_component)
    if (git_exchange_repository is None) != (git_exchange_branch is None):
        raise ValueError("git_exchange_repository et git_exchange_branch doivent être fournis ensemble")
    if git_exchange_repository is not None and postgresql_component is None:
        raise ValueError(
            "Git Exchange requires the PostgreSQL authority component for durable orientation intake"
        )
    if git_exchange_repository is not None and (
        not isinstance(git_exchange_base_revision_ref, str)
        or not git_exchange_base_revision_ref.startswith("context-revision:")
    ):
        raise ValueError(
            "Git Exchange requires the configured accepted Love base_revision_ref"
        )
    if not isinstance(local_process_allowed_caller_component_refs, tuple):
        raise TypeError("local_process_allowed_caller_component_refs must be a tuple")
    if component_resource_budgets is None:
        resource_budgets: dict[str, ComponentResourceBudget] = {}
    elif isinstance(component_resource_budgets, Mapping):
        resource_budgets = dict(component_resource_budgets)
    else:
        raise TypeError("component_resource_budgets must be a mapping")
    if any(not isinstance(budget, ComponentResourceBudget) for budget in resource_budgets.values()):
        raise TypeError("component_resource_budgets values must be ComponentResourceBudget")

    if git_exchange_repository is not None and git_exchange_branch is not None:
        from context.git_exchange_component_0289 import GitExchangeComponent
        from context.local_process_component_0289 import LocalProcessComponent

        # Git Exchange is an optional intake producer. It addresses the
        # already-composed SDF through this Scheduler's cellular request path.
        components.append(GitExchangeComponent(
            scheduler=scheduler,
            repository=git_exchange_repository,
            branch=git_exchange_branch,
            interval_seconds=git_exchange_interval_seconds,
            project_v2_id=git_exchange_project_v2_id,
            project_v2_status_field_id=git_exchange_project_v2_status_field_id,
            base_revision_ref=git_exchange_base_revision_ref,
        ))
        components.append(LocalProcessComponent(
            repository=git_exchange_repository,
            allowed_caller_component_refs=local_process_allowed_caller_component_refs,
            cgroup_path=local_process_cgroup_path,
            cgroup_mount_point=local_process_cgroup_mount_point,
        ))
    elif local_process_allowed_caller_component_refs or local_process_cgroup_path is not None:
        raise ValueError(
            "LocalProcess configuration requires Git Exchange composition"
        )

    registered_component_refs = {component.name for component in components}
    unknown_budget_refs = set(resource_budgets) - registered_component_refs
    if unknown_budget_refs:
        raise ValueError(
            "resource budgets reference unregistered components: "
            + ", ".join(sorted(unknown_budget_refs))
        )
    unknown_local_process_callers = (
        set(local_process_allowed_caller_component_refs) - registered_component_refs
    )
    if unknown_local_process_callers:
        raise ValueError(
            "LocalProcess callers are not registered: "
            + ", ".join(sorted(unknown_local_process_callers))
        )

    for component in components:
        proxy = ComponentProxy(component, scheduler)
        if proxy.name == "component:local-process":
            registry.register(
                proxy.name,
                proxy,
                parent_component_ref="component:git-exchange",
                inherited_attributes=(
                    "project_ref",
                    "correlation_ref",
                    "priority",
                    "policy_refs",
                ),
                resource_budget=resource_budgets.get(proxy.name),
            )
        else:
            registry.register(
                proxy.name,
                proxy,
                resource_budget=resource_budgets.get(proxy.name),
            )
    return scheduler


@dataclass(slots=True)
class AutonomousSchedulerOpenRcService:
    scheduler: Scheduler

    async def run(self, stop_event: asyncio.Event) -> AutonomousSchedulerReceipt:
        if not isinstance(self.scheduler, Scheduler):
            raise TypeError("le Scheduler canonique est requis")
        if not isinstance(stop_event, asyncio.Event):
            raise TypeError("stop_event doit être asyncio.Event")
        if self.scheduler.running:
            raise AutonomousSchedulerServiceError("le Scheduler est déjà actif")

        scheduler_task = asyncio.create_task(
            self.scheduler.run(), name="missipy-autonomous-scheduler"
        )
        started = stopped = joined = False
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
                (scheduler_task, stop_task), return_when=asyncio.FIRST_COMPLETED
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
                "background_operational_polling": False,
                "background_cell_polling": True,
                "git_exchange_artifact_watcher_owned": (
                    "component:git-exchange" in self.scheduler.registry.all()
                ),
            }),
        )
