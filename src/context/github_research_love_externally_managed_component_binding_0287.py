"""Bind installed backend resources and durable handler ports around Scheduler B.

The canonical Scheduler, Dispatcher, EventBus, queue and Registry are injected
by the OpenRC launcher after construction through build_autonomous_scheduler().
The r16-r59 foundation reuses those objects, opens the installed PostgreSQL,
OpenVINO and Qdrant resources, and registers the PostgreSQL authority component
in the canonical Registry.

This module loads one explicit durable-port factory, verifies that every
provider is aligned with the same foundation and Scheduler B, then returns the
typed r16-r58 component bundle. The durable-port factory must not open another
SQL connection, Qdrant client, embedding runtime, Scheduler, Dispatcher or
EventBus. PostgreSQL remains the durable authority; no internal JSON storage
or JSONL queue is introduced.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path
from types import MappingProxyType

from context.github_research_love_externally_managed_installed_composition_0287 import (
    EXTERNALLY_MANAGED_COMPONENTS_SCHEMA,
    GitHubResearchLoveExternallyManagedInstalledComponents,
    StepRunnerBuilder,
)
from context.github_research_love_externally_managed_runtime_0287 import (
    SchedulerTemporalObservationStore,
)
from context.github_research_love_grouped_publication_closure_0287 import (
    GitHubResearchLoveGroupedPublicationInputProvider,
)
from context.github_research_love_grouped_recall_synthesis_deliverable_0287 import (
    GitHubResearchLoveGroupedDownstreamInputProvider,
)
from context.github_research_love_grouped_specialist_pipeline_0287 import (
    GitHubResearchLoveGroupedInputProvider,
)
from context.github_research_love_scheduler_bootstrap_0287 import (
    GitHubResearchLoveFirstVisitInputProvider,
)
from context.love_externally_managed_installed_backend_foundation_0287 import (
    LoveExternallyManagedInstalledBackendFoundation,
    build_love_externally_managed_installed_backend_foundation,
)
from context.love_installed_runtime_factory_0287 import InstalledRuntimeFactorySettings
from kernel.scheduler import Scheduler
from kernel.scheduler_canonical_continuation import SchedulerDurableContinuationStore

EXTERNALLY_MANAGED_DURABLE_PORTS_SCHEMA = (
    "missipy.github.research_love_externally_managed_durable_ports.v1"
)
DURABLE_PORT_FACTORY_ENV = (
    "AUTODOC_GITHUB_RESEARCH_EXTERNALLY_MANAGED_DURABLE_PORT_FACTORY"
)


class GitHubResearchLoveExternallyManagedComponentBindingError(RuntimeError):
    """Raised when installed durable ports cannot align with one foundation."""


@dataclass(frozen=True, slots=True)
class GitHubResearchLoveExternallyManagedDurablePorts:
    """Durable providers built around the already-open installed foundation."""

    schema: str
    scheduler_ref: str
    base_revision_ref: str
    collection_name: str
    embedding_dimension: int
    continuation_store: SchedulerDurableContinuationStore = field(repr=False, compare=False)
    step_runner_builder: StepRunnerBuilder = field(repr=False, compare=False)
    first_visit_input_provider: GitHubResearchLoveFirstVisitInputProvider = field(repr=False, compare=False)
    grouped_input_provider: GitHubResearchLoveGroupedInputProvider = field(repr=False, compare=False)
    downstream_input_provider: GitHubResearchLoveGroupedDownstreamInputProvider = field(repr=False, compare=False)
    publication_input_provider: GitHubResearchLoveGroupedPublicationInputProvider = field(repr=False, compare=False)
    observation_store: SchedulerTemporalObservationStore = field(repr=False, compare=False)
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.schema != EXTERNALLY_MANAGED_DURABLE_PORTS_SCHEMA:
            raise GitHubResearchLoveExternallyManagedComponentBindingError(
                "schéma de ports durables externally-managed non pris en charge"
            )
        _typed_ref("scheduler_ref", self.scheduler_ref, "scheduler:")
        _typed_ref("base_revision_ref", self.base_revision_ref, "context-revision:")
        if not isinstance(self.collection_name, str) or not self.collection_name.strip():
            raise GitHubResearchLoveExternallyManagedComponentBindingError(
                "collection_name doit être non vide"
            )
        if self.embedding_dimension != 384:
            raise GitHubResearchLoveExternallyManagedComponentBindingError(
                "les ports installés doivent conserver la dimension 384"
            )
        for name in ("load_snapshot", "commit_promotion"):
            _method(self.continuation_store, name)
        if not callable(self.step_runner_builder):
            raise TypeError("step_runner_builder doit être callable")
        _methods(self.first_visit_input_provider, ("load",))
        _methods(
            self.grouped_input_provider,
            (
                "load_first_dispatch_command",
                "load_second_dispatch_command",
                "load_pair_stage_input",
            ),
        )
        _methods(
            self.downstream_input_provider,
            (
                "load_recall_command",
                "load_synthesis_command",
                "load_final_deliverable_command",
            ),
        )
        _methods(
            self.publication_input_provider,
            (
                "load_publication_command",
                "load_publication_authorization",
                "load_cycle_closure_result",
            ),
        )
        _methods(self.observation_store, ("initialize_schema", "append_many"))
        if not self.evidence_refs:
            raise GitHubResearchLoveExternallyManagedComponentBindingError(
                "les ports durables doivent exposer une preuve d'installation"
            )
        for value in self.evidence_refs:
            _typed_ref("evidence_ref", value)

    def to_mapping(self) -> Mapping[str, object]:
        return MappingProxyType(
            {
                "schema": self.schema,
                "scheduler_ref": self.scheduler_ref,
                "base_revision_ref": self.base_revision_ref,
                "collection_name": self.collection_name,
                "embedding_dimension": self.embedding_dimension,
                "evidence_refs": self.evidence_refs,
                "postgresql_durable_authority": True,
                "qdrant_projection_and_recall": True,
                "openvino_e5_reused": True,
                "new_backend_opened": False,
                "internal_json_storage_created": False,
                "jsonl_queue_created": False,
            }
        )


def build_github_research_love_externally_managed_installed_components(
    *,
    settings: InstalledRuntimeFactorySettings,
    scheduler: Scheduler,
    config_path: str | os.PathLike[str] | None = None,
    environment: Mapping[str, str] | None = None,
    application_configuration: object,
) -> GitHubResearchLoveExternallyManagedInstalledComponents:
    """Build durable ports around the canonical Scheduler supplied by OpenRC."""

    if not isinstance(scheduler, Scheduler):
        raise TypeError("scheduler doit être le Scheduler canonique")
    env = {} if environment is None else environment
    foundation = build_love_externally_managed_installed_backend_foundation(
        settings=settings,
        scheduler=scheduler,
        config_path=config_path,
        environment=env,
    )
    try:
        _validate_foundation(foundation)
        config = getattr(application_configuration, "config", {})
        service = config.get("github_research_love_service", {}) if isinstance(config, Mapping) else {}
        factories = service.get("factories", {}) if isinstance(service, Mapping) else {}
        factory_ref = str(factories.get("durable_ports", "")).strip() if isinstance(factories, Mapping) else ""
        if not factory_ref:
            raise GitHubResearchLoveExternallyManagedComponentBindingError(
                "fabrique de ports durables absente dans config/config.ini"
            )
        factory = _load_factory(factory_ref)
        provided = factory(
            **_supported_keywords(
                factory,
                {
                    "settings": settings,
                    "config_path": Path(config_path or settings.config_path),
                    "environment": env,
                    "application_configuration": application_configuration,
                    "foundation": foundation,
                    "application_configuration": application_configuration,
                },
            )
        )
        if not isinstance(
            provided,
            GitHubResearchLoveExternallyManagedDurablePorts,
        ):
            raise GitHubResearchLoveExternallyManagedComponentBindingError(
                "la fabrique durable doit retourner le bundle typé r16-r60"
            )
        _validate_alignment(foundation, provided)
        return GitHubResearchLoveExternallyManagedInstalledComponents(
            schema=EXTERNALLY_MANAGED_COMPONENTS_SCHEMA,
            scheduler=foundation.scheduler,
            scheduler_ref=foundation.scheduler_ref,
            command_store=foundation.postgresql_client,
            continuation_store=foundation.postgresql_client,
            step_runner_builder=provided.step_runner_builder,
            first_visit_input_provider=provided.first_visit_input_provider,
            grouped_input_provider=provided.grouped_input_provider,
            downstream_input_provider=provided.downstream_input_provider,
            publication_input_provider=provided.publication_input_provider,
            observation_store=provided.observation_store,
            close_callbacks=tuple(foundation.close_callbacks),
            evidence_refs=_unique_refs(
                tuple(foundation.evidence_refs) + tuple(provided.evidence_refs)
            ),
        )
    except Exception as primary_error:
        for close_error in _close_foundation(foundation):
            primary_error.add_note(
                "Échec secondaire de fermeture d'une ressource installée : "
                f"{type(close_error).__name__}: {close_error}"
            )
        raise


def _validate_foundation(
    foundation: LoveExternallyManagedInstalledBackendFoundation,
) -> None:
    for name in (
        "scheduler",
        "scheduler_ref",
        "command_store",
        "postgresql_client",
        "authority_store",
        "task_launch_transaction",
        "handler_execution_transaction",
        "projection_port",
        "collection",
        "embedder",
        "retrieval_executor",
        "base_revision_ref",
        "close_callbacks",
        "evidence_refs",
    ):
        if not hasattr(foundation, name):
            raise GitHubResearchLoveExternallyManagedComponentBindingError(
                f"la fondation installée n'expose pas {name}"
            )
    _typed_ref("foundation.scheduler_ref", foundation.scheduler_ref, "scheduler:")
    _typed_ref(
        "foundation.base_revision_ref",
        foundation.base_revision_ref,
        "context-revision:",
    )
    if not foundation.close_callbacks:
        raise GitHubResearchLoveExternallyManagedComponentBindingError(
            "la fondation doit posséder ses fermetures installées"
        )


def _validate_alignment(
    foundation: LoveExternallyManagedInstalledBackendFoundation,
    ports: GitHubResearchLoveExternallyManagedDurablePorts,
) -> None:
    if ports.scheduler_ref != foundation.scheduler_ref:
        raise GitHubResearchLoveExternallyManagedComponentBindingError(
            "scheduler_ref des ports durables diverge de la fondation"
        )
    if ports.base_revision_ref != foundation.base_revision_ref:
        raise GitHubResearchLoveExternallyManagedComponentBindingError(
            "base_revision_ref des ports durables diverge de la fondation"
        )
    collection_name = str(getattr(foundation.collection, "collection_name", ""))
    if ports.collection_name != collection_name:
        raise GitHubResearchLoveExternallyManagedComponentBindingError(
            "collection Qdrant des ports durables diverge de la fondation"
        )
    if ports.embedding_dimension != 384:
        raise GitHubResearchLoveExternallyManagedComponentBindingError(
            "dimension des ports durables divergente"
        )
    if ports.continuation_store is not foundation.postgresql_client:
        raise GitHubResearchLoveExternallyManagedComponentBindingError(
            "le store de continuation n'utilise pas le client PostgreSQL cellulaire"
        )


def _load_factory(reference: str) -> Callable[..., object]:
    module_name, separator, function_name = reference.partition(":")
    if not separator or not module_name.strip() or not function_name.strip():
        raise GitHubResearchLoveExternallyManagedComponentBindingError(
            f"{DURABLE_PORT_FACTORY_ENV} doit utiliser module:function"
        )
    try:
        module = import_module(module_name.strip())
    except Exception as exc:
        raise GitHubResearchLoveExternallyManagedComponentBindingError(
            f"impossible d'importer la fabrique durable {module_name.strip()}"
        ) from exc
    factory = getattr(module, function_name.strip(), None)
    if factory is None or not callable(factory):
        raise GitHubResearchLoveExternallyManagedComponentBindingError(
            "la fabrique durable configurée n'est pas callable"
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
    supported = {
        name
        for name, value in signature.parameters.items()
        if value.kind
        in {
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.KEYWORD_ONLY,
        }
    }
    return MappingProxyType(
        {name: value for name, value in available.items() if name in supported}
    )


def _close_foundation(
    foundation: LoveExternallyManagedInstalledBackendFoundation,
) -> tuple[Exception, ...]:
    errors: list[Exception] = []
    for callback in reversed(tuple(foundation.close_callbacks)):
        try:
            callback()
        except Exception as exc:  # noqa: BLE001 — les callbacks ferment plusieurs backends DB-API.
            errors.append(exc)
    return tuple(errors)


def _methods(value: object, names: tuple[str, ...]) -> None:
    for name in names:
        _method(value, name)


def _method(value: object, name: str) -> None:
    if not callable(getattr(value, name, None)):
        raise TypeError(f"{type(value).__name__} doit exposer {name}")


def _typed_ref(name: str, value: object, prefix: str = "") -> None:
    if not isinstance(value, str) or ":" not in value or any(ch.isspace() for ch in value):
        raise GitHubResearchLoveExternallyManagedComponentBindingError(
            f"{name} doit être une référence typée"
        )
    if prefix and not value.startswith(prefix):
        raise GitHubResearchLoveExternallyManagedComponentBindingError(
            f"{name} doit commencer par {prefix}"
        )


def _unique_refs(values: tuple[str, ...]) -> tuple[str, ...]:
    result: list[str] = []
    for value in values:
        _typed_ref("evidence_ref", value)
        if value not in result:
            result.append(value)
    return tuple(result)


__all__ = (
    "DURABLE_PORT_FACTORY_ENV",
    "EXTERNALLY_MANAGED_DURABLE_PORTS_SCHEMA",
    "GitHubResearchLoveExternallyManagedComponentBindingError",
    "GitHubResearchLoveExternallyManagedDurablePorts",
    "build_github_research_love_externally_managed_installed_components",
)
