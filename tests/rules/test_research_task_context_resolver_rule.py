"""Boundary rules for the durable research task-context resolver."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_task_context_resolver_reuses_existing_cellular_loaders() -> None:
    source = (
        ROOT / "src/context/research_task_context_resolver_0287.py"
    ).read_text(encoding="utf-8")
    assert "load_research_scientist_history_cellular" in source
    assert "load_research_project_snapshot_cellular" in source
    assert "load_research_campaign_cellular" in source
    assert "load_research_experiment_cellular" in source
    assert "load_research_scientist_qualification_request_cellular" in source
    assert "load_research_scientist_qualification_assessment_cellular" in source


def test_task_context_resolver_does_not_create_parallel_infrastructure() -> None:
    source = (
        ROOT / "src/context/research_task_context_resolver_0287.py"
    ).read_text(encoding="utf-8")
    for forbidden in (
        "EventBus(",
        "Scheduler(",
        "Dispatcher(",
        "Registry(",
        "create_task(",
        "asyncio.create_task(",
        "sqlite3",
        "psycopg",
    ):
        assert forbidden not in source


def test_task_context_resolver_keeps_lab_snapshot_explicit() -> None:
    source = (
        ROOT / "src/context/research_task_context_resolver_0287.py"
    ).read_text(encoding="utf-8")
    assert "class LaboratoryContextReference" in source
    assert "no durable lab store is implied" in source
