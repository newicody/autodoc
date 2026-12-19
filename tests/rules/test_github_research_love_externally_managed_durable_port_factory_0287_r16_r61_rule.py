from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/github_research_love_externally_managed_durable_port_factory_0287.py"
ARCHITECTURE = ROOT / 'doc' / 'history' / 'architecture' / 'GITHUB_RESEARCH_LOVE_EXTERNALLY_MANAGED_DURABLE_PORT_FACTORY_0287_R16_R61.md'
RULE = ROOT / 'doc' / 'history' / 'code-rules' / '0287_r16_r61_externally_managed_durable_port_factory_rule.md'


def test_r16_r61_keeps_architecture_boundaries_explicit() -> None:
    combined = ARCHITECTURE.read_text(encoding="utf-8") + "\n" + RULE.read_text(encoding="utf-8")
    assert "Scheduler canonique unique" in combined
    assert "PostgreSQL" in combined
    assert "Qdrant" in combined
    assert "384" in combined
    assert "stockage interne JSON" in combined
    assert "file JSONL" in combined
    assert "échoue" in combined


def test_r16_r61_source_does_not_open_or_construct_backends() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    assert "open_love_postgresql_authority" not in source
    assert "build_qdrant_client_projection_executor" not in source
    assert "build_multilingual_e5_small_pipeline" not in source
    assert "Scheduler(" not in source
    assert "Dispatcher(" not in source


def test_r16_r61_bundle_reuses_the_seven_existing_port_contracts() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    expected = (
        "SchedulerDurableContinuationStore",
        "StepRunnerBuilder",
        "GitHubResearchLoveFirstVisitInputProvider",
        "GitHubResearchLoveGroupedInputProvider",
        "GitHubResearchLoveGroupedDownstreamInputProvider",
        "GitHubResearchLoveGroupedPublicationInputProvider",
        "SchedulerTemporalObservationStore",
    )
    for contract in expected:
        assert contract in source
    for field in (
        "continuation_store",
        "step_runner_builder",
        "first_visit_input_provider",
        "grouped_input_provider",
        "downstream_input_provider",
        "publication_input_provider",
        "observation_store",
    ):
        assert f"{field}: object" not in source


def test_durable_port_factory_reads_components_ini() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    assert 'getattr(application_configuration, "components"' in source
    assert 'getattr(application_configuration, "config"' not in source
    assert "components.ini" in source
    assert "config/config.ini" not in source
