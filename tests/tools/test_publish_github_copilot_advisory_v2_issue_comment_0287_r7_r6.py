from __future__ import annotations

import json
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools/publish_github_copilot_advisory_v2_issue_comment_0287.py"


def _preview(path: Path) -> None:
    payload = {
        "schema": "missipy.github.copilot_advisory_publication_preview.v2",
        "source_candidate_ref": "request:42",
        "advisory_artifact_ref": "advisory:42",
        "concrete_objective": "Étudier la demande.",
        "expected_result": "Produire un premier avis.",
        "provided_constraints": ["Rester consultatif."],
        "success_criteria": ["L’avis est visible."],
        "workflow_run_ref": "github-actions-run:99",
        "response_digest": "d" * 64,
        "repository": "newicody/projects",
        "issue_number": 42,
        "advisory_schema": "missipy.github.copilot_advisory.v2",
        "request_authoritative": True,
        "advisory_is_authority": False,
        "operator_decision_required": True,
        "publication_gate_required": True,
        "github_mutation_performed": False,
        "remote_mutation_allowed": False,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def _fake_gh(path: Path, state: Path) -> None:
    source = f'''#!/usr/bin/env python3
import json
from pathlib import Path
import sys
state = Path({str(state)!r})
args = sys.argv[1:]
if "--method" in args and "POST" in args:
    body_arg = next(item for item in args if item.startswith("body="))
    body = body_arg.split("=", 1)[1]
    state.write_text(body, encoding="utf-8")
    print(json.dumps({{"id": 17, "html_url": "https://example/17"}}))
elif state.exists():
    print(json.dumps([{{"id": 17, "html_url": "https://example/17", "body": state.read_text(encoding="utf-8")}}]))
else:
    print("[]")
'''
    path.write_text(source, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)



def _configuration_root(path: Path) -> Path:
    source = ROOT / "config"
    target = path / "config"
    target.mkdir(parents=True)
    for name in (
        "components.ini",
        "scheduler.ini",
        "language_models.ini",
        "paths.ini",
    ):
        shutil.copy2(source / name, target / name)

    components = target / "components.ini"
    content = components.read_text(encoding="utf-8")
    start = content.index("[github_actions_artifact_copilot_cycle]")
    end = content.index("\n[github_clean_research_cycle]", start)
    policy = content[start:end]
    policy = policy.replace(
        "allow_remote_mutation = false",
        "allow_remote_mutation = true",
    )
    policy = policy.replace(
        "allow_issue_publication = false",
        "allow_issue_publication = true",
    )
    components.write_text(
        content[:start] + policy + content[end:],
        encoding="utf-8",
    )
    return target


def _run(
    preview: Path,
    gh: Path,
    config_root: Path,
    *extra: str,
) -> subprocess.CompletedProcess[str]:
    command = [
        sys.executable,
        str(TOOL),
        "--config-root",
        str(config_root),
        "--repository",
        "newicody/projects",
        "--issue-number",
        "42",
        "--preview",
        str(preview),
        "--policy-decision-id",
        "policy:copilot-v2-publish",
        "--operator-decision",
        "approve",
        "--gh-command",
        str(gh),
        "--format",
        "json",
        *extra,
    ]
    return subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


def test_issue_adapter_requires_digest_then_reads_back_created_comment(
    tmp_path: Path,
) -> None:
    preview = tmp_path / "preview.json"
    state = tmp_path / "comment.txt"
    gh = tmp_path / "gh"
    _preview(preview)
    _fake_gh(gh, state)
    config_root = _configuration_root(tmp_path)

    first = _run(preview, gh, config_root)
    assert first.returncode == 0, first.stderr
    first_payload = json.loads(first.stdout)
    digest = first_payload["plan"]["plan_digest"]
    assert first_payload["plan"]["action"] == "create"
    assert first_payload["github_mutation_performed"] is False

    denied = _run(
        preview,
        gh,
        config_root,
        "--execute",
        "--confirm-plan-digest",
        digest,
    )
    assert denied.returncode == 3
    assert "--allow-remote-mutation" in json.loads(denied.stdout)[
        "execution_error"
    ]
    assert not state.exists()

    executed = _run(
        preview,
        gh,
        config_root,
        "--execute",
        "--allow-remote-mutation",
        "--allow-issue-publication",
        "--confirm-plan-digest",
        digest,
    )
    assert executed.returncode == 0, executed.stderr
    payload = json.loads(executed.stdout)
    assert payload["github_mutation_performed"] is True
    assert payload["readback_verified"] is True
    assert payload["mutation_action"] == "created"

    replay = _run(preview, gh, config_root)
    replay_payload = json.loads(replay.stdout)
    assert replay_payload["plan"]["action"] == "replay"
    assert replay_payload["plan"]["plan_digest"] == digest
