from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/research_scientist_qualification_durable_0287.py"
SHARED_PERSISTENCE = ROOT / "src/context/research_scientist_durable_0287.py"


def test_qualification_history_uses_existing_cellular_authority() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    tree = ast.parse(source)
    functions = {
        node.name: node for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    required = {
        "persist_research_scientist_qualification_request_cellular",
        "persist_research_scientist_qualification_assessment_cellular",
        "load_research_scientist_qualification_request_cellular",
        "load_research_scientist_qualification_assessment_cellular",
        "load_research_scientist_qualification_history_cellular",
    }
    assert required <= functions.keys()
    shared_persistence = SHARED_PERSISTENCE.read_text(encoding="utf-8")
    assert "_persist(" in source
    for operation in (
        "context.object.get", "context.object.put",
        "context.revision.get", "context.revision.put",
        "context.relation.get", "context.relation.put",
    ):
        assert operation in shared_persistence
    for operation in ("context.revision.list", "context.revision.bundle.read"):
        assert operation in source
    for forbidden in (
        "authority_store", "build_autonomous_scheduler(", "EventBus(",
        "Dispatcher(", "ComponentProxy(", "initialize_schema(",
        "psycopg", "sqlite3", "QdrantClient(", "qdrant_client",
    ):
        assert forbidden not in source


def test_qualification_durability_preserves_task_scope_and_non_authorization() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    assert "task_scoped_qualification" in source
    assert "runtime_authorization" not in source
    assert "qualification_has_assessment" in source
