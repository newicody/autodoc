from __future__ import annotations

import asyncio
import json
import subprocess
from collections.abc import Mapping
from typing import Any

import pytest
from typing import Any

from context.github_project_v2_status_reconciler_0289 import (
    GitHubProjectV2StatusReconciler,
)


class _Scheduler:
    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}

    async def request_cell(
        self,
        _destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
    ) -> dict[str, object]:
        del timeout, metadata
        operation = str(payload["operation"])
        arguments = payload["arguments"]
        assert isinstance(arguments, Mapping)
        is_object = operation.startswith("context.object.")
        collection = self.objects if is_object else self.revisions
        key = "object_ref" if is_object else "revision_ref"
        if operation.endswith(".get"):
            value = collection.get(str(arguments[key]))
            result = {"object" if is_object else "revision": value}
        elif operation.endswith(".list"):
            context_ref = str(arguments["context_ref"])
            result = {
                "revisions": [
                    value for value in self.revisions.values()
                    if value.get("context_ref") == context_ref
                ]
            }
        else:
            entity_ref = str(arguments[key])
            existing = collection.get(entity_ref)
            collection.setdefault(entity_ref, dict(arguments))
            result = {
                "entity_ref": entity_ref,
                "inserted": existing is None,
                "idempotent_replay": existing is not None,
            }
        return {
            "ok": True,
            "kind": "postgresql.result",
            "schema": "missipy.postgresql.result-envelope.v1",
            "operation": operation,
            "result": result,
        }


def test_project_status_reconciliation_is_durable_and_idempotent() -> None:
    scheduler = _Scheduler()
    state = {"status": "Backlog", "body": ""}
    issue = {
        "number": 10,
        "repository_url": "https://api.github.com/repos/newicody/projects",
        "body": "",
    }

    def graphql_query(
        _query: str, _variables: Mapping[str, object],
    ) -> Mapping[str, Any]:
        return {
            "data": {
                "node": {
                    "id": "PVT_project",
                    "title": "Projet de recherche",
                    "fields": {"nodes": [{"id": "PVTSSF_status", "name": "Status"}]},
                    "items": {
                        "nodes": [{
                            "id": "PVTI_item",
                            "content": {
                                "number": 2,
                                "title": "Issue de recherche",
                                "url": "https://github.com/newicody/projects/issues/2",
                                "repository": {"nameWithOwner": "newicody/projects"},
                            },
                            "fieldValues": {
                                "nodes": [{
                                    "name": state["status"],
                                    "field": {"id": "PVTSSF_status", "name": "Status"},
                                }]
                            },
                        }],
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                    },
                }
            }
        }

    def run_process(
        command: list[str], **_kwargs: object,
    ) -> subprocess.CompletedProcess[str]:
        if command[1:3] == ["api", "repos/newicody/projects/issues/10"]:
            return subprocess.CompletedProcess(command, 0, json.dumps(issue), "")
        if "--method" in command:
            body_arg = next(value for value in command if value.startswith("body="))
            issue["body"] = body_arg.removeprefix("body=")
            return subprocess.CompletedProcess(command, 0, json.dumps(issue), "")
        raise AssertionError(command)

    reconciler = GitHubProjectV2StatusReconciler(
        repository="newicody/projects",
        project_id="PVT_project",
        status_field_id="PVTSSF_status",
        scheduler=scheduler,
        resolve_issue_root=lambda number: (10, (number, 10)),
        graphql_query=graphql_query,
        run_process=run_process,
    )

    first = asyncio.run(reconciler.reconcile())
    replay = asyncio.run(reconciler.reconcile())
    state["status"] = "In progress"
    changed = asyncio.run(reconciler.reconcile())

    assert first["baseline_count"] == 1
    assert first["transition_count"] == 0
    assert replay["baseline_count"] == 0
    assert replay["transition_count"] == 0
    assert replay["issue_publication_count"] == 0
    assert changed["transition_count"] == 1
    assert changed["issue_publication_count"] == 1
    assert "Backlog" in issue["body"]
    assert "In progress" in issue["body"]
    assert len(scheduler.objects) == 2
    assert len(scheduler.revisions) == 2
    assert all(
        revision["metadata"]["execution_authorized"] is False
        for revision in scheduler.revisions.values()
    )


def test_project_reconciler_uses_local_process_issue_read_and_update_callbacks() -> None:
    calls: list[tuple[str, object]] = []
    reconciler = GitHubProjectV2StatusReconciler(
        repository="newicody/projects",
        project_id="PVT_project",
        status_field_id="PVTSSF_status",
        scheduler=_Scheduler(),
        resolve_issue_root=lambda number: (number, (number,)),
        graphql_query=lambda _query, _variables: {},
        github_api_json=lambda endpoint: (
            calls.append(("read", endpoint)) or {"number": 7, "body": "before"}
        ),
        github_issue_body_update=lambda number, body: (
            calls.append(("update", (number, body))) or {"number": number, "body": body}
        ),
        run_process=lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("direct subprocess path must not be used")
        ),
    )

    assert reconciler._read_issue("newicody/projects", 7)["body"] == "before"
    assert reconciler._update_issue("newicody/projects", 7, "after")["body"] == "after"
    assert calls == [
        ("read", "repos/newicody/projects/issues/7"),
        ("update", (7, "after")),
    ]


def test_issue_fallbacks_fail_closed_without_cellular_callbacks_or_runner() -> None:
    reconciler = GitHubProjectV2StatusReconciler(
        scheduler=object(),
        repository="newicody/projects",
        project_id="PVT_project",
        status_field_id="PVTSSF_status",
        resolve_issue_root=lambda _issue: (1, ()),
        graphql_query=lambda _query, _variables: {},
    )
    with pytest.raises(RuntimeError, match="cellular read is unavailable"):
        reconciler._read_issue("newicody/projects", 42)
    with pytest.raises(RuntimeError, match="cellular update is unavailable"):
        reconciler._update_issue("newicody/projects", 42, "body")
