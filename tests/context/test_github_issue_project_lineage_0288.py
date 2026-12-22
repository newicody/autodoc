from __future__ import annotations

import pytest

from context.github_issue_project_activity_view_0288 import (
    ProjectActivityItem,
    ProjectActivityView,
    render_project_activity,
    replace_project_activity_section,
)
from context.github_issue_project_lineage_0288 import (
    GitHubIssueProjectLineage,
    ProjectV2ControlBinding,
    issue_ref,
    project_ref,
)


def test_project_identity_is_root_issue_and_not_project_v2() -> None:
    root = issue_ref("newicody/autodoc", 59)
    assert project_ref("newicody/autodoc", root) == project_ref(
        "newicody/autodoc", root
    )
    assert project_ref("newicody/autodoc", root) != project_ref(
        "newicody/autodoc", issue_ref("newicody/autodoc", 60)
    )


def test_issue_lineage_accepts_optional_control_board() -> None:
    root = issue_ref("newicody/autodoc", 59)
    child = issue_ref("newicody/autodoc", 61)
    board = ProjectV2ControlBinding(
        project_id="PVT_example",
        item_ref="github-project-v2-item:item123",
        status_field_ref="github-project-v2-field:status456",
        status_option="Research",
    )
    lineage = GitHubIssueProjectLineage(
        repository="newicody/autodoc",
        root_issue_ref=root,
        cycle_ordinal=1,
        source_issue_ref=root,
        result_issue_ref=child,
        verified_issue_refs=(root, child),
        control_board=board,
    )
    assert lineage.project_ref.startswith("research-project:")
    assert lineage.cycle_ref.startswith("github-issue-project-cycle:")


def test_issue_lineage_rejects_unverified_result_issue() -> None:
    root = issue_ref("newicody/autodoc", 59)
    child = issue_ref("newicody/autodoc", 61)
    with pytest.raises(ValueError, match="source and result"):
        GitHubIssueProjectLineage(
            repository="newicody/autodoc",
            root_issue_ref=root,
            cycle_ordinal=1,
            source_issue_ref=root,
            result_issue_ref=child,
            verified_issue_refs=(root,),
        )


def test_project_activity_renders_expandable_groups_sorted_by_source_date() -> None:
    view = ProjectActivityView(
        repository="newicody/autodoc",
        root_issue_number=59,
        project_state="Recherche",
        server_state="proposition persistée",
        last_activity_at="2026-12-12T18:00:00Z",
        items=(
            ProjectActivityItem(
                category="Sous-Issues",
                title="Analyse",
                activity_at="2026-12-12T17:00:00Z",
                state="open",
                url="https://github.com/newicody/autodoc/issues/61",
                source_ref="github-issue:61",
            ),
            ProjectActivityItem(
                category="Artefacts Copilot",
                title="Proposition initiale",
                activity_at="2026-12-12T16:00:00Z",
                state="proposed",
                url="https://github.com/newicody/autodoc/blob/main/copilot.json",
                source_ref="git-artifact:initial",
            ),
        ),
    )
    rendered = render_project_activity(view)
    assert rendered.count("<details>") == 2
    assert rendered.index("Analyse") < rendered.index("Proposition initiale")
    assert "2026-12-12T17:00:00Z" in rendered


def test_activity_section_replacement_preserves_operator_text() -> None:
    view = ProjectActivityView(
        repository="newicody/autodoc",
        root_issue_number=59,
        project_state="Backlog",
        server_state="en attente",
        last_activity_at="2026-12-12T18:00:00Z",
        items=(),
    )
    rendered = render_project_activity(view)
    body = "Objectif du projet.\n\n" + rendered
    replacement = replace_project_activity_section(body, rendered)
    assert replacement.startswith("Objectif du projet.")
    assert replacement.count("<!-- missipy:project-activity:v1 -->") == 1
