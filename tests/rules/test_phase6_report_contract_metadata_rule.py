from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "doc" / "history" / "reports" / "phase6"


def test_phase6_reports_declare_the_stable_review_metadata() -> None:
    required = (
        "code_rule_review:",
        "code_rule_update_required:",
        "code_rule_reason:",
        "live_path_status:",
        "live_path_uses_real_backend:",
        "external_dependencies_added:",
        "search_commands_bounded:",
    )
    reports = tuple(sorted(REPORTS.glob("PHASE6_*_TEST_REPORT.md")))

    assert reports
    for report in reports:
        content = report.read_text(encoding="utf-8")
        missing = tuple(field for field in required if field not in content)
        assert not missing, f"{report.name} is missing review metadata: {missing}"
