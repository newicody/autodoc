from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import subprocess
from collections.abc import Mapping
from typing import Any

from context.git_exchange_component_0289 import GitExchangeComponent
from context.github_project_webhook_0289 import verify_github_webhook_delivery


class _Scheduler:
    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}
        self.events: list[object] = []

    async def emit(self, event: object) -> None:
        self.events.append(event)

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
        if operation == "context.revision.list":
            result = {"revisions": list(self.revisions.values())}
        elif operation.endswith(".get"):
            objects = operation == "context.object.get"
            collection = self.objects if objects else self.revisions
            key = "object_ref" if objects else "revision_ref"
            result = {
                "object" if objects else "revision":
                    collection.get(str(arguments[key]))
            }
        else:
            objects = operation == "context.object.put"
            collection = self.objects if objects else self.revisions
            key = "object_ref" if objects else "revision_ref"
            entity_ref = str(arguments[key])
            existing = collection.get(entity_ref)
            candidate = dict(arguments)
            collection.setdefault(entity_ref, candidate)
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


def test_root_issue_webhook_is_persisted_and_initializes_issue_project() -> None:
    scheduler = _Scheduler()
    root_issue = {
        "number": 59,
        "repository_url": "https://api.github.com/repos/newicody/autodoc",
        "body": "Objectif opérateur conservé.",
    }
    body = json.dumps({
        "action": "opened",
        "repository": {"full_name": "newicody/autodoc"},
        "issue": {
            "number": 59,
            "created_at": "2026-12-16T10:00:00Z",
        },
    }).encode()
    signature = "sha256=" + hmac.new(
        b"secret", body, hashlib.sha256,
    ).hexdigest()
    delivery = verify_github_webhook_delivery(
        secret="secret",
        signature=signature,
        event_name="issues",
        expected_repository="newicody/autodoc",
        delivery_id="delivery-root-59",
        body=body,
    )

    def run_process(args: list[str], **_kwargs: Any):
        if "repos/newicody/autodoc/issues/59" in args:
            if "--method" in args:
                body_argument = next(
                    argument for argument in args
                    if argument.startswith("body=")
                )
                root_issue["body"] = body_argument.removeprefix("body=")
            return subprocess.CompletedProcess(
                args, 0, stdout=json.dumps(root_issue), stderr="",
            )
        number = next(
            int(argument.split("=", 1)[1])
            for argument in args
            if argument.startswith("number=")
        )
        response = {
            "data": {
                "repository": {
                    "nameWithOwner": "newicody/autodoc",
                    "issue": {
                        "number": number,
                        "repository": {"nameWithOwner": "newicody/autodoc"},
                        "parent": None,
                    },
                },
            },
        }
        return subprocess.CompletedProcess(
            args, 0, stdout=json.dumps(response), stderr="",
        )

    component = GitExchangeComponent(
        scheduler=scheduler,
        repository="newicody/autodoc",
        branch="main",
        run_process=run_process,
    )
    assert component.watcher.on_server_plan_context.__self__ is component

    delivery_ref = asyncio.run(component._persist_and_process_delivery(delivery))

    assert delivery_ref == "github-webhook-delivery:delivery-root-59"
    assert delivery_ref in scheduler.objects
    triggers = [
        item for item in scheduler.objects.values()
        if item.get("object_kind") == "github_issue_project_trigger"
    ]
    assert len(triggers) == 1
    assert triggers[0]["metadata"]["root_issue_ref"] == (
        "github-frame:newicody/autodoc/issues/59"
    )
    assert "Déclencheurs serveur" in root_issue["body"]
    assert "Objectif opérateur conservé." in root_issue["body"]
    assert len(scheduler.revisions) == 1



def test_project_v2_status_webhook_uses_configured_control_board_policy() -> None:
    scheduler = _Scheduler()
    root_issue = {
        "number": 59,
        "repository_url": "https://api.github.com/repos/newicody/autodoc",
        "body": "Objectif opérateur conservé.",
    }
    body = json.dumps({
        "action": "edited",
        "repository": {"full_name": "newicody/autodoc"},
        "projects_v2_item": {
            "project_node_id": "PVT_control",
            "node_id": "PVTI_root_59",
            "content_node_id": "ISSUE_59",
            "updated_at": "2026-12-16T11:00:00Z",
        },
        "changes": {
            "field_value": {
                "field_node_id": "PVTSSF_status",
                "from": {"name": "Backlog"},
                "to": {"name": "Recherche"},
            },
        },
    }).encode()
    signature = "sha256=" + hmac.new(
        b"secret", body, hashlib.sha256,
    ).hexdigest()
    delivery = verify_github_webhook_delivery(
        secret="secret",
        signature=signature,
        event_name="projects_v2_item",
        expected_repository="newicody/autodoc",
        delivery_id="delivery-status-59",
        body=body,
    )

    def run_process(args: list[str], **_kwargs: Any):
        if "repos/newicody/autodoc/issues/59" in args:
            if "--method" in args:
                body_argument = next(
                    argument for argument in args
                    if argument.startswith("body=")
                )
                root_issue["body"] = body_argument.removeprefix("body=")
            return subprocess.CompletedProcess(
                args, 0, stdout=json.dumps(root_issue), stderr="",
            )
        if any(argument.startswith("id=") for argument in args):
            response = {
                "data": {
                    "node": {
                        "id": "PVTI_root_59",
                        "project": {"id": "PVT_control"},
                        "content": {
                            "id": "ISSUE_59",
                            "number": 59,
                            "repository": {"nameWithOwner": "newicody/autodoc"},
                        },
                        "fieldValues": {
                            "nodes": [{
                                "name": "Recherche",
                                "field": {"id": "PVTSSF_status"},
                            }],
                        },
                    },
                },
            }
        else:
            number = next(
                int(argument.split("=", 1)[1])
                for argument in args
                if argument.startswith("number=")
            )
            response = {
                "data": {
                    "repository": {
                        "nameWithOwner": "newicody/autodoc",
                        "issue": {
                            "number": number,
                            "repository": {"nameWithOwner": "newicody/autodoc"},
                            "parent": None,
                        },
                    },
                },
            }
        return subprocess.CompletedProcess(
            args, 0, stdout=json.dumps(response), stderr="",
        )

    component = GitExchangeComponent(
        scheduler=scheduler,
        repository="newicody/autodoc",
        branch="main",
        run_process=run_process,
        project_v2_id="PVT_control",
        project_v2_status_field_id="PVTSSF_status",
        project_status_strategies=(("Recherche", "start-research"),),
    )

    asyncio.run(component._persist_and_process_delivery(delivery))

    triggers = [
        item for item in scheduler.objects.values()
        if item.get("object_kind") == "github_issue_project_trigger"
    ]
    assert len(triggers) == 1
    trigger_payload = json.loads(str(triggers[0]["body"]))
    assert trigger_payload["strategy_ref"] == "start-research"
    assert trigger_payload["previous_status"] == "Backlog"
    assert trigger_payload["current_status"] == "Recherche"
    assert "Objectif opérateur conservé." in root_issue["body"]
    assert "Statut ProjectV2" in root_issue["body"]
    assert "Backlog → Recherche" in root_issue["body"]



def test_periodic_project_v2_reconciliation_recovers_a_missed_transition() -> None:
    scheduler = _Scheduler()
    state = {"status": "Backlog", "updated_at": "2026-12-16T12:00:00Z"}
    root_issue = {
        "number": 59,
        "repository_url": "https://api.github.com/repos/newicody/autodoc",
        "body": "Objectif opérateur conservé.",
    }

    def run_process(args: list[str], **_kwargs: Any):
        if "repos/newicody/autodoc/issues/59" in args:
            if "--method" in args:
                body_argument = next(
                    argument for argument in args
                    if argument.startswith("body=")
                )
                root_issue["body"] = body_argument.removeprefix("body=")
            return subprocess.CompletedProcess(
                args, 0, stdout=json.dumps(root_issue), stderr="",
            )
        query = next(
            argument.removeprefix("query=")
            for argument in args
            if argument.startswith("query=")
        )
        if "ProjectV2Reconciliation" in query:
            response = {
                "data": {
                    "node": {
                        "id": "PVT_control",
                        "items": {
                            "pageInfo": {
                                "hasNextPage": False,
                                "endCursor": None,
                            },
                            "nodes": [{
                                "id": "PVTI_root_59",
                                "updatedAt": state["updated_at"],
                                "project": {"id": "PVT_control"},
                                "content": {
                                    "id": "ISSUE_59",
                                    "number": 59,
                                    "repository": {
                                        "nameWithOwner": "newicody/autodoc",
                                    },
                                },
                                "fieldValues": {
                                    "nodes": [{
                                        "name": state["status"],
                                        "field": {"id": "PVTSSF_status"},
                                    }],
                                },
                            }],
                        },
                    },
                },
            }
        else:
            number = next(
                int(argument.split("=", 1)[1])
                for argument in args
                if argument.startswith("number=")
            )
            response = {
                "data": {
                    "repository": {
                        "nameWithOwner": "newicody/autodoc",
                        "issue": {
                            "number": number,
                            "repository": {"nameWithOwner": "newicody/autodoc"},
                            "parent": None,
                        },
                    },
                },
            }
        return subprocess.CompletedProcess(
            args, 0, stdout=json.dumps(response), stderr="",
        )

    component = GitExchangeComponent(
        scheduler=scheduler,
        repository="newicody/autodoc",
        branch="main",
        run_process=run_process,
        project_v2_id="PVT_control",
        project_v2_status_field_id="PVTSSF_status",
        project_status_strategies=(("Recherche", "start-research"),),
    )

    asyncio.run(component._reconcile_project_v2_statuses())
    state["status"] = "Recherche"
    state["updated_at"] = "2026-12-16T12:30:00Z"
    asyncio.run(component._reconcile_project_v2_statuses())

    triggers = [
        item for item in scheduler.objects.values()
        if item.get("object_kind") == "github_issue_project_trigger"
    ]
    assert len(triggers) == 1
    trigger_payload = json.loads(str(triggers[0]["body"]))
    assert trigger_payload["strategy_ref"] == "start-research"
    assert trigger_payload["previous_status"] == "Backlog"
    assert trigger_payload["current_status"] == "Recherche"
