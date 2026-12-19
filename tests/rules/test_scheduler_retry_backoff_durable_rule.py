from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TASK_MODEL = ROOT / "src/kernel/scheduler_task_model.py"
TASK_GRAPH = ROOT / "src/kernel/scheduler_task_graph.py"
LAUNCH = ROOT / "src/kernel/scheduler_task_launch_preparation.py"
EXECUTION = ROOT / "src/kernel/scheduler_handler_execution.py"
LAUNCH_SQL = ROOT / "src/context/scheduler_task_launch_sql_authority_0287.py"
CONTINUATION_SQL = ROOT / "src/context/github_research_love_postgresql_continuation_store_0287.py"
EXECUTION_SQL = ROOT / "src/context/scheduler_handler_execution_sql_authority_0287.py"
CELL_CLIENT = ROOT / "src/context/postgresql_cell_client_0287.py"


def test_retry_backoff_remains_a_scheduler_task_transition() -> None:
    model = TASK_MODEL.read_text(encoding="utf-8")
    graph = TASK_GRAPH.read_text(encoding="utf-8")
    execution = EXECUTION.read_text(encoding="utf-8")
    launch = LAUNCH.read_text(encoding="utf-8")

    assert "retry_not_before: str = \"\"" in model
    assert 'parts.append(("retry_not_before", retry_not_before))' in model
    assert "retry_not_before=next_retry_not_before" in model
    assert "task.retry_backoff_active(now=occurred_at)" in graph
    assert "self.readiness_plan(occurred_at=occurred_at)" in graph
    assert "lease.created.ticket.retry_policy.retry_not_before(" in execution
    assert "retry_policy: SchedulerRetryPolicy" in launch
    assert "retry_policy=candidate.retry_policy" in launch


def test_retry_deadline_uses_existing_postgresql_authority_and_cell_transport() -> None:
    launch_sql = LAUNCH_SQL.read_text(encoding="utf-8")
    continuation_sql = CONTINUATION_SQL.read_text(encoding="utf-8")
    execution_sql = EXECUTION_SQL.read_text(encoding="utf-8")
    client = CELL_CLIENT.read_text(encoding="utf-8")

    assert "retry_not_before TEXT NOT NULL DEFAULT ''" in launch_sql
    assert '"ADD COLUMN retry_not_before TEXT NOT NULL DEFAULT \'\'"' in launch_sql
    assert "task.retry_not_before" in continuation_sql
    assert "after.retry_not_before" in continuation_sql
    assert "task_after.retry_not_before" in execution_sql
    assert '"retry_not_before": task.retry_not_before' in client
    assert 'raw["retry_not_before"] = raw.get("retry_not_before", "")' in client
    assert 'item.get("retry_backoff_active", False)' in client


def test_retry_backoff_adds_no_parallel_scheduler_or_storage() -> None:
    sources = (
        TASK_MODEL.read_text(encoding="utf-8"),
        TASK_GRAPH.read_text(encoding="utf-8"),
        EXECUTION.read_text(encoding="utf-8"),
        LAUNCH_SQL.read_text(encoding="utf-8"),
        CONTINUATION_SQL.read_text(encoding="utf-8"),
        EXECUTION_SQL.read_text(encoding="utf-8"),
    )
    for source in sources:
        assert "Scheduler(" not in source
        assert "EventBus(" not in source
        assert "json.dumps" not in source
        assert "jsonl" not in source.casefold()
