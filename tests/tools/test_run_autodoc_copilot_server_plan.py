from __future__ import annotations

import pytest

from tools.run_autodoc_copilot_server_plan import (
    _extract,
    build_server_plan_payload,
)
from contracts.git_artifact_exchange import build_git_exchange_artifact


def _initial():
    return build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=3,
        role="copilot_initial",
        payload={"objective": "Prepare a research plan"},
        created_at="2026-11-30T12:00:00Z",
    ).to_mapping()


def _proposal():
    return {
        "objective": "Analyse available measurements",
        "expected_result": "Evidence-backed research plan",
        "resource_requirements": ["CPU time"],
        "candidate_components": ["component:linux-hardware"],
        "data_sources": ["server result Issue"],
        "methods": ["compare observed and missing metrics"],
        "proposed_steps": ["inventory sources", "define analysis"],
        "success_criteria": ["traceable sources"],
    }


def test_extracts_exact_structured_research_plan_from_copilot_cli_output():
    import json

    assert _extract(json.dumps({"data": {"content": json.dumps(_proposal())}})) == _proposal()


def test_builds_plan_bound_to_child_issue_and_initial_digest():
    initial = _initial()
    marker = "autodoc:server-result:0123456789abcdef01234567"
    issue = {
        "number": 108,
        "html_url": "https://github.com/newicody/projects/issues/108",
        "title": "État opérationnel",
        "body": (
            "Résultat serveur pour l’issue initiale [#42].\n"
            "- Cycle initial : `3`\n"
            f"<!-- {marker} -->"
        ),
    }
    payload = build_server_plan_payload(
        initial=initial,
        server_issue=issue,
        research_proposal=_proposal(),
        repository="newicody/projects",
    )
    assert payload["server_issue_number"] == 108
    assert payload["responds_to_issue_number"] == 42
    assert payload["cycle_ordinal"] == 3
    assert payload["initial_artifact_digest"] == initial["payload_digest"]
    assert payload["server_issue_marker"] == marker
    assert payload["proposal_only"] is True
    assert payload["execution_authorized"] is False
    assert payload["trusted"] is False


def test_rejects_server_issue_without_source_cycle_or_stable_marker():
    issue = {
        "number": 108,
        "html_url": "https://github.com/newicody/projects/issues/108",
        "body": "An unrelated issue.",
    }
    with pytest.raises(ValueError, match="marker"):
        build_server_plan_payload(
            initial=_initial(),
            server_issue=issue,
            research_proposal=_proposal(),
            repository="newicody/projects",
        )
