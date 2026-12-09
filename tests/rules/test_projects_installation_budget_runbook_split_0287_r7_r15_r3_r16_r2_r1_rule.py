from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "templates/github/projects-repository"
INSTALLATION = BUNDLE / "INSTALLATION.md"
RUNBOOK = BUNDLE / "PROJECTS_BUNDLE_DRIFT_AUDIT.md"
MANIFEST = BUNDLE / "projects_bundle_manifest.json"


def test_installation_is_the_current_0295_two_script_runbook() -> None:
    text = INSTALLATION.read_text(encoding="utf-8")
    assert len(text.splitlines()) < 380
    for marker in (
        "Version du guide : \`0295-git-artifact-exchange\`.",
        "Deux installations indépendantes",
        "tools/install_github_projects_bundle.py",
        "tools/install_github_projectv2.py",
        "AUTODOC_BUNDLE_INSTALL_TOKEN",
        "AUTODOC_PROJECT_TOKEN",
        "Taper INSTALLER {digest}",
        "INSTALLER <digest>",
        "AUTODOC_ISSUE_COMMENT_TOKEN",
        "Ne pas utiliser \`--delete\`",
    ):
        assert marker in text


def test_detailed_drift_audit_stays_in_managed_read_only_runbook() -> None:
    text = RUNBOOK.read_text(encoding="utf-8")
    for marker in (
        "projects_bundle_manifest.json",
        "audit_projects_bundle_drift.py",
        "copy_candidates",
        "safe_delete_candidates",
        "unknown_extra_files",
        "mutation_performed = false",
        "remote_access_performed = false",
        "rsync_delete_allowed = false",
    ):
        assert marker in text
    assert MANIFEST.is_file()
