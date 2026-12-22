from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "src/context/github_research_scheduler_command_sql_authority_0287.py"
BINDING = ROOT / "src/context/love_postgresql_authority_binding_0287.py"
ARCH = ROOT / 'doc' / 'history' / 'architecture' / 'GITHUB_RESEARCH_SCHEDULER_COMMAND_SQL_AUTHORITY_0287.md'
RULE = (
    ROOT / 'doc' / 'history' / 'code-rules' / 'rules' / 'github_research_scheduler_command_sql_authority_0287_r16_r25.md'
)
README = ROOT / "templates/github/projects-repository/README_INSTALLATION.md"


def test_r16_r25_locks_relational_typed_command_authority() -> None:
    module = MODULE.read_text(encoding="utf-8")
    binding = BINDING.read_text(encoding="utf-8")
    architecture = ARCH.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    readme = README.read_text(encoding="utf-8")

    for token in [
        "class DbApiGitHubResearchSchedulerCommandStore",
        "scheduler_command_authorizations",
        "scheduler_command_github_correlations",
        "scheduler_command_context_refs",
        "scheduler_command_evidence_refs",
        '"pending"',
    ]:
        assert token in module

    ddl = module[module.index("statements = (") : module.index("def put_command")]
    assert "payload_json" not in ddl
    assert "metadata_json" not in ddl
    assert " JSON" not in ddl.upper()

    install_start = binding.index("def install_love_postgresql_schema(")
    install_end = binding.index("\ndef _load_psycopg_connector(", install_start)
    installation = binding[install_start:install_end]
    runtime_start = binding.index("def open_love_postgresql_authority(")
    runtime_end = binding.index("\ndef install_love_postgresql_schema(", runtime_start)
    runtime_binding = binding[runtime_start:runtime_end]
    assert "command_store.initialize_schema()" in installation
    assert "command_store.initialize_schema()" not in runtime_binding
    assert '"schema_initialized_idempotently": False' in binding
    assert '"scheduler_command_json_storage_used": False' in binding
    assert "Aucune de ces tables ne contient de colonne JSON" in architecture
    assert "Réserver JSON aux frontières GitHub" in rule
    assert "Autorité SQL des commandes de recherche GitHub" in architecture
    assert "Aucune de ces tables ne contient de colonne JSON" in architecture
    assert "conservé pour historique" in readme
    assert "[`INSTALLATION.md`](INSTALLATION.md)" in readme

def test_runtime_claim_returns_only_reference_without_command_hydration() -> None:
    source = MODULE.read_text(encoding="utf-8")
    start = source.index("    def claim_or_resume_active(")
    end = source.index("    def claim_next_pending(", start)
    runtime_claim = source[start:end]
    assert "_claim_next_pending_reference(" in runtime_claim
    assert "_load_command(" not in runtime_claim
    assert "_load_state(" not in runtime_claim

    claim_helper = source[
        source.index("    def _claim_next_pending_reference(") :
        source.index("    def list_pending_command_refs(", start)
    ]
    assert "RETURNING" not in claim_helper
    assert "_claim_next_pending_qmark(" in claim_helper
    assert "_claim_next_pending_postgresql(" in claim_helper

    tests = (
        ROOT
        / "tests/context/"
        "test_github_research_scheduler_command_sql_authority_0287_r16_r25.py"
    ).read_text(encoding="utf-8")
    assert "assert probe.select_count == 2" in tests
    assert "assert probe.select_count == 1" in tests
    assert "assert probe.select_count == 3" in tests
    assert "assert probe.select_count == 5" in tests
    assert "LEFT JOIN scheduler_command_authorizations" in source

