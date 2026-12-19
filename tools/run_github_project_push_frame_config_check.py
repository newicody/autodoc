#!/usr/bin/env python3
"""Check GitHub project push frame config and render/update fcron table text."""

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
from context.github_project_push_frame_config import (
    build_fcron_entry,
    build_fcron_marker,
    load_github_artifact_scan_config,
    render_config_check,
    upsert_fcron_table,
    validate_github_artifact_scan_config,
)


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate project push frame ConfigObj config and fcron table block.")
    parser.add_argument("--config-root", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--fcrontab-path", type=Path, default=None)
    parser.add_argument("--write-fcrontab", action="store_true")
    parser.add_argument("--format", choices=("json", "markdown"), default="markdown")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(tuple(sys.argv[1:] if argv is None else argv))
    application_configuration = load_application_configuration(args.config_root) if args.config_root else load_application_configuration()
    repository_root = _repository_root(application_configuration.paths)
    path_settings = dict(application_configuration.paths["github_project_push_frame"])
    for key in ("working_directory", "state_path", "inbox_dir", "fcron_table_path", "config_check_output_dir"):
        value = str(path_settings.get(key, "")).strip()
        if value:
            path_settings[key] = str(_absolute_path(Path(value), repository_root))
    config = load_github_artifact_scan_config(
        application_configuration.components["github_project_push_frame"],
        path_settings,
        python_executable=str(application_configuration.paths["python_executable"]),
        config_path=application_configuration.components_root / "components.ini",
    )
    validation = validate_github_artifact_scan_config(config)
    marker = build_fcron_marker(config)
    entry = build_fcron_entry(config)

    configured_output_dir = str(
        path_settings.get("config_check_output_dir", "")
    ).strip()
    if args.output_dir is None and not configured_output_dir:
        raise ValueError(
            "paths.ini requires github_project_push_frame.config_check_output_dir"
        )
    output_dir = _absolute_path(
        args.output_dir or Path(configured_output_dir),
        repository_root,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    table_target = _absolute_path(
        args.fcrontab_path or config.fcron_table_path,
        repository_root,
    )
    existing = table_target.read_text(encoding="utf-8") if table_target.exists() else ""
    table_candidate = upsert_fcron_table(existing, entry, marker)

    candidate_path = output_dir / "fcrontab_candidate.txt"
    report_json_path = output_dir / "github_project_push_frame_config_check.json"
    report_md_path = output_dir / "github_project_push_frame_config_check.md"
    candidate_path.write_text(table_candidate, encoding="utf-8")
    if args.write_fcrontab:
        table_target.parent.mkdir(parents=True, exist_ok=True)
        table_target.write_text(table_candidate, encoding="utf-8")

    report = {
        "schema": "missipy.github_project.project_push_frame_fcron_config_check.v1",
        "status": "ok" if validation["allowed"] else "blocked",
        "config": config.to_json_dict(),
        "validation": validation,
        "fcron": {
            "marker": marker,
            "entry": entry,
            "table_target": str(table_target),
            "candidate_path": str(candidate_path),
            "write_fcrontab": bool(args.write_fcrontab),
            "started_fcron": False,
            "openrc_touched": False,
            "idempotent": table_candidate == upsert_fcron_table(table_candidate, entry, marker),
        },
        "boundary": [
            "ConfigObj config is the source of scheduling intent",
            "fcron table text is updated idempotently without duplicates",
            "fcron service is not started or managed here",
            "scan command is scan-once and then exit",
            "no GitHub API call",
            "no SQL write",
            "no qdrant write",
            "no remote mutation",
        ],
    }
    report_json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    report_md_path.write_text(render_config_check(config), encoding="utf-8")

    if args.format == "json":
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(render_config_check(config), end="")
        print(f"fcron_candidate: `{candidate_path}`")
        print(f"idempotent: `{report['fcron']['idempotent']}`")
    return 0 if validation["allowed"] else 1


def _repository_root(paths: Mapping[str, Any]) -> Path:
    value = str(paths.get("repository_root", "")).strip()
    if not value:
        raise ValueError("paths.ini [paths].repository_root is required")
    root = Path(value).expanduser()
    return (root if root.is_absolute() else _REPO_ROOT / root).resolve()


def _absolute_path(path: Path, repository_root: Path) -> Path:
    expanded = path.expanduser()
    return expanded if expanded.is_absolute() else (repository_root / expanded).resolve()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
