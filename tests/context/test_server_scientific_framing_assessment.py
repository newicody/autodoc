from __future__ import annotations

import pytest

from context.server_scientific_framing_assessment_0287 import (
    ServerScientificFramingAssessmentError,
    build_server_scientific_framing_assessment,
)
from contracts.server_component_state import ServerComponentStateSnapshot


def _snapshot(
    component_ref: str,
    *,
    availability: str = "available",
    freshness: str = "fresh",
    status: str = "complete",
    usage_statistics: dict[str, int | float] | None = None,
) -> ServerComponentStateSnapshot:
    return ServerComponentStateSnapshot(
        component_ref=f"component:{component_ref}",
        source_ref=f"component-state-source:{component_ref}",
        observed_at="2026-12-12T09:00:00Z",
        status=status,
        availability=availability,
        freshness=freshness,
        communication_status="connected",
        usage_statistics=usage_statistics or {},
        capabilities=(f"{component_ref}.observe",),
        available_data=(f"{component_ref}.state",),
        assessment=f"État observé de {component_ref}.",
        coherence_status="coherent",
    )


def test_assessment_preserves_component_availability_load_and_provenance():
    scheduler = _snapshot(
        "scheduler",
        usage_statistics={"queue_depth": 3, "events_dispatched": 12},
    )
    hardware = _snapshot(
        "linux-hardware",
        availability="constrained",
        freshness="stale",
        status="partial",
        usage_statistics={"memory.utilization_estimate": 76.5},
    )

    assessment = build_server_scientific_framing_assessment((scheduler, hardware))

    assert assessment["coherence_status"] == "partially_coherent"
    assert assessment["component_availability"] == {
        "component:scheduler": "available",
        "component:linux-hardware": "constrained",
    }
    assert assessment["component_usage_statistics"] == {
        "component:scheduler": {"queue_depth": 3, "events_dispatched": 12},
        "component:linux-hardware": {"memory.utilization_estimate": 76.5},
    }
    assert assessment["provenance"][1] == {
        "source_ref": "component-state-source:linux-hardware",
        "observed_at": "2026-12-12T09:00:00Z",
        "freshness": "stale",
    }
    assert any("fraîcheur stale" in item for item in assessment["constraints"])
    assert assessment["scheduler_capacity_inferred_from_hardware"] is False
    assert assessment["unknown_values_defaulted_to_zero"] is False


def test_assessment_rejects_duplicate_component_snapshots():
    snapshot = _snapshot("scheduler")

    with pytest.raises(ServerScientificFramingAssessmentError, match="unique"):
        build_server_scientific_framing_assessment((snapshot, snapshot))


def test_assessment_rejects_empty_snapshot_collection():
    with pytest.raises(ServerScientificFramingAssessmentError, match="at least one"):
        build_server_scientific_framing_assessment(())
