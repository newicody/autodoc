from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

import pytest

from context.postgresql_cell_client_0287 import (
    PostgreSqlCellClient,
    PostgreSqlCellClientError,
)
from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_PLAN_SCHEMA,
    SPECIALIST_TASK_REQUEST_SCHEMA,
    SpecialistTaskPlan,
    SpecialistTaskRequest,
)
from contracts.sdf_specialist import (
    SDF_CANDIDATE_SCHEMA,
    SDF_SEARCH_BUDGET_SCHEMA,
    SDFPlanCandidate,
    SDFSearchBudget,
)
from contracts.sdf_specialist_recovery import (
    SDFIntakeRunIdentity,
    SDFRunIdentity,
    build_sdf_intake_run_identity,
    build_sdf_run_identity,
    build_sdf_search_checkpoint,
)

STAMP = "2026-12-20T10:00:00Z"


class _MemoryAuthorityClient(PostgreSqlCellClient):
    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}

    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        *,
        data_handles: tuple[object, ...] = (),
    ) -> dict[str, Any]:
        if operation == "context.object.put":
            item = dict(arguments)
            object_ref = str(item["object_ref"])
            previous = self.objects.get(object_ref)
            if previous is not None and previous != item:
                raise RuntimeError("object conflict")
            self.objects[object_ref] = item
            return {"entity_ref": object_ref}
        if operation == "context.revision.put":
            item = dict(arguments)
            revision_ref = str(item["revision_ref"])
            previous = self.revisions.get(revision_ref)
            if previous is not None and previous != item:
                raise RuntimeError("revision conflict")
            self.revisions[revision_ref] = item
            return {"entity_ref": revision_ref}
        if operation == "context.revision.get":
            revision_ref = str(arguments["revision_ref"])
            return {"revision": self.revisions.get(revision_ref)}
        if operation == "context.revision.list":
            context_ref = str(arguments["context_ref"])
            return {
                "revisions": [
                    item
                    for item in self.revisions.values()
                    if item.get("context_ref") == context_ref
                ]
            }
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
        raise AssertionError(f"unexpected PostgreSQL operation: {operation}")


def _plan() -> SpecialistTaskPlan:
    plan_ref = "specialist-task-plan:sdf-persist"
    mission_ref = "mission:sdf-persist"
    task = SpecialistTaskRequest(
        schema=SPECIALIST_TASK_REQUEST_SCHEMA,
        task_ref="specialist-task:sdf-persist",
        plan_ref=plan_ref,
        mission_ref=mission_ref,
        specialist_ref="specialist:sdf",
        task_type_ref="specialist-task-type:analysis",
        capability="analysis",
        objective="Vérifier la persistance du checkpoint.",
        input_contract_ref="contract:sdf-input.v1",
        expected_output_contract_ref="contract:sdf-output.v1",
        conversation_ref="laboratory-conversation:sdf-persist",
        return_route_ref="route:sdf-persist-return",
        constraints=("Rester pré-admission.",),
        success_criteria=("Relire le checkpoint.",),
        idempotency_key="sdf-persist-test-v1",
    )
    return SpecialistTaskPlan(
        schema=SPECIALIST_TASK_PLAN_SCHEMA,
        plan_ref=plan_ref,
        mission_ref=mission_ref,
        specialist_ref="specialist:sdf",
        tasks=(task,),
    )


def _checkpoint(
    *,
    sequence: int = 1,
    identity: SDFRunIdentity | SDFIntakeRunIdentity | None = None,
):
    if identity is None:
        identity = build_sdf_run_identity(
            scheduler_command_ref="scheduler-command:sdf-persist",
            work_package_ref="research-work-package:persist",
            source_proposal_ref="copilot-proposal:persist",
            provenance_root_digest="a" * 64,
            scientist_ref="research-scientist:sdf",
        )
    candidate = SDFPlanCandidate(
        schema=SDF_CANDIDATE_SCHEMA,
        candidate_ref="sdf-candidate:persist-root",
        source_proposal_ref=identity.source_proposal_ref,
        work_package_ref=identity.work_package_ref,
        created_at=STAMP,
        depth=0,
        plans=(_plan(),),
        rationale="Racine de test.",
        context_refs=("context:accepted",),
        evidence_refs=("artifact:source",),
    )
    budget = SDFSearchBudget(
        schema=SDF_SEARCH_BUDGET_SCHEMA,
        max_candidates=2,
        max_depth=1,
        max_model_calls=2,
        max_consultations=2,
        max_tool_calls=2,
    )
    run_digest = identity.run_ref.removeprefix("sdf-run:")
    previous_revision_ref = (
        f"context-revision:sdf-run-{run_digest}:{sequence - 1}"
        if sequence > 1
        else None
    )
    return build_sdf_search_checkpoint(
        run_identity=identity,
        sequence=sequence,
        previous_revision_ref=previous_revision_ref,
        budget=budget,
        stage="ready",
        frontier_candidate_refs=(candidate.candidate_ref,),
        candidates=(candidate,),
        completed_candidate_refs=(),
        consultations=(),
        assessments=(),
        operation_receipts=(),
        model_calls_used=0,
        consultations_used=0,
        tool_calls_used=0,
    )


def test_sdf_checkpoint_persists_reads_back_and_replays_idempotently() -> None:
    client = _MemoryAuthorityClient()
    checkpoint = _checkpoint()

    receipt = asyncio.run(client.put_sdf_checkpoint(checkpoint))
    replay = asyncio.run(client.put_sdf_checkpoint(checkpoint))
    restored = asyncio.run(
        client.get_sdf_checkpoint(
            run_ref=checkpoint.run_identity.run_ref,
            sequence=checkpoint.sequence,
        )
    )

    assert receipt == replay
    assert receipt["idempotent_readback"] is True
    assert restored == checkpoint
    revision = next(iter(client.revisions.values()))
    assert revision["producer_specialist_ref"] is None
    assert len(client.objects) == 1
    assert len(client.revisions) == 1


def test_sdf_checkpoint_read_rejects_tampered_sql_object_body() -> None:
    client = _MemoryAuthorityClient()
    checkpoint = _checkpoint()
    asyncio.run(client.put_sdf_checkpoint(checkpoint))
    object_ref = next(iter(client.objects))
    client.objects[object_ref]["body"] = "{}"

    with pytest.raises(RuntimeError, match="checkpoint SDF SQL invalide"):
        asyncio.run(
            client.get_sdf_checkpoint(
                run_ref=checkpoint.run_identity.run_ref,
                sequence=checkpoint.sequence,
            )
        )




def test_sdf_intake_anchored_checkpoint_round_trips_without_scheduler_command() -> None:
    identity = build_sdf_intake_run_identity(
        intake_ref="github-research-intake:sdf-persist",
        intake_revision_ref="context-revision:github-research-intake-sdf-persist",
        authoritative_request_ref="github-request:issue-42",
        authoritative_request_digest="e" * 64,
        work_package_ref="research-work-package:persist",
        source_proposal_ref="copilot-proposal:persist",
        provenance_root_digest="b" * 64,
        scientist_ref="research-scientist:sdf",
    )
    checkpoint = _checkpoint(identity=identity)
    client = _MemoryAuthorityClient()

    asyncio.run(client.put_sdf_checkpoint(checkpoint))
    restored = asyncio.run(
        client.get_sdf_checkpoint(
            run_ref=identity.run_ref,
            sequence=checkpoint.sequence,
        )
    )

    assert restored == checkpoint
    revision_ref = (
        "context-revision:sdf-run-"
        + identity.run_ref.removeprefix("sdf-run:")
        + ":1"
    )
    assert client.revisions[revision_ref]["evidence_refs"] == list(
        identity.evidence_refs
    )
    assert "scheduler-command:sdf-persist" not in (
        client.revisions[revision_ref]["evidence_refs"]
    )
    assert "scheduler_command_ref" not in client.objects[
        "sdf-checkpoint-object:"
        + identity.run_ref.removeprefix("sdf-run:")
        + ":1"
    ]["body"]



def test_sdf_latest_checkpoint_loads_highest_contiguous_sequence() -> None:
    client = _MemoryAuthorityClient()
    first = _checkpoint()
    second = _checkpoint(sequence=2)

    asyncio.run(client.put_sdf_checkpoint(first))
    asyncio.run(client.put_sdf_checkpoint(second))

    restored = asyncio.run(
        client.get_latest_sdf_checkpoint(run_ref=first.run_identity.run_ref)
    )

    assert restored == second


def test_sdf_latest_checkpoint_rejects_a_missing_sequence() -> None:
    client = _MemoryAuthorityClient()
    first = _checkpoint()
    second = _checkpoint(sequence=2)
    asyncio.run(client.put_sdf_checkpoint(first))
    asyncio.run(client.put_sdf_checkpoint(second))
    first_revision_ref = next(
        ref for ref, item in client.revisions.items()
        if item["metadata"]["sequence"] == 1
    )
    del client.revisions[first_revision_ref]

    with pytest.raises(
        PostgreSqlCellClientError,
        match="séquence manquante",
    ):
        asyncio.run(
            client.get_latest_sdf_checkpoint(run_ref=first.run_identity.run_ref)
        )
