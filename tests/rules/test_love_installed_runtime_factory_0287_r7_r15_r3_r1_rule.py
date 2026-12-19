from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/love_installed_runtime_factory_0287.py"
RUNTIME_CONFIG = ROOT / "config/love_installed_runtime.ini"
COMPONENTS_CONFIG = ROOT / "config/components.ini"
REPORT = ROOT / "PHASE0287_R7_R15_R3_R1_INSTALLED_RUNTIME_FACTORY_COMPOSITION_REPORT.md"


def test_factory_reuses_runtime_contract_without_constructing_backends() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    assert "ImportedActionsRuntimePorts" in text
    assert "ImportedActionsRealBackendAttestation" in text
    assert "validate_imported_actions_runtime_ports" in text
    for forbidden in (
        "Scheduler(",
        "QdrantClient(",
        "Core(",
        "compile_model(",
        "LaboratoryManager",
        "RuntimeManager",
        "new Scheduler",
    ):
        assert forbidden not in text


def test_factory_has_no_fake_or_dummy_fallback() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    runtime_config = RUNTIME_CONFIG.read_text(encoding="utf-8")
    components_config = COMPONENTS_CONFIG.read_text(encoding="utf-8")
    assert "non-real marker" in source
    assert "build_installed_runtime_ports" in runtime_config
    service = components_config.split("[github_research_love_service]", 1)[1]
    factories = service.split("[[factories]]", 1)[1]
    execution_components = next(
        (
            line.strip()
            for line in factories.splitlines()
            if line.strip().startswith("execution_components =")
        ),
        "",
    )
    assert execution_components == "execution_components ="
    assert "No dummy fallback" not in source
    assert "deterministic adapter" not in source


def test_live_closed_loop_selects_canonical_installed_factory() -> None:
    components_config = COMPONENTS_CONFIG.read_text(encoding="utf-8")
    loader = (
        ROOT / "src/context/application_configuration_0293.py"
    ).read_text(encoding="utf-8")
    assert (
        "factory = context.love_installed_runtime_factory_0287:build_runtime"
        in components_config
    )
    assert "love_runtime_path = root / \"love_installed_runtime.ini\"" in loader


def test_report_preserves_authorities_and_live_path_honesty() -> None:
    text = REPORT.read_text(encoding="utf-8")
    for marker in (
        "Scheduler reste l’unique autorité",
        "SQL reste l’autorité durable",
        "Qdrant reste une projection",
        "E5 reste verrouillé à 384 dimensions",
        "aucune preuve live n’est revendiquée",
    ):
        assert marker in text
