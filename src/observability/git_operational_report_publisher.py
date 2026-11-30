"""Publish operational snapshots to an already configured Git worktree."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
from typing import Any


class GitOperationalReportPublisher:
    """Append each changed operational snapshot as a commit and push it.

    The worktree, remote, branch and credentials are configured by deployment.
    This adapter never creates credentials or changes Git configuration.
    """

    def __init__(
        self,
        repository: Path,
        *,
        branch: str,
        relative_path: str = "autodoc/operational/server-report.json",
        remote: str = "origin",
    ) -> None:
        self.repository = Path(repository).resolve()
        self.branch = branch
        self.relative_path = Path(relative_path)
        self.remote = remote
        if not branch or branch.startswith("-") or any(ch.isspace() for ch in branch):
            raise ValueError("invalid Git branch")
        if self.relative_path.is_absolute() or ".." in self.relative_path.parts:
            raise ValueError("report path must remain inside the Git worktree")
        if not remote or remote.startswith("-"):
            raise ValueError("invalid Git remote")

    def publish(self, report: dict[str, Any]) -> dict[str, str]:
        top = self._git("rev-parse", "--show-toplevel").stdout.strip()
        if Path(top).resolve() != self.repository:
            raise RuntimeError("configured path is not the Git worktree root")
        current_branch = self._git("branch", "--show-current").stdout.strip()
        if current_branch != self.branch:
            raise RuntimeError(f"worktree branch mismatch: expected {self.branch!r}, got {current_branch!r}")
        staged_before = self._git("diff", "--cached", "--name-only").stdout.splitlines()
        if staged_before:
            raise RuntimeError("refusing to include pre-staged changes in operational commit")
        relative = self.relative_path.as_posix()
        self._push_pending_report_commits(relative)
        target = self.repository / self.relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        temporary = target.with_name(target.name + ".tmp")
        temporary.write_text(payload, encoding="utf-8")
        os.replace(temporary, target)

        self._git("add", "--", relative)
        staged_after = self._git("diff", "--cached", "--name-only").stdout.splitlines()
        if not staged_after:
            return {"status": "unchanged", "path": relative}
        if staged_after != [relative]:
            raise RuntimeError("operational commit contains unexpected staged paths")
        changed = self._git("diff", "--cached", "--quiet", check=False)
        if changed.returncode == 0:
            return {"status": "unchanged", "path": relative}
        if changed.returncode != 1:
            raise RuntimeError(f"git diff failed: {changed.stderr.strip()}")

        self._git("commit", "-m", "chore: update operational server report")
        self._git("push", self.remote, f"HEAD:refs/heads/{self.branch}")
        return {"status": "published", "path": relative}


    def _push_pending_report_commits(self, relative: str) -> None:
        """Retry a previous report push without ever pushing unrelated commits."""
        upstream = f"refs/remotes/{self.remote}/{self.branch}"
        exists = self._git("show-ref", "--verify", "--quiet", upstream, check=False)
        if exists.returncode == 1:
            return
        if exists.returncode != 0:
            raise RuntimeError(f"cannot inspect remote tracking ref {upstream}")
        commits = self._git(
            "rev-list", "--reverse", f"{upstream}..HEAD"
        ).stdout.splitlines()
        if not commits:
            return
        for commit in commits:
            subject = self._git("show", "-s", "--format=%s", commit).stdout.strip()
            paths = self._git(
                "diff-tree", "--no-commit-id", "--name-only", "-r", commit
            ).stdout.splitlines()
            if subject != "chore: update operational server report" or paths != [relative]:
                raise RuntimeError(
                    "refusing to retry push: local commits ahead of remote contain "
                    "changes outside the operational report"
                )
        self._git("push", self.remote, f"HEAD:refs/heads/{self.branch}")

    def _git(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            ["git", "-C", str(self.repository), *args],
            text=True,
            capture_output=True,
            check=False,
            env=dict(os.environ),
        )
        if check and result.returncode:
            raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
        return result
