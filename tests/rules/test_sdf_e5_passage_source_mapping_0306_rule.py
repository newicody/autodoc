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
    assert sdf_component.count("embed_specialist_memory_text(") == 2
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
    assert "SpecialistMemoryQdrantCellClient" not in sdf_component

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
