from __future__ import annotations

import pytest

from contracts.research_scientist_qualification import (
    ResearchScientistQualificationAssessment,
    ResearchScientistQualificationContractError,
    ResearchScientistQualificationRequest,
    ScientistQualificationDecision,
)

UTC = "2026-12-15T12:00:00Z"


def make_request(**changes: object) -> ResearchScientistQualificationRequest:
    values: dict[str, object] = {
        "qualification_ref": "scientist-qualification:q-1",
        "scientist_ref": "research-scientist:solver-1",
        "laboratory_ref": "laboratory:materials",
        "task_ref": "scheduler-task:task-1",
        "component_capability_ref": "component-capability:finite-elements",
        "context_revision_ref": "context-revision:revision-1",
        "context_digest_sha256": "a" * 64,
        "laboratory_context_digest_sha256": "b" * 64,
        "required_operations": ("mesh.validate", "solver.configure"),
        "evidence_refs": ("scientist-experience:experience-1", "test:qualification-1"),
        "policy_ref": "qualification-policy:materials-v1",
        "requested_at": UTC,
    }
    values.update(changes)
    return ResearchScientistQualificationRequest(**values)  # type: ignore[arg-type]


def test_request_binds_scientist_lab_task_capability_context_and_evidence() -> None:
    mapping = make_request().to_mapping()
    assert mapping["laboratory_ref"] == "laboratory:materials"
    assert mapping["task_ref"] == "scheduler-task:task-1"
    assert mapping["component_capability_ref"] == "component-capability:finite-elements"
    assert mapping["task_scoped"] is True
    assert mapping["permanent_scientist_attribute"] is False
    assert mapping["runtime_authorization_granted"] is False
    assert len(mapping["evidence_refs"]) == 2


def test_request_rejects_invalid_context_digest_and_duplicate_operations() -> None:
    with pytest.raises(ResearchScientistQualificationContractError, match="SHA-256"):
        make_request(context_digest_sha256="bad")
    with pytest.raises(ResearchScientistQualificationContractError, match="unique"):
        make_request(required_operations=("mesh.validate", "mesh.validate"))


def test_assessment_records_decision_expiry_and_evaluated_evidence() -> None:
    assessment = ResearchScientistQualificationAssessment(
        assessment_ref="scientist-qualification-assessment:a-1",
        qualification_ref="scientist-qualification:q-1",
        decision=ScientistQualificationDecision.CONDITIONAL,
        assessor_ref="research-assessor:reviewer-1",
        evaluated_evidence_refs=("test:qualification-1",),
        rationale="Approved only for mesh validation.",
        assessed_at=UTC,
        valid_until="2027-01-15T12:00:00Z",
    )
    assert assessment.to_mapping()["decision"] == "conditional"
    assert assessment.to_mapping()["runtime_authorization_granted"] is False


def test_assessment_requires_evidence_and_later_expiry() -> None:
    with pytest.raises(
        ResearchScientistQualificationContractError, match="must not be empty"
    ):
        ResearchScientistQualificationAssessment(
            assessment_ref="scientist-qualification-assessment:a-1",
            qualification_ref="scientist-qualification:q-1",
            decision=ScientistQualificationDecision.APPROVED,
            assessor_ref="research-assessor:reviewer-1",
            evaluated_evidence_refs=(),
            rationale="Accepted.",
            assessed_at=UTC,
        )
    with pytest.raises(ResearchScientistQualificationContractError, match="later than"):
        ResearchScientistQualificationAssessment(
            assessment_ref="scientist-qualification-assessment:a-2",
            qualification_ref="scientist-qualification:q-1",
            decision=ScientistQualificationDecision.APPROVED,
            assessor_ref="research-assessor:reviewer-1",
            evaluated_evidence_refs=("test:qualification-1",),
            rationale="Accepted.",
            assessed_at=UTC,
            valid_until=UTC,
        )
