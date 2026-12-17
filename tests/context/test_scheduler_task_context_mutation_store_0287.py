from __future__ import annotations

import sqlite3
from dataclasses import replace
from typing import Any, cast

import pytest

from context.context_revision_scheduler_execution_0287 import (
    TASK_CONTEXT_MUTATION_SCHEMA,
    TASK_CONTEXT_RUNTIME_STATE_SCHEMA,
    TaskContextMutation,
    TaskContextRuntimeState,
)
from context.scheduler_task_context_mutation_store_0287 import (
    PostgreSQLTaskContextMutationStore,
    SchedulerTaskContextMutationStoreError,
)

NOW = "2026-12-14T12:00:00Z"


def _state(*, version: int = 0) -> TaskContextRuntimeState:
    return TaskContextRuntimeState(
        schema=TASK_CONTEXT_RUNTIME_STATE_SCHEMA,
        task_ref="specialist-task:one",
        plan_ref="specialist-task-plan:one",
        execution_ref="task-execution:one",
        execution_state="queued",
        bound_revision_ref="context-revision:from",
        state_version=version,
        specialist_ref="specialist:one",
        laboratory_ref="laboratory:one",
        conversation_ref="laboratory-conversation:one",
        return_route_ref="route:return",
    )


def _mutation(*, version: int = 0, fork: str | None = None) -> TaskContextMutation:
    return TaskContextMutation(
        schema=TASK_CONTEXT_MUTATION_SCHEMA,
        mutation_ref="task-mutation:one",
        decision_ref="scheduler-decision:one",
        task_ref="specialist-task:one",
        action="fork_task" if fork else "rebind_before_start",
        expected_state_version=version,
        expected_execution_state="queued",
        from_revision_ref="context-revision:from",
        target_revision_ref="context-revision:target",
        scheduler_policy_ref="scheduler-policy:context-impact",
        policy_decision_id="policy-decision:approved",
        requested_at=NOW,
        fork_task_ref=fork,
    )


class _CommitTrackingConnection(sqlite3.Connection):
    commit_count: int
    rollback_count: int

    def commit(self) -> None:
        self.commit_count += 1
        super().commit()

    def rollback(self) -> None:
        self.rollback_count += 1
        super().rollback()


def _store() -> tuple[PostgreSQLTaskContextMutationStore, sqlite3.Connection]:
    connection = sqlite3.connect(":memory:")
    store = PostgreSQLTaskContextMutationStore(cast(Any, connection), paramstyle="qmark")
    store.initialize_schema()
    return store, connection


def test_sql_service_persists_receipt_and_binding_without_runtime_port() -> None:
    store, connection = _store()
    receipt = store.apply(
        _mutation().to_mapping(),
        _state().to_mapping(),
        "scheduler-task:one",
    )
    assert receipt.current_state_version == 1
    assert connection.execute(
        "SELECT scheduler_task_ref, bound_revision_ref, context_state_version "
        "FROM scheduler_task_context_bindings WHERE task_ref = ?",
        ("specialist-task:one",),
    ).fetchone() == ("scheduler-task:one", "context-revision:target", 1)


def test_replay_and_rejection_close_the_shared_connection_transaction() -> None:
    connection = sqlite3.connect(
        ":memory:",
        factory=_CommitTrackingConnection,
    )
    connection.commit_count = 0
    connection.rollback_count = 0
    store = PostgreSQLTaskContextMutationStore(
        cast(Any, connection),
        paramstyle="qmark",
    )
    store.initialize_schema()
    mutation = _mutation()
    store.apply(
        mutation.to_mapping(),
        _state().to_mapping(),
        "scheduler-task:one",
    )

    previous_commits = connection.commit_count
    replay = store.apply(
        mutation.to_mapping(),
        _state().to_mapping(),
        "scheduler-task:one",
    )
    assert replay.replay is True
    assert connection.commit_count == previous_commits + 1

    previous_rollbacks = connection.rollback_count
    collision = replace(
        mutation,
        target_revision_ref="context-revision:other",
    )
    with pytest.raises(
        SchedulerTaskContextMutationStoreError,
        match="idempotency collision",
    ):
        store.apply(
            collision.to_mapping(),
            _state().to_mapping(),
            "scheduler-task:one",
        )
    assert connection.rollback_count == previous_rollbacks + 1

    previous_rollbacks = connection.rollback_count
    with pytest.raises(SchedulerTaskContextMutationStoreError):
        store.apply(
            _mutation(version=1).to_mapping(),
            _state().to_mapping(),
            "scheduler-task:one",
        )
    assert connection.rollback_count == previous_rollbacks + 1


def test_sql_service_replay_is_idempotent_and_collision_fails_closed() -> None:
    store, connection = _store()
    mutation = _mutation()
    first = store.apply(mutation.to_mapping(), _state().to_mapping(), "scheduler-task:one")
    replay = store.apply(mutation.to_mapping(), _state().to_mapping(), "scheduler-task:one")
    assert replay == replace(first, replay=True)
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_task_context_mutations"
    ).fetchone() == (1,)
    collision = replace(mutation, target_revision_ref="context-revision:other")
    with pytest.raises(SchedulerTaskContextMutationStoreError, match="idempotency collision"):
        store.apply(collision.to_mapping(), _state().to_mapping(), "scheduler-task:one")


def test_sql_service_rejects_stale_runtime_snapshot_without_writing() -> None:
    store, connection = _store()
    with pytest.raises(SchedulerTaskContextMutationStoreError):
        store.apply(_mutation(version=1).to_mapping(), _state().to_mapping(), "scheduler-task:one")
    assert connection.execute("SELECT COUNT(*) FROM scheduler_task_context_bindings").fetchone() == (0,)
    assert connection.execute("SELECT COUNT(*) FROM scheduler_task_context_mutations").fetchone() == (0,)


def test_sql_service_stages_fork_binding_without_scheduler_identity() -> None:
    store, connection = _store()
    receipt = store.apply(
        _mutation(fork="specialist-task:fork").to_mapping(),
        _state().to_mapping(),
        "scheduler-task:one",
    )
    assert receipt.fork_task_ref == "specialist-task:fork"
    assert connection.execute(
        "SELECT task_ref, scheduler_task_ref, bound_revision_ref "
        "FROM scheduler_task_context_bindings ORDER BY task_ref"
    ).fetchall() == [
        ("specialist-task:fork", None, "context-revision:target"),
        ("specialist-task:one", "scheduler-task:one", "context-revision:from"),
    ]
