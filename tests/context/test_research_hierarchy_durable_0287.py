from __future__ import annotations

import asyncio
from collections.abc import Mapping

import pytest

from context.context_revision_sql_authority_0287 import (
    CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    ContextRevision,
    ContextRevisionMembership,
)
from context.research_hierarchy_durable_0287 import (
    ResearchHierarchyDurabilityError,
    load_research_campaign_cellular,
    load_research_experiment_cellular,
    persist_research_campaign_cellular,
    persist_research_experiment_cellular,
)
from contracts.research_hierarchy import (
    ResearchCampaign,
    ResearchExperiment,
    ResearchHierarchyRelation,
)

UTC = "2026-12-15T12:00:00Z"
DIGEST = "a" * 64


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
        if operation == "context.relation.get":
            return {"relation": self.relations.get(str(arguments["relation_ref"]))}
        if operation == "context.object.put":
            ref = str(arguments["object_ref"])
            existing = self.objects.get(ref)
            if existing is not None and existing != dict(arguments):
                raise ValueError("immutable object collision")
            inserted = existing is None
            self.objects[ref] = dict(arguments)
            return {
                "entity_ref": ref,
                "inserted": inserted,
                "idempotent_replay": not inserted,
            }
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
            return {
                "entity_ref": ref,
                "inserted": inserted,
                "idempotent_replay": not inserted,
            }
        if operation == "context.relation.put":
            ref = str(arguments["relation_ref"])
            if arguments["context_revision_ref"] not in self.revisions:
                raise ValueError("missing relation revision")
            existing = self.relations.get(ref)
            if existing is not None and existing != dict(arguments):
                raise ValueError("immutable relation collision")
            inserted = existing is None
            self.relations[ref] = dict(arguments)
            return {
                "entity_ref": ref,
                "inserted": inserted,
                "idempotent_replay": not inserted,
            }
        raise AssertionError(f"unexpected operation: {operation}")


def _project_revision(client: _FakePostgreSqlCellClient) -> str:
    revision = ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref="context-revision:project-root",
        context_ref="research-project:project-1",
        parent_revision_refs=(),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref="research-project-snapshot:snapshot-1",
                state="active",
            ),
        ),
        validation_status="accepted",
        significance="material",
        created_at=UTC,
    )
    client.objects["research-project-snapshot:snapshot-1"] = {
        "schema": "missipy.context.authority_object.v1",
        "object_ref": "research-project-snapshot:snapshot-1",
        "object_kind": "research_project_snapshot",
        "content_schema_ref": "missipy.research.project_snapshot_content.v3",
        "content_digest": "sha256:" + DIGEST,
        "title": "Project",
        "body": "{}",
        "storage_ref": None,
        "media_type": "application/json",
        "byte_count": 2,
        "metadata": {},
    }
    client.revisions[revision.revision_ref] = revision.to_mapping()
    return revision.revision_ref


def _campaign() -> ResearchCampaign:
    return ResearchCampaign(
        campaign_ref="research-campaign:campaign-1",
        project_ref="research-project:project-1",
        title="Thermal study",
        objective="Compare validated thermal models",
        protocol_ref="research-protocol:thermal-v1",
        created_at=UTC,
        evidence_refs=("evidence:campaign-review",),
    )


def _campaign_relation() -> ResearchHierarchyRelation:
    return ResearchHierarchyRelation(
        relation_ref="context-relation:project-campaign",
        source_ref="research-project:project-1",
        target_ref="research-campaign:campaign-1",
        relation_kind="project_contains_campaign",
    )


def _experiment() -> ResearchExperiment:
    return ResearchExperiment(
        experiment_ref="research-experiment:mesh-study",
        campaign_ref="research-campaign:campaign-1",
        title="Mesh study",
        research_question="Does mesh refinement reduce residual error?",
        protocol_ref="research-protocol:mesh-v1",
        context_digest=DIGEST,
        created_at=UTC,
        hypothesis_refs=("research-hypothesis:residual-decay",),
        evidence_refs=("evidence:initial-mesh",),
    )


def _experiment_relation() -> ResearchHierarchyRelation:
    return ResearchHierarchyRelation(
        relation_ref="context-relation:campaign-experiment",
        source_ref="research-campaign:campaign-1",
        target_ref="research-experiment:mesh-study",
        relation_kind="campaign_contains_experiment",
    )


def test_campaign_persists_idempotently_and_loads_with_parent_lineage() -> None:
    client = _FakePostgreSqlCellClient()
    parent_ref = _project_revision(client)
    campaign = _campaign()
    relation = _campaign_relation()

    first = asyncio.run(
        persist_research_campaign_cellular(
            campaign,
            parent_revision_ref=parent_ref,
            relation=relation,
            postgresql_client=client,
        )
    )
    replay = asyncio.run(
        persist_research_campaign_cellular(
            campaign,
            parent_revision_ref=parent_ref,
            relation=relation,
            postgresql_client=client,
        )
    )
    loaded, revision_ref = asyncio.run(
        load_research_campaign_cellular(
            campaign.campaign_ref,
            relation_ref=relation.relation_ref,
            postgresql_client=client,
        )
    )

    assert loaded == campaign
    assert revision_ref == first.revision_ref
    assert (
        first.object_inserted
        and first.revision_inserted
        and first.relation_inserted
    )
    assert replay.idempotent_replay
    assert client.operations.index("context.revision.put") < client.operations.index(
        "context.relation.put"
    )


def test_experiment_persists_under_campaign_revision_and_loads() -> None:
    client = _FakePostgreSqlCellClient()
    project_revision_ref = _project_revision(client)
    campaign = _campaign()
    campaign_relation = _campaign_relation()
    campaign_receipt = asyncio.run(
        persist_research_campaign_cellular(
            campaign,
            parent_revision_ref=project_revision_ref,
            relation=campaign_relation,
            postgresql_client=client,
        )
    )
    experiment = _experiment()
    relation = _experiment_relation()

    receipt = asyncio.run(
        persist_research_experiment_cellular(
            experiment,
            parent_revision_ref=campaign_receipt.revision_ref,
            relation=relation,
            postgresql_client=client,
        )
    )
    loaded, revision_ref = asyncio.run(
        load_research_experiment_cellular(
            experiment.experiment_ref,
            relation_ref=relation.relation_ref,
            postgresql_client=client,
        )
    )

    assert loaded == experiment
    assert revision_ref == receipt.revision_ref
    assert client.revisions[revision_ref]["parent_revision_refs"] == [
        campaign_receipt.revision_ref
    ]


def test_partial_replay_is_not_reported_as_a_full_idempotent_replay() -> None:
    client = _FakePostgreSqlCellClient()
    parent_ref = _project_revision(client)
    campaign = _campaign()
    relation = _campaign_relation()

    first = asyncio.run(
        persist_research_campaign_cellular(
            campaign,
            parent_revision_ref=parent_ref,
            relation=relation,
            postgresql_client=client,
        )
    )
    del client.relations[relation.relation_ref]

    recovered = asyncio.run(
        persist_research_campaign_cellular(
            campaign,
            parent_revision_ref=parent_ref,
            relation=relation,
            postgresql_client=client,
        )
    )

    assert first.object_inserted and first.revision_inserted and first.relation_inserted
    assert not recovered.object_inserted
    assert not recovered.revision_inserted
    assert recovered.relation_inserted
    assert not recovered.idempotent_replay


def test_campaign_rejects_a_parent_revision_from_another_project() -> None:
    client = _FakePostgreSqlCellClient()
    wrong_parent = ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref="context-revision:other-project",
        context_ref="research-project:other-project",
        parent_revision_refs=(),
        memberships=(),
        validation_status="accepted",
        significance="minor",
        created_at=UTC,
    )
    client.revisions[wrong_parent.revision_ref] = wrong_parent.to_mapping()

    with pytest.raises(ResearchHierarchyDurabilityError, match="belong to its project"):
        asyncio.run(
            persist_research_campaign_cellular(
                _campaign(),
                parent_revision_ref=wrong_parent.revision_ref,
                relation=_campaign_relation(),
                postgresql_client=client,
            )
        )

    assert "context.object.put" not in client.operations


def test_hierarchy_load_rejects_relation_with_wrong_parent() -> None:
    client = _FakePostgreSqlCellClient()
    parent_ref = _project_revision(client)
    campaign = _campaign()
    relation = _campaign_relation()
    receipt = asyncio.run(
        persist_research_campaign_cellular(
            campaign,
            parent_revision_ref=parent_ref,
            relation=relation,
            postgresql_client=client,
        )
    )
    stored_relation = client.relations[relation.relation_ref]
    client.relations[relation.relation_ref] = {
        **stored_relation,
        "source_ref": "research-project:other",
    }

    with pytest.raises(ResearchHierarchyDurabilityError, match="relation mismatch"):
        asyncio.run(
            load_research_campaign_cellular(
                campaign.campaign_ref,
                relation_ref=relation.relation_ref,
                postgresql_client=client,
            )
        )

    assert receipt.revision_ref in client.revisions
