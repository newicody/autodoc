from __future__ import annotations

from dataclasses import replace
from inspect import signature
from types import SimpleNamespace

from context.github_research_love_externally_managed_installed_composition_0287 import (
    _service_settings,
    build_github_research_love_openrc_service_bundle,
)
from context.love_installed_runtime_factory_0287 import (
    INSTALLED_RUNTIME_FACTORY_SCHEMA,
    InstalledRuntimeFactorySettings,
)
from context.scheduler_runtime_configuration_0287 import (
    load_scheduler_runtime_settings,
)

from tools.run_github_research_love_openrc_scheduler_0287 import (
    _configured_runtime_environment,
)


def test_runtime_environment_contains_only_bootstrap_and_configured_secrets() -> None:
    application_configuration = SimpleNamespace(
        components={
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


def test_love_factory_accepts_the_central_scheduler_settings() -> None:
    assert "scheduler_settings" in signature(
        build_github_research_love_openrc_service_bundle
    ).parameters


def test_love_cycle_limits_come_from_scheduler_ini() -> None:
    scheduler_settings = replace(
        load_scheduler_runtime_settings(),
        poll_interval_seconds=2.5,
        max_task_steps=9,
    )
    runtime_settings = InstalledRuntimeFactorySettings(
        schema=INSTALLED_RUNTIME_FACTORY_SCHEMA,
        config_path="/tmp/components.ini",
        provider_ref="context.real:build",
        runtime_ref="runtime:love-installed",
        scheduler_ref="scheduler:main",
        scheduler_lifecycle="externally-managed",
        sql_authority_ref="sql-authority:postgresql-love",
        projection_backend_ref="projection:qdrant-live",
        embedding_backend_ref="openvino:multilingual-e5-small",
        retrieval_backend_ref="qdrant:hybrid-live",
        model_ref="model:intfloat-multilingual-e5-small",
        model_revision="main",
        qdrant_collection="autodoc-love",
        base_revision_ref="context-revision:base",
        evidence_refs=("evidence:installed-runtime",),
    )
    application_configuration = SimpleNamespace(
        components={
            "github_research_love_service": {
                "service": {
                    "service_ref": "service:test-love",
                    "actor_ref": "actor:test-love",
                    "cause_ref": "cause:test-love",
                    "startup_yield_limit": 64,
                }
            }
        }
    )

    service = _service_settings(
        runtime_settings,
        application_configuration,
        scheduler_settings,
    )

    assert service.poll_interval_seconds == 2.5
    assert service.max_task_steps == 9
    assert service.startup_yield_limit == 64
    assert service.service_ref == "service:test-love"
