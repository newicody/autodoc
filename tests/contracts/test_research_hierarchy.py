from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from contracts.research_hierarchy import (
    ResearchCampaign,
    ResearchCampaignStatus,
    ResearchExperiment,
    ResearchExperimentStatus,
    ResearchHierarchyContractError,
    ResearchHierarchyRelation,
)

UTC = "2026-12-15T12:00:00Z"
DIGEST = "a" * 64


def test_campaign_binds_to_project_and_serializes_protocol_and_budget() -> None:
    campaign = ResearchCampaign(
        campaign_ref="research-campaign:thermal-study",
        project_ref="research-project:project-1",
        title="Thermal study",
        objective="Compare validated thermal models",
        protocol_ref="research-protocol:thermal-v1",
        budget_ref="research-budget:cpu-hours-100",
        created_at=UTC,
        evidence_refs=("evidence:initial-review",),
    )

    mapping = campaign.to_mapping()
    assert mapping["schema"] == "missipy.research.campaign.v1"
    assert mapping["project_ref"] == "research-project:project-1"
    assert mapping["budget_ref"] == "research-budget:cpu-hours-100"
    assert mapping["status"] == "draft"


def test_experiment_binds_to_one_campaign_and_reproducible_context() -> None:
    experiment = ResearchExperiment(
        experiment_ref="research-experiment:mesh-convergence",
        campaign_ref="research-campaign:thermal-study",
        title="Mesh convergence",
        research_question="How does mesh density affect the residual?",
        protocol_ref="research-protocol:thermal-v1",
        context_digest=DIGEST,
        created_at=UTC,
        status=ResearchExperimentStatus.READY,
        hypothesis_refs=("research-hypothesis:residual-decay",),
    )

    mapping = experiment.to_mapping()
    assert mapping["campaign_ref"] == "research-campaign:thermal-study"
    assert mapping["context_digest"] == DIGEST
    assert mapping["status"] == "ready"


def test_hierarchy_relations_enforce_project_campaign_experiment_direction() -> None:
    project_campaign = ResearchHierarchyRelation(
        relation_ref="context-relation:project-campaign",
        source_ref="research-project:project-1",
        target_ref="research-campaign:campaign-1",
        relation_kind="project_contains_campaign",
    )
    campaign_experiment = ResearchHierarchyRelation(
        relation_ref="context-relation:campaign-experiment",
        source_ref="research-campaign:campaign-1",
        target_ref="research-experiment:experiment-1",
        relation_kind="campaign_contains_experiment",
        context_revision_ref="context-revision:revision-1",
    )

    assert project_campaign.to_mapping()["relation_kind"] == "project_contains_campaign"
    assert campaign_experiment.to_mapping()["target_ref"] == (\n        "research-experiment:experiment-1"\n    )\n    assert campaign_experiment.to_mapping()["context_revision_ref"] == (\n        "context-revision:revision-1"\n    )


def test_campaign_is_immutable_and_normalizes_reference_sequences() -> None:
    campaign = ResearchCampaign(
        campaign_ref="research-campaign:campaign-1",
        project_ref="research-project:project-1",
        title="Campaign",
        objective="Objective",
        protocol_ref="research-protocol:v1",
        created_at=UTC,
        evidence_refs=["evidence:a"],  # type: ignore[arg-type]
    )

    assert campaign.evidence_refs == ("evidence:a",)
    with pytest.raises(FrozenInstanceError):
        campaign.title = "mutated"  # type: ignore[misc]


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"project_ref": "research-campaign:wrong"}, "research-project"),
        ({"protocol_ref": ""}, "research-protocol"),
        ({"created_at": "2026-12-15T12:00:00"}, "UTC"),
    ],
)
def test_campaign_rejects_invalid_identity_and_timestamp(
    kwargs: dict[str, str], message: str
) -> None:
    values: dict[str, object] = {
        "campaign_ref": "research-campaign:campaign-1",
        "project_ref": "research-project:project-1",
        "title": "Campaign",
        "objective": "Objective",
        "protocol_ref": "research-protocol:v1",
        "created_at": UTC,
    }
    values.update(kwargs)
    with pytest.raises(ResearchHierarchyContractError, match=message):
        ResearchCampaign(**values)  # type: ignore[arg-type]


def test_experiment_rejects_invalid_context_digest_and_duplicate_hypotheses() -> None:
    with pytest.raises(ResearchHierarchyContractError, match="SHA-256"):
        ResearchExperiment(
            experiment_ref="research-experiment:exp-1",
            campaign_ref="research-campaign:campaign-1",
            title="Experiment",
            research_question="Question?",
            protocol_ref="research-protocol:v1",
            context_digest="not-a-digest",
            created_at=UTC,
        )

    with pytest.raises(ResearchHierarchyContractError, match="unique"):
        ResearchExperiment(
            experiment_ref="research-experiment:exp-1",
            campaign_ref="research-campaign:campaign-1",
            title="Experiment",
            research_question="Question?",
            protocol_ref="research-protocol:v1",
            context_digest=DIGEST,
            created_at=UTC,
            hypothesis_refs=(
                "research-hypothesis:h1",
                "research-hypothesis:h1",
            ),
        )


def test_relation_rejects_invalid_edge_direction_and_unknown_kind() -> None:
    with pytest.raises(ResearchHierarchyContractError, match="research-project"):
        ResearchHierarchyRelation(
            relation_ref="context-relation:bad",
            source_ref="research-campaign:c1",
            target_ref="research-project:p1",
            relation_kind="project_contains_campaign",
        )

    with pytest.raises(ResearchHierarchyContractError, match="unsupported"):
        ResearchHierarchyRelation(
            relation_ref="context-relation:bad",
            source_ref="research-project:p1",
            target_ref="research-experiment:e1",
            relation_kind="project_contains_experiment",
        )
