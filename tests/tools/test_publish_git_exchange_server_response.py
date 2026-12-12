from __future__ import annotations

import pytest

from contracts.copilot_scientific_framing import (
    SERVER_RESPONSE_SCHEMA,
    validate_initial_advisory,
)
from context.server_scientific_framing_assessment_0287 import ASSESSMENT_SCHEMA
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
