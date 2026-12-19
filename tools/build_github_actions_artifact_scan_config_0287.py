#!/usr/bin/env python3
"""Render a GitHub Actions artifact-scan configuration from central settings.

The ProjectV2 query-only snapshot and GitHub Actions artifact scan are
different operational surfaces. This tool reuses the already-loaded central
ConfigObj settings from ApplicationConfiguration, keeps their common
GitHub/project/artifact identity aligned, and validates the rendered scan
settings through the existing 0165/0272 contracts.

The generated INI is returned in the report (or printed with --format ini);
it is not written to disk. The four central INI files remain the runtime source
of truth. This tool never reads a token value and performs no GitHub, SQL,
Qdrant, Scheduler or laboratory operation.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from context.application_configuration_0293 import load_application_configuration
from context.github_actions_artifact_scan_once_live_0272 import (
    GitHubActionsArtifactScanCommand,
    GitHubActionsArtifactScanSnapshot,
    build_github_actions_artifact_scan_plan,
)
from context.github_artifact_server_fetch_config import (
    GitHubArtifactServerFetchConfig,
    load_github_artifact_server_fetch_config,
)
from context.github_project_push_frame_config import (
    GithubArtifactScanConfig,
    build_github_artifact_scan_config,
    load_github_artifact_scan_config,
)

SCHEMA = "missipy.github_actions.artifact_scan_config_builder.v1"


class GitHubActionsArtifactScanConfigBuildError(RuntimeError):
    """Raised when source configs cannot form one aligned scan surface."""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-root", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--working-directory", type=Path, default=None)
    parser.add_argument("--python-executable", default=None)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument(
        "--format",
        choices=("json", "summary", "ini"),
        default="summary",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(
        tuple(sys.argv[1:] if argv is None else argv)
    )
    output_path = args.output
    repository_root = _REPO_ROOT
    try:
        application_configuration = (
            load_application_configuration(args.config_root)
            if args.config_root is not None
            else load_application_configuration()
        )
        repository_root = _repository_root(application_configuration.paths)
        scan_paths = application_configuration.paths["github_actions_artifact_scan"]
        output_path = output_path or _configured_path(scan_paths, "config_output_path")
        working_directory = args.working_directory or _configured_path(
            scan_paths,
            "working_directory",
        )
        python_executable = args.python_executable or _required_path_value(
            application_configuration.paths,
            "python_executable",
        )
        payload = build_artifact_scan_config_report(
            application_configuration=application_configuration,
            output=_absolute_output(output_path, repository_root),
            working_directory=_absolute_working_directory(working_directory, repository_root),
            python_executable=str(python_executable),
            execute=bool(args.execute),
        )
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        payload = {
            "schema": SCHEMA,
            "valid": False,
            "mode": "execute" if args.execute else "plan",
            "status": "failed",
            "issues": [f"{type(exc).__name__}: {exc}"],
            "output": (
                str(_absolute_output(output_path, repository_root))
                if output_path is not None
                else ""
            ),
            "boundaries": _boundaries(written=False),
        }

    _emit(payload, args.format)
    return 0 if payload.get("valid") is True else 2


def build_artifact_scan_config_report(
    *,
    application_configuration: object,
    output: Path,
    working_directory: Path,
    python_executable: str,
    execute: bool,
) -> dict[str, Any]:
    configuration = getattr(application_configuration, "components", {})
    paths = getattr(application_configuration, "paths", {})
    project = load_github_artifact_scan_config(
        configuration["github_project_v2_query_only"],
        paths["github_project_v2_query_only"],
        python_executable=python_executable,
        config_path=application_configuration.config_root / "components.ini",
    )
    fetch = load_github_artifact_server_fetch_config(
        configuration["github_artifact_server_fetch"],
        paths["github_artifact_server_fetch"],
        config_path=application_configuration.config_root / "components.ini",
    )
    issues = _alignment_issues(project, fetch)

    scan_paths = paths["github_actions_artifact_scan"]
    payload_mapping = _generated_mapping(
        project=project,
        fetch=fetch,
        scan_paths=scan_paths,
        working_directory=working_directory,
        python_executable=python_executable,
    )
    generated = build_github_artifact_scan_config(
        output,
        payload_mapping,
    )
    plan = build_github_actions_artifact_scan_plan(
        _snapshot(
            generated,
            fetch,
            fetch_tool=str(paths["github_actions_artifact_scan"]["fetch_tool"]),
            scan_command=_required_path_value(scan_paths, "scan_command"),
        ),
        GitHubActionsArtifactScanCommand(execute=False),
    )
    issues.extend(plan.issues)

    rendered = _render_ini(payload_mapping)
    valid = not issues
    written = False
    status = "plan-complete" if valid else "blocked"

    if execute and valid:
        status = "validated-from-central-config"

    return {
        "schema": SCHEMA,
        "valid": valid,
        "mode": "execute" if execute else "plan",
        "status": status,
        "issues": list(dict.fromkeys(issues)),
        "project_config": str(project.config_path),
        "fetch_config": str(fetch.config_path),
        "output": str(output),
        "scan_command": generated.scan_command,
        "repository": generated.external_repository,
        "workflow_name": generated.workflow_name,
        "artifact_name_prefix": generated.artifact_name_prefix,
        "token_env": generated.token_env,
        "api_url": generated.api_url,
        "project_url": generated.project_url,
        "working_directory": str(generated.working_directory),
        "python_executable": generated.python_executable,
        "content": rendered,
        "central_configuration_reused": True,
        "boundaries": _boundaries(
            written=written,
            scan_command=generated.scan_command,
        ),
    }


def _alignment_issues(
    project: GithubArtifactScanConfig,
    fetch: GitHubArtifactServerFetchConfig,
) -> list[str]:
    pairs = (
        ("repository", project.external_repository, fetch.external_repository),
        ("project_url", project.project_url, fetch.project_url),
        ("workflow_name", project.workflow_name, fetch.workflow_name),
        (
            "artifact_name_prefix",
            project.artifact_name_prefix,
            fetch.artifact_name_prefix,
        ),
        ("token_env", project.token_env, fetch.token_env),
        (
            "api_url",
            project.api_url.rstrip("/"),
            fetch.api_url.rstrip("/"),
        ),
    )
    issues = [
        f"{name} mismatch between project and fetch configs"
        for name, project_value, fetch_value in pairs
        if project_value != fetch_value
    ]
    if project.external_repository not in fetch.allowed_repositories:
        issues.append("repository missing from fetch allow-list")
    if project.external_repository not in project.allowed_repositories:
        issues.append("repository missing from project allow-list")
    return issues


def _generated_mapping(
    *,
    project: GithubArtifactScanConfig,
    fetch: GitHubArtifactServerFetchConfig,
    scan_paths: Mapping[str, Any],
    working_directory: Path,
    python_executable: str,
) -> dict[str, dict[str, object]]:
    normalized_python = python_executable.strip()
    if not normalized_python:
        raise GitHubActionsArtifactScanConfigBuildError(
            "python-executable must not be empty"
        )
    return {
        "github": {
            "token_env": fetch.token_env,
            "api_url": fetch.api_url,
        },
        "project": {
            "url": fetch.project_url,
            "owner": project.project_owner,
            "number": project.project_number,
        },
        "artifact_source": {
            "repositories": fetch.external_repository,
            "workflow_name": fetch.workflow_name,
            "artifact_name_prefix": fetch.artifact_name_prefix,
            "trigger_source": "github_action_on_ticket_event",
        },
        "scan": {
            "mode": "fcron",
            "interval_minutes": 10,
            "working_directory": str(working_directory),
            "python_executable": normalized_python,
            "scan_command": _required_path_value(scan_paths, "scan_command"),
            "state_path": _required_path_value(scan_paths, "state_path"),
            "inbox_dir": _required_path_value(scan_paths, "inbox_dir"),
            "fcron_table_path": _required_path_value(
                scan_paths,
                "fcron_table_path",
            ),
        },
        "safety": {
            "allowed_repositories": fetch.external_repository,
            "read_only_scan": "true",
            "query_only": "true",
            "graphql_mutation_allowed": "false",
            "allow_workflow_dispatch": "false",
            "allow_remote_mutation": "false",
            "allow_sql_write": "false",
            "allow_qdrant_write": "false",
        },
        "pipeline": {
            "context_option_names": ", ".join(
                project.context_option_names
            ),
            "copilot_preliminary_opinion": (
                "true"
                if project.copilot_preliminary_opinion
                else "false"
            ),
            "copilot_opinion_policy": project.copilot_opinion_policy,
            "history_mode": "append_only",
        },
    }


def _snapshot(
    project: GithubArtifactScanConfig,
    fetch: GitHubArtifactServerFetchConfig,
    *,
    fetch_tool: str,
    scan_command: str,
) -> GitHubActionsArtifactScanSnapshot:
    return GitHubActionsArtifactScanSnapshot(
        project_config_path=str(project.config_path),
        fetch_config_path=str(fetch.config_path),
        repository=project.external_repository,
        fetch_repository=fetch.external_repository,
        project_url=project.project_url,
        fetch_project_url=fetch.project_url,
        workflow_name=project.workflow_name,
        fetch_workflow_name=fetch.workflow_name,
        artifact_name_prefix=project.artifact_name_prefix,
        fetch_artifact_name_prefix=fetch.artifact_name_prefix,
        token_env=project.token_env,
        fetch_token_env=fetch.token_env,
        api_url=project.api_url,
        fetch_api_url=fetch.api_url,
        allowed_repositories=project.allowed_repositories,
        fetch_allowed_repositories=fetch.allowed_repositories,
        scan_command=scan_command,
        history_mode=project.history_mode,
        dataset_root=str(fetch.dataset.root),
        dataset_state_path=str(fetch.dataset.state_path),
        fetch_tool=fetch_tool,
        read_only_scan=True,
        read_only_fetch=True,
        allow_workflow_dispatch=False,
        allow_remote_mutation=False,
        allow_sql_write=False,
        allow_qdrant_write=False,
    )


def _render_ini(
    payload: Mapping[str, Mapping[str, object]],
) -> str:
    lines: list[str] = [
        "# Dedicated GitHub Actions artifact scan configuration.",
        "# Generated locally; no token value is stored.",
        "",
    ]
    for section, values in payload.items():
        lines.append(f"[{section}]")
        for key, value in values.items():
            lines.append(f"{key} = {value}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _repository_root(paths: Mapping[str, Any]) -> Path:
    root = Path(_required_path_value(paths, "repository_root")).expanduser()
    return (root if root.is_absolute() else _REPO_ROOT / root).resolve()


def _absolute_output(path: Path, repository_root: Path) -> Path:
    expanded = path.expanduser()
    return expanded if expanded.is_absolute() else repository_root / expanded


def _absolute_working_directory(path: Path, repository_root: Path) -> Path:
    expanded = path.expanduser()
    return expanded if expanded.is_absolute() else (repository_root / expanded).resolve()


def _configured_path(paths: Mapping[str, Any], key: str) -> Path:
    return Path(_required_path_value(paths, key)).expanduser()


def _required_path_value(paths: Mapping[str, Any], key: str) -> str:
    value = str(paths.get(key, "")).strip()
    if not value:
        raise ValueError(f"paths.ini requires {key}")
    return value


def _boundaries(
    *,
    written: bool,
    scan_command: str | None = None,
) -> dict[str, object]:
    return {
        "local_config_write_performed": written,
        "source_configs_modified": False,
        "token_value_read": False,
        "token_value_serialized": False,
        "github_api_called": False,
        "remote_mutation_performed": False,
        "sql_write_performed": False,
        "qdrant_write_performed": False,
        "scheduler_dispatch_started": False,
        "laboratory_execution_started": False,
        "canonical_scan_surface": scan_command,
    }


def _emit(payload: Mapping[str, Any], output_format: str) -> None:
    if output_format == "json":
        print(
            json.dumps(
                payload,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return
    if output_format == "ini":
        print(str(payload.get("content", "")), end="")
        return
    print(
        " ".join(
            (
                f"valid={str(payload.get('valid')).lower()}",
                f"mode={payload.get('mode', '')}",
                f"status={payload.get('status', '')}",
                f"output={payload.get('output', '')}",
                f"scan_command={payload.get('scan_command', '')}",
            )
        )
    )
    for issue in payload.get("issues", ()):
        print(f"issue: {issue}")


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
