from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "templates/github/scripts/run_autodoc_copilot_advisory.py"
REPORT = ROOT / "PHASE0287_R7_R2_COPILOT_FIRST_OPINION_ADVISORY_V2_REPORT.md"
ARCH = ROOT / "doc/history/architecture/COPILOT_FIRST_OPINION_ADVISORY_V2_0287_R7_R2.md"


def test_public_meaning_is_versioned_at_the_top_level() -> None:
    text = SCRIPT.read_text(encoding="utf-8")

    assert '"schema": "missipy.github.copilot_advisory.v2"' in text
    assert "parsed = extract_first_opinion(process.stdout)" in text
    assert "def extract_advisory" in text
    assert "def extract_first_opinion" in text
    assert "def _first_opinion_prompt" in text
    assert '("autodoc_dispatch", "context")' in text
    assert "copilot_first_opinion.v1" not in text
    assert '"first_opinion"' not in text


def test_v2_contains_declared_analysis_fields_and_validates_criteria() -> None:
    text = SCRIPT.read_text(encoding="utf-8")

    for marker in (
        '"concrete_objective": parsed["concrete_objective"]',
        '"expected_result": parsed["expected_result"]',
        '"provided_constraints": list(parsed["provided_constraints"])',
        '"success_criteria": list(parsed["success_criteria"])',
        '"scientific_representations": list(parsed["scientific_representations"])',
        '"data_requirements": list(parsed["data_requirements"])',
        '"analysis_requirements": list(parsed["analysis_requirements"])',
        '"visualization_requirements": list(parsed["visualization_requirements"])',
        '"evidence_requirements": list(parsed["evidence_requirements"])',
        '"report_outline": list(parsed["report_outline"])',
        "actual != expected",
        "if not normalized[key]",
    ):
        assert marker in text

    payload_section = text.split('payload = {', maxsplit=1)[1]
    payload_section = payload_section.split('except (', maxsplit=1)[0]
    for old_key in (
        '"summary": parsed',
        '"suggested_route": parsed',
        '"assumptions": list',
        '"questions": list',
        '"risks": list',
        '"confidence": parsed',
    ):
        assert old_key not in payload_section


def test_existing_copilot_safety_boundary_is_preserved() -> None:
    text = SCRIPT.read_text(encoding="utf-8")

    for marker in (
        '"--output-format=json"',
        '"--stream=off"',
        '"--deny-tool=read"',
        '"--deny-tool=write"',
        '"--deny-tool=shell"',
        '"--deny-tool=url"',
        '"--deny-tool=memory"',
        '"usable_as_authority": False',
    ):
        assert marker in text


def test_phase_records_code_rule_and_transition_status() -> None:
    report = REPORT.read_text(encoding="utf-8")
    architecture = ARCH.read_text(encoding="utf-8")

    assert "code_rule_review: done" in report
    assert "code_rule_update_required: false" in report
    assert "live_path_status: transition" in report
    assert "No external library was added" in report
    assert "v2 only" in architecture


def test_projects_installation_guide_matches_current_bundle_contract() -> None:
    guide = (ROOT / "templates/github/projects-repository/INSTALLATION.md").read_text(encoding="utf-8")
    bundle_installer = (ROOT / "tools/install_github_projects_bundle.py").read_text(encoding="utf-8")
    project_installer = (ROOT / "tools/install_github_projectv2.py").read_text(encoding="utf-8")
    runbook = (ROOT / "templates/github/projects-repository/COPILOT_ADVISORY_V2.md").read_text(encoding="utf-8")

    assert "Version du guide : `0295-git-artifact-exchange`." in guide
    assert "Deux installations indépendantes" in guide
    assert "tools/install_github_projects_bundle.py" in guide
    assert "tools/install_github_projectv2.py" in guide
    assert "AUTODOC_BUNDLE_INSTALL_TOKEN" in guide
    assert "AUTODOC_PROJECT_TOKEN" in guide
    assert "INSTALLER <digest>" in guide
    assert "Ne pas créer `AUTODOC_COPILOT_TOKEN`" in guide
    assert "Ne pas utiliser `--delete`" in guide
    assert "Taper INSTALLER" in bundle_installer
    assert "Taper INSTALLER {digest}" in project_installer
    assert "missipy.github.copilot_advisory.v2" in runbook
    assert "avis est consultatif et non autoritatif" in runbook

def test_roadmap_ends_with_generic_operational_closure() -> None:
    roadmap = (ROOT / 'doc' / 'history' / 'legacy-root' / 'README_CURRENT.md').read_text(encoding="utf-8")

    assert "### 0287-r7-r2 — Copilot first-opinion advisory v2" in roadmap
    assert "### 0287-r7-r10 — generic operational closure" in roadmap
    normalized = " ".join(roadmap.split())
    assert "No Chalouf or other product-specific phase follows" in normalized
    assert "### 0288" not in roadmap
    assert "Chalouf integrator" not in roadmap
