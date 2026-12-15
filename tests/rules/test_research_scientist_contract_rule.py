ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]


def test_portable_scientist_contracts_remain_pure_and_lab_independent() -> None:
    source = (ROOT / "src/contracts/research_scientist.py").read_text(
        encoding="utf-8"
    )
    assert "laboratory_owner_ref" in source
    assert "laboratory_qualification" in source
    assert "originating_laboratory_ref" in source
    assert "PROVISIONAL = \"provisional\"" in source
    assert "VALIDATED = \"validated\"" in source
    assert "validation_ref" in source
    for forbidden in (
        "PostgreSqlCellClient",
        "EventBus",
        "Scheduler(",
        "ComponentProxy(",
        "sqlite3",
        "psycopg",
    ):
        assert forbidden not in source

    assert "ResearchScientistComponentAptitude" in source
    assert "component-capability:" in source
    assert "ScientistAptitudeLevel" in source
    assert '"laboratory_qualification": False' in source
    assert "component_instance_ref" not in source
