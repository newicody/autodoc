from __future__ import annotations

from pathlib import Path

import pytest

from context.github_project_push_frame import (
    CopilotPreliminaryOpinionArtifact,
    ProjectPushContextOptions,
    build_project_push_frame_from_ticket_payload,
    validate_copilot_preliminary_opinion,
)
from context.github_project_push_frame_config import (
    build_fcron_entry,
    build_fcron_marker,
    load_github_artifact_scan_config,
    upsert_fcron_table,
)


def _configuration():
    return {
        "github": {
            "token_env": "GITHUB_TOKEN",
            "api_url": "https://api.github.com",
        },
        "project": {
            "url": "https://github.com/users/newicody/projects/2",
            "owner": "newicody",
            "number": 2,
        },
        "artifact_source": {
            "repositories": ["newicody/projects"],
            "workflow_name": "autodoc-ticket-artifact.yml",
            "artifact_name_prefix": "autodoc-ticket-artifact-",
            "trigger_source": "github_action_on_ticket_event",
        },
        "scan": {"mode": "fcron", "interval_minutes": 10},
        "safety": {
            "allowed_repositories": ["newicody/projects"],
            "read_only_scan": True,
            "allow_workflow_dispatch": False,
            "allow_remote_mutation": False,
            "allow_sql_write": False,
            "allow_qdrant_write": False,
        },
        "pipeline": {
            "context_option_names": [
                "include_current_ticket",
                "include_total_project",
                "include_repository_context",
            ],
            "copilot_preliminary_opinion": True,
            "copilot_opinion_policy": "advisory_only",
            "history_mode": "append_only",
        },
    }


def _paths(tmp_path):
    return {
        "working_directory": str(tmp_path),
        "scan_command": "tools/run_github_actions_artifact_scan_once_live_0272.py",
        "state_path": ".var/github/artifacts/state/index.json",
        "inbox_dir": ".var/github/artifacts/inbox",
        "fcron_table_path": str(tmp_path / "autodoc.fcrontab"),
    }


def test_0165_builds_config_from_central_mappings_without_secret_literal(tmp_path) -> None:
    config = load_github_artifact_scan_config(
        _configuration(),
        _paths(tmp_path),
        python_executable="/usr/bin/python",
        config_path=Path("config/components.ini"),
    )
    assert config.token_env == "GITHUB_TOKEN"
    assert config.external_repository == "newicody/projects"
    assert config.python_executable == "/usr/bin/python"
    assert config.scan_mode == "fcron"
    assert config.interval_minutes == 10
    assert config.copilot_preliminary_opinion is True
    assert config.copilot_opinion_policy == "advisory_only"
    assert "include_repository_context" in config.context_option_names


def test_0165_rejects_repository_outside_explicit_allowlist(tmp_path) -> None:
    payload = _configuration()
    payload["artifact_source"]["repositories"] = ["untrusted/source"]
    with pytest.raises(ValueError, match="repository_allowlist"):
        load_github_artifact_scan_config(
            payload,
            _paths(tmp_path),
            python_executable="/usr/bin/python",
        config_path=Path("config/components.ini"),
        )


def test_0165_rejects_secret_keys_in_config(tmp_path) -> None:
    payload = _configuration()
    payload["unexpected"] = {"secret": "ghp_not_allowed"}
    with pytest.raises(ValueError, match="secret_literal_forbidden"):
        load_github_artifact_scan_config(
            payload,
            _paths(tmp_path),
            python_executable="/usr/bin/python",
        config_path=Path("config/components.ini"),
        )


def test_0165_fcron_entry_upsert_is_idempotent_and_has_no_duplicate(tmp_path) -> None:
    config = load_github_artifact_scan_config(
        _configuration(),
        _paths(tmp_path),
        python_executable="/usr/bin/python",
        config_path=Path("config/components.ini"),
    )
    entry = build_fcron_entry(config)
    marker = build_fcron_marker(config)
    first = upsert_fcron_table("MAILTO=eric\n", entry, marker)
    second = upsert_fcron_table(first, entry, marker)
    assert first == second
    assert second.count(f"# BEGIN {marker}") == 1
    assert second.count(f"# END {marker}") == 1
    assert "*/10 * * * * cd " + str(tmp_path) in second
    assert "--config-root config" in second


def test_0165_project_push_frame_from_ticket_payload_is_minimal() -> None:
    frame = build_project_push_frame_from_ticket_payload(
        {
            "repository": "newicody/projects",
            "project": {"url": "https://github.com/users/newicody/projects/2"},
            "ticket": {"kind": "issue", "number": 42, "title": "Investigate idea", "url": "https://github.com/newicody/projects/issues/42"},
            "workflow": {"column_name": "Backlog"},
            "context_options": {"include_current_ticket": True, "include_total_project": True, "include_repository_context": True},
        }
    )
    payload = frame.to_json_dict()
    assert payload["origin_frame_id"] == "github-frame:newicody/projects/issues/42"
    assert payload["workflow"]["column_name"] == "Backlog"
    assert payload["context_options"]["include_total_project"] is True
    assert payload["context_options"]["include_repository_context"] is True


def test_0165_project_push_frame_ignores_non_mapping_nested_payloads() -> None:
    frame = build_project_push_frame_from_ticket_payload(
        {
            "repository": "newicody/projects",
            "project_url": "https://example.invalid/project",
            "ticket": None,
            "project": "not-a-mapping",
            "workflow": [],
            "context_options": None,
        }
    )

    assert frame.project_url == "https://example.invalid/project"
    assert frame.ticket_kind == "issue"
    assert frame.ticket_number == 0
    assert frame.ticket_title == ""
    assert frame.ticket_url == ""
    assert frame.column_name == ""
    assert frame.context_options == ProjectPushContextOptions()


def test_0165_copilot_preliminary_opinion_is_advisory_only() -> None:
    opinion = CopilotPreliminaryOpinionArtifact(
        origin_frame_id="github-frame:newicody/projects/issues/42",
        ticket_revision_id="github-ticket-revision:abc",
        artifact_ref="github-artifact:copilot:abc",
        summary="first orientation",
        suggested_route="architecture_review",
        confidence=0.25,
        risks=("needs local validation",),
    )
    validation = validate_copilot_preliminary_opinion(opinion)
    payload = opinion.to_json_dict()
    assert validation["allowed"] is True
    assert payload["server_use_policy"]["usable_as_hint"] is True
    assert payload["server_use_policy"]["usable_as_authority"] is False


def test_0165_context_options_default_to_current_ticket_only() -> None:
    options = ProjectPushContextOptions()
    assert options.to_json_dict()["include_current_ticket"] is True
    assert options.to_json_dict()["include_total_project"] is False


@pytest.mark.parametrize(
    ("key", "value"),
    (
        ("read_only_scan", False),
        ("allow_remote_mutation", "unknown"),
        ("allow_workflow_dispatch", True),
        ("allow_remote_mutation", True),
        ("allow_sql_write", True),
        ("allow_qdrant_write", True),
    ),
)
def test_0165_rejects_non_read_only_safety_configuration(
    tmp_path: Path,
    key: str,
    value: object,
) -> None:
    payload = _configuration()
    payload["safety"][key] = value
    with pytest.raises(ValueError, match="safety_policy"):
        load_github_artifact_scan_config(
            payload,
            _paths(tmp_path),
            python_executable="/usr/bin/python",
            config_path=Path("config/components.ini"),
        )


def test_0165_rejects_non_advisory_copilot_policy(tmp_path: Path) -> None:
    payload = _configuration()
    payload["pipeline"]["copilot_opinion_policy"] = "authoritative"
    with pytest.raises(ValueError, match="copilot_opinion_policy"):
        load_github_artifact_scan_config(
            payload,
            _paths(tmp_path),
            python_executable="/usr/bin/python",
            config_path=Path("config/components.ini"),
        )
