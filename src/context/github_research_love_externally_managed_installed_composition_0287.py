"""Assemble the installed externally-managed GitHub research runtime.

This module is a composition boundary.  It receives one already-built
process-local component bundle, assembles the existing ten Scheduler handlers,
the durable bounded cycle and the OpenRC service owner, then returns the r57
service bundle.

It does not create a second Scheduler, a parallel dispatcher, an internal JSON
store or a JSONL queue.  PostgreSQL remains the durable authority; Qdrant and
OpenVINO remain injected projection/recall components; OpenRC owns only the
process lifecycle.
"""

from __future__ import annotations

import inspect
import os
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path
from types import MappingProxyType

from context.event_bus_cell_lens_live_bridge_0284 import EventBusCellLensLiveBridge
from context.github_research_love_externally_managed_runtime_0287 import (
    BufferedPersistentHandlerInformationSink,
    ComponentStateSnapshotProvider,
    GitHubResearchLoveExternallyManagedRuntime,
    RuntimePassiveObserver,
    SchedulerTemporalObservationStore,
)
from context.github_research_love_grouped_publication_closure_0287 import (
    GitHubResearchLoveGroupedPublicationInputProvider,
    build_github_research_love_full_grouped_scheduler_bootstrap,
)
from context.github_research_love_grouped_recall_synthesis_deliverable_0287 import (
    GitHubResearchLoveGroupedDownstreamInputProvider,
)
from context.github_research_love_grouped_specialist_pipeline_0287 import (
    GitHubResearchLoveGroupedInputProvider,
)
from context.github_research_love_openrc_scheduler_service_0287 import (
    OPENRC_SCHEDULER_SERVICE_BUNDLE_SCHEMA,
    CanonicalSchedulerProcess,
    GitHubResearchLoveOpenRcSchedulerService,
    GitHubResearchLoveOpenRcServiceBundle,
    OpenRcSchedulerServiceSettings,
)
from context.github_research_love_scheduler_bootstrap_0287 import (
    GitHubResearchLoveFirstVisitInputProvider,
)
from context.github_research_scheduler_command_claim_0287 import (
    SchedulerCommandClaimCellClient,
)
from context.love_installed_runtime_factory_0287 import (
    InstalledRuntimeFactorySettings,
)
from context.scheduler_runtime_configuration_0287 import SchedulerRuntimeSettings
from contracts.event import EventType
from kernel.event_bus import EventBus
from kernel.scheduler import Scheduler
from kernel.scheduler_canonical_continuation import (
    SchedulerCanonicalBoundedCycle,
    SchedulerCanonicalCycleBound,
    SchedulerDurableContinuationStore,
    SchedulerReadyTaskStepRunner,
)
from observability.cell_lens_linux_runtime_observer import CellLensLinuxRuntimeObserver

EXTERNALLY_MANAGED_INSTALLED_COMPOSITION_SCHEMA = (
    "missipy.github.research_love_externally_managed_installed_composition.v1"
)
EXTERNALLY_MANAGED_COMPONENTS_SCHEMA = (
    "missipy.github.research_love_externally_managed_installed_components.v1"
)
COMPONENT_FACTORY_CONFIG_KEY = "components"


class GitHubResearchLoveExternallyManagedInstalledCompositionError(RuntimeError):
    """Raised when the installed long-lived composition cannot fail closed."""


StepRunnerBuilder = Callable[..., SchedulerReadyTaskStepRunner]
CloseCallback = Callable[[], object | Awaitable[object]]


@dataclass(frozen=True, slots=True)
class GitHubResearchLoveExternallyManagedInstalledComponents:
    """One process-local component set supplied by the installed server binding."""

    schema: str
    scheduler: CanonicalSchedulerProcess = field(repr=False, compare=False)
    scheduler_ref: str
    command_store: SchedulerCommandClaimCellClient = field(repr=False, compare=False)
    continuation_store: SchedulerDurableContinuationStore = field(
        repr=False,
        compare=False,
    )
    step_runner_builder: StepRunnerBuilder = field(repr=False, compare=False)
    first_visit_input_provider: GitHubResearchLoveFirstVisitInputProvider = field(
        repr=False,
        compare=False,
    )
    grouped_input_provider: GitHubResearchLoveGroupedInputProvider = field(
        repr=False,
        compare=False,
    )
    downstream_input_provider: GitHubResearchLoveGroupedDownstreamInputProvider = field(
        repr=False,
        compare=False,
    )
    publication_input_provider: GitHubResearchLoveGroupedPublicationInputProvider = field(
        repr=False,
        compare=False,
    )
    observation_store: SchedulerTemporalObservationStore = field(
        repr=False,
        compare=False,
    )
    close_callbacks: tuple[CloseCallback, ...] = field(
        default=(),
        repr=False,
        compare=False,
    )
    evidence_refs: tuple[str, ...] = ()
    component_state_provider: ComponentStateSnapshotProvider | None = field(
        default=None,
        repr=False,
        compare=False,
    )

    def __post_init__(self) -> None:
        if self.schema != EXTERNALLY_MANAGED_COMPONENTS_SCHEMA:
            raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
                "schéma de composants externally-managed non pris en charge"
            )
        if not isinstance(self.scheduler, CanonicalSchedulerProcess):
            raise TypeError("scheduler ne respecte pas CanonicalSchedulerProcess")
        _typed_ref("scheduler_ref", self.scheduler_ref, "scheduler:")
        for name in (
            "claim_or_resume_active",
            "load_snapshot",
            "commit_promotion",
            "commit_launch",
            "commit_outcome",
        ):
            _method(self.command_store, name)
        if self.continuation_store is not self.command_store:
            raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
                "claim, continuation et transactions doivent partager le client cellulaire"
            )
        if not callable(self.step_runner_builder):
            raise TypeError("step_runner_builder doit être callable")
        _provider_methods(self.first_visit_input_provider, ("load",))
        _provider_methods(
            self.grouped_input_provider,
            (
                "load_first_dispatch_command",
                "load_second_dispatch_command",
                "load_pair_stage_input",
            ),
        )
        _provider_methods(
            self.downstream_input_provider,
            (
                "load_recall_command",
                "load_synthesis_command",
                "load_final_deliverable_command",
            ),
        )
        _provider_methods(
            self.publication_input_provider,
            (
                "load_publication_command",
                "load_publication_authorization",
                "load_cycle_closure_result",
            ),
        )
        for name in ("initialize_schema", "append_many"):
            _method(self.observation_store, name)
        if self.component_state_provider is not None:
            _method(
                self.component_state_provider,
                "collect_component_state_snapshots",
            )
        for callback in self.close_callbacks:
            if not callable(callback):
                raise TypeError("chaque close_callback doit être callable")
        if not self.evidence_refs:
            raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
                "les composants doivent exposer au moins une preuve d'installation"
            )
        for value in self.evidence_refs:
            _typed_ref("evidence_ref", value)

    def to_mapping(self) -> Mapping[str, object]:
        return MappingProxyType(
            {
                "schema": self.schema,
                "scheduler_ref": self.scheduler_ref,
                "close_callback_count": len(self.close_callbacks),
                "evidence_refs": self.evidence_refs,
                "postgresql_durable_authority": True,
                "qdrant_projection_and_recall": True,
                "openvino_e5_injected": True,
                "component_state_provider_injected": self.component_state_provider is not None,
                "internal_json_storage_created": False,
                "jsonl_queue_created": False,
            }
        )


def compose_github_research_love_externally_managed_service(
    *,
    settings: InstalledRuntimeFactorySettings,
    components: GitHubResearchLoveExternallyManagedInstalledComponents,
    service_settings: OpenRcSchedulerServiceSettings,
    application_configuration: object,
    clock: Callable[[], str] | None = None,
) -> GitHubResearchLoveOpenRcServiceBundle:
    """Compose the service from the loaded central configuration and existing ports."""

    if not isinstance(settings, InstalledRuntimeFactorySettings):
        raise TypeError("settings doit être InstalledRuntimeFactorySettings")
    if settings.scheduler_lifecycle != "externally-managed":
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "la composition OpenRC exige scheduler lifecycle externally-managed"
        )
    if not isinstance(components, GitHubResearchLoveExternallyManagedInstalledComponents):
        raise TypeError("components doit être GitHubResearchLoveExternallyManagedInstalledComponents")
    if components.scheduler_ref != settings.scheduler_ref:
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "scheduler_ref des composants diverge de la configuration installée"
        )
    if service_settings.scheduler_ref != settings.scheduler_ref:
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "scheduler_ref du service diverge de la configuration installée"
        )

    dispatcher = getattr(components.scheduler, "dispatcher", None)
    if (
        dispatcher is None
        or not isinstance(getattr(dispatcher, "handlers", None), dict)
        or not callable(getattr(dispatcher, "register", None))
    ):
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "le Scheduler canonique doit exposer son Dispatcher existant"
        )
    if EventType.TICK in dispatcher.handlers:
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "EventType.TICK est déjà réservé dans le Dispatcher canonique"
        )
    event_bus_value = getattr(components.scheduler, "event_bus", None)
    if not isinstance(event_bus_value, EventBus):
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "le Scheduler doit exposer son EventBus canonique"
        )
    event_bus: EventBus = event_bus_value

    runtime_clock = clock or _utc_now
    bootstrap = build_github_research_love_full_grouped_scheduler_bootstrap(
        components.first_visit_input_provider,
        components.grouped_input_provider,
        components.downstream_input_provider,
        components.publication_input_provider,
    )
    if len(bootstrap.handler_refs) != 10 or len(bootstrap.capability_refs) != 10:
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "le bootstrap installé doit exposer exactement dix handlers"
        )

    components.observation_store.initialize_schema()
    information_sink = BufferedPersistentHandlerInformationSink(
        scheduler_ref=settings.scheduler_ref,
        clock=runtime_clock,
        event_bus=event_bus,
    )
    step_runner = components.step_runner_builder(
        **_supported_keywords(
            components.step_runner_builder,
            {
                "bootstrap": bootstrap,
                "information_sink": information_sink,
                "scheduler_ref": settings.scheduler_ref,
                "event_bus": event_bus,
                "postgresql_client": components.command_store,
                "command_store": components.command_store,
                "continuation_store": components.continuation_store,
                "task_launch_transaction": components.command_store,
                "handler_execution_transaction": components.command_store,
            },
        )
    )
    _method(step_runner, "run_ready_task")

    cycle = SchedulerCanonicalBoundedCycle(
        store=components.continuation_store,
        step_runner=step_runner,
        clock=runtime_clock,
        running_probe=lambda: bool(components.scheduler.running),
    )
    runtime = GitHubResearchLoveExternallyManagedRuntime(
        scheduler=components.scheduler,
        scheduler_ref=settings.scheduler_ref,
        actor_ref=service_settings.actor_ref,
        cause_ref=service_settings.cause_ref,
        cycle_bound=SchedulerCanonicalCycleBound(
            max_task_steps=service_settings.max_task_steps,
            max_admissions_per_cycle=service_settings.max_admissions_per_cycle,
        ),
        command_store=components.command_store,
        bootstrap=bootstrap,
        cycle=cycle,
        observation_sink=information_sink,
        observation_store=components.observation_store,
        clock=runtime_clock,
        component_state_provider=components.component_state_provider,
    )
    components_config = getattr(application_configuration, "components", {})
    observability = (
        components_config.get("observability", {})
        if isinstance(components_config, Mapping)
        else {}
    )
    cell_lens_settings = (
        observability.get("cell_lens", {})
        if isinstance(observability, Mapping)
        else {}
    )
    cell_lens_enabled = (
        _config_bool(cell_lens_settings.get("enabled", True))
        if isinstance(cell_lens_settings, Mapping)
        else True
    )
    paths = getattr(application_configuration, "paths", {})
    observers: tuple[RuntimePassiveObserver, ...] = ()
    if cell_lens_enabled:
        journal_value = (
            str(paths.get("cell_lens_journal", "")).strip()
            if isinstance(paths, Mapping)
            else ""
        )
        if not journal_value:
            raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
                "cell_lens_journal doit être configuré dans paths.ini"
            )
        transport_journal_value = (
            str(paths.get("cell_lens_transport_journal", "")).strip()
            if isinstance(paths, Mapping)
            else ""
        )
        if not transport_journal_value:
            raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
                "cell_lens_transport_journal doit être configuré dans paths.ini"
            )
        journal_path = Path(journal_value).expanduser()
        transport_journal_path = Path(transport_journal_value).expanduser()
        if not journal_path.is_absolute() or not transport_journal_path.is_absolute():
            repository_root_value = (
                str(paths.get("repository_root", "")).strip()
                if isinstance(paths, Mapping)
                else ""
            )
            if not repository_root_value:
                raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
                    "repository_root doit être configuré dans paths.ini "
                    "pour résoudre les journaux Cell Lens"
                )
            repository_root = Path(repository_root_value).expanduser()
            if not repository_root.is_absolute():
                config_root_value = getattr(
                    application_configuration, "config_root", None
                )
                if not isinstance(config_root_value, (str, Path)):
                    raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
                        "config_root absent du contexte applicatif pour résoudre repository_root"
                    )
                repository_root = (
                    Path(config_root_value).expanduser().resolve().parent
                    / repository_root
                )
            repository_root = repository_root.resolve()
            if not journal_path.is_absolute():
                journal_path = repository_root / journal_path
            if not transport_journal_path.is_absolute():
                transport_journal_path = repository_root / transport_journal_path
        observers = (
            EventBusCellLensLiveBridge(
                event_bus,
                journal_path,
                transport_journal_path=transport_journal_path,
            ),
            CellLensLinuxRuntimeObserver(event_bus),
        )
    runtime.passive_observers = observers

    dispatcher.register(EventType.TICK, runtime)

    service = GitHubResearchLoveOpenRcSchedulerService(
        scheduler=components.scheduler,
        runtime=runtime,
        settings=service_settings,
        clock=runtime_clock,
    )
    evidence_refs = _unique_refs(settings.evidence_refs + components.evidence_refs)
    return GitHubResearchLoveOpenRcServiceBundle(
        schema=OPENRC_SCHEDULER_SERVICE_BUNDLE_SCHEMA,
        service=service,
        close_callbacks=components.close_callbacks,
        evidence_refs=evidence_refs,
    )


def build_github_research_love_openrc_service_bundle(
    *,
    scheduler: Scheduler,
    application_configuration: object,
    scheduler_settings: SchedulerRuntimeSettings,
    environment: Mapping[str, str] | None = None,
) -> GitHubResearchLoveOpenRcServiceBundle:
    """Compose Love around Scheduler B using the one application config loaded in main()."""

    if not isinstance(scheduler, Scheduler):
        raise TypeError("scheduler doit être le Scheduler B canonique")
    if not isinstance(scheduler_settings, SchedulerRuntimeSettings):
        raise TypeError("scheduler_settings doit provenir de scheduler.ini")
    if scheduler.running:
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "la composition installée doit précéder Scheduler.run()"
        )
    settings = getattr(application_configuration, "runtime_factory_settings", None)
    if not isinstance(settings, InstalledRuntimeFactorySettings):
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "runtime_factory_settings absent du contexte applicatif"
        )
    if settings.scheduler_lifecycle != "externally-managed":
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "[scheduler] lifecycle doit être externally-managed pour OpenRC"
        )
    config = getattr(application_configuration, "components", {})
    service_config = (
        config.get("github_research_love_service", {})
        if isinstance(config, Mapping)
        else {}
    )
    factories = (
        service_config.get("factories", {})
        if isinstance(service_config, Mapping)
        else {}
    )
    factory_ref = (
        str(factories.get("components", "")).strip()
        if isinstance(factories, Mapping)
        else ""
    )
    if not factory_ref:
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "fabrique de composants absente dans "
            "[github_research_love_service] [factories] components de components.ini"
        )
    env = os.environ if environment is None else environment
    component_factory = _load_factory(factory_ref)
    provided = component_factory(
        **_supported_keywords(
            component_factory,
            {
                "settings": settings,
                "scheduler": scheduler,
                "config_path": Path(settings.config_path),
                "environment": env,
                "application_configuration": application_configuration,
            },
        )
    )
    if not isinstance(provided, GitHubResearchLoveExternallyManagedInstalledComponents):
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "la fabrique de composants doit retourner le bundle typé r16-r58"
        )
    return compose_github_research_love_externally_managed_service(
        settings=settings,
        components=provided,
        service_settings=_service_settings(
            settings,
            application_configuration,
            scheduler_settings,
        ),
        application_configuration=application_configuration,
    )


def _service_settings(
    settings: InstalledRuntimeFactorySettings,
    application_configuration: object,
    scheduler_settings: SchedulerRuntimeSettings,
) -> OpenRcSchedulerServiceSettings:
    if not isinstance(scheduler_settings, SchedulerRuntimeSettings):
        raise TypeError("scheduler_settings doit provenir de scheduler.ini")
    config = getattr(application_configuration, "components", {})
    service_config = (
        config.get("github_research_love_service", {})
        if isinstance(config, Mapping)
        else {}
    )
    service = (
        service_config.get("service", {})
        if isinstance(service_config, Mapping)
        else {}
    )
    if not isinstance(service, Mapping):
        service = {}
    return OpenRcSchedulerServiceSettings(
        service_ref=str(
            service.get(
                "service_ref", "service:autodoc-github-research-scheduler"
            )
        ).strip(),
        scheduler_ref=settings.scheduler_ref,
        actor_ref=str(
            service.get("actor_ref", "actor:openrc-github-research-scheduler")
        ).strip(),
        cause_ref=str(
            service.get("cause_ref", "cause:openrc-service-tick")
        ).strip(),
        poll_interval_seconds=scheduler_settings.poll_interval_seconds,
        max_task_steps=scheduler_settings.max_task_steps,
        max_admissions_per_cycle=scheduler_settings.max_admissions_per_cycle,
        startup_yield_limit=int(service.get("startup_yield_limit", 128)),
    )


def _config_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().casefold() in {"1", "true", "yes", "on"}


def _load_factory(reference: str) -> Callable[..., object]:
    module_name, separator, function_name = reference.partition(":")
    if not separator or not module_name.strip() or not function_name.strip():
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "la fabrique [github_research_love_service] [factories] components doit utiliser module:function"
        )
    try:
        module = import_module(module_name.strip())
    except Exception as exc:
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            f"impossible d'importer la fabrique de composants {module_name.strip()}"
        ) from exc
    factory = getattr(module, function_name.strip(), None)
    if factory is None or not callable(factory):
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            "la fabrique de composants configurée n'est pas callable"
        )
    return factory


def _supported_keywords(
    factory: Callable[..., object],
    available: Mapping[str, object],
) -> Mapping[str, object]:
    try:
        signature = inspect.signature(factory)
    except (TypeError, ValueError):
        return available
    if any(
        value.kind is inspect.Parameter.VAR_KEYWORD
        for value in signature.parameters.values()
    ):
        return available
    names = {
        name
        for name, value in signature.parameters.items()
        if value.kind
        in {
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.KEYWORD_ONLY,
        }
    }
    return MappingProxyType(
        {name: value for name, value in available.items() if name in names}
    )


def _provider_methods(value: object, names: tuple[str, ...]) -> None:
    for name in names:
        _method(value, name)


def _method(value: object, name: str) -> None:
    if not callable(getattr(value, name, None)):
        raise TypeError(f"{type(value).__name__} doit exposer {name}")


def _unique_refs(values: tuple[str, ...]) -> tuple[str, ...]:
    result: list[str] = []
    for value in values:
        _typed_ref("evidence_ref", value)
        if value not in result:
            result.append(value)
    return tuple(result)


def _typed_ref(name: str, value: object, prefix: str = "") -> None:
    if not isinstance(value, str) or ":" not in value or any(ch.isspace() for ch in value):
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            f"{name} doit être une référence typée"
        )
    if prefix and not value.startswith(prefix):
        raise GitHubResearchLoveExternallyManagedInstalledCompositionError(
            f"{name} doit commencer par {prefix}"
        )


def _utc_now() -> str:
    return datetime.now(tz=UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


__all__ = (
    "EXTERNALLY_MANAGED_COMPONENTS_SCHEMA",
    "EXTERNALLY_MANAGED_INSTALLED_COMPOSITION_SCHEMA",
    "GitHubResearchLoveExternallyManagedInstalledComponents",
    "GitHubResearchLoveExternallyManagedInstalledCompositionError",
    "build_github_research_love_openrc_service_bundle",
    "compose_github_research_love_externally_managed_service",
)
