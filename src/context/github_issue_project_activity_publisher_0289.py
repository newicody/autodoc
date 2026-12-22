"""Idempotent root-Issue activity projection publisher."""
from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from context.github_issue_project_activity_view_0288 import (
    ProjectActivityView,
    render_project_activity,
    replace_project_activity_section,
)


class GitHubIssueActivityPublisherError(RuntimeError):
    """Raised when the root Issue activity projection cannot be verified."""


class GitHubIssueBodyReader(Protocol):
    def __call__(self, repository: str, issue_number: int) -> Mapping[str, object]: ...


class GitHubIssueBodyUpdater(Protocol):
    def __call__(
        self,
        repository: str,
        issue_number: int,
        body: str,
    ) -> Mapping[str, object]: ...


@dataclass(frozen=True, slots=True)
class GitHubIssueActivityPublicationReceipt:
    repository: str
    issue_number: int
    body_digest: str
    changed: bool


class GitHubIssueProjectActivityPublisher:
    """Replace only the managed activity section on the verified root Issue."""

    def __init__(
        self,
        *,
        repository: str,
        read_issue: GitHubIssueBodyReader,
        update_issue: GitHubIssueBodyUpdater,
    ) -> None:
        if not repository.strip():
            raise ValueError("repository must be non-empty")
        if not callable(read_issue) or not callable(update_issue):
            raise TypeError("GitHub Issue reader and updater must be callable")
        self.repository = repository
        self.read_issue = read_issue
        self.update_issue = update_issue

    def publish(
        self,
        view: ProjectActivityView,
    ) -> GitHubIssueActivityPublicationReceipt:
        if not isinstance(view, ProjectActivityView):
            raise TypeError("view must be a ProjectActivityView")
        if view.repository != self.repository:
            raise GitHubIssueActivityPublisherError(
                "activity view repository differs from publisher configuration"
            )
        current = self.read_issue(self.repository, view.root_issue_number)
        self._validate_issue(current, view.root_issue_number)
        current_body = current.get("body")
        if current_body is None:
            current_body = ""
        if not isinstance(current_body, str):
            raise GitHubIssueActivityPublisherError(
                "root Issue body must be text or null"
            )
        rendered = render_project_activity(view)
        updated_body = replace_project_activity_section(current_body, rendered)
        changed = updated_body != current_body
        if changed:
            response = self.update_issue(
                self.repository,
                view.root_issue_number,
                updated_body,
            )
            self._validate_issue(response, view.root_issue_number)
            if response.get("body") != updated_body:
                raise GitHubIssueActivityPublisherError(
                    "GitHub Issue body read-after-write mismatch"
                )
        digest = hashlib.sha256(updated_body.encode("utf-8")).hexdigest()
        return GitHubIssueActivityPublicationReceipt(
            repository=self.repository,
            issue_number=view.root_issue_number,
            body_digest=digest,
            changed=changed,
        )

    def _validate_issue(
        self,
        issue: Mapping[str, object],
        expected_number: int,
    ) -> None:
        repository_url = issue.get("repository_url")
        repository_matches = issue.get("repository") == self.repository or (
            isinstance(repository_url, str)
            and repository_url.rstrip("/").endswith(
                "/repos/" + self.repository
            )
        )
        if issue.get("number") != expected_number or not repository_matches:
            raise GitHubIssueActivityPublisherError(
                "GitHub returned an Issue outside the configured project identity"
            )


__all__ = (
    "GitHubIssueActivityPublicationReceipt",
    "GitHubIssueActivityPublisherError",
    "GitHubIssueBodyReader",
    "GitHubIssueBodyUpdater",
    "GitHubIssueProjectActivityPublisher",
)
