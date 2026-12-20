from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

from context.event_bus_cell_lens_live_bridge_0284 import EventBusCellLensLiveBridge
from context.github_research_love_externally_managed_installed_composition_0287 import (
    EXTERNALLY_MANAGED_COMPONENTS_SCHEMA,
    GitHubResearchLoveExternallyManagedInstalledComponents,
    GitHubResearchLoveExternallyManagedInstalledCompositionError,
    _service_settings,
    compose_github_research_love_externally_managed_service,
)
from context.github_research_love_externally_managed_runtime_0287 import (
    ComponentStateSnapshotProvider,
    GitHubResearchLoveExternallyManagedRuntime,
)
from context.github_research_love_openrc_scheduler_service_0287 import (
    OpenRcSchedulerServiceSettings,
)
from context.love_installed_runtime_factory_0287 import (
    INSTALLED_RUNTIME_FACTORY_SCHEMA,
    InstalledRuntimeFactorySettings,
)
from context.scheduler_runtime_configuration_0287 import (
    load_scheduler_runtime_settings,
)
from contracts.cell import CellState
from contracts.event import Event, EventType
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from observability.cell_lens_linux_runtime_observer import CellLensLinuxRuntimeObserver


class Scheduler:
    def __init__(self) -> None:
        self.running = False
        self.event_bus = EventBus()
        self.dispatcher = Dispatcher(self.event_bus)
        self.context_interval: float | None = None

    def configure_context_interval(self, interval: float) -> None:
        self.context_interval = interval

    async def run(self) -> None:
        self.running = True

    async def shutdown(self) -> None:
        self.running = False


class CommandStore:
    async def claim_or_resume_active(
        self, *, scheduler_ref: str, claimed_at: str
    ) -> str | None:
        del scheduler_ref, claimed_at
        return None

    def put_initial_graph(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)

    def load_snapshot(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)

    def commit_promotion(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)

    def commit_launch(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)

    def commit_outcome(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)


class ObservationStore:
    initialized = False

    def initialize_schema(self) -> None:
        self.initialized = True

    def append_many(self, observations: Any) -> int:
        return len(tuple(observations))


class Provider:
    def load(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)

    def load_first_dispatch_command(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)

    def load_second_dispatch_command(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)

    def load_pair_stage_input(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)

    def load_recall_command(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)

    def load_synthesis_command(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)

    def load_final_deliverable_command(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)

    def load_publication_command(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)

    def load_publication_authorization(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)

    def load_cycle_closure_result(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)


class StepRunner:
    async def run_ready_task(self, **kwargs: Any) -> Any:
        raise AssertionError(kwargs)


def _application_configuration(
    journal_path: Path,
    *,
    cell_lens_enabled: bool = True,
    config_root: Path | None = None,
) -> object:
    return SimpleNamespace(
        components={
            "observability": {
                "cell_lens": {"enabled": cell_lens_enabled}
            }
        },
        paths={
            "cell_lens_journal": str(journal_path),
            "cell_lens_transport_journal": str(
                journal_path.with_name("cell-transport.jsonl")
            ),
            "repository_root": ".",
        },
        config_root=config_root,
    )


def _settings(lifecycle: str = "externally-managed") -> InstalledRuntimeFactorySettings:
    return InstalledRuntimeFactorySettings(
        schema=INSTALLED_RUNTIME_FACTORY_SCHEMA,
        config_path="/tmp/love.ini",
        provider_ref="context.real:build",
        runtime_ref="runtime:love-installed",
        scheduler_ref="scheduler:main",
        scheduler_lifecycle=lifecycle,
        sql_authority_ref="sql-authority:postgresql-love",
        projection_backend_ref="projection:qdrant-live",
        embedding_backend_ref="openvino:multilingual-e5-small",
        retrieval_backend_ref="qdrant:hybrid-live",
        model_ref="model:intfloat-multilingual-e5-small",
        model_revision="main",
        qdrant_collection="autodoc-love",
        base_revision_ref="context-revision:base",
        evidence_refs=("evidence:installed-runtime",),
    )


def _components(state_provider: ComponentStateSnapshotProvider | None = None) -> GitHubResearchLoveExternallyManagedInstalledComponents:
    provider = Provider()
    observation = ObservationStore()
    command_store = CommandStore()

    def build_step_runner(**kwargs: Any) -> StepRunner:
        assert len(kwargs["bootstrap"].handler_refs) == 10
        assert kwargs["scheduler_ref"] == "scheduler:main"
        assert kwargs["information_sink"].scheduler_ref == "scheduler:main"
        return StepRunner()

    return GitHubResearchLoveExternallyManagedInstalledComponents(
        schema=EXTERNALLY_MANAGED_COMPONENTS_SCHEMA,
        scheduler=Scheduler(),
        scheduler_ref="scheduler:main",
        command_store=command_store,
        continuation_store=command_store,
        step_runner_builder=build_step_runner,
        first_visit_input_provider=provider,
        grouped_input_provider=provider,
        downstream_input_provider=provider,
        publication_input_provider=provider,
        observation_store=observation,
        component_state_provider=state_provider,
        close_callbacks=(lambda: None,),
        evidence_refs=("evidence:externally-managed-components",),
    )


def test_composition_builds_one_service_with_ten_handlers() -> None:
    components = _components()
    bundle = compose_github_research_love_externally_managed_service(
        settings=_settings(),
        components=components,
        service_settings=OpenRcSchedulerServiceSettings(
            scheduler_ref="scheduler:main"
        ),
        clock=lambda: "2026-07-20T08:00:00Z",
        application_configuration=_application_configuration(
            Path("/tmp/autodoc-cell-lens-test/.var/state/cell-lens/cells.jsonl")
        ),
    )

    assert bundle.service.scheduler is components.scheduler
    runtime = cast(
        GitHubResearchLoveExternallyManagedRuntime,
        bundle.service.runtime,
    )
    scheduler = cast(Scheduler, components.scheduler)
    observers = runtime.passive_observers
    assert len(observers) == 2
    bridge, runtime_observer = observers
    assert isinstance(bridge, EventBusCellLensLiveBridge)
    assert bridge.journal_path == (
        Path("/tmp/autodoc-cell-lens-test/.var/state/cell-lens/cells.jsonl")
    )
    assert bridge._transport_writer.path == (
        Path("/tmp/autodoc-cell-lens-test/.var/state/cell-lens/cell-transport.jsonl")
    )
    assert bridge._event_bus is scheduler.event_bus
    assert isinstance(runtime_observer, CellLensLinuxRuntimeObserver)
    assert runtime_observer._event_bus is scheduler.event_bus
    assert runtime_observer.published_cell_count == 0
    assert not hasattr(scheduler, "hardware_collector")
    assert not hasattr(scheduler, "operational_publisher")
    assert runtime.scheduler is components.scheduler
    assert runtime.command_store is components.command_store
    assert runtime.cycle._store is components.continuation_store
    assert scheduler.dispatcher.handlers[EventType.TICK] is runtime
    assert runtime.actor_ref == "actor:openrc-autodoc-scheduler"
    assert runtime.cause_ref == "cause:openrc-service-tick"
    assert runtime.cycle_bound.max_task_steps == 16
    assert runtime.cycle_bound.max_admissions_per_cycle == 1
    assert len(runtime.bootstrap.handler_refs) == 10
    assert len(runtime.bootstrap.capability_refs) == 10
    assert cast(ObservationStore, components.observation_store).initialized is True
    assert bundle.evidence_refs == (
        "evidence:installed-runtime",
        "evidence:externally-managed-components",
    )


def test_scheduler_ini_admission_bound_reaches_openrc_settings() -> None:
    settings = _service_settings(
        settings=_settings(),
        application_configuration=SimpleNamespace(components={}),
        scheduler_settings=load_scheduler_runtime_settings(),
    )

    assert settings.max_admissions_per_cycle == 1


def test_relative_cell_lens_journal_uses_application_repository_root(
    tmp_path: Path,
) -> None:
    application_root = tmp_path / "application"
    components = _components()
    bundle = compose_github_research_love_externally_managed_service(
        settings=_settings(),
        components=components,
        service_settings=OpenRcSchedulerServiceSettings(
            scheduler_ref="scheduler:main"
        ),
        application_configuration=_application_configuration(
            Path(".var/state/cell-lens/cells.jsonl"),
            config_root=application_root / "config",
        ),
    )
    runtime = cast(
        GitHubResearchLoveExternallyManagedRuntime,
        bundle.service.runtime,
    )

    assert runtime.passive_observers[0].journal_path == (
        application_root / ".var/state/cell-lens/cells.jsonl"
    ).resolve()
    assert runtime.passive_observers[0]._transport_writer.path == (
        application_root / ".var/state/cell-lens/cell-transport.jsonl"
    ).resolve()


def test_composition_rejects_an_existing_tick_handler() -> None:
    components = _components()
    scheduler = cast(Scheduler, components.scheduler)
    scheduler.dispatcher.register(EventType.TICK, StepRunner())

    try:
        compose_github_research_love_externally_managed_service(
            settings=_settings(),
            components=components,
            service_settings=OpenRcSchedulerServiceSettings(
                scheduler_ref="scheduler:main"
            ),
            application_configuration=_application_configuration(
                Path("/tmp/cell-lens-disabled/cells.jsonl"),
                cell_lens_enabled=False,
            ),
        )
    except GitHubResearchLoveExternallyManagedInstalledCompositionError as exc:
        assert "EventType.TICK" in str(exc)
    else:
        raise AssertionError("an existing TICK handler must not be overwritten")


def test_composition_bridge_observes_cellular_messages_on_the_scheduler_bus(tmp_path: Path) -> None:
    components = _components()
    root = tmp_path / "installed"
    bundle = compose_github_research_love_externally_managed_service(
        settings=_settings(),
        components=components,
        service_settings=OpenRcSchedulerServiceSettings(
            scheduler_ref="scheduler:main"
        ),
        clock=lambda: "2026-11-30T12:00:00Z",
        application_configuration=_application_configuration(
            root / ".var" / "state" / "cell-lens" / "cells.jsonl"
        ),
    )
    runtime = cast(
        GitHubResearchLoveExternallyManagedRuntime,
        bundle.service.runtime,
    )
    scheduler = cast(Scheduler, components.scheduler)
    bridge = runtime.passive_observers[0]

    async def scenario() -> None:
        await bundle.service.runtime.start()
        state = CellState(
            cell_id="cell:openvino:installed",
            component_id="component:openvino",
            activity_type="embedding",
            observed_at="2026-11-30T12:00:00Z",
            activity={"model": "multilingual-e5-small"},
            load={"active_jobs": 1, "queue_depth": 0},
            capabilities=("embedding.e5.384",),
        )
        await scheduler.event_bus.publish(
            Event(
                EventType.CELL_MESSAGE,
                source="component:openvino",
                dest="broadcast",
                payload=state.to_json_dict(),
            )
        )
        await scheduler.event_bus.publish(
            Event(
                EventType.OPERATIONAL_REPORT,
                source="component:openvino",
                dest="broadcast",
                payload={"stage": "completed"},
                metadata={"source_class": "openvino", "stage": "completed"},
            )
        )
        await bundle.service.runtime.stop()

    asyncio.run(scenario())

    cells = root / ".var" / "state" / "cell-lens" / "cells.jsonl"
    transport = cells.with_name("cell-transport.jsonl")
    cell_records = [
        json.loads(line) for line in cells.read_text(encoding="utf-8").splitlines()
    ]
    transport_records = [
        json.loads(line) for line in transport.read_text(encoding="utf-8").splitlines()
    ]
    cell_record = next(
        record for record in cell_records
        if record["component_id"] == "component:openvino"
    )
    transport_record = next(
        record for record in transport_records
        if record["source"] == "component:openvino"
    )
    assert cell_record["schema"] == "missipy.cell_state.v1"
    assert transport_record["destination"] == "broadcast"
    assert transport_record["event_type"] == "OPERATIONAL_REPORT"
    stats = cast(Any, bridge).stats
    assert stats.written_count >= 1
    assert stats.transport_written_count >= 1
    assert stats.errors == ()


def test_tool_bounded_configuration_is_rejected() -> None:
    try:
        compose_github_research_love_externally_managed_service(
            settings=_settings("tool-bounded"),
            components=_components(),
            service_settings=OpenRcSchedulerServiceSettings(
                scheduler_ref="scheduler:main"
            ),
            application_configuration=_application_configuration(
                Path("/tmp/cell-lens-disabled/cells.jsonl"),
                cell_lens_enabled=False,
            ),
        )
    except GitHubResearchLoveExternallyManagedInstalledCompositionError as exc:
        assert "externally-managed" in str(exc)
    else:
        raise AssertionError("tool-bounded composition should fail closed")


def test_scheduler_reference_mismatch_is_rejected() -> None:
    try:
        compose_github_research_love_externally_managed_service(
            settings=_settings(),
            components=_components(),
            service_settings=OpenRcSchedulerServiceSettings(
                scheduler_ref="scheduler:other"
            ),
            application_configuration=_application_configuration(
                Path("/tmp/cell-lens-disabled/cells.jsonl"),
                cell_lens_enabled=False,
            ),
        )
    except GitHubResearchLoveExternallyManagedInstalledCompositionError as exc:
        assert "scheduler_ref" in str(exc)
    else:
        raise AssertionError("divergent Scheduler identity should fail closed")


class ComponentStateProvider:
    def collect_component_state_snapshots(self) -> tuple[Mapping[str, Any], ...]:
        return ({
            "component_ref": "component:openvino",
            "source_ref": "component-state-source:openvino-status",
            "observed_at": "2026-11-28T12:00:00Z",
            "status": "complete",
            "availability": "available",
            "freshness": "fresh",
            "communication_status": "connected",
            "capabilities": ["embedding.e5.384"],
            "supported_representations": ["vector embeddings"],
            "coherence_status": "coherent",
            "usage_statistics": {"requests": 4},
        },)


def test_installed_runtime_exposes_component_owned_scientific_assessment() -> None:
    components = _components(ComponentStateProvider())
    bundle = compose_github_research_love_externally_managed_service(
        settings=_settings(),
        components=components,
        service_settings=OpenRcSchedulerServiceSettings(
            scheduler_ref="scheduler:main"
        ),
        clock=lambda: "2026-11-28T12:01:00Z",
        application_configuration=_application_configuration(
            Path("/tmp/cell-lens-disabled/cells.jsonl"),
            cell_lens_enabled=False,
        ),
    )

    runtime = cast(
        GitHubResearchLoveExternallyManagedRuntime,
        bundle.service.runtime,
    )
    assessment = runtime.build_scientific_framing_assessment()

    assert assessment["coherence_status"] == "coherent"
    assert assessment["verified_capabilities"] == ["embedding.e5.384"]
    assert assessment["component_usage_statistics"]["component:openvino"]["requests"] == 4
    assert assessment["scheduler_capacity_inferred_from_hardware"] is False
