from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHITECTURE = ROOT / 'doc' / 'history' / 'architecture' / 'GITHUB_RESEARCH_LOVE_EXTERNALLY_MANAGED_COMPONENT_BINDING_0287_R16_R60.md'
RULE = ROOT / 'doc' / 'history' / 'code-rules' / '0287_r16_r60_externally_managed_component_binding_rule.md'
SOURCE = ROOT / "src/context/github_research_love_externally_managed_component_binding_0287.py"
FOUNDATION = ROOT / "src/context/love_externally_managed_installed_backend_foundation_0287.py"
CONFIG = ROOT / "config/github_research_love_externally_managed_components.example.env"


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
    assert "AUTODOC_GITHUB_RESEARCH_EXTERNALLY_MANAGED_DURABLE_PORT_FACTORY" in source
    assert "scheduler: Scheduler" in source
    assert "scheduler=scheduler" in source
    assert "AUTODOC_GITHUB_RESEARCH_EXTERNALLY_MANAGED_COMPONENT_FACTORY" in config
    assert "AUTODOC_GITHUB_RESEARCH_OPENRC_SERVICE_FACTORY" in config
    assert 'AUTODOC_GITHUB_RESEARCH_EXTERNALLY_MANAGED_DURABLE_PORT_FACTORY=""' in config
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
