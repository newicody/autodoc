"""Periodic ProjectV2 status reconciliation through GitHub and PostgreSQL cells."""
from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any

from context.github_issue_project_activity_publisher_0289 import (
    GitHubIssueProjectActivityPublisher,
)
from context.github_issue_project_activity_view_0288 import (
    ProjectActivityItem,
    ProjectActivityView,
)
from context.github_issue_project_lineage_0288 import issue_ref, project_ref
from context.github_project_v2_status_observation_durable_0289 import (
    persist_github_project_v2_status_observation_cellular,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient

MAX_PUBLISHED_STATUS_STEPS = 100

PROJECT_ITEMS_QUERY = """
query MissiPyProjectV2Status($projectId: ID!, $after: String) {
  node(id: $projectId) {
    ... on ProjectV2 {
      id
      title
      url
      closed
      fields(first: 100) {
        nodes {
          ... on ProjectV2FieldCommon { id name dataType }
        }
      }
      items(first: 100, after: $after) {
        pageInfo { hasNextPage endCursor }
        nodes {
          id
          type
          content {
            ... on Issue {
              id
              number
              title
              url
              updatedAt
              repository { nameWithOwner }
            }
          }
          fieldValues(first: 100) {
            nodes {
              ... on ProjectV2ItemFieldSingleSelectValue {
                name
                optionId
                field { ... on ProjectV2FieldCommon { id name } }
              }
            }
          }
        }
      }
    }
  }
}
""".strip()


class GitHubProjectV2StatusReconciler:
    """Poll ProjectV2, persist status transitions, and publish Issue activity."""

    def __init__(
        self,
        *,
        repository: str,
        project_id: str,
        status_field_id: str,
        resolve_issue_root: Callable[[int], tuple[int, tuple[int, ...]]],
        graphql_query: Callable[[str, Mapping[str, object]], Mapping[str, Any]],
        github_api_json: Callable[[str], Mapping[str, Any]] | None = None,
        github_issue_body_update: Callable[[int, str], Mapping[str, Any]] | None = None,
        run_process: Callable[..., Any] | None = None,
    ) -> None:
        if not repository.strip() or "/" not in repository:
            raise ValueError("repository must use owner/name form")
        if not project_id.startswith("PVT_"):
            raise ValueError("project_id must be a ProjectV2 node ID")
        if not status_field_id.startswith("PVTSSF_"):
            raise ValueError("status_field_id must identify the ProjectV2 Status field")
        if not callable(resolve_issue_root) or not callable(graphql_query):
            raise TypeError("Issue resolver and GraphQL query must be callable")
        self.repository = repository
        self.project_id = project_id
        self.status_field_id = status_field_id
        self.cell_access: Any | None = None
        self.resolve_issue_root = resolve_issue_root
        self.graphql_query = graphql_query
        self.github_api_json = github_api_json
        self.github_issue_body_update = github_issue_body_update
        self.run_process = run_process
        self.last_receipt: Mapping[str, object] | None = None

    def bind_cell_access(self, cell_access: Any) -> None:
        if not callable(getattr(cell_access, "request_cell", None)):
            raise TypeError("cell_access must expose request_cell()")
        if self.cell_access is not None:
            raise RuntimeError("ProjectV2 reconciler cell access is already bound")
        self.cell_access = cell_access

    async def reconcile(self) -> Mapping[str, object]:
        project, items = await asyncio.to_thread(self._read_project)
        fields = project.get("fields")
        field_nodes = fields.get("nodes") if isinstance(fields, Mapping) else None
        status_field = next(
            (
                field for field in field_nodes or ()
                if isinstance(field, Mapping)
                and field.get("id") == self.status_field_id
                and str(field.get("name", "")).casefold() == "status"
            ),
            None,
        )
        if status_field is None:
            raise RuntimeError(
                "ProjectV2 does not expose the explicitly configured Status field"
            )
        status_field_id = self.status_field_id
        if self.cell_access is None:
            raise RuntimeError("ProjectV2 reconciler cell access is not bound")
        client = PostgreSqlCellClient(self.cell_access)
        grouped: dict[int, list[ProjectActivityItem]] = {}
        seen_activity_refs: dict[int, set[str]] = {}
        project_states: dict[int, str] = {}
        root_cache: dict[int, tuple[int, tuple[int, ...]]] = {}
        transitions = 0
        baselines = 0
        observed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")

        for item in items:
            content = _mapping(item.get("content"))
            if (
                _mapping(content.get("repository")).get("nameWithOwner")
                != self.repository
            ):
                continue
            number = content.get("number")
            if isinstance(number, bool) or not isinstance(number, int) or number <= 0:
                continue
            status = _status_value(item, status_field_id)
            if not status:
                continue
            if number not in root_cache:
                root_cache[number] = await asyncio.to_thread(
                    self.resolve_issue_root, number,
                )
            root_number, chain = root_cache[number]
            if not chain or chain[0] != number or chain[-1] != root_number:
                raise RuntimeError(
                    "GitHub Issue resolver returned an invalid parent chain"
                )
            root_ref = issue_ref(self.repository, root_number)
            durable_project_ref = project_ref(self.repository, root_ref)
            item_id = str(item.get("id", ""))
            if not item_id:
                raise RuntimeError("GitHub ProjectV2 item is missing its node ID")
            item_ref = "github-project-v2-item:" + item_id
            status_field_ref = "github-project-v2-field:" + status_field_id
            revisions_result = await client.execute(
                "context.revision.list",
                {"context_ref": durable_project_ref},
            )
            revisions = revisions_result.get("revisions")
            if not isinstance(revisions, list):
                raise TypeError(
                    "PostgreSQL returned an invalid ProjectV2 revision list"
                )
            previous = _latest_observation(
                revisions,
                project_id=self.project_id,
                item_ref=item_ref,
                status_field_ref=status_field_ref,
            )
            previous_status = (
                str(previous.get("current_status", "")) if previous else ""
            )
            revision_ref = str(previous.get("revision_ref", "")) if previous else ""
            activity_at = (
                str(previous.get("observed_at", observed_at))
                if previous else observed_at
            )
            if previous_status != status:
                source_seed = json.dumps(
                    [self.project_id, item_ref, status_field_ref, revision_ref, status],
                    separators=(",", ":"),
                )
                source_ref = "github-project-v2-status:" + hashlib.sha256(
                    source_seed.encode("utf-8")
                ).hexdigest()
                revision_ref = (
                    await persist_github_project_v2_status_observation_cellular(
                        project_ref=durable_project_ref,
                        repository=self.repository,
                        root_issue_ref=root_ref,
                        project_id=self.project_id,
                        item_ref=item_ref,
                        status_field_ref=status_field_ref,
                        current_status=status,
                        source_ref=source_ref,
                        observed_at=observed_at,
                        postgresql_client=client,
                        parent_revision_ref=revision_ref or None,
                        previous_status=previous_status or None,
                        issue_title=str(content.get("title", f"Issue #{number}")),
                        issue_url=str(content.get("url", "")),
                    )
                )
                activity_at = observed_at
                if previous_status:
                    transitions += 1
                else:
                    baselines += 1
            url = str(content.get("url", ""))
            title = str(content.get("title", f"Issue #{number}"))
            if not url.startswith("https://"):
                raise RuntimeError("ProjectV2 Issue item has no verified HTTPS URL")
            activity_refs = seen_activity_refs.setdefault(root_number, set())
            for revision in revisions:
                if not isinstance(revision, Mapping):
                    continue
                metadata = _mapping(revision.get("metadata"))
                if (
                    metadata.get("status_observation") is not True
                    or metadata.get("project_v2_id") != self.project_id
                ):
                    continue
                historical_ref = revision.get("revision_ref")
                historical_title = metadata.get("issue_title")
                historical_url = metadata.get("issue_url")
                historical_status = metadata.get("current_status")
                previous_status = metadata.get("previous_status")
                historical_at = metadata.get("observed_at")
                if (
                    not isinstance(historical_ref, str)
                    or historical_ref in activity_refs
                    or not isinstance(historical_title, str)
                    or not historical_title
                    or not isinstance(historical_url, str)
                    or not historical_url.startswith("https://")
                    or not isinstance(historical_status, str)
                    or not historical_status
                    or not isinstance(historical_at, str)
                ):
                    continue
                grouped.setdefault(root_number, []).append(ProjectActivityItem(
                    category="ProjectV2",
                    title=(
                        f"{historical_title} — {previous_status} → {historical_status}"
                        if isinstance(previous_status, str) and previous_status
                        else f"{historical_title} — état initial : {historical_status}"
                    ),
                    activity_at=historical_at,
                    state=historical_status,
                    url=historical_url,
                    source_ref=historical_ref,
                ))
                activity_refs.add(historical_ref)
            if revision_ref not in activity_refs:
                grouped.setdefault(root_number, []).append(ProjectActivityItem(
                    category="ProjectV2",
                    title=(
                        f"{title} — {previous_status} → {status}"
                        if previous_status else f"{title} — état initial : {status}"
                    ),
                    activity_at=activity_at,
                    state=status,
                    url=url,
                    source_ref=revision_ref,
                ))
                activity_refs.add(revision_ref)
            project_states[root_number] = (
                "fermé" if project.get("closed") is True else "ouvert"
            )

        published = 0
        publisher = GitHubIssueProjectActivityPublisher(
            repository=self.repository,
            read_issue=self._read_issue,
            update_issue=self._update_issue,
        )
        for root_number, activity_items in grouped.items():
            bounded_items = sorted(
                activity_items,
                key=lambda item: datetime.fromisoformat(item.activity_at),
                reverse=True,
            )[:MAX_PUBLISHED_STATUS_STEPS]
            receipt = await asyncio.to_thread(
                publisher.publish,
                ProjectActivityView(
                    repository=self.repository,
                    root_issue_number=root_number,
                    project_state=project_states[root_number],
                    server_state="surveillance ProjectV2 active",
                    last_activity_at=max(item.activity_at for item in activity_items),
                    items=tuple(bounded_items),
                ),
            )
            published += int(receipt.changed)

        result = {
            "project_id": self.project_id,
            "status_field_id": self.status_field_id,
            "item_count": len(items),
            "baseline_count": baselines,
            "transition_count": transitions,
            "issue_publication_count": published,
            "observed_at": observed_at,
            "execution_authorized": False,
            "scheduler_admission_performed": False,
        }
        self.last_receipt = result
        return result

    def _read_project(self) -> tuple[Mapping[str, Any], list[Mapping[str, Any]]]:
        items: list[Mapping[str, Any]] = []
        cursor: str | None = None
        for _ in range(100):
            response = self.graphql_query(
                PROJECT_ITEMS_QUERY,
                {"projectId": self.project_id, "after": cursor},
            )
            data = _mapping(response.get("data"))
            node = _mapping(data.get("node"))
            if node.get("id") != self.project_id:
                raise RuntimeError("GitHub GraphQL returned another ProjectV2")
            connection = _mapping(node.get("items"))
            page_nodes = connection.get("nodes")
            if not isinstance(page_nodes, list):
                raise TypeError("GitHub GraphQL returned invalid ProjectV2 items")
            items.extend(value for value in page_nodes if isinstance(value, Mapping))
            page_info = _mapping(connection.get("pageInfo"))
            if page_info.get("hasNextPage") is not True:
                return node, items
            next_cursor = page_info.get("endCursor")
            if (
                not isinstance(next_cursor, str)
                or not next_cursor
                or next_cursor == cursor
            ):
                raise RuntimeError("GitHub ProjectV2 pagination cursor is invalid")
            cursor = next_cursor
        raise RuntimeError("GitHub ProjectV2 exceeds the 100-page polling bound")

    def _read_issue(self, repository: str, issue_number: int) -> Mapping[str, object]:
        if repository != self.repository:
            raise ValueError("Issue read repository differs from the configured repository")
        if self.github_api_json is not None:
            value = self.github_api_json(f"repos/{repository}/issues/{issue_number}")
            if not isinstance(value, Mapping):
                raise TypeError("GitHub Issue activity response must be an object")
            return value
        if self.run_process is None:
            raise RuntimeError(
                "GitHub Issue cellular read is unavailable and no isolated process runner was supplied"
            )
        result = self.run_process(
            ["gh", "api", f"repos/{repository}/issues/{issue_number}"],
            text=True, capture_output=True, check=False, timeout=10,
        )
        if result.returncode:
            raise RuntimeError("GitHub Issue activity read failed")
        value = json.loads(result.stdout)
        if not isinstance(value, Mapping):
            raise TypeError("GitHub Issue activity response must be an object")
        return value

    def _update_issue(
        self, repository: str, issue_number: int, body: str,
    ) -> Mapping[str, object]:
        if repository != self.repository:
            raise ValueError("Issue update repository differs from the configured repository")
        if self.github_issue_body_update is not None:
            value = self.github_issue_body_update(issue_number, body)
            if not isinstance(value, Mapping):
                raise TypeError("GitHub Issue update response must be an object")
            return value
        if self.run_process is None:
            raise RuntimeError(
                "GitHub Issue cellular update is unavailable and no isolated process runner was supplied"
            )
        result = self.run_process(
            [
                "gh", "api", "--method", "PATCH",
                f"repos/{repository}/issues/{issue_number}",
                "-f", "body=" + body,
            ],
            text=True, capture_output=True, check=False, timeout=10,
        )
        if result.returncode:
            raise RuntimeError("GitHub Issue activity publication failed")
        value = json.loads(result.stdout)
        if not isinstance(value, Mapping):
            raise TypeError("GitHub Issue update response must be an object")
        return value


def _latest_observation(
    revisions: list[object],
    *,
    project_id: str,
    item_ref: str,
    status_field_ref: str,
) -> Mapping[str, Any] | None:
    matches = [
        revision for revision in revisions
        if isinstance(revision, Mapping)
        and isinstance(revision.get("metadata"), Mapping)
        and revision["metadata"].get("status_observation") is True
        and revision["metadata"].get("project_v2_id") == project_id
        and revision["metadata"].get("item_ref") == item_ref
        and revision["metadata"].get("status_field_ref") == status_field_ref
    ]
    if not matches:
        return None
    latest = max(matches, key=lambda value: str(value.get("created_at", "")))
    metadata = _mapping(latest.get("metadata"))
    return {
        "current_status": metadata.get("current_status", ""),
        "revision_ref": latest.get("revision_ref", ""),
        "observed_at": metadata.get("observed_at", ""),
    }


def _status_value(item: Mapping[str, Any], field_id: str) -> str:
    values = _mapping(item.get("fieldValues")).get("nodes")
    if not isinstance(values, list):
        return ""
    for value in values:
        if not isinstance(value, Mapping):
            continue
        field = _mapping(value.get("field"))
        if field.get("id") == field_id:
            name = value.get("name")
            return name.strip() if isinstance(name, str) else ""
    return ""


def _mapping(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


__all__ = ("PROJECT_ITEMS_QUERY", "GitHubProjectV2StatusReconciler")
