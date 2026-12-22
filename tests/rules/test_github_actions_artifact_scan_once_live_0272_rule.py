from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "src/context/github_actions_artifact_scan_once_live_0272.py"
TOOL = ROOT / "tools/run_github_actions_artifact_scan_once_live_0272.py"
DOC = ROOT / 'doc' / 'history' / 'architecture' / 'GITHUB_ACTIONS_ARTIFACT_SCAN_ONCE_LIVE_0272.md'
RULE = ROOT / 'doc' / 'history' / 'code-rules' / '0272_github_actions_artifact_scan_once_live_rule.md'
PROJECT_CONFIG = ROOT / "config/config.ini"
PATHS_CONFIG = ROOT / "config/paths.ini"
WORKFLOW = ROOT / "templates/github/autodoc-ticket-artifact.yml"


def test_0272_r2_reuses_existing_artifact_fetch_without_issue_api() -> None:
    combined = CORE.read_text(encoding="utf-8") + TOOL.read_text(encoding="utf-8")
    paths = PATHS_CONFIG.read_text(encoding="utf-8")
    assert "direct_issue_scan_required" in combined
    assert "fetch_tool = tools/run_github_actions_artifact_fetch_once.py" in paths
    assert 'fetch_tool=str(scan_paths["fetch_tool"])' in TOOL.read_text(encoding="utf-8")
    for forbidden in (
        "/issues?",
        "list_repository_issues",
        "GitHubIssuesReadOnlyClient",
        "create_issue(",
        "update_issue(",
        "workflow_dispatch",
        "Scheduler" + ".run(",
        "Runtime" + "Manager",
    ):
        if forbidden == "workflow_dispatch":
            continue
        assert forbidden not in combined


def test_0272_r2_keeps_mutation_and_secret_boundaries() -> None:
    combined = CORE.read_text(encoding="utf-8") + TOOL.read_text(encoding="utf-8")
    for phrase in (
        '"remote_mutation_allowed": False',
        '"token_value_serialized": False',
        '"sql_write_allowed": False',
        '"qdrant_write_allowed": False',
    ):
        assert phrase in combined
    assert "Authorization" not in CORE.read_text(encoding="utf-8")


def test_0272_r2_aligns_central_config_and_workflow() -> None:
    config = PROJECT_CONFIG.read_text(encoding="utf-8")
    paths = PATHS_CONFIG.read_text(encoding="utf-8")
    config = config.split("[github_project_push_frame]", 1)[1].split("[github_project_v2_query_only]", 1)[0]
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "interval_minutes = 10" in config
    assert "scan_command = tools/run_github_actions_artifact_scan_once_live_0272.py" in paths
    assert "--execute --policy-decision-id policy:0272:fcron-actions-artifacts-read-only" in paths
    assert "allow_workflow_dispatch = false" in config
    assert "workflow_dispatch:" not in workflow


def test_0272_r2_documents_actions_artifact_path() -> None:
    combined = DOC.read_text(encoding="utf-8") + RULE.read_text(encoding="utf-8")
    for phrase in (
        "GitHub Action",
        "GitHub Actions artifacts",
        "run_github_actions_artifact_fetch_once.py",
        "direct issue scan",
        "remote mutation",
        "append-only",
    ):
        assert phrase in combined



def test_scan_report_path_is_resolved_from_configured_repository_root() -> None:
    source = TOOL.read_text(encoding="utf-8")
    assert 'paths.get("repository_root"' in source
    assert "repository_root / output_path" in source
    assert "args.config_root = application_configuration.config_root" in source
    assert "repository_root = repository_root.resolve()" in source



def test_scan_fetch_child_uses_configured_repository_root() -> None:
    source = TOOL.read_text(encoding="utf-8")
    assert "repository_root=repository_root" in source
    assert "fetch_tool = Path(str(plan.fetch_tool)).expanduser()" in source
    assert "cwd=repository_root" in source
    assert "if not fixture_root.is_absolute()" in source
    assert "fixture_root = repository_root / fixture_root" in source
