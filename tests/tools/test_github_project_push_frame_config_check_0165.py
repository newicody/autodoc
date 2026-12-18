from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "run_github_project_push_frame_config_check.py"


def _config_root(tmp_path: Path) -> Path:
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
    text = paths.read_text(encoding="utf-8")
    text = text.replace(
        "repository_root = .",
        f"repository_root = {tmp_path}",
        1,
    )
    text = text.replace(
        "/home/eric/projet/git/autodoc",
        str(tmp_path),
    )
    text = text.replace(
        "/home/eric/python/bin/python",
        sys.executable,
    )
    paths.write_text(text, encoding="utf-8")
    return config_root


def test_0165_config_check_writes_candidate_without_touching_system_scheduler(tmp_path: Path) -> None:
    config_root = _config_root(tmp_path)
    fcrontab_path = tmp_path / "user.fcrontab"
    completed = subprocess.run(
        [
            sys.executable,
            str(TOOL),
            "--config-root",
            str(config_root),
            "--fcrontab-path",
            str(fcrontab_path),
            "--write-fcrontab",
            "--format",
            "json",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    report = json.loads(completed.stdout)
    table = fcrontab_path.read_text(encoding="utf-8")
    assert report["status"] == "ok"
    assert (
        tmp_path
        / ".var/smoke/artifacts/0165"
        / "github_project_push_frame_config_check.json"
    ).is_file()
    assert report["fcron"]["started_fcron"] is False
    assert report["fcron"]["openrc_touched"] is False
    assert report["fcron"]["idempotent"] is True
    assert table.count("AUTODOC-GITHUB-ARTIFACT-SCAN") == 2
    assert "*/10 * * * *" in table
    assert "tools/run_github_actions_artifact_scan_once_live_0272.py" in table
    assert "--config-root " + str(config_root) in table
    assert f"cd {tmp_path} &&" in table
    assert report["config"]["scan"]["fcron_table_path"] == str(
        tmp_path / ".var/fcron/autodoc-github-artifact-scan.fcrontab"
    )
    assert report["fcron"]["table_target"] == str(fcrontab_path)
    completed_again = subprocess.run(
        [
            sys.executable,
            str(TOOL),
            "--config-root",
            str(config_root),
            "--output-dir",
            str(tmp_path / "out2"),
            "--fcrontab-path",
            str(fcrontab_path),
            "--write-fcrontab",
            "--format",
            "json",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    report_again = json.loads(completed_again.stdout)
    assert report_again["fcron"]["idempotent"] is True
    assert fcrontab_path.read_text(encoding="utf-8").count("AUTODOC-GITHUB-ARTIFACT-SCAN") == 2
