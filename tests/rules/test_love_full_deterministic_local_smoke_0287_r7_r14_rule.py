from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/love_full_deterministic_local_smoke_0287.py"
REPORT = ROOT / "PHASE0287_R7_R14_FULL_DETERMINISTIC_LOCAL_SMOKE_REPORT.md"


def test_r14_source_and_retained_phase_report_are_present() -> None:
    assert SOURCE.is_file()
    assert REPORT.is_file()
    report = REPORT.read_text(encoding="utf-8")
    assert "DOT remains source-only" in report


def test_smoke_composes_canonical_r7_r11_r12_r13_surfaces() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    for token in (
        "github_dual_artifact_run_assembly_0281",
        "correlated_research_work_package_0287",
        "apply_source_candidate_decision",
        "submit_native_love_collaboration_visit",
        "run_love_memory_evidence_liaison_synthesis",
        "plan_love_final_deliverable_publication",
        "verify_love_final_deliverable_publication_readback",
    ):
        assert token in text


def test_smoke_creates_no_parallel_runtime_or_network_client() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    forbidden = (
        "import requests",
        "import httpx",
        "import urllib",
        "import socket",
        "import subprocess",
        "class LaboratoryManager",
        "class MemoryManager",
        "class PublicationManager",
        "class Scheduler",
        "class Orchestrator",
        "QdrantClient(",
        "openvino.runtime",
    )
    for token in forbidden:
        assert token not in text


def test_smoke_requires_same_scheduler_operator_gate_and_closed_remote_boundary() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    for token in (
        "explicit_operator_gate_used",
        "same_scheduler_used",
        "remote_mutation_allowed",
        "remote_mutation_performed",
        "three_artifacts_assembled",
        "openvino_e5_384_reused",
    ):
        assert token in text


def test_phase_report_preserves_authority_boundaries_and_next_phase() -> None:
    text = REPORT.read_text(encoding="utf-8")
    assert "DOT remains source-only" in text
    assert "Code-rule review" in text
    assert "Scheduler: reused, not created or modified" in text
    assert "SQL: durable analysis and synthesis authority" in text
    assert "Qdrant: projection and recall only" in text
    assert "ProjectV2 mutation: not performed" in text
    for token in (
        "Scheduler: reused, not created or modified",
        "SQL: durable analysis and synthesis authority, exercised locally",
        "Qdrant: projection and recall only, exercised through injected ports",
        "GitHub Issue mutation: not performed",
        "0287-r7-r15",
    ):
        assert token in text
