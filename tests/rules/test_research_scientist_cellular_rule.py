from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/research_scientist_durable_0287.py"


def test_scientist_history_uses_only_cellular_authority_operations() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    tree = ast.parse(source)
    functions = {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    expected = {
        "persist_research_scientist_cellular",
        "persist_research_scientist_capability_cellular",
        "persist_research_scientist_aptitude_cellular",
        "persist_research_scientist_experience_cellular",
        "persist_research_scientist_knowledge_cellular",
        "load_research_scientist_cellular",
        "load_research_scientist_history_cellular",
        "load_research_scientist_capability_cellular",
        "load_research_scientist_aptitude_cellular",
        "load_research_scientist_experience_cellular",
        "load_research_scientist_knowledge_cellular",
    }
    assert expected <= functions.keys()
    for name in expected:
        function_source = ast.get_source_segment(source, functions[name])
        assert function_source is not None
        assert "authority_store" not in function_source
    for operation in (
        "context.object.get", "context.object.put",
        "context.revision.get", "context.revision.put",
        "context.relation.get", "context.relation.put",
    ):
        assert operation in source
    assert "await client.execute(" in ast.get_source_segment(source, functions["_get"])
    assert "await client.execute(" in ast.get_source_segment(source, functions["_persist"])
    assert "context.revision.list" in source
    assert "context.revision.bundle.read" in source


def test_scientist_persistence_does_not_create_parallel_runtime_or_storage() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    for forbidden in (
        "build_autonomous_scheduler(", "EventBus(", "Dispatcher(",
        "ComponentProxy(", "initialize_schema(", "psycopg", "sqlite3",
        "QdrantClient(", "qdrant_client",
    ):
        assert forbidden not in source


def test_scientist_durable_use_cases_cover_every_portable_contract() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    contracts = (
        "ResearchScientist", "ResearchScientistCapability",
        "ResearchScientistComponentAptitude", "ResearchScientistExperience",
        "ResearchScientistKnowledge",
    )
    for contract in contracts:
        assert contract in source


def test_live_scientist_persistence_uses_the_canonical_scheduler_b() -> None:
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
    assert "persist_research_scientist_cellular(" in function_source
    assert "persist_research_scientist_experience_cellular(" in function_source
    assert "load_research_scientist_experience_cellular(" in function_source
