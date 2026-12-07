from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from contracts.cell import CELL_STATE_SCHEMA, CellState


def _state() -> CellState:
    return CellState(
        cell_id="cell:inference-1",
        component_id="component:openvino",
        activity_type="embedding",
        observed_at="2026-11-30T12:00:00Z",
        activity={"model": "multilingual-e5-small", "phase": "encoding"},
        load={"active_jobs": 2, "queue_depth": 1},
        capabilities=("embedding", "batching"),
        needs=("memory:shared",),
        interactions=({"kind": "request", "target": "component:postgres"},),
        freshness={"age_seconds": 0.4, "status": "fresh"},
        provenance={"source": "openvino-runtime", "sequence": 42},
        task_id="task-42",
        source_class="inference",
    )


def test_cell_state_schema_and_round_trip() -> None:
    state = _state()
    assert state.schema == CELL_STATE_SCHEMA
    assert CellState.from_mapping(state.to_json_dict()) == state
    assert CellState.from_payload(state.to_json_dict()) == state
    assert state.to_json_line().endswith("\n")


def test_cell_state_copies_and_freezes_top_level_load_mapping() -> None:
    source = {"active_jobs": 2}
    state = CellState(
        cell_id="cell:1",
        component_id="component:a",
        activity_type="research",
        observed_at="2026-11-30T12:00:00Z",
        activity={},
        load=source,
    )
    source["active_jobs"] = 99
    assert state.load["active_jobs"] == 2
    with pytest.raises(TypeError):
        state.load["active_jobs"] = 3  # type: ignore[index]


def test_cell_state_recursively_freezes_nested_json_values_and_thaws_exports() -> None:
    source = {
        "nested": {
            "items": [{"value": 1}],
        },
    }
    interactions = ({"kind": "request", "details": {"targets": ["component:a"]}},)
    state = CellState(
        cell_id="cell:nested",
        component_id="component:a",
        activity_type="research",
        observed_at="2026-11-30T12:00:00Z",
        activity=source,
        load={},
        interactions=interactions,
    )

    source["nested"]["items"][0]["value"] = 99
    source["nested"]["items"].append({"value": 100})
    assert state.activity["nested"]["items"][0]["value"] == 1
    assert len(state.activity["nested"]["items"]) == 1

    with pytest.raises(TypeError, match="immutable"):
        state.activity["nested"]["items"][0]["value"] = 2
    with pytest.raises(TypeError, match="immutable"):
        state.activity["nested"]["items"].append({"value": 3})
    with pytest.raises(TypeError, match="immutable"):
        state.interactions[0]["details"]["targets"].append("component:b")

    exported = state.to_json_dict()
    exported["activity"]["nested"]["items"][0]["value"] = 7
    exported["interactions"][0]["details"]["targets"].append("component:c")
    assert state.activity["nested"]["items"][0]["value"] == 1
    assert state.interactions[0]["details"]["targets"] == ["component:a"]
    assert CellState.from_mapping(exported) != state


def test_cell_state_rejects_unknown_schema_and_non_finite_values() -> None:
    payload = _state().to_json_dict()
    payload["schema"] = "missipy.cell_state.v2"
    with pytest.raises(ValueError, match="unsupported cell state schema"):
        CellState.from_mapping(payload)

    with pytest.raises(ValueError, match="JSON-compatible finite values"):
        CellState(
            cell_id="cell:1",
            component_id="component:a",
            activity_type="research",
            observed_at="2026-11-30T12:00:00Z",
            activity={},
            load={"utilization": float("nan")},
        )


def test_cell_state_keeps_unknown_load_values_absent() -> None:
    state = CellState(
        cell_id="cell:1",
        component_id="component:a",
        activity_type="idle",
        observed_at="2026-11-30T12:00:00Z",
        activity={},
        load={},
    )
    assert state.load == {}
