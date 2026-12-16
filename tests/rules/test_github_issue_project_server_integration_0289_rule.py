from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TRIGGER = ROOT / "src/context/github_issue_project_trigger_durable_0289.py"
WEBHOOK = ROOT / "src/context/github_project_webhook_0289.py"
COMPONENT = ROOT / "src/context/git_exchange_component_0289.py"
INTAKE = ROOT / "src/context/git_exchange_server_plan_project_cellular_intake_0289.py"


def test_trigger_persistence_reuses_existing_cellular_sql_authority() -> None:
    source = TRIGGER.read_text(encoding="utf-8")
    tree = ast.parse(source)
    functions = {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert "persist_github_issue_project_trigger_cellular" in functions
    function_source = ast.get_source_segment(
        source, functions["persist_github_issue_project_trigger_cellular"]
    )
    assert function_source is not None
    for operation in (
        "context.object.get",
        "context.object.put",
        "context.revision.get",
        "context.revision.put",
    ):
        assert operation in function_source
    for forbidden in (
        "psycopg",
        "sqlite3",
        "CREATE TABLE",
        "EventBus(",
        "Dispatcher(",
        "build_autonomous_scheduler(",
    ):
        assert forbidden not in source


def test_webhook_boundary_authenticates_and_limits_untrusted_requests() -> None:
    source = WEBHOOK.read_text(encoding="utf-8")
    assert "hmac.new(" in source
    assert "hmac.compare_digest(" in source
    assert "_MAX_BODY_BYTES" in source
    assert "expected_repository" in source
    assert '"execution_authorized": True' not in source



def test_git_exchange_owns_webhook_listener_and_cellular_persistence() -> None:
    source = COMPONENT.read_text(encoding="utf-8")
    assert "asyncio.start_server(" in source
    assert "persist_github_webhook_delivery_cellular(" in source
    assert "persist_github_issue_project_trigger_cellular(" in source
    assert "PostgreSqlCellClient(self.scheduler)" in source
    assert "GitHubIssueProjectGraphQLLineageResolver(" in source
    assert "EventBus(" not in source
    assert "build_autonomous_scheduler(" not in source



def test_project_v2_reconciliation_and_activity_publication_stay_in_git_exchange() -> None:
    source = COMPONENT.read_text(encoding="utf-8")
    assert "ProjectV2Reconciliation" in source
    assert '"context.revision.list"' in source
    assert "persist_github_project_v2_status_observation_cellular(" in source
    assert "GitHubIssueProjectActivityPublisher(" in source
    assert "await asyncio.to_thread(publisher.publish, view)" in source



def test_server_plan_intake_uses_the_existing_postgresql_cell_authority() -> None:
    source = INTAKE.read_text(encoding="utf-8")
    assert "PostgreSqlCellClient(self.scheduler)" in source
    assert "persist_research_project_snapshot_cellular(" in source
    assert "context.revision.list" in source
    assert "load_research_project_snapshot_cellular(" in source
    for forbidden in (
        "psycopg",
        "sqlite3",
        "CREATE TABLE",
        "EventBus(",
        "build_autonomous_scheduler(",
    ):
        assert forbidden not in source
