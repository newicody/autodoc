from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILDER = ROOT / "src/context/autonomous_scheduler_openrc_service_0289.py"
FIRST = ROOT / "src/context/love_concept_affect_specialist_component_0289.py"
SECOND = ROOT / "src/context/love_relational_dynamics_specialist_component_0290.py"
TEST = ROOT / "tests/context/test_love_relational_dynamics_specialist_component_0290.py"
RULE = ROOT / "doc/history/code-rules/0291_autonomous_love_specialist_chain_rule.md"


def test_both_specialists_use_the_canonical_cellular_composition() -> None:
    builder = BUILDER.read_text(encoding="utf-8")
    first = FIRST.read_text(encoding="utf-8")
    second = SECOND.read_text(encoding="utf-8")
    test = TEST.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    assert "LoveConceptAffectSpecialistComponent()" in builder
    assert "LoveRelationalDynamicsSpecialistComponent()" in builder
    assert "ComponentProxy(component, scheduler)" in builder
    assert 'event.source != "scheduler:main"' in first
    assert 'event.source != "scheduler:main"' in second
    assert "concept_analysis_from_visit_result(first_result)" in second
    assert "build_concept_analysis_artifact(" in second
    assert "provider.execute(visit)" in second
    assert "durable_write_performed" in second
    assert "scheduler.request_cell(" in test
    assert "prepare_second_specialist_collaboration(" in test
    assert "PostgreSQL" in rule
