from __future__ import annotations

from context.github_issue_project_lineage_0288 import (
    GitHubIssueProjectLineage,
    ProjectV2ControlBinding,
    issue_ref,
)
from context.github_issue_project_trigger_0288 import (
    GitHubIssueProjectTriggerObservation,
    GitHubIssueProjectTriggerPolicy,
    build_github_issue_project_trigger,
)


def _lineage(*, with_board: bool = True) -> GitHubIssueProjectLineage:
    root = issue_ref("newicody/autodoc", 59)
    child = issue_ref("newicody/autodoc", 61)
    board = (
        ProjectV2ControlBinding(
            project_id="PVT_control",
            item_ref="github-project-v2-item:item-root-59",
            status_field_ref="github-project-v2-field:status",
            status_option="Backlog",
        )
        if with_board
        else None
    )
    return GitHubIssueProjectLineage(
        repository="newicody/autodoc",
        root_issue_ref=root,
        cycle_ordinal=1,
        source_issue_ref=root,
        result_issue_ref=child,
        verified_issue_refs=(root, child),
        control_board=board,
    )


def test_root_issue_creation_initializes_project_automatically() -> None:
    root = issue_ref("newicody/autodoc", 59)
    observation = GitHubIssueProjectTriggerObservation(
        kind="issue.created",
        repository="newicody/autodoc",
        root_issue_ref=root,
        issue_ref=root,
        source_ref="github-issue-node:ISSUE_59",
        occurred_at="2026-12-12T18:00:00Z",
        verified_root=True,
    )
    result = build_github_issue_project_trigger(
        observation,
        lineage=_lineage(),
        policy=GitHubIssueProjectTriggerPolicy(),
    )
    assert result.valid
    assert result.strategy_ref == "initialize-project"
    assert result.trigger_ref.startswith("github-issue-project-trigger:")
    assert result.to_mapping()["execution_authorized"] is False


def test_repeated_creation_observation_has_same_idempotency_key() -> None:
    root = issue_ref("newicody/autodoc", 59)
    observation = GitHubIssueProjectTriggerObservation(
        kind="issue.created",
        repository="newicody/autodoc",
        root_issue_ref=root,
        issue_ref=root,
        source_ref="github-issue-node:ISSUE_59",
        occurred_at="2026-12-12T18:00:00Z",
        verified_root=True,
    )
    policy = GitHubIssueProjectTriggerPolicy()
    first = build_github_issue_project_trigger(observation, lineage=_lineage(), policy=policy)
    replay = build_github_issue_project_trigger(observation, lineage=_lineage(), policy=policy)
    assert first.trigger_ref == replay.trigger_ref
    assert first.idempotency_key == replay.idempotency_key


def test_controlled_board_status_change_selects_explicit_strategy() -> None:
    root = issue_ref("newicody/autodoc", 59)
    observation = GitHubIssueProjectTriggerObservation(
        kind="project_v2.status_changed",
        repository="newicody/autodoc",
        root_issue_ref=root,
        issue_ref=root,
        source_ref="project-v2-observation:item-root-59:2026-12-12T18:10:00Z",
        occurred_at="2026-12-12T18:10:00Z",
        verified_root=True,
        project_id="PVT_control",
        item_ref="github-project-v2-item:item-root-59",
        status_field_ref="github-project-v2-field:status",
        previous_status="Backlog",
        current_status="Recherche",
        status_revision_ref="github-project-v2-status-revision:abc123",
    )
    result = build_github_issue_project_trigger(
        observation,
        lineage=_lineage(),
        policy=GitHubIssueProjectTriggerPolicy(
            status_strategies=(("Recherche", "start-research"),)
        ),
    )
    assert result.valid
    assert result.strategy_ref == "start-research"
    assert result.previous_status == "Backlog"
    assert result.current_status == "Recherche"


def test_unrelated_board_and_unmapped_status_fail_closed() -> None:
    root = issue_ref("newicody/autodoc", 59)
    observation = GitHubIssueProjectTriggerObservation(
        kind="project_v2.status_changed",
        repository="newicody/autodoc",
        root_issue_ref=root,
        issue_ref=root,
        source_ref="project-v2-observation:other-board",
        occurred_at="2026-12-12T18:10:00Z",
        verified_root=True,
        project_id="PVT_other",
        item_ref="github-project-v2-item:other-item",
        status_field_ref="github-project-v2-field:status",
        previous_status="Backlog",
        current_status="Terminé",
        status_revision_ref="github-project-v2-status-revision:def456",
    )
    result = build_github_issue_project_trigger(
        observation,
        lineage=_lineage(),
        policy=GitHubIssueProjectTriggerPolicy(
            status_strategies=(("Recherche", "start-research"),)
        ),
    )
    assert not result.valid
    assert not result.trigger_ref
    assert any("controlling board" in issue for issue in result.issues)


def test_child_issue_creation_does_not_initialize_another_project() -> None:
    root = issue_ref("newicody/autodoc", 59)
    child = issue_ref("newicody/autodoc", 61)
    observation = GitHubIssueProjectTriggerObservation(
        kind="issue.created",
        repository="newicody/autodoc",
        root_issue_ref=root,
        issue_ref=child,
        source_ref="github-issue-node:ISSUE_61",
        occurred_at="2026-12-12T18:00:00Z",
        verified_root=False,
        parent_issue_ref=root,
    )
    result = build_github_issue_project_trigger(
        observation,
        lineage=_lineage(),
        policy=GitHubIssueProjectTriggerPolicy(),
    )
    assert not result.valid
    assert not result.trigger_ref
