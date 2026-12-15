from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_research_task_context_is_a_pure_reference_manifest() -> None:
    source = (ROOT / "src/contracts/research_task_context.py").read_text(encoding="utf-8")
    for required in (
        "ResearchTaskContextManifest",
        "assemble_research_task_context",
        "scientist_revision_ref",
        "laboratory_revision_ref",
        "project_revision_ref",
        "campaign_revision_ref",
        "experiment_revision_ref",
        "laboratory_observed_at",
        "qualification_assessment_ref",
        '"execution_authorization_granted": False',
    ):
        assert required in source
    for forbidden in (
        "PostgreSqlCellClient", "EventBus", "Scheduler(", "ComponentProxy(",
        "sqlite3", "psycopg", "Qdrant",
    ):
        assert forbidden not in source
