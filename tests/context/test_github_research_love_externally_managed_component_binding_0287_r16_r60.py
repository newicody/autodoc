from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest

import context.github_research_love_externally_managed_component_binding_0287 as module
from context.autonomous_scheduler_openrc_service_0289 import (
    build_autonomous_scheduler,
)
from context.love_installed_runtime_factory_0287 import InstalledRuntimeFactorySettings


class _CellClient:
    async def claim_or_resume_active(
        self, *, scheduler_ref: str, claimed_at: str
    ) -> str | None:
        del scheduler_ref, claimed_at
        return None

    def put_initial_graph(self, **kwargs: Any) -> Any:
        return None

    def load_snapshot(self, **kwargs: Any) -> Any:
        return None

    def commit_promotion(self, **kwargs: Any) -> Any:
        return None

    def commit_launch(self, **kwargs: Any) -> Any:
        return None

    def commit_outcome(self, **kwargs: Any) -> Any:
        return None


class _FirstProvider:
    def load(self, **kwargs: Any) -> Any:
        return None


class _GroupedProvider:
    def load_first_dispatch_command(self, **kwargs: Any) -> Any:
        return None

    def load_second_dispatch_command(self, **kwargs: Any) -> Any:
        return None

    def load_pair_stage_input(self, **kwargs: Any) -> Any:
        return None


class _DownstreamProvider:
    def load_recall_command(self, **kwargs: Any) -> Any:
        return None

    def load_synthesis_command(self, **kwargs: Any) -> Any:
        return None

    def load_final_deliverable_command(self, **kwargs: Any) -> Any:
        return None


class _PublicationProvider:
    def load_publication_command(self, **kwargs: Any) -> Any:
        return None

    def load_publication_authorization(self, **kwargs: Any) -> Any:
        return None

    def load_cycle_closure_result(self, **kwargs: Any) -> Any:
        return None


class _ObservationStore:
    def initialize_schema(self) -> None:
        return None

    def append_many(self, observations: Any) -> int:
        return len(observations)


class _CommandStore:
    def claim_next_pending(self, **kwargs: Any) -> Any:
        return None


class _StepRunner:
    async def run_ready_task(self, **kwargs: Any) -> Any:
        return None


def _step_runner_builder(**kwargs: Any) -> _StepRunner:
    return _StepRunner()


def _foundation(closed: list[str], scheduler):
    return SimpleNamespace(
        scheduler=scheduler,
        scheduler_ref="scheduler:main",
        command_store=_CommandStore(),
        postgresql_client=_CellClient(),
        authority_store=object(),
        task_launch_transaction=object(),
        handler_execution_transaction=object(),
        projection_port=object(),
        collection=SimpleNamespace(collection_name="autodoc-love"),
        embedder=object(),
        retrieval_executor=object(),
        base_revision_ref="context-revision:love-root",
        close_callbacks=(
            lambda: closed.append("postgresql"),
            lambda: closed.append("qdrant"),
        ),
        evidence_refs=("evidence:foundation",),
    )


def _ports(
    continuation_store: object,
    *,
    collection_name: str = "autodoc-love",
):
    return module.GitHubResearchLoveExternallyManagedDurablePorts(
        schema=module.EXTERNALLY_MANAGED_DURABLE_PORTS_SCHEMA,
        scheduler_ref="scheduler:main",
        base_revision_ref="context-revision:love-root",
        collection_name=collection_name,
        embedding_dimension=384,
        continuation_store=continuation_store,
        step_runner_builder=_step_runner_builder,
        first_visit_input_provider=_FirstProvider(),
        grouped_input_provider=_GroupedProvider(),
        downstream_input_provider=_DownstreamProvider(),
        publication_input_provider=_PublicationProvider(),
        observation_store=_ObservationStore(),
        evidence_refs=("evidence:durable-ports",),
    )


def _settings():
    return cast(InstalledRuntimeFactorySettings, SimpleNamespace(config_path="/tmp/runtime.ini"))


def test_binding_returns_r16_r58_components_without_new_backend(monkeypatch) -> None:
    closed: list[str] = []
    scheduler = build_autonomous_scheduler()
    foundation = _foundation(closed, scheduler)
    ports = _ports(foundation.postgresql_client)
    foundation_arguments: dict[str, Any] = {}

    def build_foundation(**kwargs: Any):
        foundation_arguments.update(kwargs)
        return foundation

    monkeypatch.setattr(
        module,
        "build_love_externally_managed_installed_backend_foundation",
        build_foundation,
    )
    monkeypatch.setattr(module, "_load_factory", lambda value: lambda **kwargs: ports)

    result = module.build_github_research_love_externally_managed_installed_components(
        settings=_settings(),
        scheduler=scheduler,
        environment={},
        application_configuration=SimpleNamespace(
            components={
                "github_research_love_service": {
                    "factories": {"durable_ports": "installed:build"}
                }
            }
        ),
    )

    assert foundation_arguments["scheduler"] is scheduler
    assert result.scheduler is scheduler
    assert result.command_store is foundation.postgresql_client
    assert result.continuation_store is foundation.postgresql_client
    assert result.observation_store is ports.observation_store
    assert result.close_callbacks == foundation.close_callbacks
    assert result.evidence_refs == (
        "evidence:foundation",
        "evidence:durable-ports",
    )
    assert closed == []


def test_alignment_error_closes_foundation_in_reverse_order(monkeypatch) -> None:
    closed: list[str] = []
    scheduler = build_autonomous_scheduler()
    foundation = _foundation(closed, scheduler)
    ports = _ports(
        foundation.postgresql_client,
        collection_name="wrong-collection",
    )
    monkeypatch.setattr(
        module,
        "build_love_externally_managed_installed_backend_foundation",
        lambda **kwargs: foundation,
    )
    monkeypatch.setattr(module, "_load_factory", lambda value: lambda **kwargs: ports)

    with pytest.raises(
        module.GitHubResearchLoveExternallyManagedComponentBindingError,
        match="collection Qdrant",
    ):
        module.build_github_research_love_externally_managed_installed_components(
            settings=_settings(),
            scheduler=scheduler,
            environment={},
            application_configuration=SimpleNamespace(
                components={
                    "github_research_love_service": {
                        "factories": {"durable_ports": "installed:build"}
                    }
                }
            ),
        )

    assert closed == ["qdrant", "postgresql"]


def test_missing_durable_factory_fails_closed(monkeypatch) -> None:
    closed: list[str] = []
    scheduler = build_autonomous_scheduler()
    foundation = _foundation(closed, scheduler)
    monkeypatch.setattr(
        module,
        "build_love_externally_managed_installed_backend_foundation",
        lambda **kwargs: foundation,
    )

    with pytest.raises(
        module.GitHubResearchLoveExternallyManagedComponentBindingError,
        match="fabrique de ports durables absente",
    ):
        module.build_github_research_love_externally_managed_installed_components(
            settings=_settings(),
            scheduler=scheduler,
            environment={},
            application_configuration=SimpleNamespace(components={}),
        )

    assert closed == ["qdrant", "postgresql"]


def test_cleanup_failure_is_recorded_without_masking_alignment_error(monkeypatch) -> None:
    closed: list[str] = []
    scheduler = build_autonomous_scheduler()
    foundation = _foundation(closed, scheduler)
    ports = _ports(
        foundation.postgresql_client,
        collection_name="wrong-collection",
    )

    def fail_qdrant_close() -> None:
        closed.append("qdrant")
        raise RuntimeError("qdrant close failed")

    foundation.close_callbacks = (
        lambda: closed.append("postgresql"),
        fail_qdrant_close,
    )
    monkeypatch.setattr(
        module,
        "build_love_externally_managed_installed_backend_foundation",
        lambda **kwargs: foundation,
    )
    monkeypatch.setattr(module, "_load_factory", lambda value: lambda **kwargs: ports)

    with pytest.raises(
        module.GitHubResearchLoveExternallyManagedComponentBindingError,
        match="collection Qdrant",
    ) as captured:
        module.build_github_research_love_externally_managed_installed_components(
            settings=_settings(),
            scheduler=scheduler,
            environment={},
            application_configuration=SimpleNamespace(
                components={
                    "github_research_love_service": {
                        "factories": {"durable_ports": "installed:build"}
                    }
                }
            ),
        )

    assert closed == ["qdrant", "postgresql"]
    assert any("qdrant close failed" in note for note in captured.value.__notes__)
