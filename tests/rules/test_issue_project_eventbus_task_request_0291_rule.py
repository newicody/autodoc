from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROADMAP = ROOT / "doc/ROADMAP.md"
MODEL = ROOT / "doc/architecture/RESEARCH_EXPERIMENT_DATA_MODEL.md"
RULE = ROOT / "doc/history/code-rules/0291_issue_project_eventbus_task_request_rule.md"
LINEAGE = ROOT / "src/context/github_issue_project_lineage_0288.py"
SNAPSHOT = ROOT / "src/context/research_project_durable_snapshot_0287.py"
HIERARCHY = ROOT / "src/contracts/research_hierarchy.py"
EVENT_BUS = ROOT / "src/kernel/event_bus.py"
SQL_RULE = ROOT / "doc/history/code-rules/0287_r16_r68_postgresql_cell_scheduler_transactions_rule.md"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def normalized(path: Path) -> str:
    return " ".join(read(path).split())


def test_issue_project_identity_and_snapshot_gap_are_explicit() -> None:
    roadmap = normalized(ROADMAP)
    model = normalized(MODEL)
    rule = normalized(RULE)
    lineage = read(LINEAGE)
    snapshot = read(SNAPSHOT)
    hierarchy = read(HIERARCHY)

    assert "Une Issue racine utilisée" in roadmap
    assert "objet métier durable `ResearchProject`" in roadmap
    assert "project_ref" in lineage
    assert '"research_project_snapshot"' in snapshot
    assert "class ResearchCampaign" in hierarchy
    assert "class ResearchExperiment" in hierarchy
    assert "object_kind=research_project" in model
    assert "distinct du snapshot" in rule


def test_projectv2_remains_a_control_binding_not_project_identity() -> None:
    lineage = read(LINEAGE)
    model = read(MODEL)
    assert "ProjectV2 is optional control metadata" in lineage
    assert "ProjectV2/Kanban est une association de pilotage facultative" in model
    assert "project_id" in model


def test_eventbus_task_proposals_do_not_bypass_scheduler_or_sql_authority() -> None:
    roadmap = normalized(ROADMAP)
    rule = normalized(RULE)
    sql_rule = normalized(SQL_RULE)
    bus = read(EVENT_BUS)

    assert "proposition d'une nouvelle tâche" in roadmap
    assert "seul le Scheduler crée/admet" in sql_rule
    assert "Seul Scheduler B" in rule
    assert "_BROADCAST_DESTINATIONS" in bus


def test_postgresql_durable_operations_remain_owned_and_tick_reads_are_bounded() -> None:
    rule = read(RULE)
    sql_rule = read(SQL_RULE)
    for marker in (
        "budgets consommés",
        "réservations",
        "tentatives",
        "reçus",
        "Éviter les lectures PostgreSQL répétitives",
    ):
        assert marker in rule
    assert "Ne pas multiplier les lectures SQL dans un tick" in sql_rule
