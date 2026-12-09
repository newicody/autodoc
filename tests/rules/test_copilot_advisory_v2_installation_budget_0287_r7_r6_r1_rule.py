from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
INSTALLATION = ROOT / "templates/github/projects-repository/INSTALLATION.md"
RUNBOOK = ROOT / "templates/github/projects-repository/COPILOT_ADVISORY_V2.md"
HISTORY = ROOT / "PHASE0287_R7_R6_R1_INSTALLATION_BUDGET_CORRECTION_REPORT.md"


def test_current_installation_guide_stays_within_the_locked_line_budget() -> None:
    text = INSTALLATION.read_text(encoding="utf-8")
    assert len(text.splitlines()) < 380
    assert "Version du guide : `0295-git-artifact-exchange`." in text
    assert "COPILOT_ADVISORY_V2.md" in text


def test_copilot_v2_runbook_remains_consultative_and_non_authoritative() -> None:
    text = RUNBOOK.read_text(encoding="utf-8")
    for marker in (
        "missipy.github.copilot_advisory.v2",
        "Le premier avis Copilot est un cadrage consultatif",
        "L'avis est consultatif et non autoritatif",
        "n'admet aucune tâche et ne lance pas le Scheduler",
        "copilot-initial.json",
        "copilot-refined.json",
    ):
        assert marker in text


def test_historical_r6_budget_split_remains_recorded_without_requiring_old_guide_content() -> None:
    text = HISTORY.read_text(encoding="utf-8")
    for marker in (
        "0287-r7-r6",
        "378 lignes",
        "INSTALLATION.md",
        "COPILOT_ADVISORY_V2.md",
        "les commandes détaillées sont déplacées",
    ):
        assert marker in text
