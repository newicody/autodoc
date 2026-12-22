from __future__ import annotations

import asyncio
from collections.abc import Mapping

from context.github_project_v2_status_observation_durable_0289 import (
    persist_github_project_v2_status_observation_cellular,
)


class _PostgreSqlCell:
    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}

    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, object],
    ) -> dict[str, object]:
        if operation.endswith(".get"):
            objects = operation == "context.object.get"
            collection = self.objects if objects else self.revisions
            key = "object_ref" if objects else "revision_ref"
            return {
                "object" if objects else "revision":
                    collection.get(str(arguments[key]))
            }
        objects = operation == "context.object.put"
        collection = self.objects if objects else self.revisions
        key = "object_ref" if objects else "revision_ref"
        entity_ref = str(arguments[key])
        existing = collection.get(entity_ref)
        collection.setdefault(entity_ref, dict(arguments))
        return {
            "entity_ref": entity_ref,
            "inserted": existing is None,
            "idempotent_replay": existing is not None,
        }


def test_status_baseline_is_immutable_and_idempotent() -> None:
    cell = _PostgreSqlCell()
    arguments = {
        "project_ref": "research-project:" + "a" * 64,
        "repository": "newicody/autodoc",
        "root_issue_ref": "github-frame:newicody/autodoc/issues/59",
        "project_id": "PVT_control",
        "item_ref": "github-project-v2-item:PVTI_root_59",
        "status_field_ref": "github-project-v2-field:PVTSSF_status",
        "current_status": "Backlog",
        "source_ref": "github-project-v2-reconciliation:baseline-59",
        "observed_at": "2026-12-16T12:00:00Z",
    }

    first = asyncio.run(
        persist_github_project_v2_status_observation_cellular(
            **arguments, postgresql_client=cell,
        )
    )
    replay = asyncio.run(
        persist_github_project_v2_status_observation_cellular(
            **arguments, postgresql_client=cell,
        )
    )

    assert first == replay
    assert len(cell.objects) == 1
    assert len(cell.revisions) == 1
    revision = next(iter(cell.revisions.values()))
    assert revision["metadata"]["current_status"] == "Backlog"
    assert revision["metadata"]["execution_authorized"] is False
