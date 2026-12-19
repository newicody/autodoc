from __future__ import annotations

import pytest

from context.love_manual_runtime_configuration_0287 import (
    MANUAL_RUNTIME_CONFIGURATION_SCHEMA,
    ManualRuntimeConfigurationError,
    load_manual_installed_runtime_settings,
)


def _configuration(*, dimension: int = 384):
    return {
        "love_installed_runtime": {
            "manual_runtime": {"schema": MANUAL_RUNTIME_CONFIGURATION_SCHEMA},
            "runtime": {"runtime_ref": "runtime:love-installed"},
            "scheduler": {
                "scheduler_ref": "scheduler:main",
                "lifecycle": "externally-managed",
            },
            "sql": {
                "authority_ref": "sql-authority:context-revisions",
                "base_revision_ref": "context-revision:love-base",
            },
            "projection": {"backend_ref": "projection:context-revision-sql-authority"},
            "embedding": {
                "backend_ref": "openvino:multilingual-e5-small",
                "model_ref": "model:multilingual-e5-small",
                "model_revision": "installed",
            },
            "postgresql": {
                "host": "127.0.0.1",
                "port": 5432,
                "database": "autodoc",
                "user": "autodoc",
                "password": "local-test-password",
                "sslmode": "disable",
                "schema": "autodoc",
            },
            "qdrant": {
                "backend_ref": "qdrant:local",
                "url": "http://127.0.0.1:6333",
                "grpc_port": 6334,
                "collection": "autodoc_context_current",
                "vector_name": "",
                "dimension": dimension,
                "distance": "Cosine",
                "named_vectors_enabled": True,
                "dense_vector_name": "dense_e5_v1",
                "sparse_vector_name": "sparse_lexical_v1",
            },
            "openvino": {
                "device": "CPU",
                "dimension": 384,
                "query_prefix": "query:",
                "passage_prefix": "passage:",
            },
        }
    }


def _paths():
    return {
        "love_installed_runtime": {
            "openvino_model_dir": "/models/e5",
            "openvino_model_xml": "/models/e5/openvino_model.xml",
        }
    }


def test_manual_configuration_loads_local_backends() -> None:
    settings = load_manual_installed_runtime_settings(_configuration(), _paths())
    assert settings.postgresql.database == "autodoc"
    assert settings.qdrant.collection == "autodoc_context_current"
    assert settings.qdrant.dimension == 384
    assert settings.openvino.dimension == 384
    assert settings.openvino.model_dir == "/models/e5"
    assert settings.scheduler_lifecycle == "externally-managed"
    assert "password" not in settings.to_public_mapping()["postgresql"]


def test_manual_configuration_defaults_schema_for_legacy_runtime_ini() -> None:
    configuration = _configuration()
    configuration["love_installed_runtime"].pop("manual_runtime")

    settings = load_manual_installed_runtime_settings(configuration, _paths())

    assert settings.schema == MANUAL_RUNTIME_CONFIGURATION_SCHEMA


def test_manual_configuration_rejects_non_e5_collection() -> None:
    with pytest.raises(ManualRuntimeConfigurationError, match="dimension 384"):
        load_manual_installed_runtime_settings(
            _configuration(dimension=4),
            _paths(),
        )
