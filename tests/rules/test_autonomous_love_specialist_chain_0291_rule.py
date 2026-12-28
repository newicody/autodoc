from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILDER = ROOT / "src/context/autonomous_scheduler_openrc_service_0289.py"
FIRST = ROOT / "src/context/love_concept_affect_specialist_component_0289.py"
SECOND = ROOT / "src/context/love_relational_dynamics_specialist_component_0290.py"
SDF = ROOT / "src/context/sdf_research_specialist_component_0301.py"
SCHEDULER = ROOT / "src/kernel/scheduler.py"
RULE = ROOT / "doc/history/code-rules/0291_autonomous_love_specialist_chain_rule.md"


def test_gare_composes_independent_standard_components() -> None:
    builder = BUILDER.read_text(encoding="utf-8")
    first = FIRST.read_text(encoding="utf-8")
    second = SECOND.read_text(encoding="utf-8")
    sdf = SDF.read_text(encoding="utf-8")
    scheduler = SCHEDULER.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    assert "class SpecialistGare" in builder
    assert "def build_specialist_gare(" in builder
    assert "def build_specialist_gare_descriptors(" in builder
    assert "def registered_components(" in builder
    assert "parent_component_ref=specialist_component_parents.get(proxy.name)" in builder
    assert '("executor_capabilities", ";".join(executor_capabilities))' in builder
    assert "activation_intake=" not in builder
    assert "SDFResearchSpecialistComponent(" in builder
    assert "llm_access_bindings=llm_access_bindings" in builder
    assert "executor_component_refs=executor_component_refs" in builder
    assert "qdrant_memory_enabled=qdrant_memory_enabled" in builder
    assert "LoveConceptAffectSpecialistComponent()" in builder
    assert "LoveRelationalDynamicsSpecialistComponent()" in builder
    assert "ComponentProxy(component, scheduler)" in builder
    assert "declaring_specialist_ref" in builder

    assert "class LoveConceptAffectSpecialistComponent(Component)" in first
    assert "class LoveRelationalDynamicsSpecialistComponent(Component)" in second
    assert "capability_owner_ref" not in first
    assert "capability_owner_ref" not in second
    assert "specialist_descriptor" not in first
    assert "specialist_descriptor" not in second
    assert "owned by the SDF" not in first
    assert "owned by the SDF" not in second

    assert "class SDFResearchSpecialistComponent(Component)" in sdf
    assert '"executor_component_refs": tuple(' in sdf
    assert "LoveConceptAffectSpecialistComponent" not in sdf
    assert "LoveRelationalDynamicsSpecialistComponent" not in sdf
    assert "owned_components" not in sdf
    assert "SDFResearchGateway" not in sdf
    assert "context_owner_ref" not in scheduler
    assert "context_specialist_ref" not in scheduler

    assert "sont des composants" in rule
    assert "ne sont ni des composants enfants possédés par" in rule
