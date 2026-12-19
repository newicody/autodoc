"""Ask Copilot for one bounded research proposal responding to a server Issue."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from context.application_configuration_0293 import load_application_configuration
from contracts.git_artifact_exchange import validate_git_exchange_artifact

_PLAN_FIELDS = {
    "objective",
    "expected_result",
    "resource_requirements",
    "candidate_components",
    "data_sources",
    "methods",
    "proposed_steps",
    "success_criteria",
}


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, Mapping):
        raise TypeError(f"{path} must contain a JSON object")
    return dict(value)


def _walk(value: object):
    yield value
    if isinstance(value, Mapping):
        for key in ("content", "text", "message", "response", "data"):
            if key in value:
                yield from _walk(value[key])
        for key, child in value.items():
            if key not in {"content", "text", "message", "response", "data"}:
                yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def _extract(stdout: str) -> dict[str, Any]:
    try:
        root = json.loads(stdout.strip())
    except json.JSONDecodeError:
        root = None
    decoder = json.JSONDecoder()
    roots = [root] if root is not None else []
    if root is None:
        for index, character in enumerate(stdout):
            if character == "{":
                try:
                    value, _ = decoder.raw_decode(stdout[index:])
                except json.JSONDecodeError:
                    continue
                roots.append(value)
    for candidate_root in roots:
        for candidate in _walk(candidate_root):
            if isinstance(candidate, str):
                try:
                    candidate = json.loads(candidate)
                except json.JSONDecodeError:
                    continue
            if isinstance(candidate, Mapping) and set(candidate) == _PLAN_FIELDS:
                plan = dict(candidate)
                for field in ("objective", "expected_result"):
                    value = plan[field]
                    if not isinstance(value, str) or not value.strip():
                        raise ValueError(f"{field} must be non-empty")
                    plan[field] = value.strip()
                for field in _PLAN_FIELDS - {"objective", "expected_result"}:
                    values = plan[field]
                    if not isinstance(values, list) or not all(
                        isinstance(item, str) and item.strip() for item in values
                    ):
                        raise ValueError(f"{field} must be an array of non-empty strings")
                    plan[field] = [item.strip() for item in values]
                if not plan["proposed_steps"] or not plan["success_criteria"]:
                    raise ValueError("proposed_steps and success_criteria must not be empty")
                return plan
    raise ValueError("Copilot output contains no exact research-plan object")


def build_server_plan_payload(
    *,
    initial: Mapping[str, Any],
    server_issue: Mapping[str, Any],
    research_proposal: Mapping[str, Any],
    repository: str,
) -> dict[str, Any]:
    validate_git_exchange_artifact(initial)
    if initial.get("role") != "copilot_initial":
        raise ValueError("initial artifact role mismatch")
    issue_number = initial.get("issue_number")
    cycle = initial.get("cycle_ordinal")
    if not isinstance(issue_number, int) or isinstance(issue_number, bool):
        raise TypeError("initial issue number must be an integer")
    if not isinstance(cycle, int) or isinstance(cycle, bool):
        raise TypeError("initial cycle ordinal must be an integer")
    server_issue_number = server_issue.get("number")
    if not isinstance(server_issue_number, int) or isinstance(server_issue_number, bool):
        raise TypeError("server result Issue number must be an integer")
    expected_url = f"https://github.com/{repository}/issues/{server_issue_number}"
    if server_issue.get("html_url") != expected_url:
        raise ValueError("server result Issue URL mismatch")
    body = server_issue.get("body")
    if not isinstance(body, str):
        raise TypeError("server result Issue body must be text")
    markers = re.findall(r"autodoc:server-result:[0-9a-f]{24}", body)
    if len(markers) != 1:
        raise ValueError("server result Issue must contain exactly one stable marker")
    if f"[#{issue_number}]" not in body or f"Cycle initial : `{cycle}`" not in body:
        raise ValueError("server result Issue does not identify the initial issue and cycle")
    if not isinstance(research_proposal, Mapping) or set(research_proposal) != _PLAN_FIELDS:
        raise ValueError("research proposal does not match the exact plan schema")
    return {
        "schema": "missipy.github.copilot_server_plan.v1",
        "server_issue_number": server_issue_number,
        "server_issue_url": expected_url,
        "server_issue_marker": markers[0],
        "responds_to_issue_number": issue_number,
        "cycle_ordinal": cycle,
        "initial_artifact_digest": initial["payload_digest"],
        "research_proposal": dict(research_proposal),
        "proposal_only": True,
        "execution_authorized": False,
        "producer_kind": "github_copilot_cli",
        "trusted": False,
        "usable_as_authority": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--initial-envelope", type=Path, required=True)
    parser.add_argument("--server-issue", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--config-root", type=Path, default=None)
    parser.add_argument("--copilot-command", default=None)
    parser.add_argument("--copilot-timeout-seconds", type=int, default=None)
    args = parser.parse_args(argv)
    application_configuration = (
        load_application_configuration(args.config_root)
        if args.config_root is not None
        else load_application_configuration()
    )
    runtime_config = application_configuration.components.get("github_copilot_cli", {})
    runtime_settings = (
        runtime_config.get("runtime", {})
        if isinstance(runtime_config, Mapping)
        else {}
    )
    configured_command = str(
        application_configuration.paths.get("copilot_executable", "")
    ).strip()
    command = str(args.copilot_command or configured_command).strip()
    if not command:
        raise ValueError("paths.ini [paths].copilot_executable is required")
    timeout_value = (
        args.copilot_timeout_seconds
        if args.copilot_timeout_seconds is not None
        else runtime_settings.get("timeout_seconds", "")
    )
    try:
        timeout_seconds = int(timeout_value)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "components.ini [github_copilot_cli][runtime].timeout_seconds "
            "must be an integer"
        ) from exc
    if timeout_seconds <= 0:
        raise ValueError("Copilot timeout_seconds must be positive")
    initial = _load(args.initial_envelope)
    server_issue = _load(args.server_issue)
    validate_git_exchange_artifact(initial)
    if initial.get("repository") != args.repository:
        raise ValueError("initial artifact repository mismatch")
    body = server_issue.get("body")
    prompt = (
        "Prepare a concrete research PROJECT proposal in response to the server result Issue. "
        "Our working method is to search for and develop a project that solves the stated problem, not merely summarize resources. Propose a portfolio of independent open-source solvers and methods that can run concurrently under Scheduler control. Include deliberate redundant runs of different solvers on the same problem when comparison is scientifically useful; explain what each run measures and how concurrency is bounded. Do not assume every candidate software is installed. Preserve every outcome: best, feasible but non-optimal, dominated, infeasible, failed and interrupted runs, with parameters, versions, seeds and provenance. Design durable experiment statistics: total/evaluated/valid/rejected/interesting/retained samples, data volume, objective values, convergence, uncertainty, elapsed time and resource use. Identify which facts and aggregate statistics belong in PostgreSQL, which textual descriptions should be projected to Qdrant for recall, and which text embeddings/inference may use OpenVINO/E5. Do not use Qdrant as the primary store for raw numeric samples. Specify bounded statistical snapshots and point-cloud/series data that VisPy can visualize without emitting one EventBus event per sample. EventBus notifications should be reserved for meaningful discoveries, candidate improvements, convergence, contradictions, checkpoints and context invalidations; data references travel in event metadata and data blocks use memfd. Explain how Scheduler may continue, branch, pause, refresh context or cancel only invalidated tasks while preserving independent work and historical results. Copilot proposes; Scheduler alone admits and authorizes execution. "
        "Return exactly one JSON object with exactly these fields: "
        '{"objective":"string","expected_result":"string",'
        '"resource_requirements":["string"],"candidate_components":["string"],'
        '"data_sources":["string"],"methods":["string"],'
        '"proposed_steps":["string"],"success_criteria":["string"]}. '
        "Use only capabilities and measurements supported by the server Issue. "
        "Distinguish observed resources from proposed requirements; mark unknowns. "
        "Do not invent data, claim availability, call tools, modify files, publish, "
        "or authorize execution. This is a proposal for Scheduler admission, not a command.\n"
        + json.dumps({
            "initial_request": initial.get("payload", {}),
            "server_result_issue": {
                "number": server_issue.get("number"),
                "html_url": server_issue.get("html_url"),
                "title": server_issue.get("title"),
                "body": body,
            },
        }, ensure_ascii=False, sort_keys=True)
    )
    process = subprocess.run(
        [
            command, "-p", prompt, "--output-format=json", "--stream=off",
            "--no-color", "--no-custom-instructions", "--no-ask-user",
            "--deny-tool=read", "--deny-tool=write", "--deny-tool=shell",
            "--deny-tool=url", "--deny-tool=memory",
        ],
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        check=False,
    )
    if process.returncode:
        raise RuntimeError(f"Copilot server plan failed with status {process.returncode}")
    proposal = _extract(process.stdout)
    payload = build_server_plan_payload(
        initial=initial,
        server_issue=server_issue,
        research_proposal=proposal,
        repository=args.repository,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
