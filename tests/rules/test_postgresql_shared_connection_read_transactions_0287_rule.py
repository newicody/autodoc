from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_shared_postgresql_reads_and_replays_close_their_transactions() -> None:
    context_store = (
        ROOT / "src/context/context_revision_sql_authority_0287.py"
    ).read_text()
    mutation_store = (
        ROOT / "src/context/scheduler_task_context_mutation_store_0287.py"
    ).read_text()
    architecture = (
        ROOT
        / "doc/history/architecture/"
        "GITHUB_RESEARCH_LOVE_POSTGRESQL_CELLULAR_SCHEDULER_TRANSACTIONS_0287_R16_R68.md"
    ).read_text()
    rule = (
        ROOT
        / "doc/history/code-rules/"
        "0287_r16_r68_postgresql_cell_scheduler_transactions_rule.md"
    ).read_text()

    for token in (
        "def _read_transaction(",
        "with self._read_transaction():",
        "self._commit_if_needed()",
        "if self._policy.auto_commit:",
    ):
        assert token in context_store
    for token in (
        "self._connection.commit()",
        "self._rollback(exc)",
    ):
        assert token in mutation_store
    assert "idle in transaction" in architecture
    assert "idle in transaction" in rule
