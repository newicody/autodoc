from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def test_sdf_e5_passage_mapping_matches_runtime_contracts() -> None:
    mapping = _read(
        "doc/history/architecture/SDF_E5_PASSAGE_SOURCE_MAPPING_0306.md"
    )
    semantic_memory = _read("doc/architecture/SPECIALIST_SEMANTIC_MEMORY.md")
    sdf_component = _read(
        "src/context/sdf_research_specialist_component_0301.py"
    )
    scheduler_service = _read(
        "src/context/autonomous_scheduler_openrc_service_0289.py"
    )
    sdf_contracts = _read("src/contracts/sdf_specialist.py")
    task_contracts = _read("src/context/specialist_multitask_model_0287.py")
    e5_client = _read("src/context/specialist_e5_cell_client.py")
    qdrant_client = _read(
        "src/context/specialist_memory_qdrant_cell_client.py"
    )

    for profile in (
        "concepts",
        "methods",
        "evidence",
        "experiences",
        "problems",
        "evaluation",
    ):
        assert f"`{profile}`" in mapping
        assert profile in semantic_memory

    for token in (
        "parsed_request.objective",
        "success_criteria",
        "constraints",
        "context_level",
        "SDFConsultation.method_ref",
        "SDFMetricScore.evidence_refs",
        "SDFCandidateAssessment.evidence_refs",
        "SDFConsultation.evidence_refs",
        "SDFCandidateAssessment.summary",
        "SDFMetricScore",
        "SpecialistTaskResult",
        "human_representation",
        "machine_payload",
        "provenance_refs",
        "sdf_gateway_not_composed",
        "runtime_identity",
        "embed_specialist_memory_text()",
        "SpecialistMemoryQdrantCellClient.project()",
        "128 tokens",
        "256 KiB",
        "hint Copilot",
    ):
        assert token in mapping

    for token in (
        "class SDFMetricScore",
        "dimension_ref",
        "confidence",
        "assessor_ref",
        "method_ref",
        "evidence_refs",
        "class SDFCandidateAssessment",
        "class SDFConsultation",
    ):
        assert token in sdf_contracts

    for token in (
        "class SpecialistTaskRequest",
        "objective",
        "constraints",
        "success_criteria",
        "class SpecialistTaskResult",
        "human_representation",
        "machine_payload",
        "artifact_refs",
        "provenance_refs",
    ):
        assert token in task_contracts

    assert "async def embed_specialist_memory_text(" in sdf_component
    assert "return await self._e5_client.embed_text(" in sdf_component
    assert "blocked_reason = (" in sdf_component
    assert '"sdf_gateway_not_composed"' in sdf_component
    assert sdf_component.count("embed_specialist_memory_text(") == 3
    assert "persist_and_embed_problem_memory_passage(" in sdf_component
    for token in (
        '"embedding_state": "completed"',
        '"embedding_request_ref": embedding.request_ref',
        '"max_sequence_length": profile.embedding_space.max_sequence_length',
    ):
        assert token in sdf_component
    assert '"sdf.problem_memory_passage"' in sdf_component or (
        '"problem_memory_passage"' in sdf_component
    )
    assert "SpecialistMemoryQdrantCellClient" in sdf_component
    assert "SpecialistMemoryQdrantComponent" not in sdf_component
    assert "VECTOR_PROJECTION_METADATA_SCHEMA" in sdf_component
    assert "VectorProjectionMetadata(" in sdf_component
    assert "self._qdrant_client.project(" in sdf_component
    assert "self._qdrant_client.recall(" in sdf_component
    assert "recall_specialist_memory_passages(" in sdf_component
    assert '"context.vector_projection.put"' in sdf_component
    assert '"context.vector_projection.get"' in sdf_component
    assert 'sql_context_ref=f"sql:{passage_ref}"' in sdf_component
    assert "qdrant_memory_enabled" in sdf_component
    assert "qdrant.physical_collection" in scheduler_service
    assert "qdrant.collection_alias if qdrant.named_vectors_enabled" not in (
        scheduler_service
    )
    assert 'source_suffix = source_ref.removeprefix("sdf-memory-passage:")' in (
        sdf_component
    )
    passage_object_definition = sdf_component.split(
        "passage_object = ContextAuthorityObject(", 1
    )[1].split("object_write =", 1)[0]
    assert '"context_ref": context_ref' not in passage_object_definition
    assert '"revision_ref": revision_ref' not in passage_object_definition
    assert '"projection_ref": projection_ref' not in passage_object_definition

    for token in (
        "E5Text(role=role, content=text).prefixed",
        "SPECIALIST_E5_MAX_TEXT_BYTES",
        "SPECIALIST_E5_TEXT_UTF8_SCHEMA",
        "memory_space.point_metadata_for(profile)",
    ):
        assert token in e5_client

    for token in (
        "async def project(",
        "embedding_ref",
        "source_ref",
        "sql_context_ref",
        "memory_space: SpecialistMemorySpace",
        "profile: SpecialistE5Profile",
    ):
        assert token in qdrant_client
