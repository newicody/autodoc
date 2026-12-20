from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_scheduler_running_attempt_inventory_is_read_only_and_provider_neutral(
) -> None:
    rule = (
        ROOT
        / "doc/history/code-rules/"
        "0287_r16_r69_scheduler_orphan_inventory_rule.md"
    ).read_text()
    kernel = (ROOT / "src/kernel/scheduler_handler_execution.py").read_text()
    sql = (
        ROOT
        / "src/context/scheduler_handler_execution_sql_authority_0287.py"
    ).read_text()
    client = (ROOT / "src/context/postgresql_cell_client_0287.py").read_text()
    component = (
        ROOT / "src/context/love_postgresql_authority_component_0287.py"
    ).read_text()

    start = sql.index("    def scan_running_attempts(")
    end = sql.index("    def commit_outcome(", start)
    scan = sql[start:end]

    assert "SchedulerHandlerRecoveryCandidate" in kernel
    assert "NOT EXISTS" in scan
    assert "attempt.state = 'running'" in scan
    assert "LIMIT " in scan
    assert "SchedulerHandlerRecoveryCandidate" in scan
    assert "command_ref" in scan
    assert "scheduler.handler_execution.recovery.scan" in client
    assert "command_ref" in client
    assert "scheduler.handler_execution.recovery.scan" in component
    assert "command_ref=command_ref or None" in component
    for mutation in ("INSERT INTO", "UPDATE ", "DELETE FROM", "CREATE TABLE"):
        assert mutation not in scan
    for statement in (
        "lecture seule",
        "1..256",
        "dépourvues de commit terminal",
        "autorisation de récupération",
        "execution_boundary='unknown'",
    ):
        assert statement in rule
