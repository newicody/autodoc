from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILDER = ROOT / "src/context/autonomous_scheduler_openrc_service_0289.py"
FIRST = ROOT / "src/context/love_concept_affect_specialist_component_0289.py"
SECOND = ROOT / "src/context/love_relational_dynamics_specialist_component_0290.py"
SDF = ROOT / "src/context/sdf_research_specialist_component_0301.py"
RULE = ROOT / "doc/history/code-rules/0291_autonomous_love_specialist_chain_rule.md"


def test_love_components_are_capability_executors_owned_by_the_unique_sdf() -> None:
    builder = BUILDER.read_text(encoding="utf-8")
    first = FIRST.read_text(encoding="utf-8")
    second = SECOND.read_text(encoding="utf-8")
    sdf = SDF.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    assert '"specialist_scope", "unique"' in builder
    assert (
        'SDF_RESEARCH_SPECIALIST_COMPONENT_REF: _station_descriptor(' in builder
    )
    assert '("capability_owner_ref", "specialist:sdf")' in builder
    assert 'activation_intake="second"' in builder
    assert 'executor_component_ref=LOVE_CONCEPT_AFFECT_COMPONENT_REF' in builder
    assert 'executor_component_ref=LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF' in builder
    assert "LoveConceptAffectSpecialistComponent()" in builder
    assert "LoveRelationalDynamicsSpecialistComponent()" in builder
    assert "ComponentProxy(component, scheduler)" in builder
    assert '"capability_owner_ref": "specialist:sdf"' in first
    assert '"capability_owner_ref": "specialist:sdf"' in second
    assert '"specialist_ref": "specialist:sdf"' in sdf
    assert "specialist_descriptor" not in first
    assert "specialist_descriptor" not in second
    assert "premier avis SDF" in rule
    assert "deuxième intake" in rule
    assert "unique SDF" in rule
