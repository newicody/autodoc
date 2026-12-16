from __future__ import annotations

import pytest

from contracts.copilot_orientation_candidate import (
    candidate_path,
    validate_copilot_orientation_candidate,
)
from contracts.git_artifact_exchange import build_git_exchange_artifact_v2
from tools.run_autodoc_copilot_orientation import build_orientation_candidate


def _context():
    return build_git_exchange_artifact_v2(
        repository="newicody/projects",
        root_issue_ref="github-frame:newicody/projects/issues/17",
        source_issue_ref="github-frame:newicody/projects/issues/17",
        result_issue_ref=None,
        cycle_ordinal=2,
        role="server_context",
        payload={"schema": "missipy.github.server_context.v1"},
        created_at="2026-12-13T00:00:00Z",
        lineage_proof={
            "schema": "missipy.github.issue_lineage_proof.v1",
            "verified_at": "2026-12-13T00:00:00Z",
            "source_ancestry": [],
            "result_parent": None,
        },
    ).to_mapping()


def _orientation():
    return {
        "problem_formulation": "Represent the system with a verifiable model.",
        "guiding_axis": "Build a traceable model around measured constraints.",
        "target_solution_form": "A modular model with independently verifiable outputs.",
        "architecture_elements": ["Model", "Evidence store"],
        "component_responsibilities": ["The model represents", "The store preserves"],
        "interaction_model": ["Evidence flows into the model"],
        "expected_deliverables": ["Model specification"],
        "success_criteria": ["Traceability"],
        "laboratory_candidates": ["Laboratoire de modélisation si disponibilité confirmée"],
        "specialist_roles": ["spécialiste de modélisation"],
        "capability_requirements": ["validation reproductible"],
        "alternatives_and_tradeoffs": [],
        "open_questions": [],
    }


def test_candidate_is_separate_from_the_canonical_exchange_path():
    context = _context()
    candidate = build_orientation_candidate(
        server_context=context, orientation=_orientation(),
    )
    assert candidate["candidate_path"] == candidate_path(17, 2, 17)
    assert candidate["candidate_path"].startswith("autodoc/exchange-candidates/")
    assert candidate["server_context_artifact_ref"] == context["artifact_ref"]
    assert candidate["server_context_digest"] == context["payload_digest"]
    assert candidate["proposal_only"] is True
    assert candidate["execution_authorized"] is False
    assert candidate["trusted"] is False
    assert candidate["usable_as_authority"] is False
    assert validate_copilot_orientation_candidate(
        candidate, repository="newicody/projects",
    ) == candidate


def test_candidate_rejects_prefixed_digest_format():
    candidate = build_orientation_candidate(
        server_context=_context(), orientation=_orientation(),
    )
    candidate["server_context_digest"] = "sha256:" + candidate["server_context_digest"]
    with pytest.raises(ValueError, match="64-character SHA-256"):
        validate_copilot_orientation_candidate(
            candidate, repository="newicody/projects",
        )


def test_candidate_rejects_authority_flags_and_wrong_path():
    candidate = build_orientation_candidate(
        server_context=_context(), orientation=_orientation(),
    )
    candidate["execution_authorized"] = True
    with pytest.raises(ValueError, match="cannot authorize execution"):
        validate_copilot_orientation_candidate(
            candidate, repository="newicody/projects",
        )
    candidate["execution_authorized"] = False
    candidate["candidate_path"] = "autodoc/exchanges/forged.json"
    with pytest.raises(ValueError, match="path does not match"):
        validate_copilot_orientation_candidate(
            candidate, repository="newicody/projects",
        )
