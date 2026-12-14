from __future__ import annotations

import sqlite3
from dataclasses import replace
from typing import Any, cast

import pytest

from context.context_revision_scheduler_execution_0287 import (
    TASK_CONTEXT_MUTATION_SCHEMA,
    TASK_CONTEXT_RUNTIME_STATE_SCHEMA,
    InMemorySchedulerTaskMutationPort,
    TaskContextMutation,
    TaskContextRuntimeState,
)
from context.scheduler_task_context_mutation_sql_authority_0287 import (
    PostgreSQLSchedulerTaskMutationPort,
    SchedulerTaskContextMutationSqlAuthorityError,
)

NOW = "2026-12-14T12:00:00Z"


def _state(*, task_ref: str = "specialist-task:one", version: int = 0):
    return TaskContextRuntimeState(
        schema=TASK_CONTEXT_RUNTIME_STATE_SCHEMA,
        task_ref=task_ref,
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


def _mutation(
    *,
    action: str = "rebind_before_start",
    expected_version: int = 0,
    mutation_ref: str = "task-mutation:one",
    fork_task_ref: str | None = None,
):
    return TaskContextMutation(
        schema=TASK_CONTEXT_MUTATION_SCHEMA,
        mutation_ref=mutation_ref,
        decision_ref="scheduler-decision:one",
        task_ref="specialist-task:one",
        action=action,
        expected_state_version=expected_version,
        expected_execution_state="queued",
        from_revision_ref="context-revision:from",
        target_revision_ref="context-revision:target",
        scheduler_policy_ref="scheduler-policy:context-impact",
        policy_decision_id="policy-decision:approved",
        requested_at=NOW,
        fork_task_ref=fork_task_ref,
    )


def _port(connection: sqlite3.Connection):
    runtime = InMemorySchedulerTaskMutationPort((_state(),))
    task_refs = {"specialist-task:one": "scheduler-task:one"}
    port = PostgreSQLSchedulerTaskMutationPort(
        cast(Any, connection),
        runtime,
        scheduler_task_ref_resolver=task_refs.get,
        paramstyle="qmark",
    )
    port.initialize_schema()
    return port, runtime, task_refs


def test_context_binding_and_receipt_are_persisted_without_runtime_snapshot():
    connection = sqlite3.connect(":memory:")
    port, runtime, _task_refs = _port(connection)

    receipt = port.apply(_mutation())

    assert receipt.current_state_version == 1
    assert runtime.state("specialist-task:one").bound_revision_ref == (
        "context-revision:target"
    )
    assert connection.execute(
        "SELECT scheduler_task_ref, bound_revision_ref, context_state_version "
        "FROM scheduler_task_context_bindings WHERE task_ref = ?",
        ("specialist-task:one",),
    ).fetchone() == (
        "scheduler-task:one",
        "context-revision:target",
        1,
    )
    columns = {
        row[1]
        for row in connection.execute(
            "PRAGMA table_info(scheduler_task_context_bindings)"
        )
    }
    assert columns == {
        "task_ref",
        "bound_revision_ref",
        "pending_revision_ref",
        "stale_against_revision_ref",
        "active_checkpoint_ref",
        "context_state_version",
        "scheduler_task_ref",
        "updated_at",
    }


def test_exact_replay_returns_durable_receipt_without_duplicate_rows():
    connection = sqlite3.connect(":memory:")
    port, _runtime, _task_refs = _port(connection)
    mutation = _mutation()

    first = port.apply(mutation)
    replay = port.apply(mutation)

    assert replay == replace(first, replay=True)
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_task_context_mutations"
    ).fetchone() == (1,)


def test_reusing_mutation_reference_with_another_payload_fails_closed():
    connection = sqlite3.connect(":memory:")
    port, _runtime, _task_refs = _port(connection)
    port.apply(_mutation())

    collision = replace(
        _mutation(),
        target_revision_ref="context-revision:other",
    )
    with pytest.raises(
        SchedulerTaskContextMutationSqlAuthorityError,
        match="idempotency collision",
    ):
        port.apply(collision)


def test_stale_context_version_is_rejected_without_sql_mutation():
    connection = sqlite3.connect(":memory:")
    port, _runtime, _task_refs = _port(connection)

    with pytest.raises(SchedulerTaskContextMutationSqlAuthorityError):
        port.apply(_mutation(expected_version=1))

    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_task_context_bindings"
    ).fetchone() == (0,)
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_task_context_mutations"
    ).fetchone() == (0,)


def test_fork_persists_only_the_two_context_bindings_and_receipt():
    connection = sqlite3.connect(":memory:")
    port, runtime, _task_refs = _port(connection)

    receipt = port.apply(
        _mutation(
            action="fork_task",
            fork_task_ref="specialist-task:fork",
        )
    )

    assert receipt.fork_task_ref == "specialist-task:fork"
    assert runtime.state("specialist-task:fork").bound_revision_ref == (
        "context-revision:target"
    )
    assert connection.execute(
        "SELECT task_ref, scheduler_task_ref, bound_revision_ref, "
        "context_state_version "
        "FROM scheduler_task_context_bindings ORDER BY task_ref"
    ).fetchall() == [
        ("specialist-task:fork", None, "context-revision:target", 0),
        ("specialist-task:one", "scheduler-task:one", "context-revision:from", 1),
    ]


def test_fork_binding_is_linked_only_after_scheduler_graph_projection():
    connection = sqlite3.connect(":memory:")
    port, _runtime, task_refs = _port(connection)
    port.apply(
        _mutation(
            action="fork_task",
            fork_task_ref="specialist-task:fork",
        )
    )

    task_refs["specialist-task:fork"] = "scheduler-task:fork"
    port.bind_scheduler_task("specialist-task:fork", "scheduler-task:fork")

    assert connection.execute(
        "SELECT scheduler_task_ref FROM scheduler_task_context_bindings "
        "WHERE task_ref = ?",
        ("specialist-task:fork",),
    ).fetchone() == ("scheduler-task:fork",)


def test_receipt_insert_failure_rolls_back_binding_and_keeps_runtime_unchanged():
    connection = sqlite3.connect(":memory:")
    port, runtime, _task_refs = _port(connection)
    connection.execute(
        """
        CREATE TRIGGER reject_context_receipt
        BEFORE INSERT ON scheduler_task_context_mutations
        BEGIN
            SELECT RAISE(ABORT, 'receipt rejected');
        END
        """
    )
    connection.commit()

    with pytest.raises(SchedulerTaskContextMutationSqlAuthorityError):
        port.apply(_mutation())

    assert runtime.state("specialist-task:one").state_version == 0
    assert connection.execute(
        "SELECT COUNT(*) FROM scheduler_task_context_bindings"
    ).fetchone() == (0,)


def test_autocommit_connection_is_rejected():
    connection = sqlite3.connect(":memory:")
    connection.autocommit = True
    runtime = InMemorySchedulerTaskMutationPort((_state(),))

    with pytest.raises(
        SchedulerTaskContextMutationSqlAuthorityError,
        match="autocommit",
    ):
        PostgreSQLSchedulerTaskMutationPort(
            cast(Any, connection),
            runtime,
            scheduler_task_ref_resolver=lambda _task_ref: "scheduler-task:one",
            paramstyle="qmark",
        )
