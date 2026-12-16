from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMPONENT = ROOT / "src/context/git_exchange_component_0289.py"
WATCHER = ROOT / "src/context/git_exchange_artifact_watcher.py"
INTAKE = ROOT / "src/context/git_exchange_server_plan_project_cellular_intake_0289.py"
BUILDER = ROOT / "src/context/autonomous_scheduler_openrc_service_0289.py"
INITIAL_WORKFLOW = (
    ROOT / "templates/github/projects-repository/.github/workflows/autodoc-controlled-research.yml"
)


def test_git_exchange_uses_periodic_git_polling_without_webhook_ingress() -> None:
    source = COMPONENT.read_text(encoding="utf-8")
    assert "GitExchangeArtifactWatcher(" in source
    assert "await self.watcher.scan_once()" in source
    assert "asyncio.start_server(" not in source
    assert "_handle_webhook_request" not in source
    assert "hmac" not in source.lower()
    assert "persist_github_webhook_delivery_cellular" not in source


def test_project_board_association_is_not_a_research_trigger() -> None:
    source = COMPONENT.read_text(encoding="utf-8")
    assert "project_v2_id" in source
    assert "project_v2_association" in source
    assert "controls_research_admission" in source
    assert "_reconcile_project_v2_statuses" not in source
    assert "project_status_strategies" not in source
    assert "SCHEDULER_ROUTE_REQUEST" not in source


def test_server_response_and_orientation_are_imported_through_shared_sql_authority() -> None:
    source = INTAKE.read_text(encoding="utf-8")
    assert "async def accept_orientation(" in source
    assert "validate_git_exchange_artifact_v2(" in source
    assert "PostgreSqlCellClient(self.scheduler)" in source
    assert "persist_research_project_snapshot_cellular(" in source
    assert "context.revision.list" in source
    assert "load_research_project_snapshot_cellular(" in source
    assert "direct child of the source Issue root" in source
    for forbidden in (
        "psycopg",
        "sqlite3",
        "CREATE TABLE",
        "EventBus(",
        "Dispatcher(",
        "build_autonomous_scheduler(",
    ):
        assert forbidden not in source


def test_watcher_reads_back_the_canonical_orientation_after_candidate_publication() -> None:
    source = WATCHER.read_text(encoding="utf-8")
    assert "_ORIENTATION_PATH" in source
    assert "on_copilot_orientation_artifact" in source
    assert "predecessor_digest" in source
    assert "GitExchangeCopilotOrientationArtifactContext" in source


def test_git_exchange_requires_the_existing_postgresql_authority_component() -> None:
    source = BUILDER.read_text(encoding="utf-8")
    assert "Git Exchange requires the PostgreSQL authority component" in source
    assert "PostgreSqlCellClient" not in source


def test_server_response_issue_cannot_reenter_the_initial_issue_workflow() -> None:
    source = INITIAL_WORKFLOW.read_text(encoding="utf-8")
    assert "!startsWith(github.event.issue.title, '[MissiPy] ')" in source
    assert "!contains(github.event.issue.body, 'autodoc:server-result:')" in source
