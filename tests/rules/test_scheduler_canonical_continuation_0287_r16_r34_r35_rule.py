from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCH = ROOT / 'doc' / 'history' / 'architecture' / 'SCHEDULER_CANONICAL_CONTINUATION_0287_R16_R34_R35.md'
RULE = ROOT / 'doc' / 'history' / 'code-rules' / '0287_r16_r34_r35_scheduler_canonical_continuation_rule.md'
SOURCE = ROOT / "src/kernel/scheduler_canonical_continuation.py"


def test_r16_r34_r35_lock_grouped_canonical_scheduler_boundary() -> None:
    architecture = ARCH.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    source = SOURCE.read_text(encoding="utf-8")

    for token in (
        "relire PostgreSQL",
        "tick borné du Scheduler canonique déjà actif",
        "PostgreSQL reste l’autorité durable",
        "aucune file JSON ou JSONL",
        "VisPy reste observation-only",
    ):
        assert token in architecture

    for token in (
        "Exiger un Scheduler canonique déjà actif",
        "Borner chaque tick",
        "ne pas ajouter de manager, daemon",
        "Refuser une étape qui ne fait pas avancer durablement",
        "Examiner l'ensemble des tâches READY",
        "Autoriser exactement une admission par tick",
        "Une sélection sans tâche admise termine le tick au repos",
        "Regrouper les lectures de dépendances, contextes et preuves",
        "Conserver sans changement le contrôle de version/digest",
    ):
        assert token in rule

    assert "for _step_index in range(bound.max_task_steps)" in source
    assert "select_ready_task_admission" in source
    assert "max_admissions_per_cycle" in source
    assert "admission_plan_digests" in source
    assert "admission_reasons" in source
    assert "while True" not in source
    assert "Dispatcher(" not in source
    assert "EventBus(" not in source
    assert "json.dumps" not in source
    assert "json.loads" not in source
    assert "**values" not in source
    assert "command_ref=command_ref" in source
    assert "self._snapshot_cache: SchedulerDurableGraphSnapshot | None = None" in source
    assert "snapshot = self._cached_snapshot(" in source
    assert "self._invalidate_snapshot()" in source
    store = (
        ROOT
        / "src/context/github_research_love_postgresql_continuation_store_0287.py"
    ).read_text(encoding="utf-8")
    assert "ORDER BY m.ordinal, d.ordinal" in store
    assert "ORDER BY b.ordinal, m.ordinal" in store
    assert "ORDER BY g.ordinal, r.ordinal" in store
    assert "UNION ALL SELECT transaction_ref, committed_at" in store
    assert "ROW_NUMBER() OVER (ORDER BY occurred_at DESC, transaction_ref DESC)" in store
    assert "_load_registration_and_event_summary(command_ref)" in store
    store_tests = (
        ROOT
        / "tests/context/test_github_research_love_postgresql_continuation_store_0287.py"
    ).read_text(encoding="utf-8")
    assert "statement.lstrip().upper().startswith((\"SELECT\", \"WITH\"))" in store_tests
    assert "assert probe.select_count == 9" in store_tests
    assert "test_snapshot_registration_and_event_summary_share_one_query" in store_tests
    cycle_tests = (
        ROOT
        / "tests/kernel/test_scheduler_canonical_continuation_0287_r16_r34_r35.py"
    ).read_text(encoding="utf-8")
    assert "test_cycle_reuses_the_committed_snapshot_on_the_next_tick" in cycle_tests
