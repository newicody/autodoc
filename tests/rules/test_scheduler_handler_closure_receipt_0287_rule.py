from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_provider_closure_receipt_is_durable_and_cellular() -> None:
    rule = (
        ROOT
        / "doc/history/code-rules/"
        "0287_r16_r68_postgresql_cell_scheduler_transactions_rule.md"
    ).read_text()
    transaction = (
        ROOT
        / "src/context/scheduler_handler_execution_sql_authority_0287.py"
    ).read_text()
    client = (ROOT / "src/context/postgresql_cell_client_0287.py").read_text()
    component = (
        ROOT / "src/context/love_postgresql_authority_component_0287.py"
    ).read_text()
    completion = (
        ROOT / "src/kernel/scheduler_handler_execution_completion.py"
    ).read_text()

    assert "scheduler_handler_execution_closure_receipts" in transaction
    assert "close_receipt: SchedulerHandlerCloseReceipt" in transaction
    assert "receipt_digest" in transaction
    assert "close_execution_ref" in transaction
    assert "provider_proof_ref" in transaction
    assert "handler_execution_commit_request.v2" in client
    assert "encode_scheduler_handler_close_receipt" in client
    assert "decode_scheduler_handler_close_receipt" in component
    assert 'SCHEMA = "missipy.scheduler.handler_execution_commit.v2"' in completion
    for statement in (
        "reçu typé",
        "digest du commit",
        "rejeu",
        "sans mutation",
        "CELL_MESSAGE",
    ):
        assert statement in rule
