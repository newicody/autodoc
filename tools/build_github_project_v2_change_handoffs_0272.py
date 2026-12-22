#!/usr/bin/env python3
"""Build local SourceCandidate handoffs from a ProjectV2 change set."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, cast

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from context.application_configuration_0293 import load_application_configuration
from context.github_project_v2_change_handoff_0272 import (
    GitHubProjectV2ChangeHandoffCommand,
    GitHubProjectV2ChangeHandoffPolicy,
    build_change_handoff_batch,
    build_change_handoff_plan,
    close_change_handoff_result,
)


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-root", type=Path, default=None)
    parser.add_argument("--change-set", type=Path, default=None)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--policy-decision-id", default="")
    parser.add_argument("--max-handoffs", type=int, default=None)
    parser.add_argument("--include-baseline", action="store_true")
    parser.add_argument("--exclude-removed", action="store_true")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--format", choices=("summary", "json"), default="summary")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(tuple(sys.argv[1:] if argv is None else argv))
    application_configuration = (
        load_application_configuration(args.config_root)
        if args.config_root is not None
        else load_application_configuration()
    )
    components = application_configuration.components
    paths = application_configuration.paths
    project_configuration = _mapping(
        _mapping(components.get("github_project_v2_query_only")).get("change_handoff")
    )
    project_paths = _mapping(paths.get("github_project_v2_query_only"))
    repository_root = _repository_root(paths)

    change_set_dir = _absolute(
        Path(cast(str, project_paths["change_set_dir"])),
        repository_root,
    )
    handoff_dir = _absolute(
        Path(cast(str, project_paths["handoff_dir"])),
        repository_root,
    )
    configured_output = _absolute(
        Path(cast(str, project_paths["handoff_report_path"])),
        repository_root,
    )
    output_path = (
        _absolute(args.output, repository_root) if args.output else configured_output
    )

    include_removed = _boolean_setting(
        project_configuration.get("include_removed", True),
        key="include_removed",
    )
    include_baseline = _boolean_setting(
        project_configuration.get("include_baseline", False),
        key="include_baseline",
    )
    policy = GitHubProjectV2ChangeHandoffPolicy(
        include_added=True,
        include_changed=True,
        include_removed=False if args.exclude_removed else include_removed,
        include_baseline=True if args.include_baseline else include_baseline,
        max_handoffs=(
            args.max_handoffs
            if args.max_handoffs is not None
            else int(cast(str | int, project_configuration.get("max_handoffs", 100)))
        ),
    )
    command = GitHubProjectV2ChangeHandoffCommand(
        execute=args.execute,
        policy_decision_id=args.policy_decision_id,
    )
    change_set_path, selection_errors = _select_change_set(
        explicit=(
            _absolute(args.change_set, repository_root)
            if args.change_set is not None
            else None
        ),
        change_set_dir=change_set_dir,
    )
    plan = build_change_handoff_plan(
        command,
        change_set_path=str(change_set_path or ""),
        policy=policy,
    )
    handoff_batch: Mapping[str, Any] | None = None
    handoff_batch_path = ""
    errors = list(selection_errors)
    if args.execute and plan.valid and not errors:
        try:
            change_set = _read_json(change_set_path)
            handoff_batch = build_change_handoff_batch(
                change_set=change_set,
                policy=policy,
            )
            handoff_batch_path = str(
                _write_immutable_handoff_batch(handoff_dir, handoff_batch)
            )
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"{type(exc).__name__}:{exc}")
    result = close_change_handoff_result(
        plan,
        handoff_batch=handoff_batch,
        handoff_batch_path=handoff_batch_path,
        errors=errors,
    )
    payload = result.to_json_dict()
    _write_json_atomic(output_path, payload)
    print(
        json.dumps(payload, indent=2, sort_keys=True)
        if args.format == "json"
        else result.to_summary()
    )
    return 0 if result.valid else 2


def _mapping(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _boolean_setting(value: object, *, key: str) -> bool:
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().casefold()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(
        "components.ini [github_project_v2_query_only]"
        f"[change_handoff].{key} must be boolean"
    )


def _select_change_set(
    *,
    explicit: Path | None,
    change_set_dir: str | Path,
) -> tuple[Path | None, tuple[str, ...]]:
    if explicit is not None:
        return explicit, ()
    directory = Path(change_set_dir)
    if not directory.exists():
        return None, (f"change-set directory not found: {directory}",)
    candidates = [
        path
        for path in directory.glob("project-v2-change-set-*.json")
        if path.is_file()
    ]
    candidates.sort(key=lambda path: (path.stat().st_mtime_ns, path.name))
    if not candidates:
        return None, (f"no ProjectV2 change sets found in {directory}",)
    return candidates[-1], ()


def _read_json(path: Path | None) -> Mapping[str, Any]:
    if path is None:
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping):
        raise TypeError(f"change set must be a JSON object: {path}")
    return payload


def _write_immutable_handoff_batch(
    output_dir: Path,
    payload: Mapping[str, Any],
) -> Path:
    handoff_batch_ref = str(payload.get("handoff_batch_ref", ""))
    digest = handoff_batch_ref.rsplit(":", 1)[-1]
    if not digest:
        raise ValueError("handoff_batch_ref missing")
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"project-v2-handoff-batch-{digest}.json"
    serialized = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if path.exists():
        if path.read_text(encoding="utf-8") != serialized:
            raise ValueError(f"immutable handoff-batch collision: {path}")
        return path
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(serialized, encoding="utf-8")
    temporary.replace(path)
    return path


def _write_json_atomic(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _repository_root(paths: Mapping[str, Any]) -> Path:
    value = str(paths.get("repository_root", "")).strip()
    if not value:
        raise ValueError("paths.ini [paths].repository_root is required")
    root = Path(value).expanduser()
    return (root if root.is_absolute() else _REPO_ROOT / root).resolve()


def _absolute(path: Path, repository_root: Path) -> Path:
    expanded = path.expanduser()
    if expanded.is_absolute():
        return expanded
    return (repository_root / expanded).resolve()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
