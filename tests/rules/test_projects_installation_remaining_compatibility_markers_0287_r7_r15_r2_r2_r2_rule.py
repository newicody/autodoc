from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
INSTALLATION = ROOT / "templates/github/projects-repository/INSTALLATION.md"
WORKFLOW = ROOT / "templates/github/projects-repository/.github/workflows/autodoc-controlled-research.yml"
REPORT = ROOT / "PHASE0287_R7_R15_R2_R2_R2_PROJECTS_INSTALLATION_REMAINING_COMPATIBILITY_MARKERS_FIX_REPORT.md"
ARCH = ROOT / "doc/history/architecture/PROJECTS_INSTALLATION_REMAINING_COMPATIBILITY_MARKERS_FIX_0287_R7_R15_R2_R2_R2.md"
DOT = ROOT / "doc/history/architecture/PROJECTS_INSTALLATION_REMAINING_COMPATIBILITY_MARKERS_FIX_0287_R7_R15_R2_R2_R2.dot"
CHANGELOG = ROOT / "doc/history/legacy-root/CHANGELOG_0287_R7_R15_R2_R2_R2_PROJECTS_INSTALLATION_REMAINING_COMPATIBILITY_MARKERS_FIX.md"
MANIFEST = ROOT / "doc/history/manifests/MANIFEST_0287_R7_R15_R2_R2_R2_PROJECTS_INSTALLATION_REMAINING_COMPATIBILITY_MARKERS_FIX.md"


def test_current_installation_retains_only_explicit_historical_markers() -> None:
    text = INSTALLATION.read_text(encoding="utf-8")
    assert "Version du guide : \`0295-git-artifact-exchange\`." in text
    assert "AUTODOC_COPILOT_ADVISORY_ENABLED=false" in text
    assert "il n'est pas lu par les workflows actuels" in text
    assert "Ne pas utiliser \`--delete\`" in text
    assert "0287-r5-r2-r2" not in text


def test_current_workflow_does_not_depend_on_retired_installation_switches() -> None:
    guide = INSTALLATION.read_text(encoding="utf-8")
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert 'AUTODOC_COPILOT_REQUIRED_RESOLVED: "true"' in workflow
    assert "AUTODOC_COPILOT_ADVISORY_ENABLED" not in workflow
    assert "AUTODOC_COPILOT_ADVISORY_ENABLED=true" not in guide
    assert "--confirm-plan-digest '<PLAN_DIGEST>'" not in guide
    assert "--confirm-plan-digest ''" not in guide


def test_remaining_markers_fix_deliverables_exist() -> None:
    for path in (REPORT, ARCH, DOT, CHANGELOG, MANIFEST):
        assert path.is_file(), path
    assert not DOT.with_suffix(".svg").exists()
    report = REPORT.read_text(encoding="utf-8")
    for marker in (
        "code_rule_review: done",
        "code_rule_update_required: false",
        "live_path_status: n/a",
        "external_dependencies_added: false",
        "scheduler_modified: false",
        "network_added: false",
    ):
        assert marker in report
