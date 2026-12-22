from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from tools import install_github_projects_bundle as installer


class FakeTransport:
    def __init__(self, remote=None):
        self.remote = dict(remote or {})
        self.writes = []

    def get(self, repository, path):
        return self.remote.get(path)

    def put(self, repository, path, content, sha, message):
        self.writes.append((repository, path, content, sha, message))
        new_sha = f"blob-{len(self.writes)}"
        self.remote[path] = (content.decode("utf-8"), new_sha)
        return f"commit-{len(self.writes)}"


def test_load_manifest_reads_active_paths_and_retired_paths():
    root = Path(__file__).resolve().parents[2]
    bundle = root / "templates" / "github" / "projects-repository"
    repository, entries, retired = installer.load_manifest(
        bundle / "projects_bundle_manifest.json"
    )

    assert repository == "newicody/projects"
    assert entries
    assert any(item.destination_path == ".github/workflows/autodoc-controlled-research.yml" for item in entries)
    assert ".github/ISSUE_TEMPLATE/transversal-event.yml" in retired


def test_load_manifest_rejects_duplicate_destination(tmp_path):
    manifest = {
        "schema": installer._SCHEMA,
        "destination_repository": "owner/repo",
        "entries": [
            {"state": "active", "source_path": "a.txt", "destination_path": "same.txt"},
            {"state": "active", "source_path": "b.txt", "destination_path": "same.txt"},
        ],
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(installer.BundleInstallError, match="duplicate destination"):
        installer.load_manifest(path)


def test_build_plan_classifies_create_unchanged_and_conflict(tmp_path):
    (tmp_path / "new.txt").write_text("new", encoding="utf-8")
    (tmp_path / "same.txt").write_text("same", encoding="utf-8")
    (tmp_path / "changed.txt").write_text("source", encoding="utf-8")
    entries = (
        installer.Entry("new.txt", "new.txt", "file"),
        installer.Entry("same.txt", "same.txt", "file"),
        installer.Entry("changed.txt", "changed.txt", "file"),
    )
    remote = {
        "same.txt": ("same", "sha-same"),
        "changed.txt": ("local edit", "sha-changed"),
    }

    plan = installer.build_plan(
        source_root=tmp_path,
        entries=entries,
        repository="owner/repo",
        transport=FakeTransport(remote),
    )

    assert [item.status for item in plan] == ["create", "unchanged", "conflict"]
    assert plan[0].source_digest == hashlib.sha256(b"new").hexdigest()


def test_apply_plan_skips_unchanged_and_refuses_conflicts_by_default(tmp_path):
    (tmp_path / "same.txt").write_text("same", encoding="utf-8")
    (tmp_path / "changed.txt").write_text("source", encoding="utf-8")
    transport = FakeTransport({
        "same.txt": ("same", "sha-same"),
        "changed.txt": ("local edit", "sha-changed"),
    })
    plan = installer.build_plan(
        source_root=tmp_path,
        entries=(
            installer.Entry("same.txt", "same.txt", "file"),
            installer.Entry("changed.txt", "changed.txt", "file"),
        ),
        repository="owner/repo",
        transport=transport,
    )

    with pytest.raises(installer.BundleInstallError, match="existing files differ"):
        installer.apply_plan(plan=plan, repository="owner/repo", transport=transport)
    assert transport.writes == []


def test_apply_plan_replaces_only_after_explicit_permission(tmp_path):
    (tmp_path / "changed.txt").write_text("source", encoding="utf-8")
    transport = FakeTransport({"changed.txt": ("local edit", "sha-changed")})
    plan = installer.build_plan(
        source_root=tmp_path,
        entries=(installer.Entry("changed.txt", "changed.txt", "file"),),
        repository="owner/repo",
        transport=transport,
    )

    commits = installer.apply_plan(
        plan=plan,
        repository="owner/repo",
        transport=transport,
        replace_different=True,
    )

    assert commits == ("commit-1",)
    assert transport.writes[0][3] == "sha-changed"
    assert transport.remote["changed.txt"][0] == "source"
