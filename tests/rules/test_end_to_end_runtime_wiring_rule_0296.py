from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLAN = ROOT / "doc/architecture/AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md"
RULE = ROOT / "doc/history/code-rules/0296_end_to_end_runtime_wiring_rule.md"
ROADMAP = ROOT / "doc/ROADMAP.md"
KERNEL = ROOT / "doc/architecture/KERNEL_AND_SCHEDULER.md"
LABORATORIES = ROOT / "doc/architecture/LABORATORIES_AND_RESEARCH_EXECUTION.md"


def test_end_to_end_wiring_plan_preserves_single_authority_and_fail_closed_gates() -> None:
    plan = PLAN.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    roadmap = ROADMAP.read_text(encoding="utf-8")
    kernel = KERNEL.read_text(encoding="utf-8")
    laboratories = LABORATORIES.read_text(encoding="utf-8")

    for token in (
        "Issue GitHub humaine",
        "SCHEDULER_RESEARCH_PROPOSAL",
        "Scheduler B",
        "PostgreSqlCellClient",
        "execution_components",
        "handler_admission.enabled=false",
        "UNKNOWN",
        "relecture distante exacte",
        "Porte d'acceptation globale",
        "server-context.json",
        "copilot-orientation.json",
        "autodoc-controlled-research.yml",
        "autodoc-copilot-orientation.yml",
        "spécialiste SDF uniquement",
        "Les dix handlers décrivent le pipeline cible",
    ):
        assert token in plan
    for token in (
        "Une proposition n'est pas une tâche admise",
        "handler_admission.enabled=false",
        "UNKNOWN ne libère jamais",
        "build_autonomous_scheduler()",
        "même cycle corrélé",
        "spécialiste SDF",
        "server-context.json",
        "copilot-orientation.json",
        "autodoc-copilot-orientation.yml",
        "plan serveur",
    ):
        assert token in rule
    assert "AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md" in roadmap
    assert "AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md" in kernel
    assert "AUTODOC_END_TO_END_RUNTIME_WIRING_PLAN_0296.md" in laboratories
    assert "config/love_installed_runtime.ini" in kernel
    assert "config/config.ini" not in kernel
    assert ".var/config/love_installed_runtime.ini" not in kernel
