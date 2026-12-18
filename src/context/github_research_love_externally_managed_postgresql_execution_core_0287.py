"""Compose Scheduler execution through the installed PostgreSQL cell client.

The foundation owns the canonical Scheduler and the PostgreSQL component
binding. That component retains the connection, continuation store and SQL
transactions. This module gives the existing PostgreSqlCellClient to the
bounded cycle and step runner; it does not construct a second SQL store or
expose DB-API objects to handler execution.

No backend, Scheduler, Dispatcher, EventBus, thread, process, JSON store or
JSONL queue is created here.
"""

from __future__ import annotations

import inspect
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from importlib import import_module
from types import MappingProxyType
from typing import cast

from context.love_externally_managed_installed_backend_foundation_0287 import (
    LoveExternallyManagedInstalledBackendFoundation,
)
from context.love_postgresql_shared_adapter_port_0287 import (
    LovePostgreSqlSharedAdapterPort,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from kernel.scheduler_canonical_continuation import (
    SchedulerDurableContinuationStore,
    SchedulerReadyTaskStepRunner,
)
from kernel.scheduler_handler_execution_completion import (
    SchedulerHandlerExecutionTransaction,
)
from kernel.scheduler_task_launch_preparation import SchedulerTaskLaunchTransaction

POSTGRESQL_EXECUTION_CORE_SCHEMA = (
    "missipy.github.research_love_postgresql_execution_core.v1"
)
TRANSACTIONAL_STEP_RUNNER_FACTORY_ENV = (
    "AUTODOC_GITHUB_RESEARCH_TRANSACTIONAL_STEP_RUNNER_FACTORY"
)


class GitHubResearchLovePostgreSqlExecutionCoreError(RuntimeError):
    """Raised when the shared PostgreSQL execution core cannot fail closed."""


@dataclass(frozen=True, slots=True)
class GitHubResearchLovePostgreSqlExecutionCore:
    """Continuation and step runner bound to the installed PostgreSQL cell client."""

    schema: str
    adapter_port: LovePostgreSqlSharedAdapterPort = field(
        repr=False,
        compare=False,
    )
    continuation_store: SchedulerDurableContinuationStore = field(
        repr=False,
        compare=False,
    )
    step_runner_builder: Callable[..., SchedulerReadyTaskStepRunner] = field(
        repr=False,
        compare=False,
    )
    task_launch_transaction: SchedulerTaskLaunchTransaction = field(
        repr=False,
        compare=False,
    )
    handler_execution_transaction: SchedulerHandlerExecutionTransaction = field(
        repr=False,
        compare=False,
    )
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.schema != POSTGRESQL_EXECUTION_CORE_SCHEMA:
            raise GitHubResearchLovePostgreSqlExecutionCoreError(
                "schéma du noyau d'exécution PostgreSQL non pris en charge"
            )
        if not isinstance(self.adapter_port, LovePostgreSqlSharedAdapterPort):
            raise TypeError(
                "adapter_port doit être le port PostgreSQL partagé"
            )
        _methods(
            self.continuation_store,
            ("load_snapshot", "commit_promotion"),
        )
        if not callable(self.step_runner_builder):
            raise TypeError("step_runner_builder doit être callable")
        _methods(self.task_launch_transaction, ("commit_launch",))
        _methods(self.handler_execution_transaction, ("commit_outcome",))
        if not self.evidence_refs:
            raise GitHubResearchLovePostgreSqlExecutionCoreError(
                "le noyau d'exécution PostgreSQL doit exposer une preuve"
            )
        for value in self.evidence_refs:
            _typed_ref("evidence_ref", value)

    def to_mapping(self) -> Mapping[str, object]:
        return MappingProxyType(
            {
                "schema": self.schema,
                "evidence_refs": self.evidence_refs,
                "postgresql_connection_reused": True,
                "task_launch_transaction_reused": True,
                "handler_execution_transaction_reused": True,
                "scheduler_created": False,
                "new_backend_opened": False,
                "raw_connection_exposed": False,
                "internal_json_storage_created": False,
                "jsonl_queue_created": False,
            }
        )


def build_github_research_love_postgresql_execution_core(
    *,
    foundation: LoveExternallyManagedInstalledBackendFoundation,
    environment: Mapping[str, str] | None = None,
    application_configuration: object,
) -> GitHubResearchLovePostgreSqlExecutionCore:
    """Build continuation and step execution on the already-owned SQL port."""

    if not isinstance(
        foundation,
        LoveExternallyManagedInstalledBackendFoundation,
    ):
        raise TypeError(
            "foundation doit être LoveExternallyManagedInstalledBackendFoundation"
        )

    adapter_port = foundation.postgresql_adapter_port
    if not isinstance(adapter_port, LovePostgreSqlSharedAdapterPort):
        raise TypeError(
            "foundation.postgresql_adapter_port doit être le port partagé"
        )
    _methods(foundation.task_launch_transaction, ("commit_launch",))
    _methods(foundation.handler_execution_transaction, ("commit_outcome",))

    env = os.environ if environment is None else environment
    client = foundation.postgresql_client
    if not isinstance(client, PostgreSqlCellClient):
        raise GitHubResearchLovePostgreSqlExecutionCoreError(
            "la fondation doit fournir son client PostgreSQL cellulaire"
        )
    _methods(
        client,
        (
            "claim_or_resume_active",
            "load_snapshot",
            "commit_promotion",
            "commit_launch",
            "commit_outcome",
        ),
    )
    config = getattr(application_configuration, "config", {})
    service = config.get("github_research_love_service", {}) if isinstance(config, Mapping) else {}
    factories = service.get("factories", {}) if isinstance(service, Mapping) else {}
    factory_ref = str(factories.get("transactional_step_runner", "")).strip() if isinstance(factories, Mapping) else ""
    step_runner_factory = _load_required_factory(factory_ref)

    continuation_store = client
    step_runner_builder = _build_bound_step_runner_builder(
        foundation=foundation,
        postgresql_client=client,
        continuation_store=continuation_store,
        factory=step_runner_factory,
    )

    return GitHubResearchLovePostgreSqlExecutionCore(
        schema=POSTGRESQL_EXECUTION_CORE_SCHEMA,
        adapter_port=adapter_port,
        continuation_store=cast(
            SchedulerDurableContinuationStore,
            continuation_store,
        ),
        step_runner_builder=cast(
            Callable[..., SchedulerReadyTaskStepRunner],
            step_runner_builder,
        ),
        task_launch_transaction=client,
        handler_execution_transaction=client,
        evidence_refs=(
            "evidence:github-research-love-postgresql-execution-core-r16-r64",
            "evidence:shared-postgresql-continuation-and-step-runner",
        ),
    )


def _build_bound_step_runner_builder(
    *,
    foundation: LoveExternallyManagedInstalledBackendFoundation,
    postgresql_client: PostgreSqlCellClient,
    continuation_store: object,
    factory: Callable[..., object],
) -> Callable[..., object]:
    """Return a builder whose installed authority objects cannot be replaced."""

    def build_step_runner(**runtime_components: object) -> object:
        available = dict(runtime_components)
        for forbidden in ("foundation", "authority_store", "postgresql_adapter_port"):
            available.pop(forbidden, None)
        available.update(
            {
                "scheduler": foundation.scheduler,
                "dispatcher": foundation.dispatcher,
                "scheduler_ref": foundation.scheduler_ref,
                "postgresql_client": postgresql_client,
                "command_store": postgresql_client,
                "continuation_store": continuation_store,
                "task_launch_transaction": postgresql_client,
                "handler_execution_transaction": postgresql_client,
                "projection_port": foundation.projection_port,
                "embedder": foundation.embedder,
                "retrieval_executor": foundation.retrieval_executor,
            }
        )
        runner = factory(**_supported_keywords(factory, available))
        _methods(runner, ("run_ready_task",))
        return runner

    return build_step_runner


def _load_required_factory(reference: str) -> Callable[..., object]:
    reference = str(reference).strip()
    if not reference:
        raise GitHubResearchLovePostgreSqlExecutionCoreError(
            "fabrique transactional_step_runner absente dans config/config.ini"
        )
    module_name, separator, function_name = reference.partition(":")
    if not separator or not module_name.strip() or not function_name.strip():
        raise GitHubResearchLovePostgreSqlExecutionCoreError(
            "transactional_step_runner doit utiliser module:function"
        )
    try:
        module = import_module(module_name.strip())
    except Exception as exc:
        raise GitHubResearchLovePostgreSqlExecutionCoreError(
            "impossible d'importer la fabrique transactional_step_runner"
        ) from exc
    factory = getattr(module, function_name.strip(), None)
    if not callable(factory):
        raise GitHubResearchLovePostgreSqlExecutionCoreError(
            "la fabrique transactional_step_runner configurée dans config.ini n'est pas callable"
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


def _methods(value: object, names: tuple[str, ...]) -> None:
    for name in names:
        if not callable(getattr(value, name, None)):
            raise TypeError(f"{type(value).__name__} doit exposer {name}")


def _typed_ref(name: str, value: object) -> None:
    if (
        not isinstance(value, str)
        or ":" not in value
        or any(character.isspace() for character in value)
    ):
        raise GitHubResearchLovePostgreSqlExecutionCoreError(
            f"{name} doit être une référence typée"
        )


__all__ = (
    "POSTGRESQL_EXECUTION_CORE_SCHEMA",
    "TRANSACTIONAL_STEP_RUNNER_FACTORY_CONFIG_KEY",
    "GitHubResearchLovePostgreSqlExecutionCore",
    "GitHubResearchLovePostgreSqlExecutionCoreError",
    "build_github_research_love_postgresql_execution_core",
)
