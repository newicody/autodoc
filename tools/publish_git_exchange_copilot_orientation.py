#!/usr/bin/env python3
"""Verify and publish a Copilot orientation candidate as a canonical v2 artifact."""
from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
for path in (str(_SRC_ROOT), str(_REPO_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from contracts.copilot_orientation_candidate import (
    validate_copilot_orientation_candidate,
)
from contracts.git_artifact_exchange import (
    artifact_path_v2,
    validate_git_exchange_artifact_v2,
)
from tools.publish_git_exchange_server_issue import _resolve_lineage
from tools.run_autodoc_copilot_orientation import build_orientation_envelope

JsonRunner = Callable[..., subprocess.CompletedProcess[str]]


def _gh_json(
    gh_command: str, endpoint: str, *, run_process: JsonRunner = subprocess.run,
) -> Mapping[str, Any]:
    completed = run_process(
        [gh_command, "api", endpoint], text=True, capture_output=True, check=False,
    )
    if completed.returncode:
        raise RuntimeError("GitHub API request failed: " + completed.stderr.strip())
    try:
        value = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("GitHub API returned invalid JSON") from exc
    if not isinstance(value, Mapping):
        raise TypeError("GitHub API response must be an object")
    return value


def _read_server_context(
    *, repository: str, branch: str, path: str, gh_command: str,
    run_process: JsonRunner,
) -> dict[str, Any]:
    response = _gh_json(
        gh_command,
        f"repos/{repository}/contents/{path}?ref={branch}",
        run_process=run_process,
    )
    if response.get("encoding") != "base64" or not isinstance(response.get("content"), str):
        raise ValueError("server_context Contents response is not base64")
    try:
        raw = base64.b64decode(response["content"], validate=False)
        value = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("server_context artifact is not valid UTF-8 JSON") from exc
    if not isinstance(value, Mapping):
        raise TypeError("server_context artifact must be an object")
    context = validate_git_exchange_artifact_v2(value)
    if context.get("role") != "server_context" or context["payload"].get("schema") != "missipy.github.server_context.v1":
        raise ValueError("fetched predecessor is not a server_context v2 artifact")
    return context


def _publish_envelope(
    *, repository: str, branch: str, envelope: Mapping[str, Any],
    run_process: JsonRunner,
) -> Mapping[str, Any]:
    temporary = _REPO_ROOT / ".var" / "state" / "copilot-orientation-envelope.json"
    temporary.parent.mkdir(parents=True, exist_ok=True)
    temporary.write_text(
        json.dumps(dict(envelope), ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    try:
        completed = run_process(
            [
                sys.executable, str(_REPO_ROOT / "tools" / "publish_git_exchange_artifact.py"),
                "--repository", repository, "--branch", branch,
                "--v2-envelope", str(temporary),
            ],
            cwd=_REPO_ROOT, text=True, capture_output=True, check=False,
        )
    finally:
        temporary.unlink(missing_ok=True)
    if completed.returncode:
        raise RuntimeError(
            "canonical Copilot orientation publication failed: "
            + (completed.stderr.strip() or completed.stdout.strip())
        )
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Git transport returned invalid publication JSON") from exc
    if not isinstance(result, Mapping) or result.get("valid") is not True:
        raise RuntimeError("Git transport did not confirm Copilot orientation publication")
    return result


def publish_candidate(
    candidate: Mapping[str, Any],
    *,
    repository: str,
    branch: str,
    gh_command: str = "gh",
    run_process: JsonRunner = subprocess.run,
) -> Mapping[str, Any]:
    validated = validate_copilot_orientation_candidate(candidate, repository=repository)
    root_number = int(validated["root_issue_number"])
    issue_number = int(validated["issue_number"])
    cycle = int(validated["cycle_ordinal"])
    context_path = artifact_path_v2(root_number, cycle, issue_number, "server_context")
    context = _read_server_context(
        repository=repository, branch=branch, path=context_path,
        gh_command=gh_command, run_process=run_process,
    )
    if (
        context.get("artifact_ref") != validated["server_context_artifact_ref"]
        or context.get("payload_digest") != validated["server_context_digest"]
        or context.get("cycle_ordinal") != cycle
        or context.get("root_issue_ref") != f"github-frame:{repository}/issues/{root_number}"
        or context.get("source_issue_ref") != f"github-frame:{repository}/issues/{issue_number}"
    ):
        raise ValueError("orientation candidate does not bind the exact canonical server_context")
    root_live, _ancestry, live_proof = _resolve_lineage(
        gh_command, repository, issue_number,
    )
    if root_live != root_number:
        raise ValueError("live GitHub Issue ancestry differs from server_context root")
    fresh_context = dict(context)
    fresh_context["lineage_proof"] = live_proof
    envelope = build_orientation_envelope(
        server_context=fresh_context,
        orientation=validated["orientation"],
    )
    validate_git_exchange_artifact_v2(envelope)
    return _publish_envelope(
        repository=repository, branch=branch, envelope=envelope,
        run_process=run_process,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--candidate-envelope", type=Path, required=True)
    parser.add_argument("--gh-command", default="gh")
    args = parser.parse_args(argv)
    value = json.loads(args.candidate_envelope.read_text(encoding="utf-8"))
    if not isinstance(value, Mapping):
        raise TypeError("orientation candidate file must contain an object")
    result = publish_candidate(
        value, repository=args.repository, branch=args.branch,
        gh_command=args.gh_command,
    )
    print(json.dumps({
        "schema": "missipy.github.copilot_orientation_publication.v1",
        "valid": True,
        "status": result.get("status"),
        "artifact_ref": result.get("artifact_ref"),
        "artifact_path": result.get("artifact_path"),
        "payload_digest": result.get("payload_digest"),
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
