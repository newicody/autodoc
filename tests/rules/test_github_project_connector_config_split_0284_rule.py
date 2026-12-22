from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CENTRAL_CONFIG = ROOT / "config/components.ini"
BUNDLE_README = ROOT / "templates/github/projects-repository/README.md"
INSTALLATION = ROOT / "templates/github/projects-repository/INSTALLATION.md"
REPORT = ROOT / "PHASE0284_R1_R3_GITHUB_PROJECT_CONNECTOR_CONFIG_SPLIT_REPORT.md"


def test_query_only_and_dispatch_configs_are_separate() -> None:
    central = CENTRAL_CONFIG.read_text(encoding="utf-8")
    query = central.split("[github_project_v2_query_only]", 1)[1].split("[github_projects_workflow_dispatch]", 1)[0]
    dispatch = central.split("[github_projects_workflow_dispatch]", 1)[1]

    assert "[[workflow_dispatch]]" not in query
    assert "query_only = true" in query
    assert "graphql_mutation_allowed = false" in query
    assert "[[workflow_dispatch]]" in dispatch
    assert "repository = newicody/projects" in dispatch
    assert "allow_workflow_dispatch = false" in dispatch
    assert "allow_remote_mutation = false" in dispatch



def test_examples_no_longer_reference_retired_repository() -> None:
    combined = CENTRAL_CONFIG.read_text(encoding="utf-8")

    assert "newicody/autodoc-ideas" not in combined
    assert "repositories = newicody/projects" in combined


def test_projects_bundle_has_cumulative_installation_guide() -> None:
    readme = BUNDLE_README.read_text(encoding="utf-8")
    installation = INSTALLATION.read_text(encoding="utf-8")

    assert "INSTALLATION.md" in readme
    assert "Deux installations indépendantes" in installation
    assert "tools/install_github_projects_bundle.py" in installation
    assert "tools/install_github_projectv2.py" in installation
    assert "AUTODOC_BUNDLE_INSTALL_TOKEN" in installation
    assert "AUTODOC_PROJECT_TOKEN" in installation
    assert "Ne pas utiliser `--delete`" in installation
    assert "AUTODOC_COPILOT_ADVISORY_ENABLED=true" not in installation


def test_phase_declares_no_runtime_or_scheduler_change() -> None:
    report = REPORT.read_text(encoding="utf-8")

    assert "scheduler_modified: false" in report
    assert "new_project_mode_added_to_autodoc: false" in report
    assert "active_projects_workflow_added_to_autodoc_root: false" in report
    assert "live_path_status: n/a" in report
    assert "external_library_added: false" in report
