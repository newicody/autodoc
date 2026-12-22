from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "run_github_actions_artifact_fetch_once.py"


def _config_root(
    tmp_path: Path,
    dataset_root: Path,
    *,
    skip_already_processed: bool = True,
    max_attachment_bytes: int | None = None,
) -> Path:
    config_root = tmp_path / "config"
    config_root.mkdir()
    for name in (
        "components.ini",
        "scheduler.ini",
        "language_models.ini",
        "paths.ini",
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
        "dataset_root = .var/server_datasets/github_artifacts",
        f"dataset_root = {dataset_root}",
    )
    paths_text = paths_text.replace(
        "staging_root = .var/server_datasets/github_artifacts/staging",
        f"staging_root = {tmp_path / 'staging'}",
    )
    paths_text = paths_text.replace(
        "sync_tool = tools/run_github_artifact_server_sync_once.py",
        f"sync_tool = {ROOT / 'tools/run_github_artifact_server_sync_once.py'}",
    )
    paths.write_text(paths_text, encoding="utf-8")
    components = config_root / "components.ini"
    components_text = components.read_text(encoding="utf-8").replace(
        "skip_already_processed = true",
        f"skip_already_processed = {str(skip_already_processed).lower()}",
        1,
    )
    if max_attachment_bytes is not None:
        components_text = components_text.replace(
            "max_attachment_bytes = 524288000",
            f"max_attachment_bytes = {max_attachment_bytes}",
            1,
        )
    components.write_text(components_text, encoding="utf-8")
    assert f"repository_root = {tmp_path}" in paths_text
    return config_root


def test_0168_fetch_fixture_downloads_and_invokes_0167_dataset_sync(tmp_path: Path) -> None:
    dataset_root = tmp_path / "dataset"
    config_root = _config_root(tmp_path, dataset_root)

    fixture_root = tmp_path / "fixture"
    fixture_root.mkdir()
    (fixture_root / "workflow_runs.json").write_text(
        json.dumps({"workflow_runs": [{"id": 101, "status": "completed", "conclusion": "success"}]}) + "\n",
        encoding="utf-8",
    )
    (fixture_root / "run_101_artifacts.json").write_text(
        json.dumps(
            {
                "artifacts": [
                    {
                        "id": 202,
                        "name": "autodoc-ticket-artifact-42",
                        "expired": False,
                        "archive_download_url": "fixture://artifact_202.zip",
                    }
                ]
            }
        )
        + "\n",
        encoding="utf-8",
    )
    with ZipFile(fixture_root / "artifact_202.zip", "w") as archive:
        archive.writestr(
            "artifact_bundle.json",
            json.dumps(
                {
                    "schema": "missipy.github_action.ticket_artifact_bundle.v1",
                    "origin_frame_id": "github-frame:newicody/projects/issues/42",
                    "ticket_revision_id": "github-ticket-revision:0168demo",
                }
            )
            + "\n",
        )
        archive.writestr("ticket_artifact.json", json.dumps({"ticket": 42}) + "\n")
        archive.writestr("attachments/notes.txt", "notes\n")
        archive.writestr("attachments/photo.jpg", "fake image\n")

    completed = subprocess.run(
        [
            sys.executable,
            str(TOOL),
            "--config-root",
            str(config_root),
            "--fixture-root",
            str(fixture_root),
            "--format",
            "json",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )

    report = json.loads(completed.stdout)

    assert report["status"] == "ok"
    assert report["external_call_performed"] is False
    assert report["counts"]["downloaded_count"] == 1
    assert report["counts"]["synced_count"] == 1
    assert report["downloaded_artifacts"][0]["sync_status"] == "ok"
    sync_report = report["downloaded_artifacts"][0]["sync_report"]
    assert str(sync_report["vispy_event_path"]).startswith(str(dataset_root))
    assert sync_report["repository"] == "newicody/projects"
    assert sync_report["origin_frame_id"] == (
        "github-frame:newicody/projects/issues/42"
    )
    repository_directory = sync_report["repository"].replace("/", "__")
    assert (
        dataset_root
        / "raw"
        / repository_directory
        / "101"
        / "202"
        / "artifact_bundle.json"
    ).is_file()
    assert (dataset_root / "conversion_queue").exists()
    assert Path(report["state_path"]).exists()


def test_0168_fetch_fixture_skips_already_synced_artifact(tmp_path: Path) -> None:
    dataset_root = tmp_path / "dataset"
    config_root = _config_root(tmp_path, dataset_root)
    fixture_root = tmp_path / "fixture"
    fixture_root.mkdir()
    (fixture_root / "workflow_runs.json").write_text(json.dumps({"workflow_runs": [{"id": 101}]}) + "\n", encoding="utf-8")
    (fixture_root / "run_101_artifacts.json").write_text(
        json.dumps({"artifacts": [{"id": 202, "name": "autodoc-ticket-artifact-42", "expired": False}]}) + "\n",
        encoding="utf-8",
    )
    with ZipFile(fixture_root / "artifact_202.zip", "w") as archive:
        archive.writestr(
            "artifact_bundle.json",
            json.dumps(
                {
                    "origin_frame_id": "github-frame:newicody/projects/issues/42",
                    "ticket_revision_id": "github-ticket-revision:0168demo",
                }
            )
            + "\n",
        )
        archive.writestr("ticket_artifact.json", "{}\n")

    first = subprocess.run(
        [sys.executable, str(TOOL), "--config-root", str(config_root), "--fixture-root", str(fixture_root), "--format", "json"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    second = subprocess.run(
        [sys.executable, str(TOOL), "--config-root", str(config_root), "--fixture-root", str(fixture_root), "--format", "json"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )

    assert json.loads(first.stdout)["counts"]["synced_count"] == 1
    second_report = json.loads(second.stdout)
    assert second_report["counts"]["downloaded_count"] == 0
    assert second_report["skipped"][0]["reason"] == "already_synced"


def test_0168_fetch_reprocesses_synced_artifact_when_skip_disabled(
    tmp_path: Path,
) -> None:
    dataset_root = tmp_path / "dataset"
    config_root = _config_root(
        tmp_path,
        dataset_root,
        skip_already_processed=False,
    )
    fixture_root = tmp_path / "fixture"
    fixture_root.mkdir()
    (fixture_root / "workflow_runs.json").write_text(
        json.dumps({"workflow_runs": [{"id": 101}]}) + "\n",
        encoding="utf-8",
    )
    (fixture_root / "run_101_artifacts.json").write_text(
        json.dumps({"artifacts": [{"id": 202, "name": "autodoc-ticket-artifact-42", "expired": False}]}) + "\n",
        encoding="utf-8",
    )
    with ZipFile(fixture_root / "artifact_202.zip", "w") as archive:
        archive.writestr("artifact_bundle.json", "{}\n")
        archive.writestr("ticket_artifact.json", "{}\n")

    command = [
        sys.executable,
        str(TOOL),
        "--config-root",
        str(config_root),
        "--fixture-root",
        str(fixture_root),
        "--format",
        "json",
    ]
    first = subprocess.run(
        command, cwd=ROOT, text=True, capture_output=True, check=True
    )
    second = subprocess.run(
        command, cwd=ROOT, text=True, capture_output=True, check=True
    )

    assert json.loads(first.stdout)["counts"]["synced_count"] == 1
    second_report = json.loads(second.stdout)
    assert second_report["counts"]["downloaded_count"] == 1
    assert second_report["counts"]["synced_count"] == 1
    assert not second_report["skipped"]


def test_0168_zip_attachment_size_limit_blocks_extraction(tmp_path: Path) -> None:
    dataset_root = tmp_path / "dataset"
    config_root = _config_root(
        tmp_path,
        dataset_root,
        max_attachment_bytes=4,
    )
    fixture_root = tmp_path / "fixture"
    fixture_root.mkdir()
    (fixture_root / "workflow_runs.json").write_text(
        json.dumps({"workflow_runs": [{"id": 101}]}) + "\n",
        encoding="utf-8",
    )
    (fixture_root / "run_101_artifacts.json").write_text(
        json.dumps({"artifacts": [{"id": 202, "name": "autodoc-ticket-artifact-42", "expired": False}]}) + "\n",
        encoding="utf-8",
    )
    with ZipFile(fixture_root / "artifact_202.zip", "w") as archive:
        archive.writestr("artifact_bundle.json", "{}\n")
        archive.writestr("attachments/photo.jpg", "0123456789")

    completed = subprocess.run(
        [
            sys.executable,
            str(TOOL),
            "--config-root",
            str(config_root),
            "--fixture-root",
            str(fixture_root),
            "--format",
            "json",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode != 0
    assert "max_attachment_bytes=4" in completed.stderr
    assert not (tmp_path / "staging" / "newicody__projects" / "101" / "202").exists()
