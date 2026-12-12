"""Deterministic GitHub Issue activity summary renderer.

The rendered Markdown is intended for the root Issue body. GitHub's native
details/summary blocks provide expandable groups without creating a new UI.
Activity timestamps are source timestamps, never render-time timestamps.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlparse

_ACTIVITY_MARKER = "<!-- missipy:project-activity:v1 -->"
_END_MARKER = "<!-- /missipy:project-activity -->"
_SAFE_LINK_SCHEMES = frozenset({"https"})


@dataclass(frozen=True, slots=True)
class ProjectActivityItem:
    category: str
    title: str
    activity_at: str
    state: str
    url: str
    source_ref: str

    def __post_init__(self) -> None:
        for name in ("category", "title", "state", "source_ref"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} must be non-empty")
        try:
            stamp = datetime.fromisoformat(self.activity_at)
        except ValueError as exc:
            raise ValueError("activity_at must be ISO-8601 with timezone") from exc
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError("activity_at must include a timezone")
        parsed = urlparse(self.url)
        if parsed.scheme not in _SAFE_LINK_SCHEMES or not parsed.netloc:
            raise ValueError("activity URL must be an absolute HTTPS URL")


@dataclass(frozen=True, slots=True)
class ProjectActivityView:
    repository: str
    root_issue_number: int
    project_state: str
    server_state: str
    last_activity_at: str
    items: tuple[ProjectActivityItem, ...]


def render_project_activity(view: ProjectActivityView) -> str:
    """Render a stable, expandable section suitable for a GitHub Issue body."""
    if not view.repository.strip() or view.root_issue_number <= 0:
        raise ValueError("project identity is invalid")
    ordered = sorted(
        view.items,
        key=lambda item: (
            datetime.fromisoformat(item.activity_at),
            item.category,
            item.title,
            item.source_ref,
        ),
        reverse=True,
    )
    categories: dict[str, list[ProjectActivityItem]] = {}
    for item in ordered:
        categories.setdefault(item.category, []).append(item)

    lines = [
        _ACTIVITY_MARKER,
        "## Activité du serveur",
        "",
        f"- **Projet :** {view.repository}#{view.root_issue_number}",
        f"- **État du projet :** {view.project_state}",
        f"- **État serveur :** {view.server_state}",
        f"- **Dernière activité source :** {view.last_activity_at}",
        "",
        f"**{len(ordered)} élément(s) suivi(s)**",
        "",
    ]
    if not categories:
        lines.extend(["_Aucun élément associé n'a encore été recensé._", ""])
    for category, entries in sorted(
        categories.items(),
        key=lambda pair: (
            datetime.fromisoformat(pair[1][0].activity_at),
            pair[0],
        ),
        reverse=True,
    ):
        lines.extend(
            [
                "<details>",
                f"<summary>{html.escape(category)} — {len(entries)} élément(s)</summary>",
                "",
            ]
        )
        for item in entries:
            title = html.escape(item.title)
            state = html.escape(item.state)
            url = html.escape(item.url, quote=True)
            stamp = html.escape(item.activity_at)
            lines.append(
                f"- <a href=\"{url}\">{title}</a> — **{state}** — {stamp}"
            )
        lines.extend(["", "</details>", ""])
    lines.extend(
        [
            (
                "_Cette section est une projection de l'état durable ; "
                "les références et dates proviennent des sources observées._"
            ),
            _END_MARKER,
        ]
    )
    return "\n".join(lines)


def replace_project_activity_section(body: str, rendered: str) -> str:
    """Replace only the managed section and preserve the operator's Issue text."""
    if not isinstance(body, str):
        raise TypeError("body must be text")
    if _ACTIVITY_MARKER not in rendered or _END_MARKER not in rendered:
        raise ValueError("rendered section markers are missing")
    pattern = re.compile(
        re.escape(_ACTIVITY_MARKER) + r".*?" + re.escape(_END_MARKER),
        re.DOTALL,
    )
    if pattern.search(body):
        return pattern.sub(lambda _: rendered, body, count=1)
    return (body.rstrip() + "\n\n" + rendered).lstrip()


__all__ = (
    "ProjectActivityItem",
    "ProjectActivityView",
    "render_project_activity",
    "replace_project_activity_section",
)
