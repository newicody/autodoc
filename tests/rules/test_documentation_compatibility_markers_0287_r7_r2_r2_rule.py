from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CURRENT = ROOT / 'doc' / 'history' / 'legacy-root' / 'README_CURRENT.md'
INSTALLATION = ROOT / "templates/github/projects-repository/INSTALLATION.md"
REPORT = ROOT / "PHASE0287_R7_R2_R2_DOCUMENTATION_COMPATIBILITY_MARKERS_REPORT.md"


def test_current_installation_and_historical_compatibility_record_are_separate() -> None:
    installation = INSTALLATION.read_text(encoding="utf-8")
    report = REPORT.read_text(encoding="utf-8")

    assert "Version du guide : `0295-git-artifact-exchange`." in installation
    assert "COPILOT_ADVISORY_V2.md" in installation
    for marker in ("0287-r5-r1", "0287-r5", "0287-r5-r2-r2", "0287-r7-r2"):
        assert marker in report


def test_historical_chalouf_token_is_retired_not_scheduled() -> None:
    text = CURRENT.read_text(encoding="utf-8")

    assert "Chalouf as the final integrator scenario" in text
    assert "retired from the active roadmap" in text
    assert "### 0287-r7-r10 — generic operational closure" in text
    assert "### 0288" not in text


def test_correction_is_documentation_only() -> None:
    text = REPORT.read_text(encoding="utf-8")

    assert "runtime_change: false" in text
    assert "remote_mutation: false" in text
    assert "No external library was added" in text
