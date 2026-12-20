from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCH = ROOT / 'doc' / 'history' / 'architecture' / 'SCHEDULER_TASK_LAUNCH_SQL_AUTHORITY_0287_R16_R31_R1.md'
RULE = ROOT / 'doc' / 'history' / 'code-rules' / '0287_r16_r31_r1_scheduler_task_launch_sql_authority_rule.md'
SOURCE = ROOT / "src/context/scheduler_task_launch_sql_authority_0287.py"


def test_r16_r31_r1_documents_lock_atomic_relational_boundary() -> None:
    architecture = ARCH.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    source = SOURCE.read_text(encoding="utf-8")
    for token in (
        "connexion DB-API déjà possédée",
        "rollback complet",
        "PostgreSQL reste l’autorité durable",
        "aucune colonne JSON",
        "VisPy restent observation-only",
    ):
        assert token in architecture
    for token in (
        "Refuser l’autocommit",
        "transaction atomique",
        "rejeu exact idempotent",
        "sans JSON ni JSONL",
        "Ne pas instancier ou exécuter de handler",
    ):
        assert token in rule
    for token in (
        "class DbApiSchedulerTaskLaunchTransaction",
        "def commit_launch(",
        "self._connection.commit()",
        "self._rollback_quietly()",
        "scheduler_task_launch_transactions",
    ):
        assert token in source


def test_admission_snapshot_query_groups_command_budget_and_consumption() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    tests = (
        ROOT
        / "tests/context/test_scheduler_task_launch_sql_authority_0287_r16_r31_r1.py"
    ).read_text(encoding="utf-8")

    assert "LEFT JOIN scheduler_command_execution_budgets AS b" in source
    assert "LEFT JOIN scheduler_command_budget_states AS bs" in source
    assert "FROM scheduler_resource_inventory ORDER BY resource_ref LIMIT" in source
    assert "assert probe.select_count == 2" in tests
    assert "test_admission_sql_snapshot_rejects_a_missing_command_budget" in tests
    rule = (
        ROOT
        / "doc/history/code-rules/"
        "0287_r16_r31_r1_scheduler_task_launch_sql_authority_rule.md"
    ).read_text(encoding="utf-8")
    architecture = (
        ROOT
        / "doc/history/architecture/"
        "SCHEDULER_TASK_LAUNCH_SQL_AUTHORITY_0287_R16_R31_R1.md"
    ).read_text(encoding="utf-8")
    assert "une seule lecture SQL" in rule
    assert "une jointure SQL unique" in architecture
    assert "Aucun cache inter-ticks" in architecture


def test_launch_commit_groups_budget_and_resource_reads() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    tests = (
        ROOT
        / "tests/context/test_scheduler_task_launch_sql_authority_0287_r16_r31_r1.py"
    ).read_text(encoding="utf-8")
    architecture = ARCH.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    assert "LEFT JOIN scheduler_command_budget_states AS bs" in source
    assert "WHERE resource_ref IN (" in source
    assert '" FOR UPDATE" if self._paramstyle == "format" else ""' in source
    assert "test_launch_commit_uses_five_selects_for_multiple_resources" in tests
    assert "assert probe.select_count == 5" in tests
    assert "UPDATE conditionnel" in architecture
    assert "UPDATE conditionnel" in rule

