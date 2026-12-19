from __future__ import annotations

import sqlite3
from typing import Any, cast

import pytest

from context.github_research_love_postgresql_continuation_store_0287 import (
    DbApiGitHubResearchLovePostgreSqlContinuationStore,
    GitHubResearchLovePostgreSqlContinuationStoreError,
    build_github_research_love_postgresql_continuation_store,
)
from kernel.scheduler_canonical_continuation import SchedulerDurableGraphSnapshot
from kernel.scheduler_task_graph import SchedulerTaskGraph
from kernel.scheduler_task_model import SchedulerTask, SchedulerTaskState

NOW = "2026-07-20T12:00:00Z"
PROMOTED = "2026-07-20T12:00:01Z"


class _TransactionProbe:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.commits = 0
        self.rollbacks = 0

    def cursor(self) -> sqlite3.Cursor:
        return self.connection.cursor()

    def commit(self) -> None:
        self.commits += 1
        self.connection.commit()

    def rollback(self) -> None:
        self.rollbacks += 1
        self.connection.rollback()


def _shared_tables(connection: sqlite3.Connection) -> None:
    statements = (
        "CREATE TABLE scheduler_tasks (task_ref TEXT PRIMARY KEY, command_ref TEXT NOT NULL, task_kind_ref TEXT NOT NULL, capability_ref TEXT NOT NULL, contract_version INTEGER NOT NULL, state TEXT NOT NULL, state_version INTEGER NOT NULL, initial_priority INTEGER NOT NULL, effective_priority INTEGER NOT NULL, max_attempts INTEGER NOT NULL, attempt_count INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, parent_task_ref TEXT NOT NULL, retry_not_before TEXT NOT NULL DEFAULT '', task_digest TEXT NOT NULL)",
        "CREATE TABLE scheduler_task_dependencies (task_ref TEXT NOT NULL, ordinal INTEGER NOT NULL, dependency_task_ref TEXT NOT NULL, dependency_kind TEXT NOT NULL, PRIMARY KEY(task_ref, ordinal))",
        "CREATE TABLE scheduler_task_context_refs (task_ref TEXT NOT NULL, ordinal INTEGER NOT NULL, context_ref TEXT NOT NULL, PRIMARY KEY(task_ref, ordinal))",
        "CREATE TABLE scheduler_task_evidence_refs (task_ref TEXT NOT NULL, ordinal INTEGER NOT NULL, evidence_ref TEXT NOT NULL, PRIMARY KEY(task_ref, ordinal))",
        "CREATE TABLE scheduler_task_transitions (transition_ref TEXT PRIMARY KEY, task_ref TEXT NOT NULL, from_state TEXT NOT NULL, to_state TEXT NOT NULL, state_version INTEGER NOT NULL, occurred_at TEXT NOT NULL, actor_ref TEXT NOT NULL, cause_ref TEXT NOT NULL, transition_digest TEXT NOT NULL UNIQUE)",
        "CREATE TABLE scheduler_task_launch_transactions (transaction_ref TEXT PRIMARY KEY, command_ref TEXT NOT NULL, committed_at TEXT NOT NULL)",
        "CREATE TABLE scheduler_handler_execution_transactions (transaction_ref TEXT PRIMARY KEY, command_ref TEXT NOT NULL, released_at TEXT NOT NULL)",
    )
    for statement in statements:
        connection.execute(statement)
    connection.commit()



def _registered_store() -> tuple[
    sqlite3.Connection,
    DbApiGitHubResearchLovePostgreSqlContinuationStore,
    SchedulerTask,
    SchedulerDurableGraphSnapshot,
]:
    connection = sqlite3.connect(":memory:")
    _shared_tables(connection)
    store = DbApiGitHubResearchLovePostgreSqlContinuationStore(
        cast(Any, connection),
        scheduler_ref="scheduler:canonical",
        paramstyle="qmark",
    )
    store.initialize_schema()
    task = SchedulerTask.plan(
        task_ref="scheduler-task:first",
        command_ref="scheduler-command:research-15",
        task_kind_ref="task-kind:research",
        capability_ref="capability:love-first-visit",
        contract_version=1,
        priority=50,
        max_attempts=1,
        created_at=NOW,
    )
    graph = SchedulerTaskGraph.create(
        graph_ref="scheduler-task-graph:research-15",
        command_ref=task.command_ref,
        created_at=NOW,
        tasks=(task,),
    )
    initial = store.put_initial_graph(
        graph=graph,
        scheduler_ref="scheduler:canonical",
        source_transaction_ref="scheduler-graph-bootstrap:research-15",
    )
    return connection, store, task, initial


def test_register_promote_and_reload_graph_on_same_connection() -> None:
    connection = sqlite3.connect(":memory:")
    _shared_tables(connection)
    store = DbApiGitHubResearchLovePostgreSqlContinuationStore(
        cast(Any, connection),
        scheduler_ref="scheduler:canonical",
        paramstyle="qmark",
    )
    store.initialize_schema()
    task = SchedulerTask.plan(
        task_ref="scheduler-task:first",
        command_ref="scheduler-command:research-15",
        task_kind_ref="task-kind:research",
        capability_ref="capability:love-first-visit",
        contract_version=1,
        priority=50,
        max_attempts=1,
        created_at=NOW,
    )
    graph = SchedulerTaskGraph.create(
        graph_ref="scheduler-task-graph:research-15",
        command_ref=task.command_ref,
        created_at=NOW,
        tasks=(task,),
    )
    initial = store.put_initial_graph(
        graph=graph,
        scheduler_ref="scheduler:canonical",
        source_transaction_ref="scheduler-graph-bootstrap:research-15",
    )
    probe = _TransactionProbe(connection)
    store._connection = cast(Any, probe)
    assert initial.durable_revision == 1
    assert initial.graph.graph_digest == graph.graph_digest
    promotion = initial.graph.promote_ready(
        occurred_at=PROMOTED,
        actor_ref="scheduler:canonical",
        cause_ref="scheduler-command:research-15",
    )
    committed = store.commit_promotion(
        snapshot=initial,
        promotion=promotion,
        committed_at=PROMOTED,
        actor_ref="scheduler:canonical",
        cause_ref="scheduler-command:research-15",
    )
    assert committed.durable_revision == 2
    assert committed.graph.task(task.task_ref).state is SchedulerTaskState.READY
    assert committed.graph.graph_digest == promotion.graph.graph_digest
    assert committed.source_transaction_ref.startswith("scheduler-graph-promotion:")
    assert probe.commits == 2
    assert probe.rollbacks == 0

    replayed = store.commit_promotion(
        snapshot=initial,
        promotion=promotion,
        committed_at=PROMOTED,
        actor_ref="scheduler:canonical",
        cause_ref="scheduler-command:research-15",
    )
    assert replayed == committed
    assert probe.commits == 3
    assert probe.rollbacks == 0


def test_retry_deadline_round_trips_and_blocks_early_promotion() -> None:
    connection = sqlite3.connect(":memory:")
    _shared_tables(connection)
    store = DbApiGitHubResearchLovePostgreSqlContinuationStore(
        cast(Any, connection),
        scheduler_ref="scheduler:canonical",
        paramstyle="qmark",
    )
    store.initialize_schema()
    planned = SchedulerTask.plan(
        task_ref="scheduler-task:retry-deadline",
        command_ref="scheduler-command:retry-deadline",
        task_kind_ref="task-kind:retry-deadline",
        capability_ref="capability:retry-deadline",
        contract_version=1,
        priority=50,
        max_attempts=2,
        created_at=NOW,
    )
    waiting = planned._rebuild(
        state=SchedulerTaskState.RETRY_WAIT,
        state_version=2,
        updated_at="2026-07-20T12:01:00Z",
        attempt_count=1,
        retry_not_before="2026-07-20T12:05:00Z",
    )
    graph = SchedulerTaskGraph.create(
        graph_ref="scheduler-task-graph:retry-deadline",
        command_ref=waiting.command_ref,
        created_at=waiting.updated_at,
        tasks=(waiting,),
    )
    assert graph.updated_at == waiting.updated_at
    store.put_initial_graph(
        graph=graph,
        scheduler_ref="scheduler:canonical",
        source_transaction_ref="scheduler-graph-bootstrap:retry-deadline",
    )
    reloaded = store.load_snapshot(
        command_ref=waiting.command_ref,
        scheduler_ref="scheduler:canonical",
        loaded_at="2026-07-20T12:02:00Z",
    )
    assert reloaded.graph.task(waiting.task_ref).retry_not_before == (
        "2026-07-20T12:05:00Z"
    )

    early = reloaded.graph.promote_ready(
        occurred_at="2026-07-20T12:04:59Z",
        actor_ref="scheduler:canonical",
        cause_ref="scheduler-cause:retry-check",
    )
    assert early.changed is False
    assert early.plan.evaluations[0].retry_backoff_active is True

    due = reloaded.graph.promote_ready(
        occurred_at="2026-07-20T12:05:00Z",
        actor_ref="scheduler:canonical",
        cause_ref="scheduler-cause:retry-window-expired",
    )
    committed = store.commit_promotion(
        snapshot=reloaded,
        promotion=due,
        committed_at="2026-07-20T12:05:00Z",
        actor_ref="scheduler:canonical",
        cause_ref="scheduler-cause:retry-window-expired",
    )
    ready = committed.graph.task(waiting.task_ref)
    assert ready.state is SchedulerTaskState.READY
    assert ready.retry_not_before == ""


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE scheduler_tasks SET contract_version = ? WHERE task_ref = ?",
        "UPDATE scheduler_tasks SET state_version = ? WHERE task_ref = ?",
        "UPDATE scheduler_tasks SET initial_priority = ? WHERE task_ref = ?",
        "UPDATE scheduler_tasks SET effective_priority = ? WHERE task_ref = ?",
        "UPDATE scheduler_tasks SET max_attempts = ? WHERE task_ref = ?",
        "UPDATE scheduler_tasks SET attempt_count = ? WHERE task_ref = ?",
    ],
)
def test_snapshot_rejects_malformed_numeric_task_fields(statement: str) -> None:
    _connection, store, task, _initial = _registered_store()
    _connection.execute(statement, ("not-an-integer", task.task_ref))

    with pytest.raises(
        GitHubResearchLovePostgreSqlContinuationStoreError,
        match="SQL doit être un entier",
    ):
        store.load_snapshot(
            command_ref=task.command_ref,
            scheduler_ref="scheduler:canonical",
            loaded_at=NOW,
        )


def test_snapshot_read_commits_and_failed_read_rolls_back() -> None:
    connection, store, task, _initial = _registered_store()
    probe = _TransactionProbe(connection)
    store._connection = cast(Any, probe)

    snapshot = store.load_snapshot(
        command_ref=task.command_ref,
        scheduler_ref="scheduler:canonical",
        loaded_at=NOW,
    )
    assert snapshot.durable_revision == 1
    assert probe.commits == 1
    assert probe.rollbacks == 0

    connection.execute(
        "UPDATE scheduler_tasks SET state_version = ? WHERE task_ref = ?",
        ("invalid", task.task_ref),
    )
    with pytest.raises(
        GitHubResearchLovePostgreSqlContinuationStoreError,
        match="SQL doit être un entier",
    ):
        store.load_snapshot(
            command_ref=task.command_ref,
            scheduler_ref="scheduler:canonical",
            loaded_at=NOW,
        )
    assert probe.commits == 1
    assert probe.rollbacks == 1


def test_factory_rejects_non_string_authority_reference() -> None:
    with pytest.raises(
        GitHubResearchLovePostgreSqlContinuationStoreError,
        match="authority_ref doit être une chaîne",
    ):
        build_github_research_love_postgresql_continuation_store(
            cast(Any, sqlite3.connect(":memory:")),
            scheduler_ref="scheduler:canonical",
            authority_ref=object(),
        )
