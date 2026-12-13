"""Build a server-result Issue in memory and publish it under its source Issue.

The source Issue is the root of the native GitHub sub-issue hierarchy. The
result Issue is also added to the configured ProjectV2. No Git artifact is
written as a substitute for this publication.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from context.server_scientific_framing_assessment_0287 import (
    build_server_scientific_framing_assessment,
)
from contracts.copilot_scientific_framing import validate_initial_advisory
from contracts.git_artifact_exchange import validate_git_exchange_artifact
from contracts.server_component_state import ServerComponentStateSnapshot

_USER_PROJECT_QUERY = """
query($owner: String!, $number: Int!) {
  user(login: $owner) { projectV2(number: $number) { id title } }
}
""".strip()
_ORGANIZATION_PROJECT_QUERY = """
query($owner: String!, $number: Int!) {
  organization(login: $owner) { projectV2(number: $number) { id title } }
}
""".strip()
_ROOT_QUERY = """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    issue(number: $number) {
      id number title url
      subIssues(first: 100) {
        nodes { id number title body url }
      }
    }
  }
}
""".strip()
_SEARCH_ISSUES_QUERY = """
query($query: String!) {
  search(query: $query, type: ISSUE, first: 100) {
    nodes {
      ... on Issue { id number title body url }
    }
  }
}
""".strip()

_ADD_SUB_ISSUE = """
mutation($input: AddSubIssueInput!) {
  addSubIssue(input: $input) { issue { id number } subIssue { id number } }
}
""".strip()
_ADD_PROJECT_ITEM = """
mutation($input: AddProjectV2ItemByIdInput!) {
  addProjectV2ItemById(input: $input) { item { id } }
}
""".strip()


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _sequence(value: Any) -> Sequence[Any]:
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return value
    return ()


def _gh_json(
    gh_command: str,
    arguments: Sequence[str],
    *,
    input_payload: Mapping[str, Any] | None = None,
) -> Mapping[str, Any]:
    completed = subprocess.run(
        [gh_command, *arguments],
        text=True,
        input=(
            json.dumps(input_payload, ensure_ascii=False)
            if input_payload is not None
            else None
        ),
        capture_output=True,
        check=False,
    )
    if completed.returncode:
        detail = completed.stderr.strip() or "unknown GitHub CLI failure"
        raise RuntimeError(f"GitHub CLI failed: {detail}")
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("GitHub CLI returned invalid JSON") from exc
    if not isinstance(payload, Mapping):
        raise TypeError("GitHub API response must be an object")
    if payload.get("errors"):
        raise RuntimeError("GitHub GraphQL errors: " + json.dumps(payload["errors"]))
    return payload


def _graphql(
    gh_command: str,
    query: str,
    variables: Mapping[str, Any],
) -> Mapping[str, Any]:
    return _gh_json(
        gh_command,
        ["api", "graphql", "--input", "-"],
        input_payload={"query": query, "variables": dict(variables)},
    )


def _issue_marker(initial: Mapping[str, Any]) -> str:
    canonical = json.dumps(
        initial, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]
    return f"autodoc:server-result:{digest}"


def _build_issue(
    initial: Mapping[str, Any],
    assessment: Mapping[str, Any],
    marker: str,
) -> dict[str, str]:
    issue_number = int(initial["issue_number"])
    cycle = int(initial["cycle_ordinal"])
    payload = _mapping(initial.get("payload"))
    objective = str(
        payload.get("concrete_objective") or payload.get("objective") or ""
    ).strip()
    source_title = str(initial.get("issue_title") or initial.get("title") or "").strip()
    title_context = objective or source_title or f"issue #{issue_number}"
    title_context = " ".join(title_context.split())
    title_context = title_context[:100].rstrip()
    title = f"État opérationnel — {title_context} — cycle {cycle}"
    source_url = initial.get("html_url") or (
        f"https://github.com/{initial.get('repository', '')}/issues/{issue_number}"
    )

    lines = [
        f"Résultat serveur pour l’issue initiale [#{issue_number}]({source_url}).",
        "",
        f"- Dépôt source : `{initial.get('repository', '')}`",
        f"- Cycle initial : `{cycle}`",
        f"- Référence de l’artefact initial : `{initial.get('artifact_ref', '')}`",
        f"- Cohérence observée : **{assessment.get('coherence_status', 'unknown')}**",
        "",
        "## Cadrage initial",
        "",
        str(payload.get("concrete_objective") or "Objectif non précisé."),
        "",
        str(payload.get("expected_result") or ""),
        "",
        "## Évaluation",
        "",
        str(assessment.get("assessment", "Aucune synthèse disponible.")),
        "",
        "## Disponibilité des composants",
        "",
        "| Composant | Disponibilité | Communication |",
        "|---|---|---|",
    ]
    availability = _mapping(assessment.get("component_availability"))
    communication = _mapping(assessment.get("component_communication_status"))
    component_refs = sorted(set(availability) | set(communication))
    if component_refs:
        for component_ref in component_refs:
            lines.append(
                f"| {component_ref} | {availability.get(component_ref, 'unknown')} "
                f"| {communication.get(component_ref, 'unknown')} |"
            )
    else:
        lines.append("| Aucun composant observé | unknown | unknown |")

    for heading, key in (
        ("Charge et statistiques observées", "component_usage_statistics"),
        ("Réservations des composants", "component_reservations"),
        ("Interfaces observées", "component_interfaces"),
        ("Données disponibles", "available_data"),
        ("Données manquantes", "missing_data"),
        ("Capacités vérifiées", "verified_capabilities"),
        ("Contraintes et limites", "constraints"),
        ("Représentations prises en charge", "supported_representations"),
        ("Représentations non prises en charge", "unsupported_representations"),
        ("Plan du rapport", "report_outline"),
    ):
        value = assessment.get(key, {})
        lines.extend(("", f"## {heading}", ""))
        if isinstance(value, Mapping):
            lines.append("```json")
            lines.append(
                json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)
            )
            lines.append("```")
        elif isinstance(value, (list, tuple)):
            if value:
                lines.extend(f"- {item}" for item in value)
            else:
                lines.append("- Aucun élément déclaré.")
        else:
            lines.append(str(value))

    lines.extend(("", "## Observations et provenance", "", "```json"))
    lines.append(json.dumps({
        "component_observations": assessment.get("component_observations", []),
        "provenance": assessment.get("provenance", []),
        "observed_at": assessment.get("observed_at"),
    }, ensure_ascii=False, indent=2, sort_keys=True))
    lines.extend(("```", "", "<!-- " + marker + " -->", ""))
    return {"title": title, "body": "\n".join(lines)}


def _find_existing_issue(
    gh_command: str,
    repository: str,
    marker: str,
) -> Mapping[str, Any] | None:
    query = f'repo:{repository} is:issue "{marker}"'
    result = _graphql(gh_command, _SEARCH_ISSUES_QUERY, {"query": query})
    data = _mapping(result.get("data"))
    search = _mapping(data.get("search"))
    items = _sequence(search.get("nodes"))
    matches = [
        item for item in items
        if isinstance(item, Mapping) and marker in str(item.get("body", ""))
    ]
    if len(matches) > 1:
        raise RuntimeError(
            "multiple server-result Issues carry the same idempotency marker"
        )
    return matches[0] if matches else None


def _resolve_project_id(
    gh_command: str,
    owner: str,
    number: int,
) -> tuple[str, str]:
    variables = {"owner": owner, "number": number}
    queries = (
        ("user", _USER_PROJECT_QUERY),
        ("organization", _ORGANIZATION_PROJECT_QUERY),
    )
    last_owner_type_error: RuntimeError | None = None
    for owner_type, query in queries:
        try:
            result = _graphql(gh_command, query, variables)
        except RuntimeError as exc:
            detail = str(exc)
            if (
                "Could not resolve to a User" in detail
                or "Could not resolve to an Organization" in detail
            ):
                last_owner_type_error = exc
                continue
            raise
        data = _mapping(result.get("data"))
        owner_data = _mapping(data.get(owner_type))
        project = _mapping(owner_data.get("projectV2"))
        project_id = str(project.get("id", "")).strip()
        if project_id.startswith("PVT_"):
            return project_id, str(project.get("title", ""))

    error = RuntimeError(f"ProjectV2 {owner}/{number} could not be resolved")
    if last_owner_type_error is not None:
        raise error from last_owner_type_error
    raise error


def _root_issue(
    gh_command: str,
    repository: str,
    issue_number: int,
) -> Mapping[str, Any]:
    owner, name = repository.split("/", 1)
    result = _graphql(
        gh_command,
        _ROOT_QUERY,
        {"owner": owner, "name": name, "number": issue_number},
    )
    data = _mapping(result.get("data"))
    repo = _mapping(data.get("repository"))
    issue = _mapping(repo.get("issue"))
    if not issue.get("id"):
        raise RuntimeError(
            f"source Issue #{issue_number} was not found in {repository}"
        )
    return issue


def _create_issue(
    gh_command: str,
    repository: str,
    issue: Mapping[str, str],
) -> Mapping[str, Any]:
    result = _gh_json(
        gh_command,
        ["api", "--method", "POST", f"repos/{repository}/issues", "--input", "-"],
        input_payload=dict(issue),
    )
    created = _mapping(result)
    if not created.get("node_id") or not created.get("number"):
        raise RuntimeError("GitHub did not return the created Issue identity")
    return created


_PROJECT_ITEMS_QUERY = """
query($projectId: ID!, $cursor: String) {
  node(id: $projectId) {
    ... on ProjectV2 {
      items(first: 100, after: $cursor) {
        nodes { id content { ... on Issue { id } } }
        pageInfo { hasNextPage endCursor }
      }
    }
  }
}
""".strip()


def _find_project_item(
    gh_command: str,
    project_id: str,
    issue_node_id: str,
) -> str:
    cursor: str | None = None
    for _ in range(50):
        result = _graphql(
            gh_command,
            _PROJECT_ITEMS_QUERY,
            {"projectId": project_id, "cursor": cursor},
        )
        data = _mapping(result.get("data"))
        node = _mapping(data.get("node"))
        items = _mapping(node.get("items"))
        for raw_item in _sequence(items.get("nodes")):
            item = _mapping(raw_item)
            content = _mapping(item.get("content"))
            if content.get("id") == issue_node_id:
                return str(item.get("id", ""))
        page_info = _mapping(items.get("pageInfo"))
        if page_info.get("hasNextPage") is not True:
            return ""
        cursor_value = page_info.get("endCursor")
        if not isinstance(cursor_value, str) or not cursor_value:
            raise RuntimeError("ProjectV2 pagination returned no end cursor")
        cursor = cursor_value
    raise RuntimeError("ProjectV2 item lookup exceeded its page limit")


def _verify_project_item(
    gh_command: str,
    project_id: str,
    item_id: str,
    issue_node_id: str,
) -> bool:
    query = """
    query($itemId: ID!) {
      node(id: $itemId) {
        ... on ProjectV2Item {
          id
          project { id }
          content { ... on Issue { id } }
        }
      }
    }
    """.strip()
    result = _graphql(gh_command, query, {"itemId": item_id})
    data = _mapping(result.get("data"))
    item = _mapping(data.get("node"))
    project = _mapping(item.get("project"))
    content = _mapping(item.get("content"))
    return (
        item.get("id") == item_id
        and project.get("id") == project_id
        and content.get("id") == issue_node_id
    )


def _publish(
    *,
    gh_command: str,
    repository: str,
    source_issue_number: int,
    issue: Mapping[str, str],
    marker: str,
    project_owner: str,
    project_number: int,
) -> dict[str, Any]:
    root = _root_issue(gh_command, repository, source_issue_number)
    root_node_id = str(root["id"])
    children = [
        item for item in _sequence(_mapping(root.get("subIssues")).get("nodes"))
        if isinstance(item, Mapping)
    ]
    matches = [item for item in children if marker in str(item.get("body", ""))]
    if len(matches) > 1:
        raise RuntimeError("source Issue contains duplicate server-result sub-issues")

    created = (
        matches[0]
        if matches
        else _find_existing_issue(gh_command, repository, marker)
    )
    reused = created is not None
    if created is None:
        created = _create_issue(gh_command, repository, issue)
    child_node_id = str(created.get("node_id") or created.get("id") or "")
    if not child_node_id:
        raise RuntimeError("server-result Issue has no GraphQL node ID")

    if not matches:
        _graphql(
            gh_command,
            _ADD_SUB_ISSUE,
            {"input": {"issueId": root_node_id, "subIssueId": child_node_id}},
        )

    project_id, project_title = _resolve_project_id(
        gh_command, project_owner, project_number
    )
    item_id = _find_project_item(gh_command, project_id, child_node_id)
    if not item_id:
        project_result = _graphql(
            gh_command,
            _ADD_PROJECT_ITEM,
            {"input": {"projectId": project_id, "contentId": child_node_id}},
        )
        project_data = _mapping(project_result.get("data"))
        added = _mapping(project_data.get("addProjectV2ItemById"))
        item = _mapping(added.get("item"))
        item_id = str(item.get("id", ""))
        if not item_id:
            raise RuntimeError("ProjectV2 did not confirm the Issue item")
        if not _verify_project_item(
            gh_command, project_id, item_id, child_node_id
        ):
            raise RuntimeError("ProjectV2 Issue membership could not be verified")

    verified_root = _root_issue(gh_command, repository, source_issue_number)
    verified_children = _sequence(_mapping(verified_root.get("subIssues")).get("nodes"))
    if not any(
        isinstance(child, Mapping) and str(child.get("id", "")) == child_node_id
        for child in verified_children
    ):
        raise RuntimeError(
            "server-result Issue was not verified under its source Issue"
        )

    return {
        "issue_number": int(created["number"]),
        "issue_url": str(created.get("html_url") or created.get("url") or ""),
        "source_issue_number": source_issue_number,
        "project_owner": project_owner,
        "project_number": project_number,
        "project_title": project_title,
        "project_item_id": item_id,
        "reused_existing_issue": reused,
        "published": True,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--issue-number", type=int, required=True)
    parser.add_argument("--cycle-ordinal", type=int, required=True)
    parser.add_argument("--initial-envelope", type=Path, required=True)
    parser.add_argument("--component-snapshots", type=Path, required=True)
    parser.add_argument(
        "--project-owner",
        default=os.environ.get("AUTODOC_PROJECT_OWNER", "newicody"),
    )
    parser.add_argument(
        "--project-number",
        type=int,
        default=int(os.environ.get("AUTODOC_PROJECT_NUMBER", "3")),
    )
    parser.add_argument("--gh-command", default="gh")
    args = parser.parse_args(argv)

    initial = json.loads(args.initial_envelope.read_text(encoding="utf-8"))
    if not isinstance(initial, Mapping):
        raise TypeError("initial envelope must contain a JSON object")
    validate_git_exchange_artifact(initial)
    if (
        initial.get("repository") != args.repository
        or initial.get("issue_number") != args.issue_number
        or initial.get("cycle_ordinal") != args.cycle_ordinal
        or initial.get("role") != "copilot_initial"
    ):
        raise ValueError("initial artifact identity does not match publication request")

    advisory = _mapping(initial.get("payload"))
    validate_initial_advisory(
        {"artifact_ref": advisory.get("request_artifact_ref")},
        advisory,
    )

    snapshot_payload = json.loads(args.component_snapshots.read_text(encoding="utf-8"))
    if not isinstance(snapshot_payload, list):
        raise TypeError("component snapshots must contain an array")
    snapshots = tuple(
        ServerComponentStateSnapshot.from_mapping(item)
        for item in snapshot_payload
    )
    assessment = build_server_scientific_framing_assessment(snapshots)
    marker = _issue_marker(initial)
    issue = _build_issue(initial, assessment, marker)
    report = _publish(
        gh_command=args.gh_command,
        repository=args.repository,
        source_issue_number=args.issue_number,
        issue=issue,
        marker=marker,
        project_owner=args.project_owner,
        project_number=args.project_number,
    )
    sys.stdout.write(json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
