from __future__ import annotations

import asyncio
from collections.abc import Mapping

import pytest

from context.research_scientist_durable_0287 import (
    ResearchScientistDurabilityError,
    load_research_scientist_history_cellular,
    load_research_scientist_aptitude_cellular,
    load_research_scientist_capability_cellular,
    load_research_scientist_cellular,
    load_research_scientist_experience_cellular,
    load_research_scientist_knowledge_cellular,
    persist_research_scientist_aptitude_cellular,
    persist_research_scientist_capability_cellular,
    persist_research_scientist_cellular,
    persist_research_scientist_experience_cellular,
    persist_research_scientist_knowledge_cellular,
)
from contracts.research_scientist import (
    ResearchScientist,
    ResearchScientistCapability,
    ResearchScientistComponentAptitude,
    ResearchScientistExperience,
    ResearchScientistKnowledge,
    ScientistAptitudeLevel,
    ScientistExperienceOutcome,
    ScientistKnowledgeStatus,
)

UTC = "2026-12-15T12:00:00Z"


class _FakePostgreSqlCellClient:
    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}
        self.relations: dict[str, dict[str, object]] = {}
        self.operations: list[str] = []

    async def execute(
        self, operation: str, arguments: Mapping[str, object]
    ) -> dict[str, object]:
        self.operations.append(operation)
        if operation == "context.object.get":
            return {"object": self.objects.get(str(arguments["object_ref"]))}
        if operation == "context.revision.get":
            return {"revision": self.revisions.get(str(arguments["revision_ref"]))}
        if operation == "context.revision.list":
            context_ref = str(arguments["context_ref"])
            return {
                "revisions": [
                    item for item in self.revisions.values()
                    if item["context_ref"] == context_ref
                ]
            }
        if operation == "context.revision.bundle.read":
            revision = self.revisions.get(str(arguments["revision_ref"]))
            if revision is None:
                return {}
            objects = [
                self.objects[str(member["object_ref"])]
                for member in revision["memberships"]
            ]
            relations = [
                item for item in self.relations.values()
                if item["context_revision_ref"] == revision["revision_ref"]
            ]
            return {"revision": revision, "objects": objects, "relations": relations}
        if operation == "context.relation.get":
            return {"relation": self.relations.get(str(arguments["relation_ref"]))}
        if operation == "context.object.put":
            ref = str(arguments["object_ref"])
            existing = self.objects.get(ref)
            if existing is not None and existing != dict(arguments):
                raise ValueError("immutable object collision")
            inserted = existing is None
            self.objects[ref] = dict(arguments)
            return {"entity_ref": ref, "inserted": inserted, "idempotent_replay": not inserted}
        if operation == "context.revision.put":
            ref = str(arguments["revision_ref"])
            existing = self.revisions.get(ref)
            if existing is not None and existing != dict(arguments):
                raise ValueError("immutable revision collision")
            for parent_ref in arguments["parent_revision_refs"]:
                if parent_ref not in self.revisions:
                    raise ValueError("missing parent revision")
            for membership in arguments["memberships"]:
                if membership["object_ref"] not in self.objects:
                    raise ValueError("missing revision object")
            inserted = existing is None
            self.revisions[ref] = dict(arguments)
            return {"entity_ref": ref, "inserted": inserted, "idempotent_replay": not inserted}
        if operation == "context.relation.put":
            ref = str(arguments["relation_ref"])
            if arguments["context_revision_ref"] not in self.revisions:
                raise ValueError("missing relation revision")
            existing = self.relations.get(ref)
            if existing is not None and existing != dict(arguments):
                raise ValueError("immutable relation collision")
            inserted = existing is None
            self.relations[ref] = dict(arguments)
            return {"entity_ref": ref, "inserted": inserted, "idempotent_replay": not inserted}
        raise AssertionError(f"unexpected operation: {operation}")


def _scientist() -> ResearchScientist:
    return ResearchScientist(
        scientist_ref="research-scientist:portable-solver",
        display_name="Portable numerical specialist",
        created_at=UTC,
    )


def _capability() -> ResearchScientistCapability:
    return ResearchScientistCapability(
        capability_ref="scientist-capability:fem",
        scientist_ref=_scientist().scientist_ref,
        domain="numerical mechanics",
        capability="finite element analysis",
        methods_refs=("research-method:galerkin",),
        evidence_refs=("research-experiment:mesh-01",),
        recorded_at=UTC,
    )


def _aptitude() -> ResearchScientistComponentAptitude:
    return ResearchScientistComponentAptitude(
        aptitude_ref="scientist-tool-aptitude:openvino",
        scientist_ref=_scientist().scientist_ref,
        component_capability_ref="component-capability:openvino.embedding",
        operations=("embed.text",),
        level=ScientistAptitudeLevel.ADVANCED,
        evidence_refs=("research-experiment:e5-eval",),
        recorded_at=UTC,
        compatible_versions=("2026.4",),
    )


def _experience() -> ResearchScientistExperience:
    return ResearchScientistExperience(
        experience_ref="scientist-experience:lab-a-failed-run",
        scientist_ref=_scientist().scientist_ref,
        summary="The coarse mesh failed to converge.",
        outcome=ScientistExperienceOutcome.FAILED,
        recorded_at=UTC,
        originating_laboratory_ref="laboratory:materials-a",
        project_ref="research-project:materials",
        experiment_ref="research-experiment:mesh-01",
        task_ref="scheduler-task:mesh-run-01",
        method_refs=("research-method:galerkin",),
        evidence_refs=("evidence:residual-history",),
    )


def _knowledge() -> ResearchScientistKnowledge:
    return ResearchScientistKnowledge(
        knowledge_ref="scientist-knowledge:mesh-instability",
        scientist_ref=_scientist().scientist_ref,
        statement="The coarse mesh may be unstable for this boundary condition.",
        status=ScientistKnowledgeStatus.PROVISIONAL,
        scope_ref="knowledge-scope:boundary-condition-x",
        source_refs=("scientist-experience:lab-a-failed-run",),
        recorded_at=UTC,
    )


def _root(client: _FakePostgreSqlCellClient) -> str:
    return asyncio.run(
        persist_research_scientist_cellular(
            _scientist(), postgresql_client=client
        )
    ).revision_ref


def test_portable_scientist_identity_persists_and_loads_idempotently() -> None:
    client = _FakePostgreSqlCellClient()
    first = asyncio.run(
        persist_research_scientist_cellular(_scientist(), postgresql_client=client)
    )
    replay = asyncio.run(
        persist_research_scientist_cellular(_scientist(), postgresql_client=client)
    )
    loaded, revision_ref = asyncio.run(
        load_research_scientist_cellular(
            _scientist().scientist_ref, postgresql_client=client
        )
    )

    assert loaded == _scientist()
    assert revision_ref == first.revision_ref
    assert first.object_inserted and first.revision_inserted
    assert replay.idempotent_replay
    assert first.relation_ref is None


def test_all_portable_history_records_persist_and_reload() -> None:
    client = _FakePostgreSqlCellClient()
    root_ref = _root(client)
    records = (
        (
            _capability(),
            persist_research_scientist_capability_cellular,
            load_research_scientist_capability_cellular,
            "capability_ref",
        ),
        (
            _aptitude(),
            persist_research_scientist_aptitude_cellular,
            load_research_scientist_aptitude_cellular,
            "aptitude_ref",
        ),
        (
            _experience(),
            persist_research_scientist_experience_cellular,
            load_research_scientist_experience_cellular,
            "experience_ref",
        ),
        (
            _knowledge(),
            persist_research_scientist_knowledge_cellular,
            load_research_scientist_knowledge_cellular,
            "knowledge_ref",
        ),
    )
    for entity, persist, load, ref_field in records:
        receipt = asyncio.run(
            persist(
                entity, parent_revision_ref=root_ref, postgresql_client=client
            )
        )
        replay = asyncio.run(
            persist(
                entity, parent_revision_ref=root_ref, postgresql_client=client
            )
        )
        loaded, revision_ref = asyncio.run(
            load(
                getattr(entity, ref_field),
                scientist_ref=_scientist().scientist_ref,
                postgresql_client=client,
            )
        )
        assert loaded == entity
        assert revision_ref == receipt.revision_ref
        assert receipt.object_inserted and receipt.revision_inserted
        assert receipt.relation_inserted
        assert replay.idempotent_replay
        assert client.revisions[revision_ref]["parent_revision_refs"] == [root_ref]


def test_experience_provenance_keeps_originating_lab_without_ownership() -> None:
    client = _FakePostgreSqlCellClient()
    root_ref = _root(client)
    experience = _experience()
    receipt = asyncio.run(
        persist_research_scientist_experience_cellular(
            experience, parent_revision_ref=root_ref, postgresql_client=client
        )
    )
    stored = client.objects[experience.experience_ref]
    loaded, _ = asyncio.run(
        load_research_scientist_experience_cellular(
            experience.experience_ref,
            scientist_ref=experience.scientist_ref,
            postgresql_client=client,
        )
    )

    assert loaded.originating_laboratory_ref == "laboratory:materials-a"
    assert stored["metadata"]["portable_scientist_record"] is True
    assert client.relations[receipt.relation_ref]["source_ref"] == experience.scientist_ref


def test_child_record_rejects_parent_revision_from_another_scientist() -> None:
    client = _FakePostgreSqlCellClient()
    _root(client)
    other = ResearchScientist(
        scientist_ref="research-scientist:other",
        display_name="Other specialist",
        created_at=UTC,
    )
    other_receipt = asyncio.run(
        persist_research_scientist_cellular(other, postgresql_client=client)
    )

    with pytest.raises(ResearchScientistDurabilityError, match="root revision"):
        asyncio.run(
            persist_research_scientist_capability_cellular(
                _capability(),
                parent_revision_ref=other_receipt.revision_ref,
                postgresql_client=client,
            )
        )
    assert _capability().capability_ref not in client.objects


def test_history_load_rejects_tampered_relation() -> None:
    client = _FakePostgreSqlCellClient()
    root_ref = _root(client)
    experience = _experience()
    receipt = asyncio.run(
        persist_research_scientist_experience_cellular(
            experience, parent_revision_ref=root_ref, postgresql_client=client
        )
    )
    client.relations[receipt.relation_ref]["source_ref"] = "research-scientist:other"

    with pytest.raises(ResearchScientistDurabilityError, match="relation, lineage or provenance mismatch"):
        asyncio.run(
            load_research_scientist_experience_cellular(
                experience.experience_ref,
                scientist_ref=experience.scientist_ref,
                postgresql_client=client,
            )
        )


def test_validated_knowledge_maps_to_accepted_revision_with_validation_evidence() -> None:
    client = _FakePostgreSqlCellClient()
    root_ref = _root(client)
    knowledge = ResearchScientistKnowledge(
        knowledge_ref="scientist-knowledge:validated-claim",
        scientist_ref=_scientist().scientist_ref,
        statement="The calibrated model is stable within its validated range.",
        status=ScientistKnowledgeStatus.VALIDATED,
        scope_ref="knowledge-scope:calibrated-range",
        source_refs=("research-experiment:calibration",),
        recorded_at=UTC,
        validation_ref="knowledge-validation:review-01",
    )
    receipt = asyncio.run(
        persist_research_scientist_knowledge_cellular(
            knowledge, parent_revision_ref=root_ref, postgresql_client=client
        )
    )

    assert client.revisions[receipt.revision_ref]["validation_status"] == "accepted"
    assert client.revisions[receipt.revision_ref]["evidence_refs"] == [
        "research-experiment:calibration",
        "knowledge-validation:review-01",
    ]


def test_partial_replay_is_not_reported_as_full_idempotent_replay() -> None:
    client = _FakePostgreSqlCellClient()
    root_ref = _root(client)
    capability = _capability()
    first = asyncio.run(
        persist_research_scientist_capability_cellular(
            capability, parent_revision_ref=root_ref, postgresql_client=client
        )
    )
    del client.relations[first.relation_ref]
    recovered = asyncio.run(
        persist_research_scientist_capability_cellular(
            capability, parent_revision_ref=root_ref, postgresql_client=client
        )
    )
    assert not recovered.object_inserted
    assert not recovered.revision_inserted
    assert recovered.relation_inserted
    assert not recovered.idempotent_replay



def test_complete_scientist_history_can_be_rehydrated_from_its_identity() -> None:
    client = _FakePostgreSqlCellClient()
    root_ref = _root(client)
    records = (
        (_capability(), persist_research_scientist_capability_cellular),
        (_aptitude(), persist_research_scientist_aptitude_cellular),
        (_experience(), persist_research_scientist_experience_cellular),
        (_knowledge(), persist_research_scientist_knowledge_cellular),
    )
    for entity, persist in records:
        asyncio.run(
            persist(
                entity, parent_revision_ref=root_ref, postgresql_client=client
            )
        )

    history = asyncio.run(
        load_research_scientist_history_cellular(
            _scientist().scientist_ref, postgresql_client=client
        )
    )

    assert history.scientist == _scientist()
    assert len(history.records) == 4
    assert {type(item) for item in history.records} == {
        ResearchScientistCapability,
        ResearchScientistComponentAptitude,
        ResearchScientistExperience,
        ResearchScientistKnowledge,
    }
    assert len(history.revision_refs) == 5
