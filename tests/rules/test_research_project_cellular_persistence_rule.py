from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/research_project_durable_snapshot_0287.py"


def test_cellular_project_persistence_uses_only_typed_postgresql_operations() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    tree = ast.parse(source)
    expected = {
        "load_research_project_snapshot_cellular",
        "persist_research_project_snapshot_cellular",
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
        assert "postgresql_client.execute(" in function_source

    for operation in (
        "context.object.get",
        "context.object.put",
        "context.revision.get",
        "context.revision.put",
    ):
        assert operation in source


def test_cellular_project_persistence_does_not_create_runtime_infrastructure() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    for forbidden in (
        "build_autonomous_scheduler(",
        "EventBus(",
        "Dispatcher(",
        "ComponentProxy(",
        "initialize_schema(",
        "psycopg",
    ):
        assert forbidden not in source
