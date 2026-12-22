from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_qualification_contract_is_pure_task_scoped_and_not_authorizing() -> None:
    source = (
        ROOT / "src/contracts/research_scientist_qualification.py"
    ).read_text(encoding="utf-8")
    for required in (
        "ResearchScientistQualificationRequest",
        "ResearchScientistQualificationAssessment",
        "laboratory_ref",
        "task_ref",
        "component_capability_ref",
        "context_revision_ref",
        "evaluated_evidence_refs",
        '"runtime_authorization_granted": False',
        '"permanent_scientist_attribute": False',
    ):
        assert required in source
    for forbidden in (
        "PostgreSqlCellClient",
        "EventBus",
        "Scheduler(",
        "ComponentProxy(",
        "sqlite3",
        "psycopg",
    ):
        assert forbidden not in source
