from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def test_cell_lens_specialist_memory_flow_rule_is_explicit_and_documented() -> None:
    rule = _read(
        "doc/history/code-rules/0299_cell_lens_specialist_memory_flow_rule.md"
    )
    transport = _read("src/context/cell_transport_event.py")
    bridge = _read("src/context/event_bus_cell_lens_live_bridge_0284.py")
    adapter = _read("src/context/love_openvino_e5_async_query_adapter_0287.py")
    client = _read("src/context/specialist_memory_qdrant_cell_client.py")
    viewer = _read("tools/visualize_cell_population_vispy.py")
    architecture = _read("doc/architecture/DATA_INFERENCE_OBSERVABILITY.md")

    for token in (
        "query_ref",
        "correlation_id",
        "memory_space_access",
        "authorization_context_for(profile)",
        "point_metadata_for(profile)",
        "DataHandle",
        "memfd",
        "texte brut",
        "vecteur brut",
        "URI",
        "hash",
    ):
        assert token in rule

    for token in (
        "data_handle_content_schemas",
        "data_handle_zones",
        "data_handle_storages",
        "memory_scope",
        "embedding_space_ref",
        "query_ref",
    ):
        assert token in transport

    for token in (
        "handle.content_schema",
        "handle.zone",
        "handle.storage",
    ):
        assert token in bridge
    assert "memory_space_access" not in bridge

    for token in (
        "_validated_memory_observation_metadata",
        "memory_space.point_metadata_for(profile)",
        "SpecialistMemorySpace",
        "SpecialistE5Profile",
        "query_ref",
    ):
        assert token in adapter

    for token in (
        "data_operation",
        "memory_type",
        "query_ref",
        "memory_space_access",
    ):
        assert token in client

    for token in (
        "_memory_observation_lines",
        "_transport_event_tooltip",
        "PERSONNEL",
        "ESPACE VECTORIEL",
    ):
        assert token in viewer

    assert "Le texte d'entrée ne traverse pas encore" in architecture
    assert "vecteur float32 E5 est effectivement placé" in architecture
