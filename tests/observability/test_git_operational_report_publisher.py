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

def test_publisher_retries_report_commit_after_push_failure(tmp_path: Path):
    remote = tmp_path / "remote.git"
    worktree = tmp_path / "worktree"
    subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
    subprocess.run(["git", "init", "-b", "ops", str(worktree)], check=True, capture_output=True)
    git(worktree, "config", "user.name", "MissiPy Test")
    git(worktree, "config", "user.email", "missipy@example.invalid")
    git(worktree, "remote", "add", "origin", str(remote))
    (worktree / "README").write_text("initial\\n", encoding="utf-8")
    git(worktree, "add", "README")
    git(worktree, "commit", "-m", "initial")
    git(worktree, "push", "-u", "origin", "ops")

    publisher = GitOperationalReportPublisher(worktree, branch="ops")
    original_git = publisher._git
    failed = False

    def fail_first_push(*args, check=True):
        nonlocal failed
        if args and args[0] == "push" and not failed:
            failed = True
            return subprocess.CompletedProcess(args, 1, "", "simulated push failure")
        return original_git(*args, check=check)

    publisher._git = fail_first_push
    report = {"schema": "test", "cycle": 2}
    with pytest.raises(RuntimeError, match="git push failed"):
        publisher.publish(report)

    publisher._git = original_git
    result = publisher.publish(report)

    assert result["status"] == "unchanged"
    assert git(remote, "show", "refs/heads/ops:autodoc/operational/server-report.json")
    assert git(worktree, "status", "--porcelain") == ""
