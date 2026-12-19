from __future__ import annotations

import shutil
import sys
from pathlib import Path

from context.application_configuration_0293 import load_application_configuration
from tools import build_github_actions_artifact_scan_config_0287 as tool


def _application_configuration(tmp_path: Path, *, fetch_workflow: str | None = None):
    config_root = tmp_path / "config"
    config_root.mkdir()
    for name in (
        "components.ini",
        "love_installed_runtime.ini",
        "scheduler.ini",
        "language_models.ini",
        "paths.ini",
    ):
        shutil.copy(
            Path(__file__).resolve().parents[2] / "config" / name,
            config_root / name,
        )

    paths_path = config_root / "paths.ini"
    paths_text = paths_path.read_text(encoding="utf-8")
    paths_text = paths_text.replace(
        "repository_root = .",
        f"repository_root = {tmp_path}",
        1,
    )
    paths_text = paths_text.replace(
        "/home/eric/projet/git/autodoc",
        str(tmp_path),
    )
    paths_text = paths_text.replace(
        "/home/eric/python/bin/python",
        sys.executable,
    )
    paths_text = paths_text.replace(
        "config_output_path = .var/config/github_actions_artifact_scan.ini",
        "config_output_path = .var/config/generated-scan.ini",
    )
    paths_text = paths_text.replace(
        "state_path = .var/github/actions_artifacts/state/index.json",
        f"state_path = {tmp_path / 'scan-state/index.json'}",
    )
    paths_text = paths_text.replace(
        "inbox_dir = .var/github/actions_artifacts/inbox",
        f"inbox_dir = {tmp_path / 'scan-inbox'}",
    )
    paths_text = paths_text.replace(
        "fcron_table_path = .var/fcron/autodoc-github-actions-artifact-scan.fcrontab",
        f"fcron_table_path = {tmp_path / 'scan.fcrontab'}",
    )
    paths_path.write_text(paths_text, encoding="utf-8")

    if fetch_workflow is not None:
        config_path = config_root / "components.ini"
        config_text = config_path.read_text(encoding="utf-8")
        marker = "[github_artifact_server_fetch]"
        start = config_text.index(marker)
        end = config_text.find("\n[", start + len(marker))
        if end < 0:
            end = len(config_text)
        section = config_text[start:end].replace(
            "workflow_name = autodoc-ticket-artifact.yml",
            f"workflow_name = {fetch_workflow}",
        )
        config_path.write_text(
            config_text[:start] + section + config_text[end:],
            encoding="utf-8",
        )
    return load_application_configuration(config_root)


def test_builder_validates_central_source_sections_without_writing_an_ini(
    tmp_path: Path,
) -> None:
    application_configuration = _application_configuration(tmp_path)
    output = tmp_path / "artifact-scan.ini"

    result = tool.build_artifact_scan_config_report(
        application_configuration=application_configuration,
        output=output,
        working_directory=tmp_path,
        python_executable=sys.executable,
        execute=True,
    )

    assert result["valid"] is True
    assert result["status"] == "validated-from-central-config"
    assert output.is_file() is False
    assert result["repository"] == "newicody/projects"
    assert result["workflow_name"] == "autodoc-ticket-artifact.yml"
    assert "copilot_opinion_policy = advisory_only" in result["content"]
    assert result["scan_command"] == (
        "tools/run_github_actions_artifact_scan_once_live_0272.py"
    )
    assert result["boundaries"]["local_config_write_performed"] is False
    assert result["boundaries"]["token_value_read"] is False
    assert f"state_path = {tmp_path / 'scan-state/index.json'}" in result["content"]
    assert f"inbox_dir = {tmp_path / 'scan-inbox'}" in result["content"]
    assert f"fcron_table_path = {tmp_path / 'scan.fcrontab'}" in result["content"]


def test_builder_cli_defaults_to_configured_output_path(tmp_path: Path, capsys) -> None:
    application_configuration = _application_configuration(tmp_path)
    result = tool.main(
        [
            "--config-root",
            str(application_configuration.config_root),
            "--format",
            "json",
        ]
    )
    assert result == 0
    payload = __import__("json").loads(capsys.readouterr().out)
    assert payload["output"] == str(tmp_path / ".var/config/generated-scan.ini")
    assert not (tmp_path / ".var/config/generated-scan.ini").exists()


def test_plan_mode_does_not_write(tmp_path: Path) -> None:
    application_configuration = _application_configuration(tmp_path)
    output = tmp_path / "artifact-scan.ini"

    result = tool.build_artifact_scan_config_report(
        application_configuration=application_configuration,
        output=output,
        working_directory=tmp_path,
        python_executable=sys.executable,
        execute=False,
    )

    assert result["valid"] is True
    assert result["status"] == "plan-complete"
    assert output.exists() is False
    assert result["boundaries"]["local_config_write_performed"] is False


def test_central_alignment_mismatch_is_blocked(tmp_path: Path) -> None:
    application_configuration = _application_configuration(
        tmp_path,
        fetch_workflow="another-workflow.yml",
    )
    output = tmp_path / "artifact-scan.ini"

    result = tool.build_artifact_scan_config_report(
        application_configuration=application_configuration,
        output=output,
        working_directory=tmp_path,
        python_executable=sys.executable,
        execute=True,
    )

    assert result["valid"] is False
    assert result["status"] == "blocked"
    assert output.exists() is False
    assert (
        "workflow_name mismatch between project and fetch configs"
        in result["issues"]
    )


def test_central_config_and_tool_keep_scan_boundaries() -> None:
    root = Path(__file__).resolve().parents[2]
    source = Path(tool.__file__).read_text(encoding="utf-8")
    central = (root / "config/components.ini").read_text(encoding="utf-8")
    paths = (root / "config/paths.ini").read_text(encoding="utf-8")

    assert "workflow_name = autodoc-ticket-artifact.yml" in central
    assert "history_mode = append_only" in central
    assert "allow_remote_mutation = false" in central
    assert "allow_sql_write = false" in central
    assert "allow_qdrant_write = false" in central
    assert "scan_command = tools/run_github_actions_artifact_scan_once_live_0272.py" in paths
    assert "_repository_root(application_configuration.paths)" in source
    assert "_absolute_output(output_path, repository_root)" in source
    assert "repository_root / expanded" in source

    for forbidden in (
        "subprocess.run(",
        "requests.",
        "psycopg.connect(",
        "QdrantClient(",
        "Scheduler(",
        "gh auth token",
        "write_text(",
        "from configobj import",
        "import configobj",
        "configobj(",
    ):
        assert forbidden not in source.lower()
