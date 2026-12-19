from pathlib import Path

from configobj import ConfigObj

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config/components.ini"
PATHS = ROOT / "config/paths.ini"


def _config():
    return ConfigObj(
        str(CONFIG),
        encoding="utf-8",
        interpolation=False,
        list_values=True,
    )


def _paths():
    return ConfigObj(
        str(PATHS),
        encoding="utf-8",
        interpolation=False,
        list_values=True,
    )


def _is_true(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().casefold() in {"1", "true", "yes", "on"}


def _as_list(value: object) -> list[str]:
    if isinstance(value, (tuple, list)):
        return [str(item).strip() for item in value if str(item).strip()]
    normalized = str(value).strip()
    return [normalized] if normalized else []


def test_0275_r8_r1_preserves_the_locked_0272_scan_contract() -> None:
    parser = _config()["github_project_v2_query_only"]
    paths = _paths()["paths"]["github_project_v2_query_only"]

    assert parser["artifact_source"]["repositories"] == "newicody/projects"
    assert parser["artifact_source"]["workflow_name"] == "autodoc-ticket-artifact.yml"
    assert (
        parser["artifact_source"]["artifact_name_prefix"]
        == "autodoc-ticket-artifact-"
    )
    assert (
        parser["artifact_source"]["trigger_source"]
        == "github_action_on_ticket_event"
    )
    assert int(parser["scan"]["interval_minutes"]) == 10
    assert (
        paths["scan_command"]
        == "tools/run_github_project_v2_query_only_snapshot_0272.py "
        "--execute --policy-decision-id "
        "policy:0272:fcron-project-v2-query-only"
    )


def test_0275_r8_r1_preserves_0272_readiness_and_safety_defaults() -> None:
    parser = _config()["github_project_v2_query_only"]

    assert _as_list(parser["safety"]["allowed_repositories"]) == ["newicody/projects"]
    readiness = parser["deployment_readiness"]
    assert readiness["workflow_repository"] == "newicody/projects"
    assert readiness["workflow_name"] == "autodoc-ticket-artifact.yml"
    assert readiness["require_actions_deployment"] == "false"


def test_0275_r8_r1_keeps_the_new_dispatch_scope_isolated() -> None:
    config = _config()
    project = config["github_project_v2_query_only"]
    dispatch = config["github_projects_workflow_dispatch"]["workflow_dispatch"]

    assert "workflow_dispatch" not in project
    assert dispatch["repository"] == "newicody/projects"
    assert dispatch["workflow_name"] == "autodoc-controlled-research.yml"
    assert dispatch["target_status"] == "En cours"
    assert _is_true(dispatch["allow_workflow_dispatch"]) is False
    assert _is_true(dispatch["allow_remote_mutation"]) is False

    safety = project["safety"]
    assert _is_true(safety["query_only"]) is True
    assert _is_true(safety["graphql_mutation_allowed"]) is False
    assert _is_true(safety["allow_workflow_dispatch"]) is False
    assert _is_true(safety["allow_remote_mutation"]) is False


def test_change_handoff_runner_uses_four_file_application_configuration() -> None:
    source = (
        ROOT / "tools" / "build_github_project_v2_change_handoffs_0272.py"
    ).read_text(encoding="utf-8")
    lowered = source.lower()

    assert "load_application_configuration" in source
    assert "application_configuration.components" in source
    assert "application_configuration.paths" in source
    assert "handoff_report_path" in source
    assert "--config-root" in source
    assert "configparser" not in lowered
    assert "config/github_project_v2_query_only.example.ini" not in source
    assert "config.ini" not in source
