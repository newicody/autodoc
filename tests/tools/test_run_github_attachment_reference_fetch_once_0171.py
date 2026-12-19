from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "run_github_attachment_reference_fetch_once.py"


def _config_root(
    tmp_path: Path,
    dataset_root: str,
    *,
    repository_root: Path,
    allowed_kinds: str = "image, audio, video, pdf, archive, text, binary",
    max_attachment_bytes: int = 524288000,
) -> Path:
    source = ROOT / "config"
    target = tmp_path / "config"
    shutil.copytree(source, target)
    paths_file = target / "paths.ini"
    paths_text = paths_file.read_text(encoding="utf-8")
    paths_text = paths_text.replace(
        "repository_root = .",
        f"repository_root = {repository_root}",
        1,
    )
    paths_text = paths_text.replace(
        "dataset_root = .var/server_datasets/github_artifacts",
        f"dataset_root = {dataset_root}",
        1,
    )
    paths_file.write_text(paths_text, encoding="utf-8")
    components_file = target / "components.ini"
    components_text = components_file.read_text(encoding="utf-8")
    components_text = components_text.replace(
        "allowed_kinds = image, audio, video, pdf, archive, text, binary",
        f"allowed_kinds = {allowed_kinds}",
        1,
    )
    components_text = components_text.replace(
        "max_attachment_bytes = 524288000",
        f"max_attachment_bytes = {max_attachment_bytes}",
        1,
    )
    components_file.write_text(components_text, encoding="utf-8")
    return target


def _load_tool_module():
    spec = importlib.util.spec_from_file_location(
        "github_attachment_reference_fetch_tool", TOOL
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load attachment fetch tool")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_0171_never_reads_file_urls_from_attachment_manifests(
    tmp_path: Path,
) -> None:
    tool = _load_tool_module()
    local_secret = tmp_path / "outside-dataset-secret.txt"
    local_secret.write_text("must not be read", encoding="utf-8")
    reference = tool.GitHubAttachmentReference(
        url=local_secret.as_uri(),
        filename="attachment.txt",
        kind="text",
    )

    with pytest.raises(RuntimeError, match="network fetch disabled"):
        tool._resolve_reference_bytes(
            reference,
            None,
            False,
            token_env="AUTODOC_ATTACHMENT_TEST_TOKEN",
            max_bytes=1024,
        )
    with pytest.raises(tool.AttachmentURLPolicyError):
        tool._resolve_reference_bytes(
            reference,
            None,
            True,
            token_env="AUTODOC_ATTACHMENT_TEST_TOKEN",
            max_bytes=1024,
        )


def test_0171_only_sends_bearer_token_to_canonical_github_attachment_urls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AUTODOC_ATTACHMENT_TEST_TOKEN", "test-secret")
    tool = _load_tool_module()

    github_headers = tool._headers(
        token_env="AUTODOC_ATTACHMENT_TEST_TOKEN",
        url="https://github.com/user-attachments/assets/asset-id",
    )
    cdn_headers = tool._headers(
        token_env="AUTODOC_ATTACHMENT_TEST_TOKEN",
        url="https://private-user-images.githubusercontent.com/asset?jwt=signed",
    )
    unrelated_path_headers = tool._headers(
        token_env="AUTODOC_ATTACHMENT_TEST_TOKEN",
        url="https://github.com/some/path",
    )

    assert github_headers["Authorization"] == "Bearer test-secret"
    assert "Authorization" not in cdn_headers
    assert "Authorization" not in unrelated_path_headers


def test_0171_strips_authorization_on_cross_origin_github_redirect() -> None:
    tool = _load_tool_module()
    request = urllib.request.Request(
        "https://github.com/user-attachments/assets/asset-id",
        headers={
            "Authorization": "Bearer test-secret",
            "Proxy-Authorization": "Basic proxy-secret",
            "Cookie": "session=private",
        },
    )
    handler = tool._GitHubAttachmentRedirectHandler()

    redirected = handler.redirect_request(
        request,
        None,
        302,
        "Found",
        {},
        "https://github-production-user-asset-6210df.s3.amazonaws.com/object",
    )

    assert redirected is not None
    for header_name in ("Authorization", "Proxy-Authorization", "Cookie"):
        assert redirected.get_header(header_name) is None


def test_0171_preserves_authorization_for_same_origin_redirects() -> None:
    tool = _load_tool_module()
    request = urllib.request.Request(
        "https://github.com/user-attachments/assets/asset-id",
        headers={"Authorization": "Bearer test-secret"},
    )
    handler = tool._GitHubAttachmentRedirectHandler()

    redirected = handler.redirect_request(
        request,
        None,
        302,
        "Found",
        {},
        "https://github.com/user-attachments/assets/asset-id?download=1",
    )

    assert redirected is not None
    assert redirected.get_header("Authorization") == "Bearer test-secret"


def test_0171_strips_authorization_for_same_origin_non_attachment_redirects() -> None:
    tool = _load_tool_module()
    request = urllib.request.Request(
        "https://github.com/user-attachments/assets/asset-id",
        headers={"Authorization": "Bearer test-secret"},
    )
    handler = tool._GitHubAttachmentRedirectHandler()

    redirected = handler.redirect_request(
        request,
        None,
        302,
        "Found",
        {},
        "https://github.com/settings/profile",
    )

    assert redirected is not None
    assert redirected.get_header("Authorization") is None


def test_0171_rejects_unapproved_hosts_and_non_https_attachment_urls() -> None:
    tool = _load_tool_module()

    for url in (
        "http://github.com/user-attachments/assets/asset-id",
        "https://github.com.evil.example/user-attachments/assets/asset-id",
        "https://attacker.example/attachment",
        "https://user:password@github.com/user-attachments/assets/asset-id",
        "https://github.com:8443/user-attachments/assets/asset-id",
    ):
        with pytest.raises(tool.AttachmentURLPolicyError):
            tool._parse_attachment_url(url)


def test_0171_rejects_unapproved_redirect_targets() -> None:
    tool = _load_tool_module()
    request = urllib.request.Request(
        "https://github.com/user-attachments/assets/asset-id",
        headers={"Authorization": "Bearer test-secret"},
    )
    handler = tool._GitHubAttachmentRedirectHandler()

    with pytest.raises(tool.AttachmentURLPolicyError):
        handler.redirect_request(
            request,
            None,
            302,
            "Found",
            {},
            "https://attacker.example/steal-token",
        )


def test_0171_fetches_referenced_attachments_to_dataset_with_fixture(tmp_path: Path) -> None:
    artifact_dir = tmp_path / "artifact"
    artifact_dir.mkdir()
    fixture = tmp_path / "fixture"
    fixture.mkdir()
    repository_root = tmp_path / "configured-repository"
    repository_root.mkdir()
    dataset = repository_root / ".var" / "server_datasets" / "github_artifacts"

    (artifact_dir / "artifact_bundle.json").write_text(
        json.dumps(
            {
                "repository": "newicody/projects",
                "origin_frame_id": "github-frame:newicody/projects/issues/42",
                "ticket_revision_id": "github-ticket-revision:0171demo",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (artifact_dir / "attachment_manifest.json").write_text(
        json.dumps(
            {
                "repository": "newicody/projects",
                "origin_frame_id": "github-frame:newicody/projects/issues/42",
                "ticket_revision_id": "github-ticket-revision:0171demo",
                "attachments": [
                    {"url": "https://github.com/user-attachments/assets/photo.jpg", "filename": "photo.jpg"},
                    {"url": "https://github.com/user-attachments/assets/notes.txt", "filename": "notes.txt"},
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (fixture / "photo.jpg").write_bytes(b"fake image\n")
    (fixture / "notes.txt").write_bytes(b"notes\n")
    config_root = _config_root(
        tmp_path,
        ".var/server_datasets/github_artifacts",
        repository_root=repository_root,
    )

    completed = subprocess.run(
        [
            sys.executable,
            str(TOOL),
            "--config-root",
            str(config_root),
            "--artifact-dir",
            str(artifact_dir),
            "--run-id",
            "run0171",
            "--artifact-id",
            "artifact0171",
            "--attachment-fixture-root",
            str(fixture),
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
    assert report["counts"]["reference_count"] == 2
    assert report["counts"]["fetched_count"] == 2
    assert report["counts"]["queued_count"] == 2
    assert str(report["vispy_event_path"]).startswith(str(dataset))
    assert (dataset / "raw" / "newicody__projects" / "run0171" / "artifact0171" / "attachments" / "photo.jpg").exists()
    assert (dataset / "raw" / "newicody__projects" / "run0171" / "artifact0171" / "attachments" / "notes.txt").exists()
    assert (dataset / "conversion_queue" / "run0171-artifact0171-attachments.jsonl").exists()
    assert (dataset / "vispy_events" / "run0171-artifact0171-attachments.json").exists()


def _reference_fixture(tmp_path: Path, *, attachment_bytes: bytes) -> tuple[Path, Path, Path]:
    artifact_dir = tmp_path / "artifact"
    artifact_dir.mkdir()
    fixture = tmp_path / "fixture"
    fixture.mkdir()
    repository_root = tmp_path / "configured-repository"
    repository_root.mkdir()
    (artifact_dir / "artifact_bundle.json").write_text(
        json.dumps({
            "repository": "newicody/projects",
            "origin_frame_id": "github-frame:newicody/projects/issues/42",
            "ticket_revision_id": "github-ticket-revision:0171demo",
        }) + "\n",
        encoding="utf-8",
    )
    (artifact_dir / "attachment_manifest.json").write_text(
        json.dumps({
            "repository": "newicody/projects",
            "origin_frame_id": "github-frame:newicody/projects/issues/42",
            "ticket_revision_id": "github-ticket-revision:0171demo",
            "attachments": [
                {"url": "https://github.com/user-attachments/assets/photo.jpg", "filename": "photo.jpg"},
            ],
        }) + "\n",
        encoding="utf-8",
    )
    (fixture / "photo.jpg").write_bytes(attachment_bytes)
    return artifact_dir, fixture, repository_root


def _run_reference_fetch(
    *, artifact_dir: Path, fixture: Path, config_root: Path, run_id: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(TOOL),
            "--config-root",
            str(config_root),
            "--artifact-dir",
            str(artifact_dir),
            "--run-id",
            run_id,
            "--artifact-id",
            "artifact0171",
            "--attachment-fixture-root",
            str(fixture),
            "--format",
            "json",
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


def test_0171_skips_attachment_kinds_outside_configured_allowlist(
    tmp_path: Path,
) -> None:
    artifact_dir, fixture, repository_root = _reference_fixture(
        tmp_path,
        attachment_bytes=b"image-bytes",
    )
    config_root = _config_root(
        tmp_path,
        ".var/server_datasets/github_artifacts",
        repository_root=repository_root,
        allowed_kinds="text",
    )

    completed = _run_reference_fetch(
        artifact_dir=artifact_dir,
        fixture=fixture,
        config_root=config_root,
        run_id="run0171-kind",
    )
    report = json.loads(completed.stdout)

    assert completed.returncode == 2
    assert report["status"] == "partial"
    assert report["counts"]["fetched_count"] == 0
    assert report["counts"]["queued_count"] == 0
    assert report["counts"]["skipped_count"] == 1
    assert report["counts"]["failed_count"] == 0
    assert report["records"][0]["status"] == "unsupported_kind"
    assert not (
        repository_root
        / ".var/server_datasets/github_artifacts/raw/newicody__projects/run0171-kind/artifact0171/attachments/photo.jpg"
    ).exists()


def test_0171_rejects_referenced_attachment_over_configured_byte_limit(
    tmp_path: Path,
) -> None:
    artifact_dir, fixture, repository_root = _reference_fixture(
        tmp_path,
        attachment_bytes=b"0123456789",
    )
    config_root = _config_root(
        tmp_path,
        ".var/server_datasets/github_artifacts",
        repository_root=repository_root,
        max_attachment_bytes=4,
    )

    completed = _run_reference_fetch(
        artifact_dir=artifact_dir,
        fixture=fixture,
        config_root=config_root,
        run_id="run0171-large",
    )
    report = json.loads(completed.stdout)

    assert completed.returncode == 2
    assert report["status"] == "partial"
    assert report["records"][0]["status"] == "too_large"
    assert report["counts"]["too_large_count"] == 1
    assert report["counts"]["failed_count"] == 1
    assert "max_attachment_bytes=4" in report["records"][0]["message"]
    assert report["counts"]["queued_count"] == 0
    assert not (
        repository_root
        / ".var/server_datasets/github_artifacts/raw/newicody__projects/run0171-large/artifact0171/attachments/photo.jpg"
    ).exists()


def test_0171_rejects_repository_outside_configured_allowlist(
    tmp_path: Path,
) -> None:
    artifact_dir, fixture, repository_root = _reference_fixture(
        tmp_path,
        attachment_bytes=b"image-bytes",
    )
    manifest_path = artifact_dir / "attachment_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["repository"] = "untrusted/source"
    manifest_path.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
    config_root = _config_root(
        tmp_path,
        ".var/server_datasets/github_artifacts",
        repository_root=repository_root,
    )

    completed = _run_reference_fetch(
        artifact_dir=artifact_dir,
        fixture=fixture,
        config_root=config_root,
        run_id="run0171-untrusted",
    )

    assert completed.returncode != 0
    assert "repository is not allowed" in completed.stderr
    assert not (
        repository_root
        / ".var/server_datasets/github_artifacts/raw/untrusted__source/run0171-untrusted/artifact0171/attachments/photo.jpg"
    ).exists()
