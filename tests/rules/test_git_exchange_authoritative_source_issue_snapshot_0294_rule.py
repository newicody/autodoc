from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INTAKE = ROOT / "src/context/git_exchange_server_plan_project_cellular_intake_0289.py"
COMPONENT = ROOT / "src/context/git_exchange_component_0289.py"
PUBLISHER = ROOT / "tools/publish_git_exchange_server_issue.py"
INTAKE_TESTS = ROOT / "tests/context/test_git_exchange_server_plan_project_cellular_intake_0289.py"
PUBLISHER_TESTS = ROOT / "tests/tools/test_publish_git_exchange_server_issue.py"
ARCHITECTURE = ROOT / "doc/architecture/GIT_ARTIFACT_EXCHANGE.md"
RULE = ROOT / "doc/history/code-rules/0294_git_exchange_authoritative_source_issue_snapshot_rule.md"


def test_authoritative_source_issue_is_linked_and_read_back_before_admission() -> None:
    intake = INTAKE.read_text(encoding="utf-8")
    component = COMPONENT.read_text(encoding="utf-8")
    publisher = PUBLISHER.read_text(encoding="utf-8")
    intake_tests = INTAKE_TESTS.read_text(encoding="utf-8")
    publisher_tests = PUBLISHER_TESTS.read_text(encoding="utf-8")
    architecture = ARCHITECTURE.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    for token in (
        "request_artifact_ref",
        "_read_authoritative_source_issue",
        "_persist_authoritative_source_issue",
        "context.artifact.put",
        "context.artifact.get",
        "iter_artifact_chunks",
        '"authoritative_source_issue": {',
        "live source Issue no longer matches the original authoritative request",
    ):
        assert token in intake
    assert intake.index("source_issue = await self._read_authoritative_source_issue(") < (
        intake.index("source_issue_artifact = await self._persist_authoritative_source_issue(")
    ) < intake.index('"authoritative_source_issue": {') < intake.index(
        "proposal=project_proposal"
    )
    assert "issue_reader=self._github_api_json" in component
    assert '"request_artifact_ref": advisory.get("request_artifact_ref")' in publisher
    assert "test_source_issue_must_match_the_initial_authoritative_request" in intake_tests
    assert "test_canonical_orientation_is_retrieved_and_persisted_before_scheduler_proposal" in intake_tests
    assert 'captured["payload"]["request"]["request_artifact_ref"]' in publisher_tests
    assert "aucune admission" in architecture
    assert "Aucun accès réseau direct" in rule
