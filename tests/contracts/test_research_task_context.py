from __future__ import annotations

import pytest

from contracts.research_scientist_qualification import (
    ResearchScientistQualificationAssessment,
    ResearchScientistQualificationRequest,
    ScientistQualificationDecision,
)
from contracts.research_task_context import (
    ResearchTaskContextError,
    assemble_research_task_context,
)

UTC = "2026-12-15T16:00:00Z"


def _request(**changes: object) -> ResearchScientistQualificationRequest:
    values: dict[str, object] = {
        "qualification_ref": "scientist-qualification:q1",
        "scientist_ref": "research-scientist:s1",
        "laboratory_ref": "laboratory:materials",
        "task_ref": "scheduler-task:t1",
        "component_capability_ref": "component-capability:solver",
        "context_revision_ref": "context-revision:research1",
        "context_digest_sha256": "a" * 64,
        "laboratory_context_digest_sha256": "b" * 64,
        "required_operations": ("solver.configure",),
        "evidence_refs": ("scientist-experience:e1",),
        "policy_ref": "qualification-policy:v1",
        "requested_at": UTC,
    }
    values.update(changes)
    return ResearchScientistQualificationRequest(**values)  # type: ignore[arg-type]


def _assessment(
    decision: ScientistQualificationDecision = ScientistQualificationDecision.APPROVED,
    **changes: object,
) -> ResearchScientistQualificationAssessment:
    values: dict[str, object] = {
        "assessment_ref": "scientist-qualification-assessment:a1",
        "qualification_ref": "scientist-qualification:q1",
        "decision": decision,
        "assessor_ref": "research-assessor:r1",
        "evaluated_evidence_refs": ("scientist-experience:e1",),
        "rationale": "Evidence reviewed for this task and laboratory.",
        "assessed_at": UTC,
        "valid_until": "2027-01-15T16:00:00Z",
    }
    values.update(changes)
    return ResearchScientistQualificationAssessment(**values)  # type: ignore[arg-type]


def _assemble(**changes: object):
    values: dict[str, object] = {
        "task_ref": "scheduler-task:t1",
        "scientist_ref": "research-scientist:s1",
        "scientist_revision_ref": "context-revision:scientist1",
        "scientist_context_digest": "c" * 64,
        "capability_refs": ("scientist-capability:c1",),
        "aptitude_refs": ("scientist-tool-aptitude:a1",),
        "experience_refs": ("scientist-experience:e1",),
        "knowledge_refs": ("scientist-knowledge:k1",),
        "laboratory_ref": "laboratory:materials",
        "laboratory_context_digest": "b" * 64,
        "laboratory_observed_at": UTC,
        "laboratory_availability": "ready",
        "project_ref": "research-project:p1",
        "project_revision_ref": "context-revision:project1",
        "campaign_ref": "research-campaign:c1",
        "campaign_revision_ref": "context-revision:campaign1",
        "experiment_ref": "research-experiment:e1",
        "experiment_revision_ref": "context-revision:experiment1",
        "research_context_revision_ref": "context-revision:research1",
        "research_context_digest": "a" * 64,
        "component_capability_ref": "component-capability:solver",
        "required_operations": ("solver.configure",),
        "evidence_refs": ("scientist-experience:e1", "artifact:proof1"),
        "assembled_at": UTC,
    }
    values.update(changes)
    return assemble_research_task_context(**values)  # type: ignore[arg-type]


def test_manifest_captures_four_sources_without_copying_payloads() -> None:
    manifest = _assemble()
    mapping = manifest.to_mapping()
    assert mapping["scientist"]["experience_refs"] == ["scientist-experience:e1"]
    assert mapping["laboratory"]["availability"] == "ready"
    assert mapping["research"]["experiment_ref"] == "research-experiment:e1"
    assert mapping["task_ref"] == "scheduler-task:t1"
    assert mapping["execution_authorization_granted"] is False
    assert len(manifest.context_digest_sha256) == 64


def test_digest_is_independent_of_build_time_and_reference_order() -> None:
    first = _assemble(
        capability_refs=("scientist-capability:c2", "scientist-capability:c1")
    )
    second = _assemble(
        capability_refs=("scientist-capability:c1", "scientist-capability:c2"),
        assembled_at="2026-12-15T17:00:00Z",
    )
    assert first.context_digest_sha256 == second.context_digest_sha256


def test_manifest_rejects_duplicate_refs_and_invalid_freshness() -> None:
    with pytest.raises(ResearchTaskContextError, match="unique"):
        _assemble(evidence_refs=("artifact:proof1", "artifact:proof1"))
    with pytest.raises(ResearchTaskContextError, match="UTC"):
        _assemble(laboratory_observed_at="yesterday")


def test_qualification_must_match_exact_task_lab_scientist_and_context() -> None:
    with pytest.raises(ResearchTaskContextError, match="laboratory"):
        _assemble(
            qualification_request=_request(laboratory_ref="laboratory:other"),
            qualification_assessment=_assessment(),
        )
    with pytest.raises(ResearchTaskContextError, match="revision"):
        _assemble(
            qualification_request=_request(
                context_revision_ref="context-revision:other"
            ),
            qualification_assessment=_assessment(),
        )


def test_qualification_assessment_is_bound_to_request_and_expiry() -> None:
    manifest = _assemble(
        qualification_request=_request(),
        qualification_assessment=_assessment(),
    )
    assert manifest.to_mapping()["qualification"]["decision"] == "approved"
    with pytest.raises(ResearchTaskContextError, match="expired"):
        _assemble(
            assembled_at="2027-02-01T00:00:00Z",
            qualification_request=_request(),
            qualification_assessment=_assessment(),
        )
    with pytest.raises(ResearchTaskContextError, match="another request"):
        _assemble(
            qualification_request=_request(),
            qualification_assessment=_assessment(
                qualification_ref="scientist-qualification:other"
            ),
        )


def test_non_approved_qualification_decision_is_preserved_and_optional() -> None:
    manifest = _assemble(
        qualification_request=_request(),
        qualification_assessment=_assessment(
            ScientistQualificationDecision.CONDITIONAL
        ),
    )
    assert manifest.qualification_decision is ScientistQualificationDecision.CONDITIONAL
    assert _assemble().qualification_assessment_ref is None


def test_non_ready_laboratory_is_not_promoted() -> None:
    manifest = _assemble(laboratory_availability="unknown")
    assert manifest.to_mapping()["laboratory"]["availability"] == "unknown"



def test_qualification_operations_and_evidence_must_be_in_assembled_context() -> None:
    with pytest.raises(ResearchTaskContextError, match="operations"):
        _assemble(
            qualification_request=_request(required_operations=("solver.solve",)),
            qualification_assessment=_assessment(),
        )
    with pytest.raises(ResearchTaskContextError, match="evidence"):
        _assemble(
            qualification_request=_request(evidence_refs=("artifact:missing",)),
            qualification_assessment=_assessment(),
        )


def test_qualification_cannot_be_requested_or_assessed_in_the_future() -> None:
    with pytest.raises(ResearchTaskContextError, match="later than"):
        _assemble(
            qualification_request=_request(requested_at="2026-12-16T00:00:00Z"),
            qualification_assessment=_assessment(),
        )
    with pytest.raises(ResearchTaskContextError, match="later than"):
        _assemble(
            qualification_request=_request(),
            qualification_assessment=_assessment(
                assessed_at="2026-12-16T00:00:00Z"
            ),
        )
