from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/contracts/research_hierarchy.py"


def test_hierarchy_contracts_are_immutable_typed_and_serializable() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    for marker in (
        "class ResearchCampaign(",
        "class ResearchExperiment(",
        "class ResearchHierarchyRelation(",
        "ResearchCampaignStatus",
        "ResearchExperimentStatus",
        "missipy.research.campaign.v1",
        "missipy.research.experiment.v1",
        "missipy.research.hierarchy_relation.v1",
    ):
        assert marker in source
    assert source.count("@dataclass(frozen=True, slots=True)") == 3
    assert "def to_mapping(" in source


def test_contract_layer_does_not_take_runtime_or_persistence_authority() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    for forbidden in (
        "Scheduler(",
        "EventBus(",
        "PostgreSqlCellClient",
        "psycopg",
        "sqlite3",
        "qdrant",
        "openvino",
        "subprocess",
        "requests",
        "httpx",
    ):
        assert forbidden not in source


def test_campaign_experiment_parentage_and_context_are_explicit() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    for marker in (
        '"project_ref": self.project_ref',
        '"campaign_ref": self.campaign_ref',
        '"context_digest": self.context_digest',
        '"relation_kind": self.relation_kind',
        '"evidence_refs": list(self.evidence_refs)',
    ):
        assert marker in source
