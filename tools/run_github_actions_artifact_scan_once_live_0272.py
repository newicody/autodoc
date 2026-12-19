#!/usr/bin/env python3
"""Bind the existing 0168 GitHub Actions artifact fetch into a gated scan-once."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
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
    close_github_actions_artifact_scan_result,
)
from context.github_artifact_server_fetch_config import (
    load_github_artifact_server_fetch_config,
)
from context.github_project_push_frame_config import (
    load_github_artifact_scan_config,
)


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run one bounded GET/download scan of GitHub Actions artifacts using "
            "the existing 0168 fetch and 0167 dataset sync surfaces."
        )
    )
    parser.add_argument("--config-root", type=Path, default=None)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--policy-decision-id", default="")
    parser.add_argument("--max-runs", type=int, default=10)
    parser.add_argument("--max-artifacts", type=int, default=20)
    parser.add_argument("--fixture-root", type=Path, default=None)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--format", choices=("json", "summary"), default="summary")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(tuple(sys.argv[1:] if argv is None else argv))
    application_configuration = load_application_configuration(args.config_root) if args.config_root else load_application_configuration()
    args.config_root = application_configuration.components_root
    paths = application_configuration.paths
    repository_root_value = str(paths.get("repository_root", "")).strip()
    if not repository_root_value:
        raise ValueError("paths.ini [paths].repository_root is required")
    repository_root = Path(repository_root_value).expanduser()
    if not repository_root.is_absolute():
        repository_root = _REPO_ROOT / repository_root
    repository_root = repository_root.resolve()
    project = load_github_artifact_scan_config(
        application_configuration.components["github_project_push_frame"],
        application_configuration.paths["github_project_push_frame"],
        python_executable=str(application_configuration.paths["python_executable"]),
        config_path=application_configuration.components_root / "components.ini",
    )
    fetch = load_github_artifact_server_fetch_config(
        application_configuration.components["github_artifact_server_fetch"],
        application_configuration.paths["github_artifact_server_fetch"],
        config_path=application_configuration.components_root / "components.ini",
    )
    project_payload = project.to_json_dict()
    fetch_payload = fetch.to_json_dict()
    scan_paths = application_configuration.paths["github_actions_artifact_scan"]

    snapshot = _build_snapshot(
        project,
        fetch,
        project_payload,
        fetch_payload,
        fetch_tool=str(scan_paths["fetch_tool"]),
    )
    command = GitHubActionsArtifactScanCommand(
        execute=args.execute,
        policy_decision_id=args.policy_decision_id,
        max_runs=args.max_runs,
        max_artifacts=args.max_artifacts,
        fixture_mode=args.fixture_root is not None,
        force=args.force,
    )
    plan = build_github_actions_artifact_scan_plan(snapshot, command)

    child_returncode: int | None = None
    child_report: Mapping[str, Any] | None = None
    token_present = False
    if args.execute and plan.valid:
        token_present = bool(os.environ.get(plan.token_env, ""))
        if args.fixture_root is None and not token_present:
            child_returncode = 2
            child_report = {
                "status": "blocked",
                "errors": [{"error": f"missing token environment variable: {plan.token_env}"}],
                "counts": {"error_count": 1},
                "external_call_performed": False,
            }
        else:
            fixture_root = args.fixture_root
            if fixture_root is not None:
                fixture_root = fixture_root.expanduser()
                if not fixture_root.is_absolute():
                    fixture_root = repository_root / fixture_root
            child_returncode, child_report = _run_existing_fetch_tool(
                args=args,
                plan=plan,
                repository_root=repository_root,
                fixture_root=fixture_root,
            )

    result = close_github_actions_artifact_scan_result(
        plan,
        child_returncode=child_returncode,
        child_report=child_report,
        token_present=token_present,
    )
    payload = result.to_json_dict()
    output_path = args.output or Path(str(scan_paths["report_path"]))
    output_path = output_path.expanduser()
    if not output_path.is_absolute():
        output_path = repository_root / output_path
    _write_json_atomic(output_path, payload)
    if args.format == "json":
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(result.to_summary())
    return 0 if result.valid else 2


def _build_snapshot(
    project: object,
    fetch: object,
    project_payload: Mapping[str, Any],
    fetch_payload: Mapping[str, Any],
    *,
    fetch_tool: str,
) -> GitHubActionsArtifactScanSnapshot:
    project_safety = _mapping(project_payload.get("safety"))
    fetch_safety = _mapping(fetch_payload.get("safety"))
    dataset = fetch.dataset
    return GitHubActionsArtifactScanSnapshot(
        project_config_path=str(project.config_path),
        fetch_config_path=str(fetch.config_path),
        repository=str(project.external_repository),
        fetch_repository=str(fetch.external_repository),
        project_url=str(project.project_url),
        fetch_project_url=str(fetch.project_url),
        workflow_name=str(project.workflow_name),
        fetch_workflow_name=str(fetch.workflow_name),
        artifact_name_prefix=str(project.artifact_name_prefix),
        fetch_artifact_name_prefix=str(fetch.artifact_name_prefix),
        token_env=str(project.token_env),
        fetch_token_env=str(fetch.token_env),
        api_url=str(project.api_url),
        fetch_api_url=str(fetch.api_url),
        allowed_repositories=tuple(project.allowed_repositories),
        fetch_allowed_repositories=tuple(fetch.allowed_repositories),
        scan_command=str(project.scan_command),
        history_mode=str(project.history_mode),
        dataset_root=str(dataset.root),
        dataset_state_path=str(dataset.state_path),
        fetch_tool=fetch_tool,
        read_only_scan=bool(project_safety.get("read_only_scan", True)),
        read_only_fetch=bool(fetch_safety.get("read_only_fetch", True)),
        allow_workflow_dispatch=bool(project_safety.get("allow_workflow_dispatch", False)),
        allow_remote_mutation=bool(
            project_safety.get("allow_remote_mutation", False)
            or fetch_safety.get("allow_remote_mutation", False)
        ),
        allow_sql_write=bool(
            project_safety.get("allow_sql_write", False)
            or fetch_safety.get("allow_sql_write", False)
        ),
        allow_qdrant_write=bool(
            project_safety.get("allow_qdrant_write", False)
            or fetch_safety.get("allow_qdrant_write", False)
        ),
    )


def _run_existing_fetch_tool(
    *,
    args: argparse.Namespace,
    plan: object,
    repository_root: Path,
    fixture_root: Path | None,
) -> tuple[int, Mapping[str, Any]]:
    fetch_tool = Path(str(plan.fetch_tool)).expanduser()
    if not fetch_tool.is_absolute():
        fetch_tool = repository_root / fetch_tool
    command = [
        sys.executable,
        str(fetch_tool),
        "--repository",
        str(plan.repository),
        "--workflow-name",
        str(plan.workflow_name),
        "--artifact-name-prefix",
        str(plan.artifact_name_prefix),
        "--max-runs",
        str(plan.max_runs),
        "--max-artifacts",
        str(plan.max_artifacts),
        "--format",
        "json",
    ]
    if args.config_root is not None:
        command.extend(("--config-root", str(args.config_root)))
    if fixture_root is not None:
        command.extend(("--fixture-root", str(fixture_root)))
    if args.force:
        command.append("--force")
    completed = subprocess.run(
        command,
        cwd=repository_root,
        text=True,
        capture_output=True,
        check=False,
    )
    try:
        payload = json.loads(completed.stdout) if completed.stdout.strip() else {}
    except json.JSONDecodeError:
        payload = {
            "status": "invalid_json",
            "errors": [
                {
                    "error": "fetch tool did not emit JSON",
                    "stderr": completed.stderr[-2000:],
                }
            ],
            "counts": {"error_count": 1},
            "external_call_performed": args.fixture_root is None,
        }
    return completed.returncode, payload if isinstance(payload, Mapping) else {}


def _mapping(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _write_json_atomic(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
