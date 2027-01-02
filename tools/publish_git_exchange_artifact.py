#!/usr/bin/env python3
"""Publish one validated exchange envelope to a GitHub repository commit.

The script is a one-shot adapter around the GitHub Contents API (gh CLI).
It never overwrites an existing path: identical content is a replay, different
content is a collision.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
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

from contracts.copilot_scientific_framing import (
    FramingHandshake,
    validate_initial_advisory,
    validate_refined_request,
    validate_server_response,
)
from contracts.git_artifact_exchange import (
    GitArtifactExchangeError,
    build_git_exchange_artifact,
    canonical_payload_digest,
    classify_existing_path,
    validate_git_exchange_artifact,
    validate_git_exchange_artifact_v2,
)


def _github_cli_environment() -> dict[str, str]:
    allowed = ("PATH", "HOME", "XDG_CONFIG_HOME", "GH_CONFIG_DIR", "GH_HOST", "LANG", "LC_ALL", "TMPDIR", "GH_TOKEN", "GITHUB_TOKEN")
    return {key: os.environ[key] for key in allowed if key in os.environ}


def _gh(args: list[str], *, allow_404: bool = False) -> dict[str, Any] | None:
    env = _github_cli_environment()
    process = subprocess.run(
        ["gh", "api", *args],
        cwd=_REPO_ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    if process.returncode:
        if allow_404 and ("404" in process.stderr or "Not Found" in process.stderr):
            return None
        raise RuntimeError(f"GitHub API request failed: {process.stderr.strip()}")
    try:
        payload = json.loads(process.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("GitHub API returned invalid JSON") from exc
    if not isinstance(payload, Mapping):
        raise TypeError("GitHub API response must be an object")
    return dict(payload)


def _read_remote(repository: str, branch: str, path: str) -> dict[str, Any] | None:
    result = _gh(
        ["-X", "GET", "repos/" + repository + "/contents/" + path, "-f", "ref=" + branch],
        allow_404=True,
    )
    if result is None:
        return None
    if result.get("encoding") != "base64" or not isinstance(result.get("content"), str):
        raise RuntimeError("GitHub Contents response is not base64 content")
    raw = base64.b64decode(result["content"])
    value = json.loads(raw.decode("utf-8"))
    if not isinstance(value, Mapping):
        raise TypeError("existing exchange artifact must be a JSON object")
    return dict(value)


def _publish(repository: str, branch: str, envelope: Mapping[str, Any]) -> tuple[str, str]:
    path = str(envelope["artifact_path"])
    existing = _read_remote(repository, branch, path)
    action = classify_existing_path(existing, envelope)
    if action == "replay":
        return "replay-noop", ""
    if action == "collision":
        raise GitArtifactExchangeError("append-only Git artifact path collision")
    content = json.dumps(
        dict(envelope), ensure_ascii=False, sort_keys=True, indent=2
    ) + "\n"
    encoded_content = base64.b64encode(content.encode("utf-8")).decode("ascii")
    write_result = _gh([
        "-X", "PUT",
        "repos/" + repository + "/contents/" + path,
        "-f", "message=autodoc: publish " + str(envelope["role"])
             + " issue " + str(envelope["issue_number"])
             + " cycle " + str(envelope["cycle_ordinal"]),
        "-f", "content=" + encoded_content,
        "-f", "branch=" + branch,
    ])
    readback = _read_remote(repository, branch, path)
    if readback is None:
        raise RuntimeError("published Git artifact is missing on readback")
    validate_git_exchange_artifact(readback)
    if readback.get("payload_digest") != envelope.get("payload_digest"):
        raise RuntimeError("published Git artifact readback digest mismatch")
    if not isinstance(write_result, Mapping):
        raise TypeError("GitHub Contents API returned an invalid publication response")
    commit = write_result.get("commit")
    commit_sha = str(commit.get("sha", "")).strip() if isinstance(commit, Mapping) else ""
    if not commit_sha:
        raise RuntimeError("GitHub Contents API did not return the publication commit SHA")
    return "created", commit_sha



def _same_v2_identity_and_lineage(existing: Mapping[str, Any], incoming: Mapping[str, Any]) -> bool:
    proof = existing.get("lineage_proof", {})
    incoming_proof = incoming.get("lineage_proof", {})
    old_edges = proof.get("source_ancestry", []) if isinstance(proof, Mapping) else []
    new_edges = incoming_proof.get("source_ancestry", []) if isinstance(incoming_proof, Mapping) else []
    def edge_identity(edges: Any) -> list[tuple[Any, Any]]:
        return [(edge.get("parent_issue_ref"), edge.get("child_issue_ref")) for edge in edges if isinstance(edge, Mapping)]
    fields = (
        "repository", "root_issue_ref", "source_issue_ref", "result_issue_ref",
        "cycle_ordinal", "role", "artifact_path", "artifact_ref",
    )
    if not all(existing.get(field) == incoming.get(field) for field in fields):
        return False
    if edge_identity(old_edges) != edge_identity(new_edges):
        return False

    if existing.get("payload_digest") == incoming.get("payload_digest"):
        return True
    if existing.get("role") != "server_context":
        return False

    old_payload = existing.get("payload")
    new_payload = incoming.get("payload")
    old_request = old_payload.get("request") if isinstance(old_payload, Mapping) else None
    new_request = new_payload.get("request") if isinstance(new_payload, Mapping) else None
    if not isinstance(old_request, Mapping) or not isinstance(new_request, Mapping):
        return False
    linkage_fields = ("initial_artifact_ref", "initial_payload_digest")
    return all(
        isinstance(old_request.get(field), str)
        and bool(old_request[field])
        and old_request.get(field) == new_request.get(field)
        for field in linkage_fields
    )


def _publish_v2(repository: str, branch: str, envelope: Mapping[str, Any]) -> tuple[str, str]:
    validate_git_exchange_artifact_v2(envelope)
    if envelope.get("repository") != repository:
        raise ValueError("v2 envelope repository mismatch")
    path = str(envelope["artifact_path"])
    existing = _read_remote(repository, branch, path)
    if existing is not None:
        validate_git_exchange_artifact_v2(existing)
        if _same_v2_identity_and_lineage(existing, envelope):
            return "replay-noop", ""
        raise GitArtifactExchangeError("append-only v2 Git artifact path collision")
    content = json.dumps(dict(envelope), ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    encoded = base64.b64encode(content.encode("utf-8")).decode("ascii")
    source_number = str(envelope["source_issue_ref"]).rsplit("/", 1)[-1]
    result = _gh([
        "-X", "PUT", "repos/" + repository + "/contents/" + path,
        "-f", "message=autodoc: publish " + str(envelope["role"]) + " source issue " + source_number + " cycle " + str(envelope["cycle_ordinal"]),
        "-f", "content=" + encoded, "-f", "branch=" + branch,
    ])
    readback = _read_remote(repository, branch, path)
    if readback is None:
        raise RuntimeError("published v2 Git artifact is missing on readback")
    validate_git_exchange_artifact_v2(readback)
    if readback.get("payload_digest") != envelope.get("payload_digest"):
        raise RuntimeError("published v2 Git artifact readback digest mismatch")
    if not _same_v2_identity_and_lineage(readback, envelope):
        raise RuntimeError("published v2 Git artifact readback identity mismatch")
    commit = result.get("commit") if isinstance(result, Mapping) else None
    sha = str(commit.get("sha", "")).strip() if isinstance(commit, Mapping) else ""
    if not sha:
        raise RuntimeError("GitHub Contents API did not return the v2 publication commit SHA")
    return "created", sha


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, Mapping):
        raise TypeError(f"{path} must contain a JSON object")
    return dict(value)


def _handshake(initial_envelope: Mapping[str, Any]) -> FramingHandshake:
    validate_git_exchange_artifact(initial_envelope)
    if initial_envelope.get("role") != "copilot_initial":
        raise ValueError("initial artifact role mismatch")
    advisory = initial_envelope["payload"]
    request = {"artifact_ref": advisory.get("request_artifact_ref")}
    return validate_initial_advisory(request, advisory)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--issue-number", type=int)
    parser.add_argument("--cycle-ordinal", type=int)
    parser.add_argument("--role", choices=("copilot_initial", "server_response", "copilot_refined", "copilot_server_plan"))
    parser.add_argument("--payload", type=Path)
    parser.add_argument("--envelope", type=Path)
    parser.add_argument("--v2-envelope", type=Path)
    parser.add_argument("--initial-envelope", type=Path)
    parser.add_argument("--server-response-envelope", type=Path)
    parser.add_argument("--created-at", default="")
    args = parser.parse_args(argv)

    if args.v2_envelope is not None:
        if args.envelope is not None or args.payload is not None or args.role is not None:
            parser.error("--v2-envelope cannot be combined with v1 envelope/payload arguments")
        envelope = _load(args.v2_envelope)
        validate_git_exchange_artifact_v2(envelope)
        if envelope.get("repository") != args.repository:
            raise ValueError("provided v2 envelope repository mismatch")
        status, commit_sha = _publish_v2(args.repository, args.branch, envelope)
        print(json.dumps({
            "schema": "missipy.github.git_artifact_publication_result.v2",
            "valid": True, "status": status, "commit_sha": commit_sha,
            "artifact_ref": envelope["artifact_ref"], "artifact_path": envelope["artifact_path"],
            "payload_digest": envelope["payload_digest"], "commit_push_transport": True,
            "overwrite_performed": False,
        }, ensure_ascii=False, sort_keys=True))
        return 0
    if args.role is None or args.payload is None or args.issue_number is None or args.cycle_ordinal is None:
        parser.error("v1 publication requires --role, --payload, --issue-number and --cycle-ordinal")
    payload = _load(args.payload)
    predecessor_ref = ""
    predecessor_digest = ""
    if args.role == "server_response":
        if args.initial_envelope is None:
            parser.error("--initial-envelope is required for server_response")
        handshake = _handshake(_load(args.initial_envelope))
        validate_server_response(handshake, payload)
        initial = _load(args.initial_envelope)
        predecessor_ref = str(initial["artifact_ref"])
        predecessor_digest = str(initial["payload_digest"])
    elif args.role == "copilot_server_plan":
        if args.initial_envelope is None:
            parser.error("copilot_server_plan requires --initial-envelope")
        initial = _load(args.initial_envelope)
        validate_git_exchange_artifact(initial)
        if initial.get("role") != "copilot_initial":
            raise ValueError("server plan predecessor must be copilot_initial")
        if (
            initial.get("repository") != args.repository
            or initial.get("issue_number") != args.issue_number
            or initial.get("cycle_ordinal") != args.cycle_ordinal
        ):
            raise ValueError("server plan predecessor identity mismatch")
        predecessor_ref = str(initial["artifact_ref"])
        predecessor_digest = str(initial["payload_digest"])
    elif args.role == "copilot_refined":
        if args.initial_envelope is None or args.server_response_envelope is None:
            parser.error("refined role requires both predecessor envelopes")
        initial = _load(args.initial_envelope)
        response_envelope = _load(args.server_response_envelope)
        handshake = _handshake(initial)
        validate_git_exchange_artifact(response_envelope)
        if response_envelope.get("role") != "server_response":
            raise ValueError("server response artifact role mismatch")
        response = response_envelope["payload"]
        validate_server_response(handshake, response)
        if response_envelope.get("predecessor_ref") != initial.get("artifact_ref"):
            raise ValueError("server response does not reference the initial artifact")
        if response_envelope.get("predecessor_digest") != initial.get("payload_digest"):
            raise ValueError("server response predecessor digest does not match initial artifact")
        validate_refined_request(handshake, response, payload)
        predecessor_ref = str(response_envelope["artifact_ref"])
        predecessor_digest = str(response_envelope["payload_digest"])
    if args.envelope is not None:
        if args.role != "copilot_initial":
            parser.error("--envelope is currently reserved for the initial Copilot artifact")
        envelope = _load(args.envelope)
        validate_git_exchange_artifact(envelope)
        if (
            envelope.get("repository") != args.repository
            or envelope.get("issue_number") != args.issue_number
            or envelope.get("cycle_ordinal") != args.cycle_ordinal
            or envelope.get("role") != args.role
        ):
            raise ValueError("provided envelope identity does not match publication arguments")
        if envelope.get("payload_digest") != canonical_payload_digest(payload):
            raise ValueError("provided envelope payload digest does not match payload")
    else:
        envelope = build_git_exchange_artifact(
            repository=args.repository,
            issue_number=args.issue_number,
            cycle_ordinal=args.cycle_ordinal,
            role=args.role,
            payload=payload,
            created_at=args.created_at or datetime.now(UTC).isoformat(),
            predecessor_ref=predecessor_ref,
            predecessor_digest=predecessor_digest,
        ).to_mapping()
    if args.role == "copilot_initial":
        _handshake(envelope)
    result, commit_sha = _publish(args.repository, args.branch, envelope)
    print(json.dumps({
        "schema": "missipy.github.git_artifact_publication_result.v1",
        "valid": True,
        "status": result,
        "commit_sha": commit_sha,
        "artifact_ref": envelope["artifact_ref"],
        "artifact_path": envelope["artifact_path"],
        "payload_digest": envelope["payload_digest"],
        "commit_push_transport": True,
        "overwrite_performed": False,
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
