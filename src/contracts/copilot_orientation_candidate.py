"""Untrusted transport contract for Copilot orientation candidates."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from contracts.git_artifact_exchange import artifact_path_v2

CANDIDATE_SCHEMA = "missipy.github.copilot_orientation_candidate.v1"
ORIENTATION_FIELDS = frozenset({
    "problem_formulation", "guiding_axis", "target_solution_form",
    "architecture_elements", "component_responsibilities", "interaction_model",
    "expected_deliverables", "success_criteria", "laboratory_candidates",
    "specialist_roles", "capability_requirements", "alternatives_and_tradeoffs",
    "open_questions",
})
_REQUIRED_LIST_FIELDS = frozenset({
    "architecture_elements", "component_responsibilities", "interaction_model",
    "expected_deliverables", "success_criteria",
})
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")


def candidate_path(root_issue_number: int, cycle_ordinal: int, issue_number: int) -> str:
    for name, value in (
        ("root_issue_number", root_issue_number),
        ("cycle_ordinal", cycle_ordinal),
        ("issue_number", issue_number),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer")
    return (
        "autodoc/exchange-candidates/copilot-orientation/issues/"
        f"{root_issue_number}/cycles/{cycle_ordinal}/sources/{issue_number}/candidate.json"
    )


def validate_orientation(value: object) -> dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != ORIENTATION_FIELDS:
        raise ValueError("orientation does not match the exact research-orientation schema")
    normalized: dict[str, Any] = {}
    for field in ("problem_formulation", "guiding_axis", "target_solution_form"):
        item = value[field]
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"{field} must be non-empty")
        normalized[field] = item.strip()
    for field in ORIENTATION_FIELDS - {
        "problem_formulation", "guiding_axis", "target_solution_form",
    }:
        items = value[field]
        if not isinstance(items, list) or not all(
            isinstance(item, str) and item.strip() for item in items
        ):
            raise ValueError(f"{field} must be an array of non-empty strings")
        normalized[field] = [item.strip() for item in items]
        if field in _REQUIRED_LIST_FIELDS and not normalized[field]:
            raise ValueError(f"{field} must not be empty")
    return normalized


def validate_copilot_orientation_candidate(
    value: Mapping[str, Any],
    *,
    repository: str,
    expected_path: str | None = None,
) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise TypeError("orientation candidate must be an object")
    required = {
        "schema", "repository", "root_issue_number", "issue_number",
        "cycle_ordinal", "server_context_artifact_ref", "server_context_digest",
        "orientation", "producer_kind", "proposal_only", "execution_authorized",
        "trusted", "usable_as_authority", "candidate_path",
    }
    if set(value) != required:
        raise ValueError("orientation candidate fields do not match the exact schema")
    if value.get("schema") != CANDIDATE_SCHEMA:
        raise ValueError("unsupported orientation candidate schema")
    if value.get("repository") != repository:
        raise ValueError("orientation candidate repository mismatch")
    root_number = value.get("root_issue_number")
    issue_number = value.get("issue_number")
    cycle = value.get("cycle_ordinal")
    for name, number in (
        ("root_issue_number", root_number), ("issue_number", issue_number),
        ("cycle_ordinal", cycle),
    ):
        if isinstance(number, bool) or not isinstance(number, int) or number <= 0:
            raise ValueError(f"{name} must be a positive integer")
    expected_candidate_path = candidate_path(root_number, cycle, issue_number)
    if value.get("candidate_path") != expected_candidate_path:
        raise ValueError("orientation candidate path does not match its identity")
    if expected_path is not None and expected_path != expected_candidate_path:
        raise ValueError("orientation candidate was found at a non-canonical path")
    context_path = artifact_path_v2(root_number, cycle, issue_number, "server_context")
    expected_context_ref = f"git-artifact:{repository}:{context_path}"
    if value.get("server_context_artifact_ref") != expected_context_ref:
        raise ValueError("orientation candidate server_context reference mismatch")
    digest = value.get("server_context_digest")
    if not isinstance(digest, str) or not _DIGEST_RE.fullmatch(digest):
        raise ValueError("server_context_digest must be a 64-character SHA-256 hex digest")
    if value.get("producer_kind") != "github_copilot_cli":
        raise ValueError("unexpected orientation candidate producer")
    if value.get("proposal_only") is not True:
        raise ValueError("orientation candidate must be proposal-only")
    if value.get("execution_authorized") is not False:
        raise ValueError("orientation candidate cannot authorize execution")
    if value.get("trusted") is not False or value.get("usable_as_authority") is not False:
        raise ValueError("orientation candidate cannot be trusted or used as authority")
    result = dict(value)
    result["orientation"] = validate_orientation(value.get("orientation"))
    return result
