#!/usr/bin/env python3
"""Fetch and validate one Git-backed Copilot/server exchange artifact."""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from contracts.git_artifact_exchange import (
    artifact_path,
    validate_git_exchange_artifact,
    validate_git_exchange_artifact_v2,
)


def _github_cli_environment() -> dict[str, str]:
    allowed = ("PATH", "HOME", "XDG_CONFIG_HOME", "GH_CONFIG_DIR", "GH_HOST", "LANG", "LC_ALL", "TMPDIR", "GH_TOKEN", "GITHUB_TOKEN")
    return {key: os.environ[key] for key in allowed if key in os.environ}


_SERVER_CONTEXT_PATH = re.compile(
    r"^autodoc/exchanges/issues/([1-9][0-9]*)/cycles/([1-9][0-9]*)/"
    r"sources/([1-9][0-9]*)/server-context\.json$"
)


def _gh_json(endpoint: str, *, env: Mapping[str, str]) -> Mapping[str, object]:
    process = subprocess.run(
        ["gh", "api", endpoint],
        text=True,
        capture_output=True,
        env=dict(env),
        check=False,
    )
    if process.returncode:
        raise RuntimeError(f"Git artifact fetch failed: {process.stderr.strip()}")
    try:
        value = json.loads(process.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError("GitHub Git API returned invalid JSON") from exc
    if not isinstance(value, Mapping):
        raise TypeError("GitHub Git API response must be an object")
    return value


def _tree_entries(repository: str, branch: str, *, env: Mapping[str, str]) -> list[Mapping[str, object]]:
    commit = _gh_json(f"repos/{repository}/commits/{branch}", env=env)
    commit_sha = commit.get("sha")
    if not isinstance(commit_sha, str) or not commit_sha:
        raise ValueError("GitHub commit response has no commit SHA")
    tree = _gh_json(
        f"repos/{repository}/git/trees/{commit_sha}?recursive=1",
        env=env,
    )
    entries = tree.get("tree")
    if not isinstance(entries, list):
        raise TypeError("GitHub tree response has no tree entries")
    if tree.get("truncated") is True:
        raise ValueError("GitHub recursive tree was truncated; refusing an incomplete path lookup")
    return [item for item in entries if isinstance(item, Mapping)]


def _read_blob(repository: str, branch: str, path: str, *, env: Mapping[str, str]) -> bytes:
    """Resolve a path through Git's tree/blob API, avoiding Contents API lookups."""
    entry = next(
        (
            item for item in _tree_entries(repository, branch, env=env)
            if item.get("path") == path and item.get("type") == "blob"
        ),
        None,
    )
    if not isinstance(entry, Mapping):
        raise FileNotFoundError(f"Git artifact not found in {repository}@{branch}: {path}")
    blob_sha = entry.get("sha")
    if not isinstance(blob_sha, str) or not blob_sha:
        raise ValueError("Git tree entry has no blob SHA")
    blob = _gh_json(f"repos/{repository}/git/blobs/{blob_sha}", env=env)
    blob_content = blob.get("content")
    if blob.get("encoding") != "base64" or not isinstance(blob_content, str):
        raise ValueError("GitHub blob response has unexpected encoding or content")
    try:
        return base64.b64decode(blob_content, validate=False)
    except (ValueError, TypeError) as exc:
        raise ValueError("GitHub blob content is not valid base64") from exc


def _find_server_context_path(
    repository: str, branch: str, issue_number: int, cycle_ordinal: int,
    *, root_issue_number: int, env: Mapping[str, str],
) -> str:
    matches = []
    for entry in _tree_entries(repository, branch, env=env):
        path = entry.get("path")
        if not isinstance(path, str) or entry.get("type") != "blob":
            continue
        match = _SERVER_CONTEXT_PATH.fullmatch(path)
        if match is None:
            continue
        root, cycle, source = map(int, match.groups())
        if root == root_issue_number and cycle == cycle_ordinal and source == issue_number:
            matches.append((root, path))
    if len(matches) != 1:
        raise ValueError(
            "expected exactly one server_context for the requested source Issue/cycle; "
            f"found {len(matches)}"
        )
    return matches[0][1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--issue-number", type=int, required=True,
                        help="source Issue number")
    parser.add_argument("--cycle-ordinal", type=int, required=True)
    parser.add_argument("--root-issue-number", type=int)
    role_group = parser.add_mutually_exclusive_group(required=True)
    role_group.add_argument(
        "--role",
        choices=("copilot_initial", "server_response", "copilot_refined", "copilot_server_plan"),
    )
    role_group.add_argument("--v2-role", choices=("server_context",))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)

    environment = _github_cli_environment()
    if args.v2_role == "server_context":
        if args.root_issue_number is None or args.root_issue_number <= 0:
            parser.error("--root-issue-number is required and must be positive for server_context v2")
        path = _find_server_context_path(
            args.repository, args.branch, args.issue_number, args.cycle_ordinal,
            root_issue_number=args.root_issue_number, env=environment,
        )
        raw = _read_blob(args.repository, args.branch, path, env=environment)
        try:
            envelope = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Git artifact blob must contain UTF-8 JSON") from exc
        if not isinstance(envelope, Mapping):
            raise TypeError("Git artifact envelope must be a JSON object")
        validate_git_exchange_artifact_v2(envelope)
        match = _SERVER_CONTEXT_PATH.fullmatch(path)
        assert match is not None
        root_number, cycle_number, source_number = map(int, match.groups())
        expected_root = f"github-frame:{args.repository}/issues/{root_number}"
        expected_source = f"github-frame:{args.repository}/issues/{source_number}"
        if (
            envelope.get("role") != "server_context"
            or envelope.get("repository") != args.repository
            or envelope.get("root_issue_ref") != expected_root
            or envelope.get("source_issue_ref") != expected_source
            or envelope.get("cycle_ordinal") != cycle_number
            or source_number != args.issue_number
            or cycle_number != args.cycle_ordinal
        ):
            raise ValueError("fetched server_context identity does not match requested Issue/cycle")
        artifact_ref = envelope["artifact_ref"]
        digest = envelope["payload_digest"]
    else:
        path = artifact_path(args.issue_number, args.cycle_ordinal, args.role)
        raw = _read_blob(args.repository, args.branch, path, env=environment)
        try:
            envelope = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Git artifact blob must contain UTF-8 JSON") from exc
        if not isinstance(envelope, Mapping):
            raise TypeError("Git artifact envelope must be a JSON object")
        validate_git_exchange_artifact(envelope)
        if (
            envelope.get("role") != args.role
            or envelope.get("repository") != args.repository
            or envelope.get("issue_number") != args.issue_number
            or envelope.get("cycle_ordinal") != args.cycle_ordinal
            or envelope.get("artifact_path") != path
        ):
            raise ValueError("fetched artifact identity does not match requested Git path")
        artifact_ref = envelope["artifact_ref"]
        digest = envelope["payload_digest"]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(raw)
    print(json.dumps({
        "schema": "missipy.github.git_artifact_fetch_result.v1",
        "valid": True,
        "artifact_ref": artifact_ref,
        "artifact_path": path,
        "payload_digest": digest,
        "output": str(args.output),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
