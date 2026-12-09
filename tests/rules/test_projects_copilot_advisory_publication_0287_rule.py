from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BUILDER = (
    ROOT
    / "templates/github/projects-repository/scripts/"
    "build_copilot_advisory_publication_preview.py"
)
RUNNER = (
    ROOT
    / "templates/github/projects-repository/scripts/"
    "project_copilot_advisory_from_run.py"
)
RUNBOOK = (
    ROOT
    / "templates/github/projects-repository/"
    "COPILOT_ADVISORY_PUBLICATION.md"
)
INSTALLATION = (
    ROOT / "templates/github/projects-repository/INSTALLATION.md"
)
WORKFLOW = (
    ROOT
    / "templates/github/projects-repository/.github/workflows/"
    "autodoc-controlled-research.yml"
)
REPORT = (
    ROOT
    / "PHASE0287_R7_R1_COPILOT_ADVISORY_PROJECTV2_"
    "PUBLICATION_REPORT.md"
)


def test_artifact_correlation_is_required():
    text = BUILDER.read_text(encoding="utf-8")
    for marker in (
        "request/advisory correlation mismatch",
        "request/manifest correlation mismatch",
        "authoritative request digest mismatch",
        "Copilot advisory digest mismatch",
        "advisory_is_authority",
        "operator_decision_required",
        "publication_gate_required",
    ):
        assert marker in text


def test_runner_reuses_controlled_projection_adapter():
    text = RUNNER.read_text(encoding="utf-8")
    assert "project_copilot_advisory_fields" in text
    assert "CopilotFieldProjectionCommand" in text
    assert "execute_copilot_field_projection" in text
    assert "AUTODOC_REMOTE_MUTATION_ALLOWED" in text
    assert "AUTODOC_PROJECT_PROJECTION_ALLOWED" in text
    assert "--confirm-plan-digest" in text
    assert "workflow_self_authorized" in text


def test_workflow_still_cannot_self_publish():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "Upload optional Copilot advisory" in text
    assert "project_copilot_advisory_from_run.py" not in text
    assert "project_copilot_advisory_fields.py" not in text


def test_installation_links_current_advisory_runbook_within_budget():
    text = INSTALLATION.read_text(encoding="utf-8")
    assert "COPILOT_ADVISORY_V2.md" in text
    assert "Version du guide : `0295-git-artifact-exchange`." in text
    assert len(text.splitlines()) < 380
    runbook = RUNBOOK.read_text(encoding="utf-8")
    assert "missipy.github.copilot_advisory.v2" in runbook
    assert "Le premier avis Copilot est un cadrage consultatif" in runbook
    assert "L'avis est consultatif et non autoritatif" in runbook


def test_report_explains_missing_visible_advisories():
    text = REPORT.read_text(encoding="utf-8")
    assert "artifact upload was already working" in text
    assert "field projection was not invoked" in text
