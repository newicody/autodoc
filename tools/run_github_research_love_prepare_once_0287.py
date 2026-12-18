#!/usr/bin/env python3
"""Prepare one real GitHub research/love cycle up to operator confirmation.

This operator entrypoint composes existing one-shot application surfaces:

1. validate and optionally write the dedicated Actions scan configuration;
2. inspect installed PostgreSQL/Qdrant/OpenVINO readiness without writes;
3. run the canonical read-only GitHub Actions artifact fetch;
4. invoke the existing r16-r20 ``prepare`` command;
5. stop at the exact publication plan digest.

It never publishes to an Issue or ProjectV2 and never constructs a second
Scheduler, Dispatcher, SQL authority, Qdrant client, OpenVINO runtime or
laboratory provider.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools import build_github_actions_artifact_scan_config_0287 as scan_builder
from tools import check_love_installed_runtime_0287 as runtime_check
from tools import run_github_actions_artifact_fetch_once_0287 as fetch_tool
from tools import run_github_research_love_closed_loop_0287 as closed_loop_tool
from context.application_configuration_0293 import load_application_configuration

SCHEMA = "missipy.github.research_love_prepare_once.v1"
_DEFAULT_RUNTIME_FACTORY = (
    "context.love_installed_runtime_factory_0287:build_runtime"
)


class GitHubResearchLovePrepareOnceError(RuntimeError):
    """Raised when the one-command preparation must fail closed."""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-root", type=Path, default=None)
    parser.add_argument(
        "--runtime-factory",
        default="",
        help="Optional override; the default is loaded from config/config.ini.",
    )
    parser.add_argument("--policy-decision-id", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument(
        "--existing-fetch-cycle-report",
        type=Path,
        help="Reuse one explicit previously fetched cycle report and skip the incremental GitHub artifact fetch.",
    )
    parser.add_argument("--issue-number", type=int, required=True)
    parser.add_argument("--project-owner", default="")
    parser.add_argument("--project-number", type=int, default=0)
    parser.add_argument("--project-field-name", default="")
    parser.add_argument("--project-status-value", default="")
    parser.add_argument("--gh-command", default="gh")
    parser.add_argument("--project-token-env", default="")
    parser.add_argument("--max-runs", type=int, default=50)
    parser.add_argument("--max-artifacts", type=int, default=150)
    parser.add_argument("--max-artifact-bytes", type=int, default=5 * 1024 * 1024)
    parser.add_argument("--skip-openvino-compile", action="store_true")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--prepared-output", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--format", choices=("json", "summary"), default="summary")
    return parser

def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(
        tuple(sys.argv[1:] if argv is None else argv)
    )
    try:
        payload = prepare_once_report(args)
    except (OSError, TypeError, ValueError, RuntimeError) as exc:
        payload = {
            "schema": SCHEMA,
            "valid": False,
            "mode": "execute" if args.execute else "plan",
            "status": "failed",
            "issues": [f"{type(exc).__name__}: {exc}"],
            "boundaries": _boundaries(
                execute=bool(args.execute),
                fetch_performed=False,
                prepare_performed=False,
            ),
        }

    _write_json_atomic(_absolute_output(args.output), payload)
    _emit(payload, str(args.format))
    return 0 if payload.get("valid") is True else 2


def prepare_once_report(
    args: argparse.Namespace,
) -> dict[str, Any]:
    application_configuration = (
        load_application_configuration(args.config_root)
        if args.config_root
        else load_application_configuration()
    )
    configuration = application_configuration.config
    paths = application_configuration.paths
    policy_decision_id = _policy_decision_id(args.policy_decision_id)
    prepared_output = _absolute_output(args.prepared_output)
    report_output = _absolute_output(args.output)
    existing_fetch_cycle_report = (
        _absolute_input(args.existing_fetch_cycle_report)
        if args.existing_fetch_cycle_report is not None
        else None
    )
    if existing_fetch_cycle_report is not None and not existing_fetch_cycle_report.is_file():
        raise GitHubResearchLovePrepareOnceError(
            "existing fetch cycle report does not exist: " + str(existing_fetch_cycle_report)
        )

    project_path_settings = paths["github_project_push_frame"]
    scan = scan_builder.build_artifact_scan_config_report(
        application_configuration=application_configuration,
        output=report_output.with_name("github_actions_artifact_scan_config_validation.json"),
        working_directory=Path(str(project_path_settings.get("working_directory", _REPO_ROOT))),
        python_executable=str(project_path_settings.get("python_executable", sys.executable)),
        execute=bool(args.execute),
    )
    if scan.get("valid") is not True:
        return _blocked(
            mode="execute" if args.execute else "plan",
            status="scan-config-blocked",
            issues=_issues(scan),
            scan=scan,
            runtime=None,
            fetch=None,
        )

    runtime = _runtime_readiness(
        application_configuration,
        compile_openvino_model=not bool(args.skip_openvino_compile),
    )
    if runtime.get("valid") is not True:
        return _blocked(
            mode="execute" if args.execute else "plan",
            status="runtime-not-ready",
            issues=_issues(runtime),
            scan=scan,
            runtime=runtime,
            fetch=None,
        )

    runtime_settings = application_configuration.runtime_factory_settings
    if not args.execute:
        return {
            "schema": SCHEMA,
            "valid": True,
            "mode": "plan",
            "status": "ready-for-execute",
            "issues": [],
            "scan_configuration": scan,
            "runtime_readiness": runtime,
            "fetch_cycle": None,
            "fetch_cycle_report": str(existing_fetch_cycle_report) if existing_fetch_cycle_report else "",
            "fetch_strategy": "reuse-existing" if existing_fetch_cycle_report else "incremental-fetch",
            "prepared_cycle": None,
            "publication_plan_digest": "",
            "prepared_output": str(prepared_output),
            "next_command": "rerun this command with --execute",
            "boundaries": _boundaries(
                execute=False,
                fetch_performed=False,
                prepare_performed=False,
            ),
        }

    if not runtime_settings.qdrant_point_write_allowed:
        raise GitHubResearchLovePrepareOnceError(
            "Qdrant point writes are disabled in config/config.ini"
        )
    if not runtime_settings.qdrant_search_allowed:
        raise GitHubResearchLovePrepareOnceError(
            "Qdrant search is disabled in config/config.ini"
        )

    closed_loop = configuration["love_actions_closed_loop"]
    closed_project = closed_loop["project"]
    project_runtime = closed_loop["runtime"]
    project_github = closed_loop["github"]
    query_project = configuration["github_project_v2_query_only"]["project"]
    query_github = configuration["github_project_v2_query_only"]["github"]
    runtime_factory_ref = str(args.runtime_factory or project_runtime.get("factory", "")).strip()
    if not runtime_factory_ref:
        raise GitHubResearchLovePrepareOnceError(
            "Love runtime factory is missing from config/config.ini"
        )
    project_owner = str(args.project_owner or query_project.get("owner", "")).strip()
    project_number = int(args.project_number or query_project.get("number", 0))
    project_field_name = str(args.project_field_name or closed_project.get("field_name", "Résumé")).strip()
    project_status_value = str(args.project_status_value or closed_project.get("status_value", "Livrable final prêt")).strip()
    project_token_env = str(args.project_token_env or project_github.get("token_env", query_github.get("token_env", "GITHUB_TOKEN"))).strip()
    if not project_token_env or not os.environ.get(project_token_env, "").strip():
        raise GitHubResearchLovePrepareOnceError(
            "missing ProjectV2 token environment variable: " + project_token_env
        )

    fetch_reused = existing_fetch_cycle_report is not None
    if existing_fetch_cycle_report is not None:
        fetch_cycle_report = str(existing_fetch_cycle_report)
        fetch = {
            "schema": "missipy.github.research_love.existing_fetch_cycle_selection.v1",
            "valid": True,
            "status": "existing-fetch-cycle-selected",
            "issues": [],
            "reports": {"cycle": fetch_cycle_report},
            "boundaries": {
                "operator_selected_exact_report": True,
                "incremental_fetch_skipped": True,
                "report_validation_delegated_to_closed_loop_loader": True,
                "secret_value_serialized": False,
            },
        }
    else:
        artifact_config = configuration["github_artifact_server_fetch"]
        artifact_token_env = str(artifact_config["github"].get("token_env", "GITHUB_TOKEN")).strip()
        if not os.environ.get(artifact_token_env, "").strip():
            raise GitHubResearchLovePrepareOnceError(
                "missing GitHub artifact token environment variable: " + artifact_token_env
            )
        fetch_arguments = [
            "--policy-decision-id",
            policy_decision_id + ":fetch",
            "--max-runs",
            str(int(args.max_runs)),
            "--max-artifacts",
            str(int(args.max_artifacts)),
            "--execute",
            "--format",
            "json",
        ]
        if args.config_root is not None:
            fetch_arguments.extend(("--config-root", str(args.config_root)))
        fetch = _invoke_json_main(
            fetch_tool.main,
            tuple(fetch_arguments),
            label="artifact fetch",
        )
        if fetch.get("valid") is not True:
            return _blocked(
                mode="execute",
                status="artifact-fetch-failed",
                issues=_issues(fetch),
                scan=scan,
                runtime=runtime,
                fetch=fetch,
            )
        if fetch.get("status") != "artifacts-fetched":
            return _blocked(
                mode="execute",
                status="artifact-fetch-incomplete",
                issues=["artifact fetch status must be artifacts-fetched"],
                scan=scan,
                runtime=runtime,
                fetch=fetch,
            )
        reports = _required_mapping(fetch, "reports")
        fetch_cycle_report = _required_text(reports, "cycle")

    prepared_arguments = [
        "prepare",
        "--fetch-cycle-report",
        fetch_cycle_report,
        "--run-id",
        str(args.run_id),
        "--runtime-factory",
        runtime_factory_ref,
        "--policy-decision-id",
        policy_decision_id + ":prepare",
        "--max-artifact-bytes",
        str(int(args.max_artifact_bytes)),
        "--issue-number",
        str(int(args.issue_number)),
        "--project-owner",
        project_owner,
        "--project-number",
        str(project_number),
        "--project-field-name",
        project_field_name,
        "--project-status-value",
        project_status_value,
        "--gh-command",
        str(args.gh_command),
        "--token-env",
        project_token_env,
        "--output",
        str(prepared_output),
        "--format",
        "json",
    ]
    prepared = _invoke_json_main(
        closed_loop_tool.main,
        tuple(prepared_arguments),
        label="closed-loop prepare",
    )
    if prepared.get("valid") is not True:
        return _blocked(
            mode="execute",
            status="prepare-failed",
            issues=_issues(prepared),
            scan=scan,
            runtime=runtime,
            fetch=fetch,
            prepared=prepared,
        )

    digest = _required_text(prepared, "publication_plan_digest")
    if prepared.get("status") != "publication-confirmation-required":
        raise GitHubResearchLovePrepareOnceError(
            "prepared cycle did not stop at publication confirmation"
        )

    return {
        "schema": SCHEMA,
        "valid": True,
        "mode": "execute",
        "status": "publication-confirmation-required",
        "issues": [],
        "scan_configuration": scan,
        "runtime_readiness": runtime,
        "fetch_cycle": fetch,
        "fetch_cycle_report": fetch_cycle_report,
        "fetch_strategy": "reuse-existing" if fetch_reused else "incremental-fetch",
        "prepared_cycle": prepared,
        "prepared_output": str(prepared_output),
        "publication_plan_digest": digest,
        "next_command": (
            "python tools/run_github_research_love_closed_loop_0287.py "
            "complete --prepared-report "
            f"{prepared_output} --confirm-plan-digest {digest} "
            "--runtime-factory " + runtime_factory_ref
            + " --output /tmp/github-love-completed.json"
        ),
        "boundaries": _boundaries(
            execute=True,
            fetch_performed=not fetch_reused,
            prepare_performed=True,
            existing_fetch_cycle_reused=fetch_reused,
        ),
    }


def _runtime_readiness(
    application_configuration: object,
    *,
    compile_openvino_model: bool,
) -> dict[str, Any]:
    settings = application_configuration.manual_runtime_settings
    report = runtime_check.inspect_manual_runtime_readiness(
        settings,
        compile_openvino_model=compile_openvino_model,
    )
    mapping = dict(report.to_mapping())
    mapping["valid"] = bool(report.valid)
    return mapping



def _invoke_json_main(
    function: Callable[[Sequence[str] | None], int],
    argv: Sequence[str],
    *,
    label: str,
) -> dict[str, Any]:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        return_code = function(tuple(argv))
    raw = buffer.getvalue().strip()
    if not raw:
        raise GitHubResearchLovePrepareOnceError(
            f"{label} produced no JSON stdout"
        )
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise GitHubResearchLovePrepareOnceError(
            f"{label} stdout is not valid JSON"
        ) from exc
    if not isinstance(value, Mapping):
        raise GitHubResearchLovePrepareOnceError(
            f"{label} stdout must contain an object"
        )
    payload = dict(value)
    payload["returncode"] = return_code
    if return_code != 0 and payload.get("valid") is True:
        raise GitHubResearchLovePrepareOnceError(
            f"{label} returned {return_code} despite valid=true"
        )
    return payload


def _blocked(
    *,
    mode: str,
    status: str,
    issues: Sequence[str],
    scan: Mapping[str, Any] | None,
    runtime: Mapping[str, Any] | None,
    fetch: Mapping[str, Any] | None,
    prepared: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "valid": False,
        "mode": mode,
        "status": status,
        "issues": list(issues),
        "scan_configuration": scan,
        "runtime_readiness": runtime,
        "fetch_cycle": fetch,
        "prepared_cycle": prepared,
        "publication_plan_digest": "",
        "boundaries": _boundaries(
            execute=mode == "execute",
            fetch_performed=fetch is not None,
            prepare_performed=prepared is not None,
        ),
    }


def _issues(value: Mapping[str, Any]) -> list[str]:
    raw = value.get("issues")
    if not isinstance(raw, list):
        return ["child report did not provide an issues list"]
    return [str(item) for item in raw]


def _policy_decision_id(value: object) -> str:
    normalized = str(value).strip()
    if not normalized.startswith("policy:"):
        raise GitHubResearchLovePrepareOnceError(
            "policy-decision-id must start with policy:"
        )
    return normalized


def _require_effect_gate(name: str) -> None:
    enabled = os.environ.get(name, "").strip().casefold()
    if enabled not in {"1", "true", "yes", "on"}:
        raise GitHubResearchLovePrepareOnceError(
            f"missing explicit effect gate {name}"
        )


def _required_mapping(
    value: Mapping[str, Any],
    name: str,
) -> Mapping[str, Any]:
    candidate = value.get(name)
    if not isinstance(candidate, Mapping):
        raise GitHubResearchLovePrepareOnceError(
            f"{name} must be an object"
        )
    return candidate


def _required_text(
    value: Mapping[str, Any],
    name: str,
) -> str:
    candidate = value.get(name)
    if not isinstance(candidate, str) or not candidate.strip():
        raise GitHubResearchLovePrepareOnceError(
            f"{name} must not be empty"
        )
    return candidate.strip()


def _absolute_input(path: Path) -> Path:
    return path if path.is_absolute() else (_REPO_ROOT / path).resolve()


def _absolute_output(path: Path) -> Path:
    return path if path.is_absolute() else _REPO_ROOT / path


def _write_json_atomic(
    path: Path,
    payload: Mapping[str, Any],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(
            payload,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def _boundaries(
    *,
    execute: bool,
    fetch_performed: bool,
    prepare_performed: bool,
    existing_fetch_cycle_reused: bool = False,
) -> dict[str, object]:
    return {
        "operator_entrypoint_only": True,
        "existing_scan_config_builder_reused": True,
        "existing_runtime_readiness_reused": True,
        "existing_artifact_fetch_reused": True,
        "existing_closed_loop_prepare_reused": True,
        "new_scheduler_created": False,
        "new_dispatcher_created": False,
        "new_sql_store_created": False,
        "new_qdrant_client_created": False,
        "new_openvino_runtime_created": False,
        "new_laboratory_provider_created": False,
        "remote_issue_mutation_performed": False,
        "project_v2_mutation_performed": False,
        "artifact_fetch_performed": fetch_performed,
        "existing_fetch_cycle_reused": existing_fetch_cycle_reused,
        "automatic_historical_fallback_performed": False,
        "local_prepare_performed": prepare_performed,
        "sql_write_possible": execute and prepare_performed,
        "qdrant_write_possible": execute and prepare_performed,
        "operator_confirmation_required": prepare_performed,
        "secret_value_serialized": False,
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
    print(
        " ".join(
            (
                f"valid={str(payload.get('valid')).lower()}",
                f"mode={payload.get('mode', '')}",
                f"status={payload.get('status', '')}",
                (
                    "plan_digest="
                    f"{payload.get('publication_plan_digest', '')}"
                ),
                (
                    "prepared_output="
                    f"{payload.get('prepared_output', '')}"
                ),
            )
        )
    )
    for issue in payload.get("issues", ()):
        print(f"issue: {issue}")


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
