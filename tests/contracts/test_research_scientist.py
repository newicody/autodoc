from __future__ import annotations

import pytest

from contracts.research_scientist import (
    ResearchScientist,
    ResearchScientistCapability,
    ResearchScientistComponentAptitude,
    ResearchScientistContractError,
    ResearchScientistExperience,
    ResearchScientistKnowledge,
    ResearchScientistStatus,
    ScientistAptitudeLevel,
    ScientistExperienceOutcome,
    ScientistKnowledgeStatus,
)

UTC = "2026-12-15T12:00:00Z"


def test_scientist_identity_is_portable_and_has_no_laboratory_owner() -> None:
    scientist = ResearchScientist(
        scientist_ref="research-scientist:solver-1",
        display_name="Numerical specialist",
        created_at=UTC,
    )

    mapping = scientist.to_mapping()
    assert mapping["schema"] == "missipy.research.scientist.v1"
    assert mapping["laboratory_owner_ref"] is None
    assert mapping["status"] == ResearchScientistStatus.ACTIVE.value


def test_capability_retains_methods_and_evidence_without_granting_lab_qualification() -> None:
    capability = ResearchScientistCapability(
        capability_ref="scientist-capability:finite-elements",
        scientist_ref="research-scientist:solver-1",
        domain="numerical mechanics",
        capability="finite element analysis",
        methods_refs=("research-method:galerkin",),
        evidence_refs=("research-experiment:exp-1",),
        recorded_at=UTC,
    )

    mapping = capability.to_mapping()
    assert mapping["methods_refs"] == ["research-method:galerkin"]
    assert mapping["laboratory_qualification"] is False


def test_experience_keeps_originating_lab_and_failed_work() -> None:
    experience = ResearchScientistExperience(
        experience_ref="scientist-experience:exp-1",
        scientist_ref="research-scientist:solver-1",
        summary="The selected discretization was unstable.",
        outcome=ScientistExperienceOutcome.FAILED,
        recorded_at=UTC,
        originating_laboratory_ref="laboratory:materials",
        experiment_ref="research-experiment:exp-1",
        method_refs=("research-method:galerkin",),
        evidence_refs=("research-experiment:exp-1",),
    )

    mapping = experience.to_mapping()
    assert mapping["outcome"] == "failed"
    assert mapping["originating_laboratory_ref"] == "laboratory:materials"


def test_provisional_knowledge_is_not_promoted_by_recording_experience() -> None:
    knowledge = ResearchScientistKnowledge(
        knowledge_ref="scientist-knowledge:claim-1",
        scientist_ref="research-scientist:solver-1",
        statement="This material model may be unstable outside its calibration range.",
        status=ScientistKnowledgeStatus.PROVISIONAL,
        scope_ref="knowledge-scope:material-x",
        source_refs=("research-experiment:exp-1",),
        recorded_at=UTC,
    )

    assert knowledge.to_mapping()["status"] == "provisional"


def test_validated_knowledge_requires_explicit_validation_provenance() -> None:
    with pytest.raises(ResearchScientistContractError, match="requires validation_ref"):
        ResearchScientistKnowledge(
            knowledge_ref="scientist-knowledge:claim-2",
            scientist_ref="research-scientist:solver-1",
            statement="Validated statement.",
            status=ScientistKnowledgeStatus.VALIDATED,
            scope_ref="knowledge-scope:material-x",
            source_refs=("research-experiment:exp-1",),
            recorded_at=UTC,
        )


def test_scientist_rejects_self_predecessor() -> None:
    with pytest.raises(ResearchScientistContractError, match="cannot succeed itself"):
        ResearchScientist(
            scientist_ref="research-scientist:solver-1",
            display_name="Specialist",
            created_at=UTC,
            predecessor_ref="research-scientist:solver-1",
        )


def test_component_aptitude_targets_stable_capability_not_lab_instance() -> None:
    aptitude = ResearchScientistComponentAptitude(
        aptitude_ref="scientist-tool-aptitude:vispy-rendering",
        scientist_ref="research-scientist:solver-1",
        component_capability_ref="component-capability:vispy.rendering",
        operations=("render.mesh", "configure.camera"),
        level=ScientistAptitudeLevel.ADVANCED,
        evidence_refs=("research-experiment:exp-2",),
        recorded_at=UTC,
        compatible_versions=("1.x",),
    )

    mapping = aptitude.to_mapping()
    assert mapping["component_capability_ref"] == "component-capability:vispy.rendering"
    assert mapping["operations"] == ["render.mesh", "configure.camera"]
    assert mapping["level"] == "advanced"
    assert mapping["laboratory_qualification"] is False
    assert "laboratory_ref" not in mapping
    assert "component_instance_ref" not in mapping


def test_component_aptitude_rejects_runtime_instance_as_capability_reference() -> None:
    with pytest.raises(ResearchScientistContractError, match="component-capability"):
        ResearchScientistComponentAptitude(
            aptitude_ref="scientist-tool-aptitude:vispy-rendering",
            scientist_ref="research-scientist:solver-1",
            component_capability_ref="component:vispy-local",
            operations=("render.mesh",),
            level=ScientistAptitudeLevel.INTERMEDIATE,
            evidence_refs=(),
            recorded_at=UTC,
        )


def test_component_aptitude_requires_unique_operations() -> None:
    with pytest.raises(ResearchScientistContractError, match="operations must be unique"):
        ResearchScientistComponentAptitude(
            aptitude_ref="scientist-tool-aptitude:vispy-rendering",
            scientist_ref="research-scientist:solver-1",
            component_capability_ref="component-capability:vispy.rendering",
            operations=("render.mesh", "render.mesh"),
            level=ScientistAptitudeLevel.BASIC,
            evidence_refs=(),
            recorded_at=UTC,
        )
