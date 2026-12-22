from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from context.server_scientific_framing_assessment_0287 import ASSESSMENT_SCHEMA
from contracts.copilot_scientific_framing import (
    SERVER_RESPONSE_SCHEMA,
    validate_initial_advisory,
)
from contracts.git_artifact_exchange import build_git_exchange_artifact
from tools import publish_git_exchange_server_response as publisher
from tools.publish_git_exchange_server_response import _build_server_response


def _handshake():
    request = {"artifact_ref": "github-request:42"}
    advisory = {
        "schema": "missipy.github.copilot_advisory.v2",
        "artifact_ref": "github-advisory:42",
        "request_artifact_ref": "github-request:42",
        "concrete_objective": "Produire une analyse scientifique.",
        "expected_result": "Un rapport complet.",
        "provided_constraints": ["Ne pas inventer de données."],
        "success_criteria": ["Résultats sourcés."],
        "scientific_representations": ["tableaux"],
        "data_requirements": ["mesures horodatées"],
        "analysis_requirements": ["comparaison"],
        "visualization_requirements": ["courbes"],
        "evidence_requirements": ["provenance"],
        "report_outline": ["Méthode", "Résultats"],
        "trusted": False,
        "usable_as_authority": False,
    }
    return validate_initial_advisory(request, advisory)


def _assessment():
    return {
        "schema": ASSESSMENT_SCHEMA,
        "coherence_status": "partially_coherent",
        "assessment": "État partiellement cohérent.",
        "supported_representations": ["tableaux"],
        "unsupported_representations": [],
        "available_data": ["memory.used"],
        "missing_data": ["cpu.utilization"],
        "verified_capabilities": ["hardware.memory_observation"],
        "constraints": ["component:linux-hardware: fraîcheur stale"],
        "report_outline": ["État", "Limites"],
        "provenance": [{
            "source_ref": "component-state-source:linux-hardware",
            "observed_at": "2026-12-12T09:00:00Z",
            "freshness": "stale",
        }],
        "component_observations": [{
            "component_ref": "component:linux-hardware",
            "usage_statistics": {"memory.used": 1024},
        }],
        "component_availability": {"component:linux-hardware": "constrained"},
        "component_communication_status": {"component:linux-hardware": "connected"},
        "component_reservations": {"component:linux-hardware": []},
        "component_interfaces": {"component:linux-hardware": ["linux.sysfs"]},
        "component_usage_statistics": {
            "component:linux-hardware": {"memory.used": 1024},
        },
        "observed_at": "2026-12-12T09:00:01Z",
        "scheduler_capacity_inferred_from_hardware": False,
        "unknown_values_defaulted_to_zero": False,
    }


def test_response_envelope_preserves_component_details_and_assessment_schema():
    assessment = _assessment()

    response = _build_server_response(_handshake(), assessment)

    assert response["schema"] == SERVER_RESPONSE_SCHEMA
    assert response["assessment_schema"] == ASSESSMENT_SCHEMA
    for field in (
        "component_observations",
        "component_availability",
        "component_communication_status",
        "component_reservations",
        "component_interfaces",
        "component_usage_statistics",
        "observed_at",
        "scheduler_capacity_inferred_from_hardware",
        "unknown_values_defaulted_to_zero",
    ):
        assert response[field] == assessment[field]
    assert assessment["schema"] == ASSESSMENT_SCHEMA
    assert response["execution_authorized"] is False
    assert response["recursive_clarification_allowed"] is False


def test_response_envelope_rejects_an_unexpected_assessment_schema():
    assessment = _assessment()
    assessment["schema"] = "missipy.other.schema.v1"

    with pytest.raises(ValueError, match="unexpected scientific framing assessment schema"):
        _build_server_response(_handshake(), assessment)


def test_response_envelope_rejects_missing_required_assessment_fields():
    assessment = _assessment()
    del assessment["provenance"]

    with pytest.raises(ValueError, match="provenance"):
        _build_server_response(_handshake(), assessment)


def test_main_publishes_snapshot_derived_details_in_server_artifact(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    advisory = {
        "schema": "missipy.github.copilot_advisory.v2",
        "artifact_ref": "github-advisory:42",
        "request_artifact_ref": "github-request:42",
        "concrete_objective": "Produire une analyse scientifique.",
        "expected_result": "Un rapport complet.",
        "provided_constraints": ["Ne pas inventer de données."],
        "success_criteria": ["Résultats sourcés."],
        "scientific_representations": ["tableaux"],
        "data_requirements": ["mesures horodatées"],
        "analysis_requirements": ["comparaison"],
        "visualization_requirements": ["courbes"],
        "evidence_requirements": ["provenance"],
        "report_outline": ["Méthode", "Résultats"],
        "trusted": False,
        "usable_as_authority": False,
    }
    initial = build_git_exchange_artifact(
        repository="newicody/projects",
        issue_number=42,
        cycle_ordinal=1,
        role="copilot_initial",
        payload=advisory,
        created_at="2026-12-12T09:00:00Z",
    ).to_mapping()
    snapshot = {
        "component_ref": "component:linux-hardware",
        "source_ref": "component-state-source:linux-hardware",
        "observed_at": "2026-12-12T09:00:00Z",
        "status": "partial",
        "availability": "constrained",
        "freshness": "stale",
        "communication_status": "connected",
        "capabilities": ["hardware.memory_observation"],
        "interfaces": ["linux.sysfs"],
        "usage_statistics": {"memory.used": 1024},
        "available_data": ["memory.used"],
        "missing_data": ["cpu.utilization"],
        "constraints": ["CPU measurement unavailable"],
        "assessment": "État matériel partiel.",
        "coherence_status": "partially_coherent",
        "errors": ["CPU measurement unavailable"],
    }
    snapshots_path = tmp_path / "snapshots.json"
    snapshots_path.write_text(json.dumps([snapshot]), encoding="utf-8")
    published = {}

    def fake_run(command, **kwargs):
        if "fetch_git_exchange_artifact.py" in command[1]:
            output = Path(command[command.index("--output") + 1])
            output.write_text(json.dumps(initial), encoding="utf-8")
        elif "publish_git_exchange_artifact.py" in command[1]:
            payload_path = Path(command[command.index("--payload") + 1])
            published.update(json.loads(payload_path.read_text(encoding="utf-8")))
            assert command[command.index("--role") + 1] == "server_response"
        else:
            raise AssertionError(f"unexpected subprocess: {command}")
        return subprocess.CompletedProcess(command, 0, "published", "")

    monkeypatch.setattr(publisher.subprocess, "run", fake_run)

    result = publisher.main([
        "--repository", "newicody/projects",
        "--branch", "main",
        "--issue-number", "42",
        "--cycle-ordinal", "1",
        "--component-snapshots", str(snapshots_path),
        "--work-dir", str(tmp_path / "work"),
    ])

    assert result == 0
    assert capsys.readouterr().out == "published"
    assert published["schema"] == SERVER_RESPONSE_SCHEMA
    assert published["assessment_schema"] == ASSESSMENT_SCHEMA
    assert published["component_availability"] == {
        "component:linux-hardware": "constrained",
    }
    assert published["component_usage_statistics"] == {
        "component:linux-hardware": {"memory.used": 1024},
    }
    assert published["missing_data"] == ["cpu.utilization"]
    assert published["provenance"][0]["freshness"] == "stale"
    assert "CPU measurement unavailable" in published["constraints"]
    assert published["execution_authorized"] is False
    assert published["recursive_clarification_allowed"] is False
