from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools/run_github_actions_artifact_fetch_once_0287.py"


def _central_config_root(tmp_path: Path) -> Path:
    config_root = tmp_path / "config"
    config_root.mkdir()
    for name in (
        "components.ini",
        "scheduler.ini",
        "language_models.ini",
        "paths.ini",
        "config.ini",
    ):
        shutil.copy(ROOT / "config" / name, config_root / name)
    paths = config_root / "paths.ini"
    paths_text = paths.read_text(encoding="utf-8")
    paths_text = paths_text.replace(
        "repository_root = .",
        f"repository_root = {tmp_path}",
        1,
    )
    paths_text = paths_text.replace(
        "/home/eric/python/bin/python",
        sys.executable,
    )
    paths_text = paths_text.replace(
        ".var/reports/github_actions_artifact_fetch_cycle",
        str(tmp_path / "reports"),
    )
    paths_text = paths_text.replace(
        ".var/locks/github_actions_artifact_fetch_cycle.lock",
        str(tmp_path / "cycle.lock"),
    )
    paths.write_text(paths_text, encoding="utf-8")
    return config_root




def test_r16_r4_r3_r3_r1_fetch_is_canonical_and_non_mutating() -> None:
    text = TOOL.read_text(encoding="utf-8")
    for marker in (
        "load_application_configuration",
        "github_actions_artifact_fetch_cycle",
        "python_executable",
        "_configured_path",
        "projects_repository_owns_initial_copilot_comment",
        '"local_initial_copilot_comment_publication": False',
        '"remote_issue_mutation_allowed": False',
        "fcntl.LOCK_EX | fcntl.LOCK_NB",
        'status = "artifacts-fetched"',
    ):
        assert marker in text

    paths_text = (ROOT / "config/paths.ini").read_text(encoding="utf-8")
    assert (
        "scan_command = tools/run_github_actions_artifact_scan_once_live_0272.py"
        in paths_text
    )
    assert 'scan_paths, "scan_command"' in text

    for forbidden in (
        "run_github_actions_ready_run_copilot_issue_publication_once_0287.py",
        "AUTODOC_REMOTE_MUTATION_ALLOWED",
        "AUTODOC_ISSUE_PUBLICATION_ALLOWED",
        "issues: write",
        "Scheduler.run(",
        "LaboratoryManager",
        "while True",
        "time.sleep(",
    ):
        assert forbidden not in text


def test_r16_r4_r3_r3_r1_execute_fetches_without_issue_mutation_gates(
    tmp_path: Path,
) -> None:
    config_root = _central_config_root(tmp_path)

    scan = tmp_path / "scan.py"
    scan.write_text(
        """#!/usr/bin/env python3
from pathlib import Path
import argparse, json
assert Path.cwd() == Path(__file__).parent
p=argparse.ArgumentParser()
p.add_argument('--config-root')
p.add_argument('--policy-decision-id'); p.add_argument('--max-runs')
p.add_argument('--max-artifacts'); p.add_argument('--format')
p.add_argument('--execute', action='store_true')
a=p.parse_args()
print(json.dumps({
    'schema':'missipy.github_actions.artifact_scan_once_live.v1',
    'valid':True,
    'status':'completed',
    'counts':{'ready_run_count':1},
    'ready_runs':[{'run_id':'29622831972'}],
    'execute':a.execute,
}))
""",
        encoding="utf-8",
    )
    paths = config_root / "paths.ini"
    paths_text = paths.read_text(encoding="utf-8")
    paths_text = paths_text.replace(
        "scan_command = tools/run_github_actions_artifact_scan_once_live_0272.py",
        f"scan_command = {scan}",
        1,
    )
    paths.write_text(paths_text, encoding="utf-8")

    env = dict(os.environ)
    env.pop("AUTODOC_REMOTE_MUTATION_ALLOWED", None)
    env.pop("AUTODOC_ISSUE_PUBLICATION_ALLOWED", None)

    completed = subprocess.run(
        [
            sys.executable,
            str(TOOL),
            "--config-root",
            str(config_root),
            "--policy-decision-id",
            "policy:test:r16-r4-r3-r3-r1",
            "--execute",
            "--format",
            "json",
        ],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr or completed.stdout
    report = json.loads(completed.stdout)
    assert report["schema"] == "missipy.github_actions.artifact_fetch_cycle_once.v1"
    assert report["valid"] is True
    assert report["status"] == "artifacts-fetched"
    assert report["counts"]["ready_run_count"] == 1
    assert report["ready_runs"][0]["run_id"] == "29622831972"
    assert report["boundaries"]["projects_repository_owns_initial_copilot_comment"] is True
    assert report["boundaries"]["local_initial_copilot_comment_publication"] is False
    assert report["boundaries"]["remote_issue_mutation_allowed"] is False
    assert Path(report["reports"]["cycle"]).is_file()
    assert Path(report["reports"]["cycle"]).is_relative_to(tmp_path / "reports")
    assert (tmp_path / "cycle.lock").exists()



def test_fetch_paths_are_resolved_from_configured_repository_root() -> None:
    source = TOOL.read_text(encoding="utf-8")
    assert "_normalize_paths(args, application_configuration)" in source
    assert 'paths.get("repository_root"' in source
    assert "repository_root / value" in source
    assert "cwd=args.repository_root" in source
    assert "cwd=cwd" in source
    assert "def _absolute(" not in source
