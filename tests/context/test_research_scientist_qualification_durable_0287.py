from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import replace

import pytest

from context.research_scientist_qualification_durable_0287 import (
    ResearchScientistQualificationDurabilityError,
    load_research_scientist_qualification_assessment_cellular,
    load_research_scientist_qualification_history_cellular,
    load_research_scientist_qualification_request_cellular,
    persist_research_scientist_qualification_assessment_cellular,
    persist_research_scientist_qualification_request_cellular,
)
from contracts.research_scientist_qualification import (
    ResearchScientistQualificationAssessment,
    ResearchScientistQualificationRequest,
    ScientistQualificationDecision,
)

UTC = "2026-12-15T12:00:00Z"


class _FakeCellClient:
    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}
        self.relations: dict[str, dict[str, object]] = {}

    async def execute(
        self, operation: str, arguments: Mapping[str, object]
    ) -> dict[str, object]:
        if operation == "context.object.get":
            return {"object": self.objects.get(str(arguments["object_ref"]))}
        if operation == "context.revision.get":
            return {"revision": self.revisions.get(str(arguments["revision_ref"]))}
        if operation == "context.relation.get":
            return {"relation": self.relations.get(str(arguments["relation_ref"]))}
        if operation == "context.revision.list":
            context_ref = str(arguments["context_ref"])
            return {
                "revisions": [
                    item
                    for item in self.revisions.values()
                    if item["context_ref"] == context_ref
                ]
            }
        if operation == "context.revision.bundle.read":
            revision = self.revisions.get(str(arguments["revision_ref"]))
            if revision is None:
                return {}
            return {
                "revision": revision,
                "objects": [
                    self.objects[str(member["object_ref"])]
                    for member in revision["memberships"]
                ],
                "relations": [
                    relation
                    for relation in self.relations.values()
                    if relation["context_revision_ref"] == revision["revision_ref"]
                ],
            }
        if operation in {
            "context.object.put",
            "context.revision.put",
            "context.relation.put",
        }:
            stores = {
                "context.object.put": (self.objects, "object_ref"),
                "context.revision.put": (self.revisions, "revision_ref"),
                "context.relation.put": (self.relations, "relation_ref"),
            }
            store, key = stores[operation]
            ref = str(arguments[key])
            existing = store.get(ref)
            if existing is not None and existing != dict(arguments):
                raise ValueError("immutable collision")
            if operation == "context.revision.put":
                assert all(
                    parent in self.revisions
                    for parent in arguments["parent_revision_refs"]
                )
                assert all(
                    member["object_ref"] in self.objects
                    for member in arguments["memberships"]
                )
            if operation == "context.relation.put":
                assert arguments["context_revision_ref"] in self.revisions
            store[ref] = dict(arguments)
            inserted = existing is None
            return {
                "entity_ref": ref,
                "inserted": inserted,
                "idempotent_replay": not inserted,
            }
        raise AssertionError(operation)


def _request() -> ResearchScientistQualificationRequest:
    return ResearchScientistQualificationRequest(
        qualification_ref="scientist-qualification:lab-a-task-7",
        scientist_ref="research-scientist:portable-specialist",
        laboratory_ref="laboratory:lab-a",
        task_ref="scheduler-task:task-7",
        component_capability_ref="component-capability:solver-run",
        context_revision_ref="context-revision:" + "a" * 64,
        context_digest_sha256="b" * 64,
        laboratory_context_digest_sha256="c" * 64,
        required_operations=("solver.configure", "solver.execute"),
        evidence_refs=(
            "scientist-experience:prior-lab-b",
            "research-experiment:validation",
        ),
        policy_ref="qualification-policy:solver-v2",
        requested_at=UTC,
    )


def _assessment(
    ref: str = "scientist-qualification-assessment:first",
    supersedes: str | None = None,
    qualification_ref: str | None = None,
) -> ResearchScientistQualificationAssessment:
    return ResearchScientistQualificationAssessment(
        assessment_ref=ref,
        qualification_ref=qualification_ref or _request().qualification_ref,
        decision=ScientistQualificationDecision.APPROVED,
        assessor_ref="research-assessor:lab-a-reviewer",
        evaluated_evidence_refs=(
            "scientist-experience:prior-lab-b",
            "research-experiment:validation",
        ),
        rationale=(
            "Evidence satisfies the scoped operations under the supplied "
            "laboratory context."
        ),
        assessed_at=UTC,
        valid_until="2027-01-15T12:00:00Z",
        supersedes_assessment_ref=supersedes,
    )


def test_request_and_assessment_roundtrip_and_idempotent_replay() -> None:
    client = _FakeCellClient()
    request = _request()
    first = asyncio.run(
        persist_research_scientist_qualification_request_cellular(
            request, postgresql_client=client
        )
    )
    replay = asyncio.run(
        persist_research_scientist_qualification_request_cellular(
            request, postgresql_client=client
        )
    )
    assert replay.idempotent_replay
    loaded, root_ref = asyncio.run(
        load_research_scientist_qualification_request_cellular(
            request.qualification_ref, postgresql_client=client
        )
    )
    assert loaded == request
    assert root_ref == first.revision_ref

    assessment = _assessment()
    receipt = asyncio.run(
        persist_research_scientist_qualification_assessment_cellular(
            assessment, postgresql_client=client
        )
    )
    repeated = asyncio.run(
        persist_research_scientist_qualification_assessment_cellular(
            assessment, postgresql_client=client
        )
    )
    assert repeated.idempotent_replay
    loaded_assessment, revision_ref = asyncio.run(
        load_research_scientist_qualification_assessment_cellular(
            assessment.assessment_ref,
            qualification_ref=request.qualification_ref,
            postgresql_client=client,
        )
    )
    assert loaded_assessment == assessment
    assert revision_ref == receipt.revision_ref
    assert client.revisions[revision_ref]["parent_revision_refs"] == [root_ref]
    assert (
        client.revisions[revision_ref]["context_ref"] == request.qualification_ref
    )
    assert (
        client.relations[receipt.relation_ref]["source_ref"]
        == request.qualification_ref
    )


def test_history_rehydrates_multiple_append_only_assessments() -> None:
    client = _FakeCellClient()
    request = _request()
    asyncio.run(
        persist_research_scientist_qualification_request_cellular(
            request, postgresql_client=client
        )
    )
    first = _assessment()
    asyncio.run(
        persist_research_scientist_qualification_assessment_cellular(
            first, postgresql_client=client
        )
    )
    second = _assessment(
        "scientist-qualification-assessment:second",
        first.assessment_ref,
    )
    asyncio.run(
        persist_research_scientist_qualification_assessment_cellular(
            second, postgresql_client=client
        )
    )
    history = asyncio.run(
        load_research_scientist_qualification_history_cellular(
            request.qualification_ref, postgresql_client=client
        )
    )
    assert history.request == request
    assert history.assessments == (first, second)
    assert len(history.revision_refs) == 3


def test_supersession_cannot_cross_qualification_boundaries() -> None:
    client = _FakeCellClient()
    request = _request()
    asyncio.run(
        persist_research_scientist_qualification_request_cellular(
            request, postgresql_client=client
        )
    )
    foreign_request = replace(
        request, qualification_ref="scientist-qualification:other"
    )
    foreign = _assessment(
        "scientist-qualification-assessment:foreign",
        qualification_ref=foreign_request.qualification_ref,
    )
    asyncio.run(
        persist_research_scientist_qualification_request_cellular(
            foreign_request, postgresql_client=client
        )
    )
    asyncio.run(
        persist_research_scientist_qualification_assessment_cellular(
            foreign, postgresql_client=client
        )
    )
    invalid = _assessment(
        "scientist-qualification-assessment:invalid",
        foreign.assessment_ref,
    )
    with pytest.raises(ResearchScientistQualificationDurabilityError):
        asyncio.run(
            persist_research_scientist_qualification_assessment_cellular(
                invalid, postgresql_client=client
            )
        )


def test_history_rejects_tampered_relation() -> None:
    client = _FakeCellClient()
    request = _request()
    asyncio.run(
        persist_research_scientist_qualification_request_cellular(
            request, postgresql_client=client
        )
    )
    assessment = _assessment()
    receipt = asyncio.run(
        persist_research_scientist_qualification_assessment_cellular(
            assessment, postgresql_client=client
        )
    )
    assert receipt.relation_ref is not None
    client.relations[receipt.relation_ref]["source_ref"] = (
        "scientist-qualification:tampered"
    )
    with pytest.raises(ResearchScientistQualificationDurabilityError):
        asyncio.run(
            load_research_scientist_qualification_assessment_cellular(
                assessment.assessment_ref,
                qualification_ref=request.qualification_ref,
                postgresql_client=client,
            )
        )
