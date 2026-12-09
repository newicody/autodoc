from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
INSTALLATION = ROOT / "templates/github/projects-repository/INSTALLATION.md"
WORKFLOW = ROOT / "templates/github/projects-repository/.github/workflows/autodoc-controlled-research.yml"
BUNDLE_INSTALLER = ROOT / "tools/install_github_projects_bundle.py"
PROJECT_INSTALLER = ROOT / "tools/install_github_projectv2.py"


def test_installation_respects_current_bundle_version_and_scope() -> None:
    text = INSTALLATION.read_text(encoding="utf-8")
    assert len(text.splitlines()) < 380
    for marker in (
        "Version du guide : `0295-git-artifact-exchange`.",
        "Deux installations indépendantes",
        "tools/install_github_projects_bundle.py",
        "tools/install_github_projectv2.py",
        "AUTODOC_BUNDLE_INSTALL_TOKEN",
        "AUTODOC_PROJECT_TOKEN",
        "AUTODOC_EXCHANGE_GIT_TOKEN",
        "AUTODOC_ISSUE_COMMENT_TOKEN",
        "INSTALLER <digest>",
        "Ne pas créer `AUTODOC_COPILOT_TOKEN`",
        "Ne pas utiliser `--delete`",
    ):
        assert marker in text


def test_installers_require_their_own_explicit_confirmation() -> None:
    bundle = BUNDLE_INSTALLER.read_text(encoding="utf-8")
    project = PROJECT_INSTALLER.read_text(encoding="utf-8")
    guide = INSTALLATION.read_text(encoding="utf-8")

    assert "--dry-run" in bundle
    assert "--replace-different" in bundle
    assert "Taper INSTALLER" in bundle
    assert "--confirm-plan-digest" in project
    assert "Taper INSTALLER {digest}" in project
    assert "INSTALLER <digest>" in guide
    assert "--confirm-plan-digest '<PLAN_DIGEST>'" not in guide
    assert "--confirm-plan-digest ''" not in guide


def test_copilot_workflow_uses_scoped_permissions_and_pinned_cli() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")
    guide = INSTALLATION.read_text(encoding="utf-8")

    assert "copilot-requests: write" in workflow
    assert 'AUTODOC_COPILOT_REQUIRED_RESOLVED: "true"' in workflow
    assert "AUTODOC_COPILOT_REQUIRED: ${{ env.AUTODOC_COPILOT_REQUIRED_RESOLVED }}" in workflow
    assert "AUTODOC_COPILOT_CLI_VERSION" in workflow
    assert "Ne pas créer `AUTODOC_COPILOT_TOKEN`" in guide
    assert "AUTODOC_COPILOT_ADVISORY_ENABLED=false" in guide
    assert "il n'est pas lu par les workflows actuels" in guide
    assert "AUTODOC_COPILOT_ADVISORY_ENABLED=true" not in guide


def test_current_readiness_and_drift_tools_are_documented() -> None:
    guide = INSTALLATION.read_text(encoding="utf-8")
    for marker in (
        "scripts/check_projects_bundle_readiness.py",
        "scripts/audit_projects_bundle_drift.py",
        "scripts/reconcile_projectv2_configuration.py",
        "Le réconciliateur recalcule le plan",
        "ne touche jamais",
        "Les fichiers différents nécessitent",
    ):
        assert marker in guide


def test_deliverables_and_code_rule_review_exist() -> None:
    report = ROOT / "PHASE0287_R7_R15_R2_R2_R1_PROJECTS_INSTALLATION_BUDGET_COMPATIBILITY_FIX_REPORT.md"
    arch = ROOT / "doc/history/architecture/PROJECTS_INSTALLATION_BUDGET_COMPATIBILITY_FIX_0287_R7_R15_R2_R2_R1.md"
    dot = ROOT / "doc/history/architecture/PROJECTS_INSTALLATION_BUDGET_COMPATIBILITY_FIX_0287_R7_R15_R2_R2_R1.dot"
    changelog = ROOT / "doc/history/legacy-root/CHANGELOG_0287_R7_R15_R2_R2_R1_PROJECTS_INSTALLATION_BUDGET_COMPATIBILITY_FIX.md"
    manifest = ROOT / "doc/history/manifests/MANIFEST_0287_R7_R15_R2_R2_R1_PROJECTS_INSTALLATION_BUDGET_COMPATIBILITY_FIX.md"

    for path in (report, arch, dot, changelog, manifest):
        assert path.is_file(), path
    assert not dot.with_suffix(".svg").exists()
    text = report.read_text(encoding="utf-8")
    for marker in (
        "code_rule_review: done",
        "code_rule_update_required: false",
        "live_path_status: transition",
        "external_dependencies_added: false",
        "scheduler_modified: false",
        "network_added: false",
        "github_api_added: false",
    ):
        assert marker in text
