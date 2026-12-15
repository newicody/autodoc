from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/research_hierarchy_durable_0287.py"


def test_campaign_and_experiment_persistence_use_cellular_authority_only() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    tree = ast.parse(source)
    expected = {
        "persist_research_campaign_cellular",
        "persist_research_experiment_cellular",
        "load_research_campaign_cellular",
        "load_research_experiment_cellular",
    }
    functions = {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert expected <= functions.keys()
    for name in expected:
        function_source = ast.get_source_segment(source, functions[name])
        assert function_source is not None
        assert "authority_store" not in function_source

    assert "await _persist(" in ast.get_source_segment(
        source, functions["persist_research_campaign_cellular"]
    )
    assert "await _persist(" in ast.get_source_segment(
        source, functions["persist_research_experiment_cellular"]
    )
    assert "await _load(" in ast.get_source_segment(
        source, functions["load_research_campaign_cellular"]
    )
    assert "await _load(" in ast.get_source_segment(
        source, functions["load_research_experiment_cellular"]
    )
    assert "await client.execute(" in ast.get_source_segment(
        source, functions["_get"]
    )
    assert "await client.execute(" in ast.get_source_segment(
        source, functions["_persist"]
    )

    for operation in (
        "context.object.get",
        "context.object.put",
        "context.relation.get",
        "context.relation.put",
        "context.revision.get",
        "context.revision.put",
    ):
        assert operation in source


def test_hierarchy_persistence_does_not_create_runtime_or_sql_infrastructure() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    for forbidden in (
        "build_autonomous_scheduler(",
        "EventBus(",
        "Dispatcher(",
        "ComponentProxy(",
        "initialize_schema(",
        "psycopg",
        "sqlite3",
    ):
        assert forbidden not in source


def test_live_hierarchy_integration_uses_the_canonical_scheduler_b() -> None:
    integration = ROOT / (
        "tests/context/test_love_postgresql_live_cell_integration_0287.py"
    )
    source = integration.read_text(encoding="utf-8")
    tree = ast.parse(source)
    target = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.AsyncFunctionDef)
        and node.name == "test_live_project_campaign_experiment_via_openrc_scheduler_b"
    )
    function_source = ast.get_source_segment(source, target)
    assert function_source is not None
    assert "build_autonomous_scheduler(" in function_source
    assert "AutonomousSchedulerOpenRcService(" in function_source
    assert "PostgreSqlCellClient(scheduler)" in function_source
    for use_case in (
        "persist_research_project_snapshot_cellular(",
        "load_research_project_snapshot_cellular(",
        "persist_research_campaign_cellular(",
        "load_research_campaign_cellular(",
        "persist_research_experiment_cellular(",
        "load_research_experiment_cellular(",
    ):
        assert use_case in function_source
    for forbidden in (
        "EventBus(",
        "Dispatcher(",
        "Registry(",
        "Scheduler(",
        "ComponentProxy(",
    ):
        assert forbidden not in function_source
