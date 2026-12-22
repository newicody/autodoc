"""Produce a bounded Copilot research orientation from server_context v2."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from context.application_configuration_0293 import load_application_configuration
from contracts.copilot_orientation_candidate import (
    CANDIDATE_SCHEMA,
    candidate_path,
    validate_copilot_orientation_candidate,
)
from contracts.git_artifact_exchange import (
    build_git_exchange_artifact_v2,
    validate_git_exchange_artifact_v2,
)

_ORIENTATION_SCHEMA = "missipy.github.copilot_orientation.v1"
_ORIENTATION_FIELDS = {
    "problem_formulation",
    "guiding_axis",
    "target_solution_form",
    "architecture_elements",
    "component_responsibilities",
    "interaction_model",
    "expected_deliverables",
    "success_criteria",
    "laboratory_candidates",
    "specialist_roles",
    "capability_requirements",
    "alternatives_and_tradeoffs",
    "open_questions",
}
_REQUIRED_LIST_FIELDS = {
    "architecture_elements",
    "component_responsibilities",
    "interaction_model",
    "expected_deliverables",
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
    """Extract one exact orientation from Copilot's JSON or JSONL response."""
    roots: list[object] = []
    is_event_stream = False
    lines = [line for line in stdout.splitlines() if line.strip()]
    if lines:
        records: list[object] = []
        for line in lines:
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                records = []
                break
        if records:
            is_event_stream = any(
                isinstance(record, Mapping) and "type" in record
                for record in records
            )
            if is_event_stream:
                for record in records:
                    if isinstance(record, Mapping) and record.get("type") == (
                        "assistant.message"
                    ):
                        roots.append(record.get("data", record))
            else:
                roots = records
    if not roots and not is_event_stream:
        try:
            roots = [json.loads(stdout.strip())]
        except json.JSONDecodeError:
            decoder = json.JSONDecoder()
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
            if isinstance(candidate, Mapping) and set(candidate) == _ORIENTATION_FIELDS:
                orientation = dict(candidate)
                for field in (
                    "problem_formulation",
                    "guiding_axis",
                    "target_solution_form",
                ):
                    value = orientation[field]
                    if not isinstance(value, str) or not value.strip():
                        raise ValueError(f"{field} must be non-empty")
                    orientation[field] = value.strip()
                for field in _ORIENTATION_FIELDS - {
                    "problem_formulation",
                    "guiding_axis",
                    "target_solution_form",
                }:
                    values = orientation[field]
                    if not isinstance(values, list) or not all(
                        isinstance(item, str) and item.strip() for item in values
                    ):
                        raise ValueError(f"{field} must be an array of non-empty strings")
                    orientation[field] = [item.strip() for item in values]
                    if field in _REQUIRED_LIST_FIELDS and not orientation[field]:
                        raise ValueError(f"{field} must not be empty")
                return orientation
    raise ValueError("Copilot output contains no exact research-orientation object")


def build_orientation_payload(
    *,
    server_context: Mapping[str, Any],
    orientation: Mapping[str, Any],
) -> dict[str, Any]:
    """Bind the intermediate orientation to one immutable server context."""
    if server_context.get("role") != "server_context":
        raise ValueError("orientation predecessor must be server_context")
    validate_git_exchange_artifact_v2(server_context)
    if server_context["payload"].get("schema") != "missipy.github.server_context.v1":
        raise ValueError("unexpected server_context payload schema")
    if not isinstance(orientation, Mapping) or set(orientation) != _ORIENTATION_FIELDS:
        raise ValueError("orientation does not match the exact orientation schema")
    normalized = _extract(json.dumps(dict(orientation), ensure_ascii=False))
    return {
        "schema": _ORIENTATION_SCHEMA,
        "server_context_artifact_ref": server_context["artifact_ref"],
        "server_context_digest": server_context["payload_digest"],
        "orientation": normalized,
        "producer_kind": "github_copilot_cli",
        "proposal_only": True,
        "execution_authorized": False,
        "trusted": False,
        "usable_as_authority": False,
    }


def build_orientation_envelope(
    *,
    server_context: Mapping[str, Any],
    orientation: Mapping[str, Any],
    created_at: str | None = None,
) -> dict[str, Any]:
    """Build the canonical v2 envelope from a context with verified lineage."""
    payload = build_orientation_payload(
        server_context=server_context,
        orientation=orientation,
    )
    envelope = build_git_exchange_artifact_v2(
        repository=str(server_context["repository"]),
        root_issue_ref=str(server_context["root_issue_ref"]),
        source_issue_ref=str(server_context["source_issue_ref"]),
        result_issue_ref=server_context.get("result_issue_ref"),
        cycle_ordinal=server_context["cycle_ordinal"],
        role="copilot_orientation",
        payload=payload,
        created_at=created_at or datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        lineage_proof=server_context["lineage_proof"],
        predecessor_ref=str(server_context["artifact_ref"]),
        predecessor_digest=str(server_context["payload_digest"]),
    ).to_mapping()
    validate_git_exchange_artifact_v2(envelope)
    return envelope


def build_orientation_candidate(
    *,
    server_context: Mapping[str, Any],
    orientation: Mapping[str, Any],
) -> dict[str, Any]:
    """Build a non-authoritative Git transport object, not a canonical v2 artifact."""
    payload = build_orientation_payload(
        server_context=server_context,
        orientation=orientation,
    )
    repository = str(server_context["repository"])
    root_number = int(str(server_context["root_issue_ref"]).rsplit("/", 1)[-1])
    issue_number = int(str(server_context["source_issue_ref"]).rsplit("/", 1)[-1])
    cycle = int(server_context["cycle_ordinal"])
    candidate = {
        "schema": CANDIDATE_SCHEMA,
        "repository": repository,
        "root_issue_number": root_number,
        "issue_number": issue_number,
        "cycle_ordinal": cycle,
        "server_context_artifact_ref": str(server_context["artifact_ref"]),
        "server_context_digest": str(server_context["payload_digest"]),
        "orientation": payload["orientation"],
        "producer_kind": payload["producer_kind"],
        "proposal_only": True,
        "execution_authorized": False,
        "trusted": False,
        "usable_as_authority": False,
        "candidate_path": candidate_path(root_number, cycle, issue_number),
    }
    return validate_copilot_orientation_candidate(candidate, repository=repository)


def _prompt(
    server_context: Mapping[str, Any],
    server_issue: Mapping[str, Any] | None = None,
) -> str:
    issue_context = None
    if server_issue is not None:
        issue_context = {
            "number": server_issue.get("number"),
            "html_url": server_issue.get("html_url"),
            "title": server_issue.get("title"),
            "body": server_issue.get("body"),
        }
    return (
        "Produce the research orientation that will guide the proposed research process; "
        "this is a proposal, never an execution command. Use both the verified server_context "
        "and the server response Issue, which describes current component activity, availability, "
        "architecture, interfaces and possibilities. If the human-readable Issue and the "
        "structured server_context disagree, prioritize the verified structured context. "
        "Refine the initial research objective against what the server actually reports. Identify candidate laboratories only where "
        "the observed component context supports them, and identify the specialist roles and "
        "capabilities needed. Clearly distinguish an existing/observed capability from a "
        "candidate or missing capability; do not claim that a laboratory or specialist is "
        "available merely because it is declared. Do not assign, launch or authorize work. "
        "State the problem formulation, guiding axis and target solution form; describe the "
        "architecture, component responsibilities, interactions, deliverables, success criteria, "
        "trade-offs and unresolved questions. Do not produce a detailed execution schedule, "
        "commands, installation instructions or resource reservations. Preserve unknowns. "
        "Return exactly one JSON object with exactly these fields: "
        '{"problem_formulation":"string","guiding_axis":"string",'
        '"target_solution_form":"string","architecture_elements":["string"],'
        '"component_responsibilities":["string"],"interaction_model":["string"],'
        '"expected_deliverables":["string"],"success_criteria":["string"],'
        '"laboratory_candidates":["string"],"specialist_roles":["string"],'
        '"capability_requirements":["string"],'
        '"alternatives_and_tradeoffs":["string"],"open_questions":["string"]}.\n'
        + json.dumps({
            "server_context": server_context["payload"],
            "server_response_issue": issue_context,
        }, ensure_ascii=False, sort_keys=True)
    )

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--server-context-envelope", type=Path, required=True)
    parser.add_argument("--server-issue-envelope", type=Path)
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

    server_context = _load(args.server_context_envelope)
    validate_git_exchange_artifact_v2(server_context)
    if server_context.get("repository") != args.repository:
        raise ValueError("server_context repository mismatch")
    if server_context.get("role") != "server_context":
        raise ValueError("server_context envelope role mismatch")

    server_issue = None
    result_issue_ref = server_context.get("result_issue_ref")
    if result_issue_ref is not None:
        if args.server_issue_envelope is None:
            raise ValueError("server response Issue is required for this server_context")
        server_issue = _load(args.server_issue_envelope)
        expected_number = int(str(result_issue_ref).rsplit("/", 1)[-1])
        marker = server_context["payload"].get("server_issue_marker")
        body = server_issue.get("body")
        if (
            server_issue.get("number") != expected_number
            or not isinstance(body, str)
            or not isinstance(marker, str)
            or body.count(marker) != 1
            or server_issue.get("html_url") != (
                f"https://github.com/{args.repository}/issues/{expected_number}"
            )
        ):
            raise ValueError("server response Issue does not match server_context lineage")

    process = subprocess.run(
        [
            command,
            "-p",
            _prompt(server_context, server_issue),
            "--output-format=json",
            "--stream=off",
            "--no-color",
            "--no-custom-instructions",
            "--no-ask-user",
            "--deny-tool=read",
            "--deny-tool=write",
            "--deny-tool=shell",
            "--deny-tool=url",
            "--deny-tool=memory",
        ],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        check=False,
    )
    if process.returncode:
        raise RuntimeError(
            f"Copilot research orientation failed with status {process.returncode}"
        )
    orientation = _extract(process.stdout)
    candidate = build_orientation_candidate(
        server_context=server_context,
        orientation=orientation,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(candidate, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
