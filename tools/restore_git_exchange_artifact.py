#!/usr/bin/env python3
"""Restore an already-published initial Copilot artifact without regenerating it."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SRC_ROOT = Path(__file__).resolve().parents[1] / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from contracts.git_artifact_exchange import validate_git_exchange_artifact

if __package__:
    from .publish_git_exchange_artifact import _handshake, _read_remote
else:
    from publish_git_exchange_artifact import _handshake, _read_remote


def restore(
    repository: str,
    branch: str,
    issue_number: int,
    cycle_ordinal: int,
    payload_path: Path,
    envelope_path: Path,
) -> bool:
    artifact_path = (
        f"autodoc/exchanges/issues/{issue_number}/cycles/"
        f"{cycle_ordinal}/copilot-initial.json"
    )
    envelope = _read_remote(repository, branch, artifact_path)
    if envelope is None:
        return False
    validate_git_exchange_artifact(envelope)
    expected = {
        "repository": repository,
        "issue_number": issue_number,
        "cycle_ordinal": cycle_ordinal,
        "role": "copilot_initial",
        "artifact_path": artifact_path,
    }
    for key, value in expected.items():
        if envelope.get(key) != value:
            raise ValueError(f"existing initial artifact {key} mismatch")
    _handshake(envelope)
    payload_path.parent.mkdir(parents=True, exist_ok=True)
    envelope_path.parent.mkdir(parents=True, exist_ok=True)
    payload_path.write_text(
        json.dumps(envelope["payload"], ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    envelope_path.write_text(
        json.dumps(envelope, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--issue-number", type=int, required=True)
    parser.add_argument("--cycle-ordinal", type=int, required=True)
    parser.add_argument("--payload-output", type=Path, required=True)
    parser.add_argument("--envelope-output", type=Path, required=True)
    args = parser.parse_args(argv)
    found = restore(
        args.repository, args.branch, args.issue_number, args.cycle_ordinal,
        args.payload_output, args.envelope_output,
    )
    print(json.dumps({"exists": found, "reused": found}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
