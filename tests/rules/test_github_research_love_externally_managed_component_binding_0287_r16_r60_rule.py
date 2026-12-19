from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHITECTURE = ROOT / 'doc' / 'history' / 'architecture' / 'GITHUB_RESEARCH_LOVE_EXTERNALLY_MANAGED_COMPONENT_BINDING_0287_R16_R60.md'
RULE = ROOT / 'doc' / 'history' / 'code-rules' / '0287_r16_r60_externally_managed_component_binding_rule.md'
SOURCE = ROOT / "src/context/github_research_love_externally_managed_component_binding_0287.py"
FOUNDATION = ROOT / "src/context/love_externally_managed_installed_backend_foundation_0287.py"
CONFIG = ROOT / "config/components.ini"


def test_r16_r60_documents_architecture_boundaries() -> None:
    combined = ARCHITECTURE.read_text(encoding="utf-8") + "\n" + RULE.read_text(
        encoding="utf-8"
    )
    for token in (
        "Scheduler canonique unique",
        "PostgreSQL",
        "Qdrant",
        "OpenVINO",
        "OpenRC",
        "file JSONL",
        "stockage interne JSON",
        "observation-only",
    ):
        assert token in combined


def test_r16_r60_keeps_factories_explicit_and_source_without_parallel_backend() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    config = CONFIG.read_text(encoding="utf-8")
    assert "durable_ports" in source
    assert "application_configuration" in source
    assert "scheduler: Scheduler" in source
    assert "scheduler=scheduler" in source
    assert "components = context.github_research_love_externally_managed_component_binding_0287:build_github_research_love_externally_managed_installed_components" in config
    assert "durable_ports = context.github_research_love_externally_managed_durable_port_factory_0287:build_github_research_love_externally_managed_durable_ports" in config
    assert "service = context.github_research_love_externally_managed_installed_composition_0287:build_github_research_love_openrc_service_bundle" in config
    for forbidden in (
        "Scheduler(",
        "Dispatcher(",
        "EventBus(",
        "import json",
        "jsonlines",
        "JSONLWriter",
    ):
        assert forbidden not in source



def test_r16_r60_reuses_existing_typed_ports() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    foundation = FOUNDATION.read_text(encoding="utf-8")

    for contract in (
        "continuation_store: SchedulerDurableContinuationStore",
        "step_runner_builder: StepRunnerBuilder",
        "first_visit_input_provider: GitHubResearchLoveFirstVisitInputProvider",
        "grouped_input_provider: GitHubResearchLoveGroupedInputProvider",
        "downstream_input_provider: GitHubResearchLoveGroupedDownstreamInputProvider",
        "publication_input_provider: GitHubResearchLoveGroupedPublicationInputProvider",
        "observation_store: SchedulerTemporalObservationStore",
    ):
        assert contract in source

    assert "command_store: SchedulerCommandClaimStore" in foundation
    assert "primary_error.add_note(" in source
    assert "return tuple(errors)" in source


def test_component_binding_uses_components_ini_after_configuration_migration() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    assert 'getattr(application_configuration, "components"' in source
    assert 'getattr(application_configuration, "config"' not in source
    assert "components.ini" in source
    assert "config/config.ini" not in source
