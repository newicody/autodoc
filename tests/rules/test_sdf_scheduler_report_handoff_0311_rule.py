from pathlib import Path

from context.scheduler_handler_admission_manifest_0287 import HANDLER_TYPES

ROOT = Path(__file__).resolve().parents[2]
EVENTS = ROOT / "src/contracts/event.py"
SCHEDULER = ROOT / "src/kernel/scheduler.py"
COMPONENT = ROOT / "src/context/sdf_research_specialist_component_0301.py"
PERSISTENCE = ROOT / "src/context/sdf_scheduler_report_handoff_0311.py"
CONTRACT = ROOT / "src/contracts/sdf_scheduler_report_0311.py"
EXPERT = ROOT / "src/experts/sdf_research_specialist.py"
RULE = ROOT / "doc/history/code-rules/0311_sdf_scheduler_report_handoff_rule.md"
PLAN = ROOT / "doc/architecture/SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md"


def test_sdf_report_handoff_is_registered_and_durable_without_new_handlers() -> None:
    event = EVENTS.read_text(encoding="utf-8")
    scheduler = SCHEDULER.read_text(encoding="utf-8")
    component = COMPONENT.read_text(encoding="utf-8")
    persistence = PERSISTENCE.read_text(encoding="utf-8")
    contract = CONTRACT.read_text(encoding="utf-8")
    expert = EXPERT.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    plan = PLAN.read_text(encoding="utf-8")

    assert "SDF_RESEARCH_REPORT = auto()" in event
    assert "_SchedulerSDFResearchReportHandler" in scheduler
    assert "received_sdf_research_reports" in scheduler
    assert "sdf_research_result_from_finished_checkpoint" in scheduler
    assert "load_sdf_intake_invocation_cellular" in scheduler
    assert "persist_sdf_scheduler_report_receipt_cellular" in scheduler
    assert "SDF report source proxy is not running" in scheduler
    assert "EventType.SDF_RESEARCH_REPORT" in component
    assert "await reply" in component
    assert "context.object.put" in persistence
    assert "context.revision.put" in persistence
    assert "context.revision.bundle.read" in persistence
    assert "scheduler_admission_performed" in persistence
    assert "scheduler_admission_granted" in contract
    assert "sdf_research_result_from_finished_checkpoint" in expert
    assert len(HANDLER_TYPES) == 10
    assert "Règle 0311" in rule
    assert "Mise à jour 33" in plan


def test_sdf_scheduler_receipt_does_not_create_a_graph_or_admit_work() -> None:
    scheduler = SCHEDULER.read_text(encoding="utf-8")
    persistence = PERSISTENCE.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    assert '"candidate_graph_created": False' in scheduler
    assert '"scheduler_admission_performed": False' in scheduler
    assert '"specialist_execution_started": False' in scheduler
    assert '"candidate_graph_created": False' in persistence
    assert '"scheduler_admission_performed": False' in persistence
    assert "aucun" in rule.casefold()
