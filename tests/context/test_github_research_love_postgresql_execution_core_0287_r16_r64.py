from __future__ import annotations

from typing import Any, cast

import pytest

from context import (
    github_research_love_externally_managed_postgresql_execution_core_0287 as module,
)
from context.love_externally_managed_installed_backend_foundation_0287 import (
    LoveExternallyManagedInstalledBackendFoundation,
)
from context.love_postgresql_shared_adapter_port_0287 import (
    LOVE_POSTGRESQL_SHARED_ADAPTER_PORT_SCHEMA,
    LovePostgreSqlSharedAdapterPort,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient


class _Connection:
    def cursor(self):
        return object()

    def commit(self):
        return None

    def rollback(self):
        return None


class _LaunchTransaction:
    def commit_launch(self, **kwargs):
        return kwargs


class _FinishTransaction:
    def commit_outcome(self, **kwargs):
        return kwargs


class _Runner:
    def __init__(self, **values) -> None:
        self.values = values

    async def run_ready_task(self, **kwargs):
        return kwargs


def _foundation(
    *,
    port: LovePostgreSqlSharedAdapterPort,
    launch: object,
    finish: object,
) -> LoveExternallyManagedInstalledBackendFoundation:
    value = object.__new__(LoveExternallyManagedInstalledBackendFoundation)
    for name, item in {
        "scheduler": object(),
        "dispatcher": object(),
        "scheduler_ref": "scheduler:love-installed",
        "authority_store": object(),
        "postgresql_adapter_port": port,
        "postgresql_client": PostgreSqlCellClient(object()),
        "command_store": object(),
        "task_launch_transaction": launch,
        "handler_execution_transaction": finish,
        "projection_port": object(),
        "embedder": object(),
        "retrieval_executor": object(),
    }.items():
        object.__setattr__(value, name, item)
    return value


def test_core_reuses_cellular_client_over_shared_postgresql_authority(
    monkeypatch,
) -> None:
    connection = _Connection()
    port = LovePostgreSqlSharedAdapterPort(
        schema=LOVE_POSTGRESQL_SHARED_ADAPTER_PORT_SCHEMA,
        sql_authority_ref="sql-authority:love-postgresql",
        paramstyle="format",
        _connection=connection,
    )
    launch = _LaunchTransaction()
    finish = _FinishTransaction()
    foundation = _foundation(port=port, launch=launch, finish=finish)

    def runner_factory(**kwargs):
        return _Runner(**kwargs)

    monkeypatch.setattr(
        module,
        "_load_required_factory",
        lambda reference: runner_factory,
    )

    core = module.build_github_research_love_postgresql_execution_core(
        foundation=foundation,
        environment={},
        application_configuration=SimpleNamespace(
            config={
                "github_research_love_service": {
                    "factories": {
                        "transactional_step_runner": "installed:build"
                    }
                }
            }
        ),
    )

    assert core.adapter_port is port
    assert core.continuation_store is foundation.postgresql_client
    assert core.task_launch_transaction is foundation.postgresql_client
    assert core.handler_execution_transaction is foundation.postgresql_client

    replacement_launch = object()
    runner = core.step_runner_builder(
        custom_ref="custom:test",
        task_launch_transaction=replacement_launch,
    )
    runner_values = cast(Any, runner).values
    assert runner_values["task_launch_transaction"] is foundation.postgresql_client
    assert runner_values["handler_execution_transaction"] is foundation.postgresql_client
    assert runner_values["continuation_store"] is core.continuation_store
    assert "foundation" not in runner_values
    assert "authority_store" not in runner_values
    assert "postgresql_adapter_port" not in runner_values
    assert runner_values["postgresql_client"] is foundation.postgresql_client
    assert runner_values["custom_ref"] == "custom:test"

    mapping = core.to_mapping()
    assert mapping["postgresql_connection_reused"] is True
    assert mapping["task_launch_transaction_reused"] is True
    assert mapping["handler_execution_transaction_reused"] is True
    assert mapping["new_backend_opened"] is False


def test_missing_step_runner_factory_fails_closed() -> None:
    with pytest.raises(
        module.GitHubResearchLovePostgreSqlExecutionCoreError,
        match="fabrique transactional_step_runner absente dans config/config.ini",
    ):
        module._load_required_factory("")
