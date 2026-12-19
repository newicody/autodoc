from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "src/context/github_research_love_externally_managed_postgresql_execution_core_0287.py"
COMPOSITION = ROOT / "src/context/github_research_love_externally_managed_durable_component_composition_0287.py"
CONFIG = ROOT / "config/components.ini"
ARCHITECTURE = ROOT / 'doc' / 'history' / 'architecture' / 'GITHUB_RESEARCH_LOVE_POSTGRESQL_EXECUTION_CORE_0287_R16_R64.md'
RULE = ROOT / 'doc' / 'history' / 'code-rules' / '0287_r16_r64_postgresql_execution_core_rule.md'
REPORT = ROOT / "PHASE0287_R16_R64_TEST_REPORT.md"


def test_r16_r64_documents_authority_and_process_boundaries() -> None:
    combined = "\n".join(
        path.read_text(encoding="utf-8")
        for path in (ARCHITECTURE, RULE, REPORT)
    )
    for marker in (
        "Scheduler canonique",
        "PostgreSQL",
        "Qdrant",
        "OpenVINO E5",
        "384",
        "OpenRC",
        "stockage métier JSON",
        "file JSONL",
        "échoue fermé",
    ):
        assert marker in combined


def test_r16_r68_core_reuses_cellular_scheduler_authority() -> None:
    source = CORE.read_text(encoding="utf-8")
    for marker in (
        "client = foundation.postgresql_client",
        '"claim_or_resume_active"',
        '"load_snapshot"',
        '"commit_promotion"',
        '"commit_launch"',
        '"commit_outcome"',
        "continuation_store = client",
        '"postgresql_client": postgresql_client',
    ):
        assert marker in source
    for forbidden in (
        '"authority_store": foundation.authority_store',
        '"postgresql_adapter_port": adapter_port',
        '"foundation": foundation',
        "open_love_postgresql_authority",
        "Scheduler(",
        "Dispatcher(",
        "EventBus(",
        "json.dumps",
        ".jsonl",
        "subprocess",
        "threading",
    ):
        assert forbidden not in source


def test_r16_r64_composition_rejects_execution_object_replacement() -> None:
    source = COMPOSITION.read_text(encoding="utf-8")
    for marker in (
        "build_github_research_love_postgresql_execution_core",
        "execution_core.adapter_port is not postgresql.adapter_port",
        "provided.continuation_store is not execution_core.continuation_store",
        "provided.step_runner_builder is not execution_core.step_runner_builder",
        "execution_core.task_launch_transaction is not",
        "execution_core.handler_execution_transaction is not",
    ):
        assert marker in source


def test_r16_r68_configuration_exposes_only_active_core_factories() -> None:
    text = CONFIG.read_text(encoding="utf-8")
    assert "transactional_step_runner = context.github_research_love_transactional_step_runner_0287:build_github_research_love_transactional_step_runner" in text
    assert "execution_components = " in text
    assert "AUTODOC_GITHUB_RESEARCH_TRANSACTIONAL_STEP_RUNNER_FACTORY" not in text


def test_execution_core_uses_components_ini_after_configuration_migration() -> None:
    source = CORE.read_text(encoding="utf-8")
    assert 'getattr(application_configuration, "components"' in source
    assert 'getattr(application_configuration, "config"' not in source
    assert "components.ini" in source
    assert "config/config.ini" not in source
