from pathlib import Path

import pytest

from context.github_artifact_server_fetch_config import (
    load_github_artifact_server_fetch_config,
)


def test_dataset_root_from_paths_ini_is_authoritative(tmp_path: Path) -> None:
    configured_root = tmp_path / "github-artifacts"
    configuration = {
        "github": {"token_env": "GITHUB_TOKEN", "api_url": "https://api.github.com"},
        "project": {"url": "https://github.com/users/newicody/projects/2"},
        "artifact_source": {
            "repositories": "newicody/projects",
            "workflow_name": "autodoc-ticket-artifact.yml",
            "artifact_name_prefix": "autodoc-ticket-artifact-",
        },
        "attachments": {"allowed_kinds": "image, pdf"},
        "conversion": {"queue_after_complete_sync": "true"},
        "safety": {
            "allowed_repositories": "newicody/projects",
            "read_only_fetch": True,
            "allow_workflow_dispatch": False,
            "allow_remote_mutation": False,
            "allow_sql_write": False,
            "allow_qdrant_write": False,
        },
    }
    paths = {
        "dataset_root": str(configured_root),
        "raw_dir": "raw",
        "index_dir": "index",
        "history_dir": "history",
        "conversion_queue_dir": "conversion_queue",
        "converted_dir": "converted",
        "vispy_events_dir": "vispy_events",
        "state_file": "index/fetch_state.json",
    }

    result = load_github_artifact_server_fetch_config(
        configuration,
        paths,
        config_path=tmp_path / "components.ini",
    )

    assert result.dataset.root == configured_root
    assert result.dataset.state_path == configured_root / "index/fetch_state.json"
    assert result.to_json_dict()["safety"] == {
        "allowed_repositories": ["newicody/projects"],
        "read_only_fetch": True,
        "allow_workflow_dispatch": False,
        "allow_remote_mutation": False,
        "allow_sql_write": False,
        "allow_qdrant_write": False,
    }

def test_missing_dataset_paths_are_rejected() -> None:
    try:
        load_github_artifact_server_fetch_config({}, {}, config_path=Path("config/components.ini"))
    except ValueError as exc:
        assert "dataset_root" in str(exc)
    else:
        raise AssertionError("missing paths.ini entries must be rejected")



@pytest.mark.parametrize(
    ("key", "value"),
    (
        ("read_only_fetch", False),
        ("allow_remote_mutation", "unknown"),
        ("allow_workflow_dispatch", True),
        ("allow_remote_mutation", True),
        ("allow_sql_write", True),
        ("allow_qdrant_write", True),
    ),
)
def test_artifact_fetch_rejects_non_read_only_safety_configuration(
    tmp_path: Path,
    key: str,
    value: object,
) -> None:
    configuration = {
        "github": {"token_env": "GITHUB_TOKEN"},
        "artifact_source": {"repositories": "newicody/projects"},
        "safety": {
            "allowed_repositories": "newicody/projects",
            "read_only_fetch": True,
            "allow_workflow_dispatch": False,
            "allow_remote_mutation": False,
            "allow_sql_write": False,
            "allow_qdrant_write": False,
        },
    }
    configuration["safety"][key] = value
    paths = {
        "dataset_root": str(tmp_path / "dataset"),
        "raw_dir": "raw",
        "index_dir": "index",
        "history_dir": "history",
        "conversion_queue_dir": "conversion_queue",
        "converted_dir": "converted",
        "vispy_events_dir": "vispy_events",
        "state_file": "index/fetch_state.json",
    }
    with pytest.raises(ValueError, match="safety_policy"):
        load_github_artifact_server_fetch_config(
            configuration,
            paths,
            config_path=tmp_path / "components.ini",
        )


@pytest.mark.parametrize("max_attachment_bytes", (0, -1))
def test_artifact_fetch_rejects_non_positive_attachment_size_limit(
    tmp_path: Path,
    max_attachment_bytes: int,
) -> None:
    configuration = {
        "github": {"token_env": "GITHUB_TOKEN"},
        "artifact_source": {"repositories": "newicody/projects"},
        "attachments": {"allowed_kinds": "image", "max_attachment_bytes": max_attachment_bytes},
        "safety": {
            "allowed_repositories": "newicody/projects",
            "read_only_fetch": True,
            "allow_workflow_dispatch": False,
            "allow_remote_mutation": False,
            "allow_sql_write": False,
            "allow_qdrant_write": False,
        },
    }
    paths = {
        "dataset_root": str(tmp_path / "dataset"),
        "raw_dir": "raw",
        "index_dir": "index",
        "history_dir": "history",
        "conversion_queue_dir": "conversion_queue",
        "converted_dir": "converted",
        "vispy_events_dir": "vispy_events",
        "state_file": "index/fetch_state.json",
    }
    with pytest.raises(ValueError, match="max_attachment_bytes_invalid"):
        load_github_artifact_server_fetch_config(
            configuration,
            paths,
            config_path=tmp_path / "components.ini",
        )


def test_artifact_fetch_rejects_unknown_attachment_kind(tmp_path: Path) -> None:
    configuration = {
        "github": {"token_env": "GITHUB_TOKEN"},
        "artifact_source": {"repositories": "newicody/projects"},
        "attachments": {"allowed_kinds": "image, executable"},
        "safety": {
            "allowed_repositories": "newicody/projects",
            "read_only_fetch": True,
            "allow_workflow_dispatch": False,
            "allow_remote_mutation": False,
            "allow_sql_write": False,
            "allow_qdrant_write": False,
        },
    }
    paths = {
        "dataset_root": str(tmp_path / "dataset"),
        "raw_dir": "raw",
        "index_dir": "index",
        "history_dir": "history",
        "conversion_queue_dir": "conversion_queue",
        "converted_dir": "converted",
        "vispy_events_dir": "vispy_events",
        "state_file": "index/fetch_state.json",
    }
    with pytest.raises(ValueError, match="attachment_kinds_unsupported"):
        load_github_artifact_server_fetch_config(
            configuration,
            paths,
            config_path=tmp_path / "components.ini",
        )


def test_artifact_fetch_rejects_malformed_skip_already_processed(tmp_path: Path) -> None:
    configuration = {
        "github": {"token_env": "GITHUB_TOKEN"},
        "artifact_source": {"repositories": "newicody/projects"},
        "conversion": {
            "queue_after_complete_sync": True,
            "skip_already_processed": "unknown",
        },
        "safety": {
            "allowed_repositories": "newicody/projects",
            "read_only_fetch": True,
            "allow_workflow_dispatch": False,
            "allow_remote_mutation": False,
            "allow_sql_write": False,
            "allow_qdrant_write": False,
        },
    }
    paths = {
        "dataset_root": str(tmp_path / "dataset"),
        "raw_dir": "raw",
        "index_dir": "index",
        "history_dir": "history",
        "conversion_queue_dir": "conversion_queue",
        "converted_dir": "converted",
        "vispy_events_dir": "vispy_events",
        "state_file": "index/fetch_state.json",
    }
    with pytest.raises(ValueError, match="skip_already_processed_invalid"):
        load_github_artifact_server_fetch_config(
            configuration,
            paths,
            config_path=tmp_path / "components.ini",
        )
