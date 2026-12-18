#!/usr/bin/env python3
"""Run one bounded ProjectV2 snapshot, diff and En cours dispatch pass."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from context.application_configuration_0293 import load_application_configuration  # noqa: E402


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Compose the existing 0272 query-only snapshot and local diff "
            "with the governed 0275-r8 workflow dispatcher."
        )
    )
    parser.add_argument("--config-root", type=Path, default=None)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--policy-decision-id", default="")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--format", choices=("json", "summary"), default="summary")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(tuple(sys.argv[1:] if argv is None else argv))
    application_configuration = (
        load_application_configuration(args.config_root)
        if args.config_root
        else load_application_configuration()
    )
    if args.output is None:
        paths = application_configuration.paths
        path_section = paths.get("github_projects_workflow_dispatch", {})
        output_value = str(path_section.get("runner_report_path", "")).strip()
        repository_root_value = str(paths.get("repository_root", "")).strip()
        if not output_value or not repository_root_value:
            raise ValueError(
                "paths.ini requires repository_root and "
                "github_projects_workflow_dispatch.runner_report_path"
            )
        repository_root = Path(repository_root_value)
        if not repository_root.is_absolute():
            repository_root = _REPO_ROOT / repository_root
        output_path = Path(output_value).expanduser()
        args.output = output_path if output_path.is_absolute() else repository_root / output_path

    issues: list[str] = []
    steps: list[dict[str, Any]] = []

    if args.execute and not args.policy_decision_id.strip():
        issues.append("policy_decision_id is required for execute mode")

    commands = _commands(args)
    if args.execute and not issues:
        for name, command in commands:
            completed = subprocess.run(
                command,
                cwd=_REPO_ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
            steps.append(
                {
                    "name": name,
                    "command": command,
                    "returncode": completed.returncode,
                    "stdout": completed.stdout[-4000:],
                    "stderr": completed.stderr[-4000:],
                }
            )
            if completed.returncode != 0:
                issues.append(f"{name} failed with {completed.returncode}")
                break

    payload: Mapping[str, Any] = {
        "schema": "missipy.github.project_v2_en_cours_dispatch_once.v1",
        "valid": not issues,
        "execute": args.execute,
        "policy_decision_id": args.policy_decision_id,
        "issues": issues,
        "steps": steps,
        "planned_commands": [
            {"name": name, "command": command}
            for name, command in commands
        ],
        "boundaries": {
            "bounded_single_pass": True,
            "loop_added": False,
            "daemon_added": False,
            "openrc_service_added": False,
            "scheduler_modified": False,
            "scheduler_run_modified": False,
            "project_mutation_allowed": False,
            "issue_mutation_allowed": False,
            "workflow_dispatch_is_only_remote_mutation": True,
        },
    }
    _write_json_atomic(args.output, payload)
    if args.format == "json":
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(
            " ".join(
                (
                    f"github_project_v2_en_cours_dispatch_once_valid={not issues}",
                    f"execute={args.execute}",
                    f"steps={len(steps)}",
                    f"issues={len(issues)}",
                    "bounded_single_pass=True",
                )
            )
        )
    return 0 if not issues else 2


def _commands(args: argparse.Namespace) -> list[tuple[str, list[str]]]:
    python = sys.executable
    policy = args.policy_decision_id
    return [
        (
            "project_v2_query_only_snapshot_0272",
            [
                python,
                "tools/run_github_project_v2_query_only_snapshot_0272.py",
                *(("--config-root", str(args.config_root)) if args.config_root else ()),
                "--execute",
                "--policy-decision-id",
                f"{policy}:snapshot",
            ],
        ),
        (
            "project_v2_snapshot_change_detection_0272",
            [
                python,
                "tools/detect_github_project_v2_snapshot_changes_0272.py",
                *(("--config-root", str(args.config_root)) if args.config_root else ()),
                "--execute",
                "--policy-decision-id",
                f"{policy}:diff",
            ],
        ),
        (
            "project_v2_en_cours_dispatch_0275_r8",
            [
                python,
                "tools/dispatch_github_project_v2_en_cours_transitions_0275_r8.py",
                *(("--config-root", str(args.config_root)) if args.config_root else ()),
                "--execute",
                "--policy-decision-id",
                f"{policy}:dispatch",
            ],
        ),
    ]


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
