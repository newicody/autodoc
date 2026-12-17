from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INTAKE = ROOT / "src/context/git_exchange_server_plan_project_cellular_intake_0289.py"
COMPONENT = ROOT / "src/context/git_exchange_component_0289.py"
SCHEDULER_BUILDER = ROOT / "src/context/autonomous_scheduler_openrc_service_0289.py"
OPENRC_RUNNER = ROOT / "tools/run_autonomous_scheduler_openrc_0289.py"
PERSISTENCE = ROOT / "src/context/github_research_love_intake_persistence_0287.py"
RECEIVER = ROOT / "src/context/git_exchange_server_plan_artifact_receiver.py"
FORM = ROOT / "templates/github/projects-repository/.github/ISSUE_TEMPLATE/research.yml"
INTAKE_TESTS = ROOT / "tests/context/test_git_exchange_server_plan_project_cellular_intake_0289.py"
ARCHITECTURE = ROOT / "doc/architecture/GIT_ARTIFACT_EXCHANGE.md"
RULE = ROOT / "doc/history/code-rules/0295_authoritative_github_love_intake_rule.md"


def test_authoritative_github_issue_becomes_a_durable_non_admitted_love_intake() -> None:
    intake = INTAKE.read_text(encoding="utf-8")
    component = COMPONENT.read_text(encoding="utf-8")
    scheduler_builder = SCHEDULER_BUILDER.read_text(encoding="utf-8")
    openrc_runner = OPENRC_RUNNER.read_text(encoding="utf-8")
    persistence = PERSISTENCE.read_text(encoding="utf-8")
    receiver = RECEIVER.read_text(encoding="utf-8")
    form = FORM.read_text(encoding="utf-8")
    tests = INTAKE_TESTS.read_text(encoding="utf-8")
    architecture = ARCHITECTURE.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    for token in (
        "_parse_authoritative_issue_request",
        "_persist_love_research_intake",
        "LoveStudyRequest(",
        "SpecialistTaskRequest(",
        "LaboratoryVisitRequest(",
        "build_github_research_love_intake_bundle(",
        "persist_github_research_love_intake_cellular(",
        "proposal_only",
        "execution_authorized",
    ):
        assert token in intake
    assert "base_revision_ref=settings.base_revision_ref" in openrc_runner
    assert "git_exchange_base_revision_ref" in scheduler_builder
    assert "base_revision_ref=base_revision_ref" in component
    assert "context.artifact.get" in persistence
    assert "durable_love_intake_ref" in receiver
    assert "label: Niveau de contexte" in form
    assert "required: true" in form
    assert "test_authoritative_issue_parser_requires_context_level" in tests
    assert 'assert intake.last_love_intake_receipt["action"] == "replay"' in tests
    assert "aucune admission" in architecture
    assert "Aucun nouveau store" in rule
