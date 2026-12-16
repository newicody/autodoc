from __future__ import annotations

from context.github_issue_project_activity_view_0288 import (
    ProjectActivityView,
)
from context.github_issue_project_activity_publisher_0289 import (
    GitHubIssueActivityPublisherError,
    GitHubIssueProjectActivityPublisher,
)


def _view() -> ProjectActivityView:
    return ProjectActivityView(
        repository="newicody/autodoc",
        root_issue_number=59,
        project_state="Recherche",
        server_state="proposition persistée",
        last_activity_at="2026-12-12T18:00:00Z",
        items=(),
    )


def test_publisher_preserves_operator_text_and_is_idempotent() -> None:
    issue = {
        "repository": "newicody/autodoc",
        "number": 59,
        "body": "Objectif conservé par l'opérateur.",
    }
    writes: list[str] = []

    def read_issue(_repository: str, _number: int):
        return dict(issue)

    def update_issue(_repository: str, _number: int, body: str):
        writes.append(body)
        issue["body"] = body
        return dict(issue)

    publisher = GitHubIssueProjectActivityPublisher(
        repository="newicody/autodoc",
        read_issue=read_issue,
        update_issue=update_issue,
    )
    first = publisher.publish(_view())
    replay = publisher.publish(_view())

    assert first.changed
    assert not replay.changed
    assert len(writes) == 1
    assert issue["body"].startswith("Objectif conservé par l'opérateur.")
    assert str(issue["body"]).count("<!-- missipy:project-activity:v1 -->") == 1


def test_publisher_rejects_an_issue_from_another_repository() -> None:
    publisher = GitHubIssueProjectActivityPublisher(
        repository="newicody/autodoc",
        read_issue=lambda _repository, _number: {
            "repository": "someone/else",
            "number": 59,
            "body": "",
        },
        update_issue=lambda *_args: {},
    )
    try:
        publisher.publish(_view())
    except GitHubIssueActivityPublisherError as exc:
        assert "outside the configured project identity" in str(exc)
    else:
        raise AssertionError("cross-repository Issue must be rejected")
