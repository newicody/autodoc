from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/sdf_research_specialist_component_0301.py"
SCHEDULER = ROOT / "src/context/autonomous_scheduler_openrc_service_0289.py"
HARDWARE = ROOT / "src/observability/linux_hardware_collector.py"
KERNEL = ROOT / "src/observability/kernel_telemetry.py"
RULE = ROOT / "doc/history/code-rules/0310_sdf_machine_context_enrichment_rule.md"
PLAN = ROOT / "doc/architecture/SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md"


def test_sdf_machine_context_reuses_the_existing_scheduler_cells() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    scheduler = SCHEDULER.read_text(encoding="utf-8")
    hardware = HARDWARE.read_text(encoding="utf-8")
    kernel = KERNEL.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    plan = PLAN.read_text(encoding="utf-8")

    assert "LinuxHardwareCollector()" in scheduler
    assert "KernelTelemetry()" in scheduler
    assert "hardware.snapshot.request" in hardware
    assert "kernel.telemetry.status.request" in kernel
    assert "async def discover_machine_context(" in source
    assert '"kind": "hardware.snapshot.request"' in source
    assert '"kind": "kernel.telemetry.status.request"' in source
    assert '"machine_context": dict(machine_context)' in source
    assert "scheduler_capacity_inferred" in source
    assert '"raw_process_details_included": False' in source
    assert "return_exceptions=True" in source
    assert "InvalidCellResponseEnvelope" in source
    assert "Règle 0310" in rule
    assert "Mise à jour 32" in plan


def test_sdf_machine_context_never_requests_raw_process_data_or_admission() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    start = source.index("    async def discover_machine_context(")
    end = source.index("    async def initialize(", start)
    discovery = source[start:end]

    assert "kernel.process.snapshot.request" not in discovery
    assert "kernel.telemetry.selection.request" not in discovery
    assert "scheduler_admission_granted" not in discovery
    assert "processes" not in discovery
    assert "command" not in discovery
    assert '"scheduler_capacity_inferred": False' in discovery
    assert '"raw_process_details_included": False' in discovery
