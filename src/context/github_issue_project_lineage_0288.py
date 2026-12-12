"""Issue-rooted project lineage; ProjectV2 is optional control metadata.

The root Issue, scoped by repository, is the durable project identity. A
ProjectV2 board may be attached as an explicitly selected control surface, but
never participates in the project identity or cycle ancestry.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any

_REPOSITORY_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_ISSUE_PREFIX = "github-frame:"
_CYCLE_PREFIX = "github-issue-project-cycle:"
_BOARD_PREFIX = "github-project-v2:"
_ITEM_PREFIX = "github-project-v2-item:"
_FIELD_PREFIX = "github-project-v2-field:"


def issue_ref(repository: str, number: int) -> str:
    repository = repository.strip()
    if not _REPOSITORY_RE.fullmatch(repository):
        raise ValueError("repository must use owner/name form")
    if isinstance(number, bool) or not isinstance(number, int) or number <= 0:
        raise ValueError("issue number must be positive")
    return f"{_ISSUE_PREFIX}{repository}/issues/{number}"


def project_ref(repository: str, root_issue_ref: str) -> str:
    _validate_issue_ref(repository, root_issue_ref)
    digest = hashlib.sha256(
        f"{repository}\0{root_issue_ref}".encode("utf-8")
    ).hexdigest()
    return f"research-project:{digest}"


@dataclass(frozen=True, slots=True)
class ProjectV2ControlBinding:
    """Optional, explicitly selected ProjectV2 control board and Status field."""

    project_id: str
    item_ref: str
    status_field_ref: str
    status_option: str

    def __post_init__(self) -> None:
        if not self.project_id.startswith("PVT_"):
            raise ValueError("project_id must be a ProjectV2 node ID")
        if not self.item_ref.startswith(_ITEM_PREFIX):
            raise ValueError("item_ref must be a ProjectV2 item reference")
        if not self.status_field_ref.startswith(_FIELD_PREFIX):
            raise ValueError("status_field_ref must be a ProjectV2 field reference")
        if not self.status_option.strip():
            raise ValueError("status_option must be non-empty")


@dataclass(frozen=True, slots=True)
class GitHubIssueProjectLineage:
    repository: str
    root_issue_ref: str
    cycle_ordinal: int
    source_issue_ref: str
    result_issue_ref: str
    verified_issue_refs: tuple[str, ...]
    parent_revision_ref: str = ""
    control_board: ProjectV2ControlBinding | None = None
    metadata: tuple[tuple[str, str], ...] = ()

    @property
    def project_ref(self) -> str:
        return project_ref(self.repository, self.root_issue_ref)

    @property
    def cycle_ref(self) -> str:
        payload = {
            "repository": self.repository,
            "root_issue_ref": self.root_issue_ref,
            "cycle_ordinal": self.cycle_ordinal,
            "source_issue_ref": self.source_issue_ref,
            "result_issue_ref": self.result_issue_ref,
            "parent_revision_ref": self.parent_revision_ref,
        }
        digest = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        return f"{_CYCLE_PREFIX}{digest[:24]}"

    def __post_init__(self) -> None:
        if not _REPOSITORY_RE.fullmatch(self.repository):
            raise ValueError("repository must use owner/name form")
        for name in ("root_issue_ref", "source_issue_ref", "result_issue_ref"):
            _validate_issue_ref(self.repository, getattr(self, name))
        if (
            isinstance(self.cycle_ordinal, bool)
            or not isinstance(self.cycle_ordinal, int)
            or self.cycle_ordinal <= 0
        ):
            raise ValueError("cycle_ordinal must be positive")
        refs = tuple(self.verified_issue_refs)
        if len(refs) != len(set(refs)):
            raise ValueError("verified_issue_refs must be unique")
        for ref in refs:
            _validate_issue_ref(self.repository, ref)
        if self.root_issue_ref not in refs:
            raise ValueError("verified hierarchy must include its root Issue")
        if self.source_issue_ref not in refs or self.result_issue_ref not in refs:
            raise ValueError("source and result Issues must belong to verified hierarchy")
        if self.cycle_ordinal == 1 and self.parent_revision_ref:
            raise ValueError("initial cycle must not have a parent revision")
        if self.cycle_ordinal > 1 and not self.parent_revision_ref.startswith(
            "context-revision:"
        ):
            raise ValueError("later cycles require a parent context revision")
        keys = [key for key, _ in self.metadata]
        if any(not key.strip() for key in keys) or len(keys) != len(set(keys)):
            raise ValueError("metadata keys must be non-empty and unique")


def _validate_issue_ref(repository: str, value: str) -> None:
    prefix = f"{_ISSUE_PREFIX}{repository}/issues/"
    if not isinstance(value, str) or not value.startswith(prefix):
        raise ValueError("Issue reference must belong to the project repository")
    number = value.removeprefix(prefix)
    if not number.isdigit() or int(number) <= 0:
        raise ValueError("Issue reference must contain a positive number")


__all__ = (
    "GitHubIssueProjectLineage",
    "ProjectV2ControlBinding",
    "issue_ref",
    "project_ref",
)
