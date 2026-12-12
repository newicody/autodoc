"""Verified creation and ProjectV2-status triggers for Issue-rooted projects.

Webhook deliveries and polling observations converge on the same immutable
trigger reference. This module is a pure decision boundary: it performs no
GitHub IO, persistence, EventBus publication or Scheduler admission.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Mapping

from context.github_issue_project_lineage_0288 import (
    GitHubIssueProjectLineage,
    project_ref,
)

TriggerKind = Literal["issue.created", "project_v2.status_changed"]


@dataclass(frozen=True, slots=True)
class GitHubIssueProjectTriggerObservation:
    kind: TriggerKind
    repository: str
    root_issue_ref: str
    issue_ref: str
    source_ref: str
    occurred_at: str
    verified_root: bool
    parent_issue_ref: str = ""
    project_id: str = ""
    item_ref: str = ""
    status_field_ref: str = ""
    previous_status: str = ""
    current_status: str = ""
    status_revision_ref: str = ""


@dataclass(frozen=True, slots=True)
class GitHubIssueProjectTriggerPolicy:
    """Explicit mapping from controlled board statuses to server strategies."""

    status_strategies: tuple[tuple[str, str], ...] = ()
    allow_initial_creation: bool = True

    def __post_init__(self) -> None:
        names = [name for name, _ in self.status_strategies]
        if len(names) != len(set(names)):
            raise ValueError("status strategy names must be unique")
        if any(not name.strip() or not strategy.strip() for name, strategy in self.status_strategies):
            raise ValueError("status names and strategies must be non-empty")


@dataclass(frozen=True, slots=True)
class GitHubIssueProjectTrigger:
    valid: bool
    issues: tuple[str, ...]
    kind: TriggerKind
    project_ref: str
    trigger_ref: str
    strategy_ref: str
    source_ref: str
    occurred_at: str
    previous_status: str
    current_status: str
    idempotency_key: str

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": "missipy.github.issue_project_trigger.v1",
            "valid": self.valid,
            "issues": list(self.issues),
            "kind": self.kind,
            "project_ref": self.project_ref,
            "trigger_ref": self.trigger_ref,
            "strategy_ref": self.strategy_ref,
            "source_ref": self.source_ref,
            "occurred_at": self.occurred_at,
            "previous_status": self.previous_status,
            "current_status": self.current_status,
            "idempotency_key": self.idempotency_key,
            "execution_authorized": False,
            "scheduler_admission_performed": False,
        }


def build_github_issue_project_trigger(
    observation: GitHubIssueProjectTriggerObservation,
    *,
    lineage: GitHubIssueProjectLineage,
    policy: GitHubIssueProjectTriggerPolicy,
) -> GitHubIssueProjectTrigger:
    """Validate a creation/status observation against the verified root lineage."""
    issues: list[str] = []
    try:
        occurred = datetime.fromisoformat(
            observation.occurred_at.replace("Z", "+00:00")
        )
    except ValueError:
        occurred = None
    if occurred is None or occurred.tzinfo is None or occurred.utcoffset() is None:
        issues.append("occurred_at must be timezone-aware ISO-8601")
    if not observation.source_ref.strip():
        issues.append("source_ref must be non-empty")
    if (
        observation.repository != lineage.repository
        or observation.root_issue_ref != lineage.root_issue_ref
        or observation.issue_ref != lineage.root_issue_ref
        or not observation.verified_root
        or observation.parent_issue_ref
    ):
        issues.append("trigger must target the verified root Issue")
    if observation.kind == "issue.created":
        if not policy.allow_initial_creation:
            issues.append("automatic project creation is disabled by policy")
        if lineage.cycle_ordinal != 1:
            issues.append("Issue creation can only initialize cycle one")
        if any((
            observation.project_id,
            observation.item_ref,
            observation.status_field_ref,
            observation.previous_status,
            observation.current_status,
        )):
            issues.append("Issue creation must not carry a ProjectV2 status transition")
        strategy = "initialize-project"
    elif observation.kind == "project_v2.status_changed":
        binding = lineage.control_board
        if binding is None:
            issues.append("project has no configured controlling ProjectV2 board")
        elif (
            observation.project_id != binding.project_id
            or observation.item_ref != binding.item_ref
            or observation.status_field_ref != binding.status_field_ref
        ):
            issues.append("status change does not belong to the controlling board/item/field")
        if not observation.status_revision_ref.strip():
            issues.append("status_revision_ref must identify the observed source revision")
        if not observation.previous_status.strip() or not observation.current_status.strip():
            issues.append("both previous and current statuses are required")
        if observation.previous_status == observation.current_status:
            issues.append("unchanged status is not a transition")
        strategy = dict(policy.status_strategies).get(observation.current_status, "")
        if not strategy:
            issues.append("current status has no explicit server strategy")
    else:
        issues.append("unsupported trigger kind")
        strategy = ""
    issues = list(dict.fromkeys(issues))
    project_identity = project_ref(lineage.repository, lineage.root_issue_ref)
    identity_payload = {
        "project_ref": project_identity,
        "kind": observation.kind,
        "source_ref": observation.source_ref,
        "status_revision_ref": observation.status_revision_ref,
        "previous_status": observation.previous_status,
        "current_status": observation.current_status,
        "strategy_ref": strategy,
    }
    digest = hashlib.sha256(
        json.dumps(identity_payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    trigger_ref = f"github-issue-project-trigger:{digest}"
    return GitHubIssueProjectTrigger(
        valid=not issues,
        issues=tuple(issues),
        kind=observation.kind,
        project_ref=project_identity,
        trigger_ref=trigger_ref if not issues else "",
        strategy_ref=strategy if not issues else "",
        source_ref=observation.source_ref,
        occurred_at=observation.occurred_at,
        previous_status=observation.previous_status,
        current_status=observation.current_status,
        idempotency_key=digest if not issues else "",
    )


__all__ = (
    "GitHubIssueProjectTrigger",
    "GitHubIssueProjectTriggerObservation",
    "GitHubIssueProjectTriggerPolicy",
    "build_github_issue_project_trigger",
)
