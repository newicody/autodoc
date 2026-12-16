from __future__ import annotations

import asyncio
from collections.abc import Mapping

import pytest

from context.github_issue_project_lineage_0288 import (
    GitHubIssueProjectLineage,
    issue_ref,
)
from context.github_issue_project_trigger_0288 import (
    GitHubIssueProjectTriggerObservation,
    GitHubIssueProjectTriggerPolicy,
    build_github_issue_project_trigger,
)
from context.github_issue_project_trigger_durable_0289 import (
    persist_github_issue_project_trigger_cellular,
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
            collection = (
                self.objects
                if operation == "context.object.get"
                else self.revisions
            )
            key = "object_ref" if operation == "context.object.get" else "revision_ref"
            return {
                "object" if operation == "context.object.get" else "revision":
                    collection.get(str(arguments[key]))
            }
        collection = (
            self.objects
            if operation == "context.object.put"
            else self.revisions
        )
        key = "object_ref" if operation == "context.object.put" else "revision_ref"
        entity_ref = str(arguments[key])
        existing = collection.get(entity_ref)
        candidate = dict(arguments)
        if existing is not None and existing != candidate:
            raise AssertionError("immutable write collision")
        collection.setdefault(entity_ref, candidate)
        return {
            "entity_ref": entity_ref,
            "inserted": existing is None,
            "idempotent_replay": existing is not None,
        }


def _trigger():
    root = issue_ref("newicody/autodoc", 59)
    child = issue_ref("newicody/autodoc", 61)
    lineage = GitHubIssueProjectLineage(
        repository="newicody/autodoc",
        root_issue_ref=root,
        cycle_ordinal=1,
        source_issue_ref=root,
        result_issue_ref=child,
        verified_issue_refs=(root, child),
    )
    observation = GitHubIssueProjectTriggerObservation(
        kind="issue.created",
        repository="newicody/autodoc",
        root_issue_ref=root,
        issue_ref=root,
        source_ref="github-issue-node:ISSUE_59",
        occurred_at="2026-12-12T18:00:00Z",
        verified_root=True,
    )
    trigger = build_github_issue_project_trigger(
        observation,
        lineage=lineage,
        policy=GitHubIssueProjectTriggerPolicy(),
    )
    return trigger, lineage


def test_trigger_is_persisted_as_immutable_context_object_and_revision() -> None:
    trigger, lineage = _trigger()
    cell = _PostgreSqlCell()

    revision_ref = asyncio.run(
        persist_github_issue_project_trigger_cellular(
            trigger, lineage, postgresql_client=cell,
        )
    )

    assert trigger.trigger_ref in cell.objects
    assert revision_ref in cell.revisions
    payload = cell.objects[trigger.trigger_ref]
    assert payload["object_kind"] == "github_issue_project_trigger"
    assert payload["metadata"]["root_issue_ref"] == lineage.root_issue_ref
    assert payload["metadata"]["execution_authorized"] is False
    assert cell.revisions[revision_ref]["context_ref"] == lineage.project_ref


def test_webhook_and_reconciliation_replay_same_trigger_idempotently() -> None:
    trigger, lineage = _trigger()
    cell = _PostgreSqlCell()

    first = asyncio.run(
        persist_github_issue_project_trigger_cellular(
            trigger, lineage, postgresql_client=cell,
        )
    )
    replay = asyncio.run(
        persist_github_issue_project_trigger_cellular(
            trigger, lineage, postgresql_client=cell,
        )
    )

    assert replay == first
    assert len(cell.objects) == 1
    assert len(cell.revisions) == 1


def test_invalid_trigger_cannot_be_persisted() -> None:
    trigger, lineage = _trigger()
    invalid = type(trigger)(
        valid=False,
        issues=("not verified",),
        kind=trigger.kind,
        project_ref=trigger.project_ref,
        trigger_ref="",
        strategy_ref="",
        source_ref=trigger.source_ref,
        occurred_at=trigger.occurred_at,
        previous_status=trigger.previous_status,
        current_status=trigger.current_status,
        idempotency_key="",
    )
    with pytest.raises(ValueError, match="only valid triggers"):
        asyncio.run(
            persist_github_issue_project_trigger_cellular(
                invalid, lineage, postgresql_client=_PostgreSqlCell(),
            )
        )
