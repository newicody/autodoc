from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from tools import publish_git_exchange_server_issue as publisher


def _assessment() -> dict[str, Any]:
    return {
        "coherence_status": "partially_coherent",
        "assessment": "État opérationnel partiel.",
        "component_availability": {"component:linux-hardware": "constrained"},
        "component_communication_status": {"component:linux-hardware": "connected"},
        "component_usage_statistics": {"component:linux-hardware": {"memory.used": 4096}},
        "available_data": ["memory.used"],
        "missing_data": ["cpu.utilization"],
        "verified_capabilities": ["hardware.memory_observation"],
        "constraints": ["CPU measurement unavailable"],
        "supported_representations": ["tableaux"],
        "unsupported_representations": [],
        "report_outline": ["Disponibilité", "Charge", "Limites"],
        "component_observations": [{"component_ref": "component:linux-hardware"}],
        "provenance": [{"source_ref": "component-state-source:linux-hardware"}],
        "observed_at": "2026-12-12T10:00:00Z",
    }


def _initial() -> dict[str, Any]:
    return {
        "repository": "newicody/projects",
        "issue_number": 42,
        "cycle_ordinal": 1,
        "role": "copilot_initial",
        "artifact_ref": "git-artifact:newicody/projects:issue:42:cycle:1:copilot_initial",
        "html_url": "https://github.com/newicody/projects/issues/42",
        "payload": {
            "concrete_objective": "Évaluer la disponibilité des services.",
        },
    }



def test_resolve_project_id_uses_user_owner_without_organization_lookup(monkeypatch) -> None:
    calls: list[str] = []

    def graphql(_command: str, query: str, _variables: Mapping[str, Any]):
        calls.append(query)
        assert "user(login: $owner)" in query
        return {"data": {"user": {"projectV2": {"id": "PVT_user_3", "title": "Autodoc"}}}}

    monkeypatch.setattr(publisher, "_graphql", graphql)

    assert publisher._resolve_project_id("gh", "newicody", 3) == ("PVT_user_3", "Autodoc")
    assert len(calls) == 1


def test_resolve_project_id_falls_back_to_organization_owner(monkeypatch) -> None:
    calls: list[str] = []

    def graphql(_command: str, query: str, _variables: Mapping[str, Any]):
        calls.append(query)
        if "user(login: $owner)" in query:
            raise RuntimeError("GitHub CLI failed: Could not resolve to a User")
        assert "organization(login: $owner)" in query
        return {
            "data": {
                "organization": {
                    "projectV2": {"id": "PVT_org_3", "title": "Autodoc Org"}
                }
            }
        }

    monkeypatch.setattr(publisher, "_graphql", graphql)

    assert publisher._resolve_project_id("gh", "autodoc-org", 3) == (
        "PVT_org_3",
        "Autodoc Org",
    )
    assert len(calls) == 2


def test_verify_project_item_checks_item_project_and_issue(monkeypatch) -> None:
    responses = iter([
        {"id": "ITEM", "project": {"id": "PROJECT"}, "content": {"id": "ISSUE"}},
        {"id": "ITEM", "project": {"id": "OTHER"}, "content": {"id": "ISSUE"}},
        {"id": "ITEM", "project": {"id": "PROJECT"}, "content": {"id": "OTHER"}},
    ])

    def graphql(_command: str, query: str, variables: Mapping[str, Any]):
        assert "node(id: $itemId)" in query
        assert variables == {"itemId": "ITEM"}
        return {"data": {"node": next(responses)}}

    monkeypatch.setattr(publisher, "_graphql", graphql)

    assert publisher._verify_project_item("gh", "PROJECT", "ITEM", "ISSUE")
    assert not publisher._verify_project_item("gh", "PROJECT", "ITEM", "ISSUE")
    assert not publisher._verify_project_item("gh", "PROJECT", "ITEM", "ISSUE")


def test_build_issue_keeps_operational_details_and_stable_marker() -> None:
    initial = _initial()
    marker = publisher._issue_marker(initial)

    issue = publisher._build_issue(initial, _assessment(), marker)

    assert issue["title"].startswith("État opérationnel")
    assert "issues/42" in issue["body"]
    assert "constrained" in issue["body"]
    assert "memory.used" in issue["body"]
    assert "CPU measurement unavailable" in issue["body"]
    assert marker in issue["body"]
    assert publisher._issue_marker(initial) == marker


def test_publish_creates_links_and_adds_issue_to_project(monkeypatch) -> None:
    marker = "autodoc:server-result:abc123"
    events: list[str] = []
    root_responses = [
        {"id": "PARENT", "subIssues": {"nodes": []}},
        {"id": "PARENT", "subIssues": {"nodes": [{"id": "CHILD"}]}},
    ]

    monkeypatch.setattr(
        publisher, "_root_issue",
        lambda *args: root_responses.pop(0),
    )
    monkeypatch.setattr(
        publisher, "_find_existing_issue",
        lambda *args: None,
    )

    def create_issue(*args):
        events.append("create_issue")
        return {
            "node_id": "CHILD",
            "number": 43,
            "html_url": "https://github.com/newicody/projects/issues/43",
        }

    monkeypatch.setattr(publisher, "_create_issue", create_issue)
    monkeypatch.setattr(
        publisher, "_resolve_project_id",
        lambda *args: ("PVT_project_3", "Autodoc"),
    )
    project_item_results = iter(("", "ITEM"))
    monkeypatch.setattr(
        publisher, "_find_project_item",
        lambda *args: next(project_item_results),
    )

    def graphql(_command: str, query: str, _variables: Mapping[str, Any]):
        if "addSubIssue" in query:
            events.append("link_sub_issue")
            return {"data": {"addSubIssue": {"subIssue": {"id": "CHILD"}}}}
        if "addProjectV2ItemById" in query:
            events.append("add_project_item")
            return {"data": {"addProjectV2ItemById": {"item": {"id": "ITEM"}}}}
        if "ProjectV2Item" in query:
            events.append("verify_project_item")
            return {
                "data": {
                    "node": {
                        "id": "ITEM",
                        "project": {"id": "PVT_project_3"},
                        "content": {"id": "CHILD"},
                    }
                }
            }
        raise AssertionError("unexpected GraphQL operation")

    monkeypatch.setattr(publisher, "_graphql", graphql)

    report = publisher._publish(
        gh_command="gh",
        repository="newicody/projects",
        source_issue_number=42,
        issue={"title": "Result", "body": marker},
        marker=marker,
        project_owner="newicody",
        project_number=3,
    )

    assert events == [
        "create_issue",
        "link_sub_issue",
        "add_project_item",
        "verify_project_item",
    ]
    assert report["published"] is True
    assert report["issue_number"] == 43
    assert report["source_issue_number"] == 42
    assert report["project_number"] == 3
    assert report["project_item_id"] == "ITEM"
    assert report["reused_existing_issue"] is False


def test_publish_reuses_existing_sub_issue_and_project_item(monkeypatch) -> None:
    marker = "autodoc:server-result:abc123"
    child = {
        "id": "CHILD",
        "number": 43,
        "title": "Result",
        "body": f"result\\n<!-- {marker} -->",
        "url": "https://github.com/newicody/projects/issues/43",
    }
    monkeypatch.setattr(
        publisher, "_root_issue",
        lambda *args: {"id": "PARENT", "subIssues": {"nodes": [child]}},
    )
    monkeypatch.setattr(
        publisher, "_resolve_project_id",
        lambda *args: ("PVT_project_3", "Autodoc"),
    )
    monkeypatch.setattr(
        publisher, "_find_project_item",
        lambda *args: "ITEM",
    )

    def unexpected(*_args, **_kwargs):
        raise AssertionError("existing issue must not be recreated or relinked")

    monkeypatch.setattr(publisher, "_find_existing_issue", unexpected)
    monkeypatch.setattr(publisher, "_create_issue", unexpected)
    monkeypatch.setattr(publisher, "_graphql", unexpected)

    report = publisher._publish(
        gh_command="gh",
        repository="newicody/projects",
        source_issue_number=42,
        issue={"title": "Result", "body": marker},
        marker=marker,
        project_owner="newicody",
        project_number=3,
    )

    assert report["published"] is True
    assert report["reused_existing_issue"] is True
    assert report["issue_number"] == 43
    assert report["project_item_id"] == "ITEM"


def test_find_existing_issue_uses_graphql_search(monkeypatch) -> None:
    marker = "autodoc:server-result:abc123"
    calls: list[tuple[str, Mapping[str, Any]]] = []

    def graphql(_command: str, query: str, variables: Mapping[str, Any]):
        calls.append((query, variables))
        return {
            "data": {
                "search": {
                    "nodes": [
                        {
                            "id": "ISSUE_NODE",
                            "number": 43,
                            "body": f"result\\n<!-- {marker} -->",
                        }
                    ]
                }
            }
        }

    monkeypatch.setattr(publisher, "_graphql", graphql)

    result = publisher._find_existing_issue("gh", "newicody/projects", marker)

    assert result is not None
    assert result["id"] == "ISSUE_NODE"
    assert len(calls) == 1
    assert "search(query: $query" in calls[0][0]
    assert calls[0][1]["query"] == (
        f'repo:newicody/projects is:issue "{marker}"'
    )
