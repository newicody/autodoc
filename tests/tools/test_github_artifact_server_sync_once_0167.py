from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "run_github_artifact_server_sync_once.py"


def _config_root(tmp_path: Path, dataset_root: Path) -> Path:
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
    )
    paths_text = paths_text.replace(
        "dataset_root = .var/server_datasets/github_artifacts",
        f"dataset_root = {dataset_root.relative_to(tmp_path)}",
    )
    paths.write_text(paths_text, encoding="utf-8")
    return config_root


def test_0167_server_sync_copies_artifact_and_queues_attachments(tmp_path: Path) -> None:
    artifact_dir = tmp_path / "downloaded"
    attachments = artifact_dir / "attachments"
    attachments.mkdir(parents=True)
    (artifact_dir / "artifact_bundle.json").write_text(
        json.dumps(
            {
                "schema": "missipy.github_action.ticket_artifact_bundle.v1",
                "origin_frame_id": "github-frame:newicody/projects/issues/42",
                "ticket_revision_id": "github-ticket-revision:0167demo",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (artifact_dir / "ticket_artifact.json").write_text(
        json.dumps({"ticket": 42}) + "\n",
        encoding="utf-8",
    )
    (attachments / "photo.jpg").write_text("fake image\n", encoding="utf-8")
    (attachments / "notes.txt").write_text("notes\n", encoding="utf-8")

    dataset_root = tmp_path / "dataset"
    config_root = _config_root(tmp_path, dataset_root)
    completed = subprocess.run(
        [
            sys.executable,
            str(TOOL),
            "--config-root",
            str(config_root),
            "--artifact-dir",
            str(artifact_dir),
            "--repository",
            "newicody/projects",
            "--run-id",
            "run0167",
            "--artifact-id",
            "artifact0167",
            "--format",
            "json",
        ],
        cwd=tmp_path,
        text=True,
        capture_output=True,
        check=True,
    )

    report = json.loads(completed.stdout)
    assert str(report["vispy_event_path"]).startswith(str(dataset_root))
    assert report["status"] == "ok"
    assert report["counts"]["attachment_count"] == 2
    assert report["counts"]["queued_count"] == 2
    assert len(report["attachments"]) == 2
    assert len(report["queue_records"]) == 2
    assert report["artifact_record"]["status"] == "synced"
    assert Path(report["vispy_event_path"]).exists()
    assert (dataset_root / "conversion_queue").exists()
    assert (dataset_root / "raw").exists()
