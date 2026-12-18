from __future__ import annotations

from types import SimpleNamespace

from tools.run_github_research_love_openrc_scheduler_0287 import (
    _configured_runtime_environment,
)


def test_runtime_environment_contains_only_bootstrap_and_configured_secrets() -> None:
    application_configuration = SimpleNamespace(
        config={
            "github_artifact_server_fetch": {
                "github": {"token_env": "ARTIFACT_READ_TOKEN"},
            },
            "love_installed_runtime": {
                "qdrant": {"api_key_env": "LOCAL_QDRANT_SECRET"},
            },
        }
    )
    source = {
        "PATH": "/usr/bin",
        "HOME": "/home/autodoc",
        "GH_CONFIG_DIR": "/home/autodoc/.config/gh",
        "ARTIFACT_READ_TOKEN": "artifact-secret",
        "LOCAL_QDRANT_SECRET": "qdrant-secret",
        "UNRELATED_SECRET": "do-not-propagate",
        "AUTODOC_CONTROLFS_ROOT": "/tmp/unrelated-controlfs",
        "PGPASSWORD": "ambient-postgres-password",
    }

    result = _configured_runtime_environment(application_configuration, source)

    assert result == {
        "PATH": "/usr/bin",
        "HOME": "/home/autodoc",
        "GH_CONFIG_DIR": "/home/autodoc/.config/gh",
        "ARTIFACT_READ_TOKEN": "artifact-secret",
        "LOCAL_QDRANT_SECRET": "qdrant-secret",
    }
