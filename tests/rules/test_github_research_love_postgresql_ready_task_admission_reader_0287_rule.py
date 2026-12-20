from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
READER = (
    ROOT
    / "src/context/github_research_love_postgresql_ready_task_admission_reader_0287.py"
)
BINDING = (
    ROOT
    / "src/context/github_research_love_canonical_ready_task_binding_0287.py"
)
RULE = (
    ROOT
    / "doc/history/code-rules/0287_r16_r30_scheduler_task_admission_rule.md"
)
AUDIT = (
    ROOT
    / "doc/history/architecture/"
    "GITHUB_RESEARCH_LOVE_ADMISSION_REHYDRATION_AUDIT_R16_R67.md"
)
SCHEDULER_CONFIG = ROOT / "config/scheduler.ini"


def test_ready_reader_uses_existing_cell_and_admission_contracts() -> None:
    reader = READER.read_text(encoding="utf-8")
    binding = BINDING.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    scheduler = SCHEDULER_CONFIG.read_text(encoding="utf-8")

    assert "load_task_admission_inputs" in reader
    assert "resolve_for(" in reader
    assert "load_scheduler_handler_admission_manifest()" in reader
    assert "SchedulerCommandExecutionBudget(" in reader
    assert "SchedulerTaskExecutionBudget(" in reader
    assert "SchedulerTaskAdmissionPlanner(" in reader
    assert "SchedulerAdmissionStatus.ADMITTED" in reader
    assert "GitHubResearchLoveReadyTaskAdmission(" in reader
    assert "Awaitable[" in binding
    assert "Le lecteur READY PostgreSQL cellulaire" in rule
    assert "enabled = false" in scheduler


def test_ready_reader_does_not_open_or_mutate_postgresql_directly() -> None:
    reader = READER.read_text(encoding="utf-8")
    for forbidden in (
        "connect(",
        ".cursor(",
        "INSERT INTO",
        "UPDATE ",
        "DELETE FROM",
        "EventBus",
        "Dispatcher",
        "asyncio.create_task",
    ):
        assert forbidden not in reader


def test_ready_reader_keeps_deferral_out_of_the_execution_path() -> None:
    reader = READER.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    audit = AUDIT.read_text(encoding="utf-8")

    assert "load_ready_task_admission_selection_for_candidates" in reader
    assert "max_admissions=1" in reader
    assert "if not admitted:" in reader
    assert "task_ref=None" in reader
    assert "admission=None" in reader
    assert "La fabrique `execution_components` reste vide" in audit
    assert "différés ou rejetés" in audit
    assert "max_admissions_per_cycle" in audit
    assert "une seule fois" in rule
    assert "Ne jamais relire budget ou inventaire par tâche candidate" in rule


def test_ready_reader_fetches_one_sql_snapshot_for_all_ready_candidates() -> None:
    reader_tests = (
        ROOT
        / "tests/context/"
        "test_github_research_love_postgresql_ready_task_admission_reader_0287.py"
    ).read_text(encoding="utf-8")
    assert (
        "def test_reader_arbitrates_all_ready_candidates_with_one_sql_snapshot()"
        in reader_tests
    )
    assert "assert client.calls == [(COMMAND_REF, SCHEDULER_REF)]" in reader_tests

