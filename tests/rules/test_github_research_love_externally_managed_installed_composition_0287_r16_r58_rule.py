from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "src/context/github_research_love_externally_managed_installed_composition_0287.py"
ARCHITECTURE = ROOT / "doc/history/architecture/GITHUB_RESEARCH_LOVE_EXTERNALLY_MANAGED_INSTALLED_COMPOSITION_0287_R16_R58.md"
RULE = ROOT / "doc/history/code-rules/0287_r16_r58_externally_managed_installed_composition_rule.md"
RUNTIME = ROOT / "src/context/github_research_love_externally_managed_runtime_0287.py"
COMPONENTS = ROOT / "config/components.ini"


def test_r16_r58_keeps_architecture_boundaries_explicit() -> None:
    combined = ARCHITECTURE.read_text(encoding="utf-8") + "\n" + RULE.read_text(
        encoding="utf-8"
    )
    for value in (
        "Scheduler canonique unique",
        "PostgreSQL",
        "Qdrant",
        "OpenVINO",
        "OpenRC",
        "externally-managed",
        "dix handlers",
        "file JSONL",
        "stockage interne JSON",
    ):
        assert value in combined


def test_r16_r58_does_not_create_parallel_runtime_authorities() -> None:
    source = MODULE.read_text(encoding="utf-8")
    assert "build_github_research_love_full_grouped_scheduler_bootstrap" in source
    assert "SchedulerCanonicalBoundedCycle" in source
    assert "PriorityQueue(" not in source
    assert "Dispatcher(" not in source
    assert "EventBus(" not in source
    assert "json.dumps" not in source
    assert '"jsonl_queue_created": False' in source
    assert "EventBusCellLensLiveBridge" in source
    assert "LaboratoryManager" not in source



def test_r16_r58_uses_typed_existing_runtime_ports() -> None:
    source = MODULE.read_text(encoding="utf-8")
    runtime = RUNTIME.read_text(encoding="utf-8")

    assert "component_state_provider: ComponentStateSnapshotProvider | None" in source
    assert "observers: tuple[RuntimePassiveObserver, ...]" in source
    assert "isinstance(event_bus_value, EventBus)" in source
    assert "CellLensLinuxRuntimeObserver(event_bus)" in source
    assert "LinuxHardwareCollector" not in source
    assert "hardware_collector" not in source
    assert "_configure_operational_reporting" not in source
    assert "setattr(scheduler" not in source
    assert "def handler_refs(self) -> tuple[str, ...]" in runtime
    assert "def capability_refs(self) -> tuple[str, ...]" in runtime


def test_installed_composition_uses_components_ini_and_scheduler_ini() -> None:
    source = MODULE.read_text(encoding="utf-8")
    assert 'getattr(application_configuration, "components"' in source
    assert 'getattr(application_configuration, "config"' not in source
    assert "scheduler_settings: SchedulerRuntimeSettings" in source
    assert "poll_interval_seconds=scheduler_settings.poll_interval_seconds" in source
    assert "max_task_steps=scheduler_settings.max_task_steps" in source
    assert "max_admissions_per_cycle=scheduler_settings.max_admissions_per_cycle" in source
    assert "max_admissions_per_cycle=service_settings.max_admissions_per_cycle" in source
    assert '"cell_lens_transport_journal"' in source
    assert "transport_journal_path=transport_journal_path" in source
    assert "config/config.ini" not in source


def test_love_component_settings_do_not_duplicate_scheduler_limits() -> None:
    source = COMPONENTS.read_text(encoding="utf-8")
    service_section = source.split("[github_research_love_service]", 1)[1]
    service_section = service_section.split(
        "[github_actions_artifact_copilot_cycle]", 1
    )[0]
    service = service_section.split("[[service]]", 1)[1].split(
        "[[backends]]", 1
    )[0]

    assert "poll_interval_seconds" not in service
    assert "max_task_steps" not in service
