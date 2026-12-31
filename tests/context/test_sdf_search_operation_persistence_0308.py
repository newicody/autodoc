from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any, Literal

import pytest

from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from context.sdf_search_operation_persistence_0308 import (
    SDFCellOperationPersistenceError,
    load_sdf_cell_operation_result_cellular,
    persist_sdf_cell_operation_result_cellular,
)
from contracts.sdf_specialist import (
    SDF_ASSESSMENT_SCHEMA,
    SDF_CONSULTATION_SCHEMA,
    SDF_SCORE_SCHEMA,
    SDFCandidateAssessment,
    SDFConsultation,
    SDFMetricScore,
)
from contracts.sdf_specialist_recovery import (
    build_sdf_cell_operation_idempotency_key,
)
from experts.sdf_research_specialist import SDFVariantBatch

STAMP = "2026-12-31T12:00:00Z"


class _MemoryAuthorityClient(PostgreSqlCellClient):
    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}

    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        **_kwargs: Any,
    ) -> dict[str, Any]:
        if operation == "context.object.put":
            item = dict(arguments)
            object_ref = str(item["object_ref"])
            previous = self.objects.get(object_ref)
            if previous is not None and previous != item:
                raise RuntimeError("immutable object conflict")
            self.objects[object_ref] = item
            return {"entity_ref": object_ref}
        if operation == "context.revision.put":
            item = dict(arguments)
            revision_ref = str(item["revision_ref"])
            previous = self.revisions.get(revision_ref)
            if previous is not None and previous != item:
                raise RuntimeError("immutable revision conflict")
            self.revisions[revision_ref] = item
            return {"entity_ref": revision_ref}
        if operation == "context.revision.get":
            revision_ref = str(arguments["revision_ref"])
            return {"revision": self.revisions.get(revision_ref)}
        if operation == "context.revision.bundle.read":
            revision_ref = str(arguments["revision_ref"])
            revision = self.revisions.get(revision_ref)
            if revision is None:
                return {"revision": None, "objects": []}
            memberships = revision["memberships"]
            refs = {
                str(item["object_ref"])
                for item in memberships
                if isinstance(item, Mapping)
            }
            return {
                "revision": revision,
                "objects": [
                    item for ref, item in self.objects.items() if ref in refs
                ],
                "artifacts": [],
                "relations": [],
                "projections": [],
            }
        raise AssertionError(f"unexpected operation: {operation}")


def _assessment() -> SDFCandidateAssessment:
    score = SDFMetricScore(
        schema=SDF_SCORE_SCHEMA,
        dimension_ref="sdf-dimension:criterion-1",
        value=0.8,
        direction="maximize",
        confidence=0.7,
        assessor_ref="model:qwen3",
        method_ref="method:sdf-success-criteria-fit.v1",
        assessed_at=STAMP,
        evidence_refs=("artifact:human-request",),
        rationale="Le candidat traite le critère avec une méthode vérifiable.",
    )
    return SDFCandidateAssessment(
        schema=SDF_ASSESSMENT_SCHEMA,
        assessment_ref="sdf-assessment:root",
        candidate_ref="sdf-candidate:root",
        assessed_at=STAMP,
        scores=(score,),
        evidence_refs=("artifact:human-request",),
        summary="Évaluation pré-admission fondée sur le critère humain.",
        model_call_count=1,
        tool_call_count=0,
    )


def _consultation() -> SDFConsultation:
    return SDFConsultation(
        schema=SDF_CONSULTATION_SCHEMA,
        consultation_ref="sdf-consultation:physics-context",
        candidate_ref="sdf-candidate:root",
        source_ref="laboratory:physics",
        source_kind="laboratory",
        received_at=STAMP,
        method_ref="method:catalogue-context-read.v1",
        recommendation=(
            "Les métadonnées de laboratoire ne prouvent pas une capacité active."
        ),
        constraints=("Cette fixture ne déclenche aucun service.",),
        evidence_refs=("artifact:human-request",),
    )


def _key(
    operation: Literal["consult", "assess", "propose_variants"],
) -> str:
    return build_sdf_cell_operation_idempotency_key(
        run_ref="sdf-run:operation-persistence",
        operation=operation,
        candidate_ref="sdf-candidate:root",
        recipient_ref="component:sdf-llm",
    )


def _persist_arguments(
    value: object,
    *,
    operation: Literal["consult", "assess", "propose_variants"] = "assess",
) -> dict[str, object]:
    return {
        "run_ref": "sdf-run:operation-persistence",
        "operation": operation,
        "candidate_ref": "sdf-candidate:root",
        "recipient_ref": "component:sdf-llm",
        "idempotency_key": _key(operation),
        "request_digest": "a" * 64,
        "value": value,
        "model_calls_used": 1 if operation == "assess" else 0,
        "tool_calls_used": 0,
        "evidence_refs": ("artifact:human-request",),
        "created_at": STAMP,
    }


def test_sdf_assessment_result_is_committed_read_back_and_replayed() -> None:
    client = _MemoryAuthorityClient()
    arguments = _persist_arguments(_assessment())

    first = asyncio.run(
        persist_sdf_cell_operation_result_cellular(client, **arguments)
    )
    replay = asyncio.run(
        persist_sdf_cell_operation_result_cellular(client, **arguments)
    )
    restored = asyncio.run(
        load_sdf_cell_operation_result_cellular(
            client,
            run_ref="sdf-run:operation-persistence",
            operation="assess",
            candidate_ref="sdf-candidate:root",
            recipient_ref="component:sdf-llm",
            idempotency_key=_key("assess"),
            request_digest="a" * 64,
        )
    )

    assert restored == first == replay
    assert first.cell_receipt_ref.startswith(
        "context-revision:sdf-cell-operation-result:"
    )
    assert first.value == _assessment()
    assert len(client.objects) == 1
    assert len(client.revisions) == 1
    revision = next(iter(client.revisions.values()))
    assert revision["validation_status"] == "proposed"
    assert revision["producer_specialist_ref"] == "specialist:sdf"
    assert revision["evidence_refs"] == ["artifact:human-request"]


def test_sdf_consultation_result_round_trips_as_a_typed_tuple() -> None:
    client = _MemoryAuthorityClient()
    arguments = _persist_arguments(
        (_consultation(),),
        operation="consult",
    )

    persisted = asyncio.run(
        persist_sdf_cell_operation_result_cellular(client, **arguments)
    )
    restored = asyncio.run(
        load_sdf_cell_operation_result_cellular(
            client,
            run_ref="sdf-run:operation-persistence",
            operation="consult",
            candidate_ref="sdf-candidate:root",
            recipient_ref="component:sdf-llm",
            idempotency_key=_key("consult"),
            request_digest="a" * 64,
        )
    )

    assert restored == persisted
    assert restored.value == (_consultation(),)


def test_sdf_empty_variant_batch_round_trips_as_a_typed_result() -> None:
    client = _MemoryAuthorityClient()
    batch = SDFVariantBatch(candidates=())
    arguments = _persist_arguments(batch, operation="propose_variants")

    persisted = asyncio.run(
        persist_sdf_cell_operation_result_cellular(client, **arguments)
    )
    restored = asyncio.run(
        load_sdf_cell_operation_result_cellular(
            client,
            run_ref="sdf-run:operation-persistence",
            operation="propose_variants",
            candidate_ref="sdf-candidate:root",
            recipient_ref="component:sdf-llm",
            idempotency_key=_key("propose_variants"),
            request_digest="a" * 64,
        )
    )

    assert restored == persisted
    assert isinstance(restored.value, SDFVariantBatch)
    assert restored.value.candidates == ()


def test_sdf_persistence_rejects_an_idempotency_key_for_another_lineage() -> None:
    client = _MemoryAuthorityClient()
    arguments = _persist_arguments(_assessment())
    arguments["idempotency_key"] = "sdf-idempotency:wrong-lineage"

    with pytest.raises(ValueError, match="operation lineage"):
        asyncio.run(
            persist_sdf_cell_operation_result_cellular(client, **arguments)
        )

    assert client.objects == {}
    assert client.revisions == {}


def test_sdf_operation_result_lookup_rejects_a_different_request_digest() -> None:
    client = _MemoryAuthorityClient()
    asyncio.run(
        persist_sdf_cell_operation_result_cellular(
            client,
            **_persist_arguments(_assessment()),
        )
    )

    with pytest.raises(SDFCellOperationPersistenceError, match="does not match"):
        asyncio.run(
            load_sdf_cell_operation_result_cellular(
                client,
                run_ref="sdf-run:operation-persistence",
                operation="assess",
                candidate_ref="sdf-candidate:root",
                recipient_ref="component:sdf-llm",
                idempotency_key=_key("assess"),
                request_digest="b" * 64,
            )
        )


def test_sdf_operation_result_lookup_rejects_a_tampered_object_body() -> None:
    client = _MemoryAuthorityClient()
    asyncio.run(
        persist_sdf_cell_operation_result_cellular(
            client,
            **_persist_arguments(_assessment()),
        )
    )
    object_ref = next(iter(client.objects))
    client.objects[object_ref]["body"] = (
        " " + str(client.objects[object_ref]["body"])
    )

    with pytest.raises(SDFCellOperationPersistenceError, match="canonical"):
        asyncio.run(
            load_sdf_cell_operation_result_cellular(
                client,
                run_ref="sdf-run:operation-persistence",
                operation="assess",
                candidate_ref="sdf-candidate:root",
                recipient_ref="component:sdf-llm",
                idempotency_key=_key("assess"),
                request_digest="a" * 64,
            )
        )


def test_missing_sdf_operation_result_returns_none() -> None:
    client = _MemoryAuthorityClient()

    result = asyncio.run(
        load_sdf_cell_operation_result_cellular(
            client,
            run_ref="sdf-run:operation-persistence",
            operation="assess",
            candidate_ref="sdf-candidate:root",
            recipient_ref="component:sdf-llm",
            idempotency_key=_key("assess"),
            request_digest="a" * 64,
        )
    )

    assert result is None
