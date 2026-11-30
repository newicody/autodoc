import subprocess
from pathlib import Path

import pytest

from observability.git_operational_report_publisher import GitOperationalReportPublisher


def git(path: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(path), *args],
        check=True,
        text=True,
        capture_output=True,
    )
    return result.stdout.strip()


def test_publisher_commits_only_report_and_pushes_configured_branch(tmp_path: Path):
    remote = tmp_path / "remote.git"
    worktree = tmp_path / "worktree"
    subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
    subprocess.run(["git", "init", "-b", "ops", str(worktree)], check=True, capture_output=True)
    git(worktree, "config", "user.name", "MissiPy Test")
    git(worktree, "config", "user.email", "missipy@example.invalid")
    git(worktree, "remote", "add", "origin", str(remote))
    (worktree / "README").write_text("initial\n", encoding="utf-8")
    git(worktree, "add", "README")
    git(worktree, "commit", "-m", "initial")
    git(worktree, "push", "-u", "origin", "ops")

    publisher = GitOperationalReportPublisher(worktree, branch="ops")
    result = publisher.publish({"schema": "test", "cycle": 1})

    assert result["status"] == "published"
    assert git(remote, "show", "refs/heads/ops:autodoc/operational/server-report.json")
    assert git(worktree, "status", "--porcelain") == ""


def test_publisher_refuses_pre_staged_unrelated_changes(tmp_path: Path):
    worktree = tmp_path / "worktree"
    subprocess.run(["git", "init", "-b", "ops", str(worktree)], check=True, capture_output=True)
    git(worktree, "config", "user.name", "MissiPy Test")
    git(worktree, "config", "user.email", "missipy@example.invalid")
    (worktree / "other.txt").write_text("staged\n", encoding="utf-8")
    git(worktree, "add", "other.txt")

    publisher = GitOperationalReportPublisher(worktree, branch="ops")
    with pytest.raises(RuntimeError, match="pre-staged"):
        publisher.publish({"schema": "test"})
