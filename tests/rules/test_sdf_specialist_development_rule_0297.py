from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLAN = ROOT / "doc/architecture/SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md"
RULE = ROOT / "doc/history/code-rules/0297_sdf_specialist_development_rule.md"
AUDIT = ROOT / "doc/history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md"
ROADMAP = ROOT / "doc/ROADMAP.md"
KERNEL = ROOT / "doc/architecture/KERNEL_AND_SCHEDULER.md"
LABORATORIES = ROOT / "doc/architecture/LABORATORIES_AND_RESEARCH_EXECUTION.md"


def test_sdf_plan_keeps_scope_and_single_scheduler_authority() -> None:
    plan = PLAN.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    audit = AUDIT.read_text(encoding="utf-8")
    roadmap = ROADMAP.read_text(encoding="utf-8")
    kernel = KERNEL.read_text(encoding="utf-8")
    laboratories = LABORATORIES.read_text(encoding="utf-8")

    for token in (
        "research-scientist:sdf",
        "SDFResearchGateway",
        "build_autonomous_scheduler()",
        "PostgreSqlCellClient",
        "DataHandle",
        "handler_admission.enabled=false",
        "Étape A",
        "Étape G",
        "copilot-orientation.json",
        "Les neuf autres handlers",
        "OpenVINO/E5",
        "execution_backend=not_configured",
        "pré-admission",
        "GitHubResearchSchedulerCommand",
        "SCHEDULER_RESEARCH_PROPOSAL",
        "SpecialistLaboratoryMessageV2",
        "read_revision_bundle()",
        "checkpoint",
        "LLMSpecialistAdapter",
        "FakeLLMExecutor",
        "RealOpenVINORuntime",
        "SchedulerCanonicalBoundedCycle.run()",
        "run_tick()",
        "register_research_specialist_scheduler_graph()",
        "ResearchSpecialistPlanBinding",
        "put_initial_graph()",
        "source_proposal_ref",
        "Pareto",
        "14 étapes Love",
        "laboratory.context.request",
        "component:specialist-love-concept-affect",
        "component:specialist-love-relational-dynamics",
        "load.status=not_connected",
        "SDFConsultation",
        "SpecialistLaboratoryMessageV2",
        "contract-only",
    ):
        assert token in plan
    for token in (
        "specialist:sdf",
        "Scheduler B",
        "server-context.json",
        "copilot-orientation.json",
        "PostgreSqlCellClient",
        "handler_admission.enabled=false",
        "pré-admission",
        "GitHubResearchSchedulerCommand",
        "SpecialistLaboratoryMessageV2",
        "dix handlers",
        "checkpoint",
        "LLMSpecialistExecutor",
        "FakeLLMExecutor",
        "RealOpenVINORuntime",
        "SchedulerCanonicalBoundedCycle.run()",
        "run_tick()",
        "register_research_specialist_scheduler_graph()",
        "put_initial_graph()",
        "Pareto",
        "source_proposal_ref",
        "ResearchSpecialistPlanBinding",
        "laboratory.context.request",
        "scheduler_admission_status=admitted",
        "contract-only",
        "SDFConsultation",
    ):
        assert token in rule
    assert "SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md" in roadmap
    assert "SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md" in kernel
    assert "SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md" in laboratories
    for token in (
        "Gateway de production",
        "load.status=not_connected",
        "SDFResearchGateway",
        "PostgreSqlCellClient",
        "A1 à A5",
        "déjà sélectionnée, déjà admise et réservée",
        "SCHEDULER_RESEARCH_PROPOSAL",
        "context.revision",
        "dix handlers",
        "LLMSpecialistAdapter",
        "FakeLLMExecutor",
        "OpenVINOModelProfile",
        "RealOpenVINORuntime",
        "SchedulerCanonicalBoundedCycle.run()",
        "run_tick()",
        "register_research_specialist_scheduler_graph()",
        "PostgreSqlCellClient",
        "put_initial_graph()",
        "ResearchSpecialistPlanBinding",
        "14 étapes Love",
        "laboratory.context.request",
        "component:specialist-love-concept-affect",
        "component:specialist-love-relational-dynamics",
        "scheduler_admission_status",
        "contract-only",
        "laboratory.capabilities.request",
    ):
        assert token in audit
    assert "SDF_SPECIALIST_WIRING_AUDIT_0297.md" in plan
    assert "execution_backend=not_configured" in rule
