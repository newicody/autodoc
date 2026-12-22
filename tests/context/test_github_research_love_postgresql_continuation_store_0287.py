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
from kernel.scheduler_task_graph import (
    SchedulerTaskBarrier,
    SchedulerTaskBarrierKind,
    SchedulerTaskBranchCondition,
    SchedulerTaskBranchGate,
    SchedulerTaskBranchMode,
    SchedulerTaskBranchRule,
    SchedulerTaskGraph,
)
from kernel.scheduler_task_model import (
    SchedulerTask,
    SchedulerTaskDependency,
    SchedulerTaskDependencyKind,
    SchedulerTaskState,
)

NOW = "2026-07-20T12:00:00Z"
PROMOTED = "2026-07-20T12:00:01Z"


class _TransactionProbe:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.commits = 0
        self.rollbacks = 0
        self.select_count = 0

    def cursor(self) -> _CountingCursor:
        return _CountingCursor(self.connection.cursor(), self)

    def commit(self) -> None:
        self.commits += 1
        self.connection.commit()

    def rollback(self) -> None:
        self.rollbacks += 1
        self.connection.rollback()


class _CountingCursor:
    def __init__(
        self,
        cursor: sqlite3.Cursor,
        probe: _TransactionProbe,
    ) -> None:
        self._cursor = cursor
        self._probe = probe

    def execute(
        self,
        statement: str,
        parameters: tuple[object, ...] = (),
    ) -> sqlite3.Cursor:
        if statement.lstrip().upper().startswith(("SELECT", "WITH")):
            self._probe.select_count += 1
        return self._cursor.execute(statement, parameters)

    def fetchone(self) -> Any:
        return self._cursor.fetchone()

    def fetchall(self) -> list[Any]:
        return self._cursor.fetchall()

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    def close(self) -> None:
        self._cursor.close()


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
    assert probe.select_count == 15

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
    assert probe.select_count == 23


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



def test_snapshot_batches_task_and_graph_relationship_reads() -> None:
    connection = sqlite3.connect(":memory:")
    _shared_tables(connection)
    store = DbApiGitHubResearchLovePostgreSqlContinuationStore(
        cast(Any, connection),
        scheduler_ref="scheduler:canonical",
        paramstyle="qmark",
    )
    store.initialize_schema()

    root = SchedulerTask.plan(
        task_ref="scheduler-task:batch-root",
        command_ref="scheduler-command:batch",
        task_kind_ref="task-kind:batch-root",
        capability_ref="capability:batch",
        contract_version=1,
        priority=80,
        max_attempts=2,
        created_at=NOW,
        context_refs=("context:root",),
        evidence_refs=("evidence:root",),
    )
    left = SchedulerTask.plan(
        task_ref="scheduler-task:batch-left",
        command_ref=root.command_ref,
        task_kind_ref="task-kind:batch-left",
        capability_ref="capability:batch",
        contract_version=1,
        priority=60,
        max_attempts=2,
        created_at=NOW,
        parent_task_ref=root.task_ref,
        dependencies=(
            SchedulerTaskDependency(
                task_ref=root.task_ref,
                kind=SchedulerTaskDependencyKind.SUCCEEDED,
            ),
        ),
        context_refs=("context:left",),
        evidence_refs=("evidence:left",),
    )
    right = SchedulerTask.plan(
        task_ref="scheduler-task:batch-right",
        command_ref=root.command_ref,
        task_kind_ref="task-kind:batch-right",
        capability_ref="capability:batch",
        contract_version=1,
        priority=60,
        max_attempts=2,
        created_at=NOW,
        parent_task_ref=root.task_ref,
        dependencies=(
            SchedulerTaskDependency(
                task_ref=root.task_ref,
                kind=SchedulerTaskDependencyKind.SUCCEEDED,
            ),
        ),
        context_refs=("context:right",),
        evidence_refs=("evidence:right",),
    )
    final = SchedulerTask.plan(
        task_ref="scheduler-task:batch-final",
        command_ref=root.command_ref,
        task_kind_ref="task-kind:batch-final",
        capability_ref="capability:batch",
        contract_version=1,
        priority=40,
        max_attempts=2,
        created_at=NOW,
        parent_task_ref=root.task_ref,
        dependencies=(
            SchedulerTaskDependency(
                task_ref=left.task_ref,
                kind=SchedulerTaskDependencyKind.SUCCEEDED,
            ),
            SchedulerTaskDependency(
                task_ref=right.task_ref,
                kind=SchedulerTaskDependencyKind.SUCCEEDED,
            ),
        ),
        context_refs=("context:final",),
        evidence_refs=("evidence:final",),
    )
    barrier = SchedulerTaskBarrier(
        barrier_ref="scheduler-barrier:batch-final",
        target_task_ref=final.task_ref,
        member_task_refs=(left.task_ref, right.task_ref),
        kind=SchedulerTaskBarrierKind.ALL_TERMINAL,
    )
    gate = SchedulerTaskBranchGate(
        gate_ref="scheduler-branch-gate:batch-final",
        target_task_ref=final.task_ref,
        mode=SchedulerTaskBranchMode.ANY,
        rules=(
            SchedulerTaskBranchRule(
                source_task_ref=left.task_ref,
                condition=SchedulerTaskBranchCondition.TERMINAL,
            ),
            SchedulerTaskBranchRule(
                source_task_ref=right.task_ref,
                condition=SchedulerTaskBranchCondition.TERMINAL,
            ),
        ),
    )
    graph = SchedulerTaskGraph.create(
        graph_ref="scheduler-task-graph:batch",
        command_ref=root.command_ref,
        created_at=NOW,
        tasks=(root, left, right, final),
        barriers=(barrier,),
        branch_gates=(gate,),
    )
    store.put_initial_graph(
        graph=graph,
        scheduler_ref="scheduler:canonical",
        source_transaction_ref="scheduler-graph-bootstrap:batch",
    )

    probe = _TransactionProbe(connection)
    store._connection = cast(Any, probe)
    snapshot = store.load_snapshot(
        command_ref=root.command_ref,
        scheduler_ref="scheduler:canonical",
        loaded_at=NOW,
    )

    assert snapshot.graph.graph_digest == graph.graph_digest
    assert snapshot.graph.tasks == graph.tasks
    assert snapshot.graph.barriers == (barrier,)
    assert snapshot.graph.branch_gates == (gate,)
    assert probe.select_count == 9


def test_snapshot_registration_and_event_summary_share_one_query() -> None:
    connection, store, task, _initial = _registered_store()
    connection.execute(
        "INSERT INTO scheduler_task_launch_transactions "
        "(transaction_ref, command_ref, committed_at) VALUES (?, ?, ?)",
        ("scheduler-launch:batch", task.command_ref, NOW),
    )
    connection.execute(
        "INSERT INTO scheduler_handler_execution_transactions "
        "(transaction_ref, command_ref, released_at) VALUES (?, ?, ?)",
        ("zzzz-handler-execution:source", task.command_ref, NOW),
    )
    connection.commit()

    probe = _TransactionProbe(connection)
    store._connection = cast(Any, probe)
    snapshot = store.load_snapshot(
        command_ref=task.command_ref,
        scheduler_ref="scheduler:canonical",
        loaded_at=NOW,
    )

    assert snapshot.durable_revision == 3
    assert snapshot.source_transaction_ref == "zzzz-handler-execution:source"
    assert probe.select_count == 7

