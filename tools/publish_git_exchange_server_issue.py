"""Publish a verified server_context v2 Git Exchange artifact."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from context.server_scientific_framing_assessment_0287 import (
    build_server_scientific_framing_assessment,
)
from contracts.copilot_scientific_framing import validate_initial_advisory
from contracts.git_artifact_exchange import (
    LINEAGE_PROOF_SCHEMA,
    build_git_exchange_artifact_v2,
    validate_git_exchange_artifact,
    validate_git_exchange_artifact_v2,
)
from contracts.server_component_state import ServerComponentStateSnapshot

_MAX_ANCESTRY_DEPTH = 32


def _utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _gh_json(gh_command: str, arguments: Sequence[str], *, allow_404: bool = False) -> Mapping[str, Any] | None:
    completed = subprocess.run([gh_command, "api", *arguments], text=True, capture_output=True, check=False)
    if completed.returncode:
        detail = completed.stderr.strip() or "unknown GitHub CLI failure"
        if allow_404 and ("404" in detail or "Not Found" in detail):
            return None
        raise RuntimeError("GitHub API request failed: " + detail)
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("GitHub API returned invalid JSON") from exc
    if not isinstance(payload, Mapping):
        raise TypeError("GitHub API response must be an object")
    return payload


def _issue_ref(repository: str, number: int) -> str:
    return "github-frame:" + repository + "/issues/" + str(number)


def _resolve_lineage(gh_command: str, repository: str, source_issue_number: int) -> tuple[int, list[dict[str, str]], dict[str, Any]]:
    if "/" not in repository or source_issue_number <= 0:
        raise ValueError("repository and source Issue identity must be valid")
    source = _gh_json(gh_command, ["repos/" + repository + "/issues/" + str(source_issue_number)])
    if source is None or isinstance(source.get("number"), bool) or source.get("number") != source_issue_number:
        raise RuntimeError("source Issue could not be verified in the requested repository")
    expected_url = "https://api.github.com/repos/" + repository
    source_url = source.get("repository_url")
    if source_url is not None and str(source_url).rstrip("/") != expected_url:
        raise RuntimeError("source Issue belongs to a different repository")
    owner, name = repository.split("/", 1)
    current = source_issue_number
    visited = {current}
    reverse_edges: list[dict[str, str]] = []
    while True:
        endpoint = "/repos/" + owner + "/" + name + "/issues/" + str(current) + "/parent"
        parent = _gh_json(
            gh_command, ["repos/" + repository + "/issues/" + str(current) + "/parent"],
            allow_404=True,
        )
        if parent is None:
            root_number = current
            break
        parent_number = parent.get("number")
        if isinstance(parent_number, bool) or not isinstance(parent_number, int) or parent_number <= 0:
            raise RuntimeError("GitHub returned an invalid parent Issue identity")
        parent_url = parent.get("repository_url")
        if parent_url is not None and str(parent_url).rstrip("/") != expected_url:
            raise RuntimeError("parent Issue belongs to a different repository")
        if parent_number == current or parent_number in visited:
            raise RuntimeError("GitHub Issue ancestry contains a cycle")
        if len(reverse_edges) >= _MAX_ANCESTRY_DEPTH:
            raise RuntimeError("GitHub Issue ancestry exceeds maximum depth")
        reverse_edges.append({
            "parent_issue_ref": _issue_ref(repository, parent_number),
            "child_issue_ref": _issue_ref(repository, current),
            "verification_endpoint": endpoint,
            "observed_at": _utc_now(),
        })
        visited.add(parent_number)
        current = parent_number
    ancestry = list(reversed(reverse_edges))
    proof = {
        "schema": LINEAGE_PROOF_SCHEMA, "verified_at": _utc_now(),
        "source_ancestry": ancestry, "result_parent": None,
    }
    return root_number, ancestry, proof


def _publish_v2(*, repository: str, branch: str, envelope: Mapping[str, Any]) -> Mapping[str, Any]:
    validate_git_exchange_artifact_v2(envelope)
    if envelope.get("repository") != repository:
        raise ValueError("server_context repository does not match publication request")
    temporary = _REPO_ROOT / ".var" / "state" / "server-context-envelope.json"
    temporary.parent.mkdir(parents=True, exist_ok=True)
    temporary.write_text(json.dumps(dict(envelope), ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    try:
        completed = subprocess.run([
            sys.executable, str(_REPO_ROOT / "tools" / "publish_git_exchange_artifact.py"),
            "--repository", repository, "--branch", branch, "--v2-envelope", str(temporary),
        ], cwd=_REPO_ROOT, text=True, capture_output=True, check=False)
    finally:
        temporary.unlink(missing_ok=True)
    if completed.returncode:
        raise RuntimeError("server_context Git publication failed: " + (completed.stderr.strip() or completed.stdout.strip()))
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Git transport returned invalid publication JSON") from exc
    if not isinstance(result, Mapping) or result.get("valid") is not True:
        raise RuntimeError("Git transport did not confirm server_context publication")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--issue-number", type=int, required=True)
    parser.add_argument("--cycle-ordinal", type=int, required=True)
    parser.add_argument("--initial-envelope", type=Path, required=True)
    parser.add_argument("--component-snapshots", type=Path, required=True)
    parser.add_argument("--gh-command", default="gh")
    args = parser.parse_args(argv)
    initial = json.loads(args.initial_envelope.read_text(encoding="utf-8"))
    if not isinstance(initial, Mapping):
        raise TypeError("initial envelope must contain a JSON object")
    validate_git_exchange_artifact(initial)
    if (
        initial.get("repository") != args.repository
        or initial.get("issue_number") != args.issue_number
        or initial.get("cycle_ordinal") != args.cycle_ordinal
        or initial.get("role") != "copilot_initial"
    ):
        raise ValueError("initial artifact identity does not match publication request")
    advisory = initial["payload"]
    validate_initial_advisory({"artifact_ref": advisory.get("request_artifact_ref")}, advisory)
    raw_snapshots = json.loads(args.component_snapshots.read_text(encoding="utf-8"))
    if not isinstance(raw_snapshots, list):
        raise TypeError("component snapshots must contain an array")
    snapshots = tuple(ServerComponentStateSnapshot.from_mapping(item) for item in raw_snapshots)
    assessment = build_server_scientific_framing_assessment(snapshots)
    root_number, _ancestry, proof = _resolve_lineage(args.gh_command, args.repository, args.issue_number)
    payload = {
        "schema": "missipy.github.server_context.v1",
        "request": {
            "initial_artifact_ref": initial.get("artifact_ref"),
            "initial_payload_digest": initial.get("payload_digest"),
            "objective": advisory.get("concrete_objective"),
            "expected_result": advisory.get("expected_result"),
        },
        "scheduler_component_snapshots": [item.to_mapping() for item in snapshots],
        "scientific_framing_assessment": assessment,
        "authority": {
            "context_source": "scheduler_and_registered_components",
            "copilot_is_authority": False,
            "execution_authorized": False,
        },
    }
    envelope = build_git_exchange_artifact_v2(
        repository=args.repository,
        root_issue_ref=_issue_ref(args.repository, root_number),
        source_issue_ref=_issue_ref(args.repository, args.issue_number),
        result_issue_ref=None, cycle_ordinal=args.cycle_ordinal,
        role="server_context", payload=payload, created_at=_utc_now(),
        lineage_proof=proof,
    ).to_mapping()
    validate_git_exchange_artifact_v2(envelope)
    report = _publish_v2(repository=args.repository, branch=args.branch, envelope=envelope)
    sys.stdout.write(json.dumps({
        "schema": "missipy.github.server_context_publication.v1", "valid": True,
        "status": report.get("status"), "artifact_ref": envelope["artifact_ref"],
        "artifact_path": envelope["artifact_path"], "payload_digest": envelope["payload_digest"],
        "root_issue_ref": envelope["root_issue_ref"], "source_issue_ref": envelope["source_issue_ref"],
        "result_issue_ref": None,
    }, ensure_ascii=False, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
