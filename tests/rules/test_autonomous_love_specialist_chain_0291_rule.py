from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILDER = ROOT / "src/context/autonomous_scheduler_openrc_service_0289.py"
FIRST = ROOT / "src/context/love_concept_affect_specialist_component_0289.py"
SECOND = ROOT / "src/context/love_relational_dynamics_specialist_component_0290.py"
SDF = ROOT / "src/context/sdf_research_specialist_component_0301.py"
RULE = ROOT / "doc/history/code-rules/0291_autonomous_love_specialist_chain_rule.md"


def test_gare_composes_specialist_roots_with_their_existing_executors() -> None:
    builder = BUILDER.read_text(encoding="utf-8")
    first = FIRST.read_text(encoding="utf-8")
    second = SECOND.read_text(encoding="utf-8")
    sdf = SDF.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    assert "class SpecialistGare" in builder
    assert "def build_specialist_gare(" in builder
    assert "def build_specialist_gare_descriptors(" in builder
    assert "SDFResearchSpecialistComponent()" in builder
    assert "LoveConceptAffectSpecialistComponent()" not in builder
    assert "LoveRelationalDynamicsSpecialistComponent()" not in builder
    assert "def registered_components(" in builder
    assert "parent_component_ref=specialist_component_parents.get(proxy.name)" in builder
    assert "ComponentProxy(component, scheduler)" in builder
    assert '("executor_capabilities", ";".join(executor_capabilities))' in builder
    assert "activation_intake=" not in builder
    assert '"capabilities": (' in sdf
    assert '"executor_component_refs": tuple(' in sdf
    assert '"capability_owner_ref": "specialist:sdf"' in first
    assert '"capability_owner_ref": "specialist:sdf"' in second
    assert '"specialist_ref": "specialist:sdf"' in sdf
    assert "self._owned_components: tuple[Component, ...] = (" in sdf
    assert "LoveConceptAffectSpecialistComponent()" in sdf
    assert "LoveRelationalDynamicsSpecialistComponent()" in sdf
    assert "owned_components" in sdf
    assert "specialist_descriptor" not in first
    assert "specialist_descriptor" not in second
    assert "La Gare est le réceptacle des spécialistes racines" in rule
    assert "Le spécialiste SDF instancie exactement deux composants exécutants" in rule
    assert "deux intakes successifs" in rule
    assert "SpecialistCapabilityContract" in rule
