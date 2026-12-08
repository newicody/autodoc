from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/correlated_research_work_package_0287.py"
REPORT = ROOT / "PHASE0287_R7_R7_CORRELATED_RESEARCH_WORK_PACKAGE_REPORT.md"


def test_work_package_reuses_existing_ingress_and_locks_boundaries() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    for marker in (
        'WORK_PACKAGE_SCHEMA = "missipy.research.correlated_work_package.v1"',
        'RUN_ASSEMBLY_SCHEMA = "missipy.github.dual_artifact_run_assembly.v1"',
        'INTAKE_SCHEMA = "missipy.github.dual_artifact_source_candidate_intake.v1"',
        'ATTACHMENT_MANIFEST_SCHEMA = "missipy.github_issue.attachment_manifest.v1"',
        "advisory_used_as_hint_only",
        "attachment_bytes_embedded",
        "local_path_exposed",
        "scheduler_route_created",
        "sql_write_performed",
        "qdrant_write_performed",
        "github_mutation_performed",
    ):
        assert marker in source

    assert "requests." not in source
    assert "urllib.request" not in source
    assert "subprocess" not in source
    assert "Scheduler(" not in source


def test_phase_report_records_work_package_contract_and_next_boundary() -> None:
    text = REPORT.read_text(encoding="utf-8")
    assert "Phase 0287-r7-r7 — correlated research work package" in text
    assert "missipy.research.correlated_work_package.v1" in text
    assert "never embeds attachment bytes" in text
    assert "Scheduler route" in text
    assert "GitHub mutation" in text
    assert "specialist/laboratory message contract" in text


def test_phase_evidence_declares_read_only_contract_status() -> None:
    report = REPORT.read_text(encoding="utf-8")
    for marker in (
        "code_rule_review: done",
        "code_rule_update_required: false",
        "live_path_status: contract_ready",
        "installation_update_required: false",
        "work-package builder    = pure/read-only",
        "Scheduler route         = not created in this phase",
        "SQL/Qdrant writes       = not performed",
        "GitHub mutation         = not performed",
    ):
        assert marker in report
