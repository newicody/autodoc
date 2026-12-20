from __future__ import annotations

from types import SimpleNamespace
from typing import cast

import context.love_postgresql_authority_binding_0287 as module
from context.love_manual_runtime_configuration_0287 import (
    ManualInstalledRuntimeSettings,
)


class _Connection:
    autocommit = False


class _AuthorityStore:
    def __init__(self, connection: object, policy: object) -> None:
        self.connection = connection
        self.policy = policy
        self.initialized = False
        self.close_count = 0

    def initialize_schema(self) -> None:
        self.initialized = True

    def close(self) -> None:
        self.close_count += 1


class _CommandStore:
    def __init__(self, connection: object, policy: object) -> None:
        self.connection = connection
        self.policy = policy
        self.initialized = False

    def initialize_schema(self) -> None:
        self.initialized = True


class _LaunchTransaction:
    def __init__(
        self,
        connection: object,
        *,
        paramstyle: str,
    ) -> None:
        self.connection = connection
        self.paramstyle = paramstyle
        self.initialized = False

    def initialize_schema(self) -> None:
        self.initialized = True


class _ExecutionTransaction(_LaunchTransaction):
    pass


def _settings() -> ManualInstalledRuntimeSettings:
    postgresql = SimpleNamespace(
        host="127.0.0.1",
        port=5432,
        database="autodoc",
        user="autodoc",
        password="test-password",
        sslmode="disable",
        connect_timeout_seconds=5,
        schema_name="autodoc",
    )
    return cast(ManualInstalledRuntimeSettings, SimpleNamespace(
        runtime_ref="runtime:love-installed",
        sql_authority_ref="sql-authority:love-postgresql",
        base_revision_ref="context-revision:love-root",
        config_path="config/love_installed_runtime.ini",
        postgresql=postgresql,
    ))


def test_binding_reuses_one_owned_connection_for_all_sql_ports(monkeypatch) -> None:
    connection = _Connection()
    verified: list[tuple[object, object]] = []

    monkeypatch.setattr(module, "DbApiContextRevisionAuthorityStore", _AuthorityStore)
    monkeypatch.setattr(module, "DbApiGitHubResearchSchedulerCommandStore", _CommandStore)
    monkeypatch.setattr(module, "DbApiSchedulerTaskLaunchTransaction", _LaunchTransaction)
    monkeypatch.setattr(
        module,
        "DbApiSchedulerHandlerExecutionTransaction",
        _ExecutionTransaction,
    )
    monkeypatch.setattr(
        module,
        "_verify_postgresql_schema",
        lambda value, settings: verified.append((value, settings)),
    )
    monkeypatch.setattr(
        module,
        "ensure_love_base_revision",
        lambda authority_store, settings: module.LovePostgreSqlBaseRevisionSeedReceipt(
            schema=module.LOVE_POSTGRESQL_BASE_REVISION_SEED_SCHEMA,
            revision_ref="context-revision:love-root",
            context_ref="context:love-root",
            inserted=True,
            idempotent_replay=False,
        ),
    )

    binding = module.open_love_postgresql_authority(
        _settings(),
        connector=lambda **kwargs: connection,
    )

    assert verified and verified[0][0] is connection
    assert verified[0][1].schema_name == "autodoc"
    authority_store = cast(_AuthorityStore, binding.authority_store)
    assert authority_store.connection is connection
    assert binding.scheduler_command_store is not None
    command_store = cast(_CommandStore, binding.scheduler_command_store)
    assert command_store.connection is connection
    transaction_value = binding.scheduler_task_launch_transaction
    assert transaction_value is not None
    transaction = cast(_LaunchTransaction, transaction_value)
    assert transaction.connection is connection
    assert transaction.paramstyle == "format"
    assert transaction.initialized is False
    assert binding.receipt.boundaries["scheduler_task_launch_schema_initialized"] is True
    assert binding.receipt.boundaries["schema_verified_at_runtime"] is True
    assert binding.receipt.boundaries["schema_initialized_idempotently"] is False
    assert binding.receipt.boundaries["scheduler_task_launch_transaction_bound"] is True
    assert binding.receipt.boundaries["scheduler_task_launch_uses_owned_connection"] is True
    assert binding.receipt.boundaries["scheduler_task_launch_handler_executed"] is False
    completion_value = binding.scheduler_handler_execution_transaction
    assert completion_value is not None
    completion = cast(_ExecutionTransaction, completion_value)
    assert completion.connection is connection
    assert completion.paramstyle == "format"
    assert completion.initialized is False
    assert (
        binding.receipt.boundaries[
            "scheduler_handler_execution_transaction_bound"
        ]
        is True
    )
    assert (
        binding.receipt.boundaries[
            "scheduler_handler_execution_uses_owned_connection"
        ]
        is True
    )
    assert (
        binding.receipt.boundaries["scheduler_handler_execution_replayed"]
        is False
    )

    binding.close()
    binding.close()
    assert authority_store.close_count == 1
