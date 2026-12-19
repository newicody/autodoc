from pathlib import Path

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

def test_missing_dataset_paths_are_rejected() -> None:
    try:
        load_github_artifact_server_fetch_config({}, {}, config_path=Path("config/components.ini"))
    except ValueError as exc:
        assert "dataset_root" in str(exc)
    else:
        raise AssertionError("missing paths.ini entries must be rejected")

