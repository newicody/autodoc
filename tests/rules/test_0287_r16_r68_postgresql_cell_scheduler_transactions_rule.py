from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCH = ROOT / "doc/history/architecture/GITHUB_RESEARCH_LOVE_POSTGRESQL_CELLULAR_SCHEDULER_TRANSACTIONS_0287_R16_R68.md"
RULE = ROOT / "doc/history/code-rules/0287_r16_r68_postgresql_cell_scheduler_transactions_rule.md"
CLIENT = ROOT / "src/context/postgresql_cell_client_0287.py"
COMPONENT = ROOT / "src/context/love_postgresql_authority_component_0287.py"
SQL_FINISH = ROOT / "src/context/scheduler_handler_execution_sql_authority_0287.py"
SQL_LAUNCH = ROOT / "src/context/scheduler_task_launch_sql_authority_0287.py"
CONTINUATION = ROOT / "src/context/github_research_love_postgresql_continuation_store_0287.py"
EXECUTION_CORE = ROOT / "src/context/github_research_love_externally_managed_postgresql_execution_core_0287.py"
CLAIM_PORT = ROOT / "src/context/github_research_scheduler_command_claim_0287.py"
CONTINUATION_PORT = ROOT / "src/kernel/scheduler_canonical_continuation.py"
BINDING = ROOT / "src/context/github_research_love_externally_managed_component_binding_0287.py"
PROVIDER_COMPOSITION = ROOT / "src/context/github_research_love_externally_managed_durable_component_composition_0287.py"


def test_r16_r68_documents_the_cellular_transaction_boundary() -> None:
    architecture = ARCH.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    for marker in (
        "scheduler.command.claim_or_resume",
        "scheduler.continuation.snapshot.load",
        "scheduler.continuation.promotion.commit",
        "scheduler.task.launch.commit",
        "scheduler.handler_execution.commit",
        "scheduler.handler_execution.recovery.scan",
        "scheduler.handler_execution.recovery.commit",
        "ne revendique donc pas la reprise complète après crash",
    ):
        assert marker in architecture
    for marker in (
        "encodeurs/décodeurs explicites",
        "Ne jamais relancer aveuglément une tentative RUNNING",
        "released_at",
        "CELL_MESSAGE",
        "store append-only des observations temporelles",
        "pas une autorité de cycle de vie",
    ):
        assert marker in rule


def test_client_and_component_use_only_explicit_scheduler_contracts() -> None:
    client = CLIENT.read_text(encoding="utf-8")
    component = COMPONENT.read_text(encoding="utf-8")
    for operation in (
        "scheduler.command.claim_or_resume",
        "scheduler.continuation.snapshot.load",
        "scheduler.continuation.promotion.commit",
        "scheduler.task.launch.commit",
        "scheduler.handler_execution.commit",
        "scheduler.handler_execution.recovery.scan",
        "scheduler.handler_execution.recovery.commit",
    ):
        assert operation in client
        assert operation in component
    for codec in (
        "encode_scheduler_task",
        "encode_scheduler_attempt",
        "encode_scheduler_transition",
        "encode_scheduler_snapshot",
        "decode_scheduler_snapshot",
        "decode_scheduler_promotion",
    ):
        assert codec in client
    assert "def _wire_value" not in client


def test_terminal_commit_replay_uses_attempt_identity_and_original_receipt() -> None:
    source = SQL_FINISH.read_text(encoding="utf-8")
    assert "def _load_replay_by_attempt(" in source
    assert "WHERE attempt_ref=" in source
    assert "released_at=str(row[11])" in source
    assert "collision de clôture pour une tentative déjà terminée" in source


def test_shared_connection_reads_close_their_dbapi_transactions() -> None:
    finish = SQL_FINISH.read_text(encoding="utf-8")
    launch = SQL_LAUNCH.read_text(encoding="utf-8")
    continuation = CONTINUATION.read_text(encoding="utf-8")
    assert "self._connection.commit()" in finish
    assert "self._rollback(exc)" in finish
    assert "self._connection.commit()" in launch
    assert "self._rollback_quietly()" in launch
    assert "def _load_snapshot(" in continuation
    assert "self._connection.commit()" in continuation
    assert "self._rollback_quietly()" in continuation


def test_runner_factory_does_not_receive_raw_postgresql_authority() -> None:
    source = EXECUTION_CORE.read_text(encoding="utf-8")
    assert '"authority_store": foundation.authority_store' not in source
    assert '"postgresql_adapter_port": adapter_port' not in source
    assert '"foundation": foundation' not in source
    assert '"postgresql_client": postgresql_client' in source


def test_business_provider_factory_cannot_bypass_postgresql_component() -> None:
    source = PROVIDER_COMPOSITION.read_text(encoding="utf-8")
    for forbidden in (
        '"foundation": foundation',
        '"postgresql_boundary": postgresql',
        '"postgresql_adapter_port": postgresql.adapter_port',
        '"postgresql_execution_core": execution_core',
    ):
        assert forbidden not in source
    assert '"postgresql_client": foundation.postgresql_client' in source


def test_installed_binding_returns_one_cell_client_for_claim_and_continuation() -> None:
    source = BINDING.read_text(encoding="utf-8")
    assert "command_store=foundation.postgresql_client" in source
    assert "continuation_store=foundation.postgresql_client" in source
    assert "ports.continuation_store is not foundation.postgresql_client" in source


def test_continuation_client_protocol_is_limited_to_cycle_operations() -> None:
    source = CONTINUATION_PORT.read_text(encoding="utf-8")
    start = source.index("class SchedulerDurableContinuationStore(Protocol):")
    end = source.index("\n\nclass SchedulerReadyTaskStepRunner", start)
    contract = source[start:end]
    assert "def load_snapshot(" in contract
    assert "def commit_promotion(" in contract
    assert "put_initial_graph" not in contract


def test_sql_store_and_scheduler_runtime_claim_ports_are_separate() -> None:
    source = CLAIM_PORT.read_text(encoding="utf-8")
    assert "class SchedulerCommandClaimStore(Protocol)" in source
    assert "def claim_next_pending(" in source
    assert "class SchedulerCommandClaimCellClient(Protocol)" in source
    assert "async def claim_or_resume_active(" in source
