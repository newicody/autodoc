from __future__ import annotations

import sys
from types import MappingProxyType, ModuleType, SimpleNamespace
from typing import Any, cast

import pytest

import context.love_installed_runtime_factory_0287 as factory
from context.application_configuration_0293 import load_application_configuration


def _configuration(provider: str = "installed_provider:build") -> dict[str, Any]:
    return {
        "love_installed_runtime": {
            "provider": {"factory": provider},
            "runtime": {
                "schema": factory.INSTALLED_RUNTIME_FACTORY_SCHEMA,
                "runtime_ref": "runtime:love-installed",
            },
            "scheduler": {
                "scheduler_ref": "scheduler:main",
                "lifecycle": "externally-managed",
            },
            "sql": {
                "authority_ref": "sql-authority:context-revisions",
                "base_revision_ref": "context-revision:love-base",
            },
            "projection": {"backend_ref": "projection:sql-authority"},
            "embedding": {
                "backend_ref": "openvino:multilingual-e5-small",
                "model_ref": "model:multilingual-e5-small",
                "model_revision": "2026-07",
                "dimension": 384,
            },
            "qdrant": {
                "backend_ref": "qdrant:local",
                "collection": "autodoc_context_e5_384",
            },
            "evidence": {
                "refs": [
                    "evidence:openvino-model",
                    "evidence:qdrant-collection",
                ]
            },
        }
    }


def _settings():
    return factory.load_installed_runtime_factory_settings(_configuration())


def test_settings_are_loaded_from_central_configuration() -> None:
    settings = _settings()
    assert settings.provider_ref == "installed_provider:build"
    assert settings.scheduler_lifecycle == "externally-managed"
    assert settings.embedding_dimension == 384
    assert settings.qdrant_collection == "autodoc_context_e5_384"
    assert settings.evidence_refs == (
        "evidence:openvino-model",
        "evidence:qdrant-collection",
    )


def test_evidence_refs_accept_configobj_lists_and_delimited_strings() -> None:
    configuration = _configuration()
    settings = factory.load_installed_runtime_factory_settings(configuration)
    assert settings.evidence_refs == (
        "evidence:openvino-model",
        "evidence:qdrant-collection",
    )

    configuration["love_installed_runtime"]["evidence"]["refs"] = (
        "evidence:openvino-model, evidence:qdrant-collection"
    )
    settings = factory.load_installed_runtime_factory_settings(configuration)
    assert settings.evidence_refs == (
        "evidence:openvino-model",
        "evidence:qdrant-collection",
    )


def test_evidence_refs_load_from_real_components_ini() -> None:
    application_configuration = load_application_configuration()
    settings = factory.load_installed_runtime_factory_settings(
        application_configuration.components
    )
    assert settings.evidence_refs == (
        "config:love-installed-runtime",
        "service:postgresql-18",
        "service:qdrant",
        "model:multilingual-e5-small",
    )


def test_missing_central_settings_have_operator_facing_error() -> None:
    with pytest.raises(factory.InstalledRuntimeFactoryError, match="runtime_ref"):
        factory.load_installed_runtime_factory_settings({"love_installed_runtime": {}})


def test_non_real_provider_markers_are_rejected() -> None:
    with pytest.raises(factory.InstalledRuntimeFactoryError, match="non-real"):
        factory.load_installed_runtime_factory_settings(
            _configuration("tests.fake_runtime:build")
        )


def test_provider_mapping_is_composed_into_existing_runtime_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = _settings()
    provider_module = ModuleType("installed_provider")
    ports = {
        "scheduler": object(),
        "dispatcher": object(),
        "authority_store": object(),
        "projection_port": object(),
        "collection": SimpleNamespace(collection_name="autodoc_context_e5_384"),
        "embedder": object(),
        "executor": object(),
    }
    provider_module.build = lambda **_: MappingProxyType(ports)
    monkeypatch.setitem(sys.modules, "installed_provider", provider_module)

    seen: dict[str, Any] = {}

    class Attestation:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)
            seen["attestation"] = kwargs

    class RuntimePorts:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)
            seen["ports"] = kwargs

    monkeypatch.setattr(factory, "ImportedActionsRealBackendAttestation", Attestation)
    monkeypatch.setattr(factory, "ImportedActionsRuntimePorts", RuntimePorts)
    monkeypatch.setattr(factory, "validate_imported_actions_runtime_ports", lambda value: value)

    result = factory.build_runtime(
        settings=settings,
        repository="newicody/projects",
        run_id=cast(str, 123),
        request_payload=MappingProxyType({"issue_number": 42}),
        runtime_context=MappingProxyType({"cycle_ref": "cycle:42"}),
        created_at="2026-07-17T00:00:00Z",
    )

    runtime_result = cast(Any, result)
    assert runtime_result.schema == factory.IMPORTED_ACTIONS_RUNTIME_PORTS_SCHEMA
    assert runtime_result.runtime_ref == "runtime:love-installed"
    assert runtime_result.scheduler is ports["scheduler"]
    assert runtime_result.base_revision_ref == "context-revision:love-base"
    assert runtime_result.scheduler_lifecycle == "externally-managed"
    assert seen["attestation"]["schema"] == factory.IMPORTED_ACTIONS_REAL_BACKEND_ATTESTATION_SCHEMA
    assert seen["attestation"]["embedding_dimension"] == 384
    assert seen["attestation"]["scheduler_contract_reused"] is True
    assert seen["attestation"]["sql_authority_reused"] is True
    assert seen["attestation"]["openvino_e5_real"] is True
    assert seen["attestation"]["qdrant_write_real"] is True
    assert seen["attestation"]["qdrant_returns_references_only"] is True


def test_provider_must_return_every_existing_port(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider_module = ModuleType("installed_provider")
    provider_module.build = lambda **_: {"scheduler": object()}
    monkeypatch.setitem(sys.modules, "installed_provider", provider_module)
    monkeypatch.setattr(
        factory,
        "ImportedActionsRealBackendAttestation",
        lambda **kwargs: SimpleNamespace(**kwargs),
    )

    with pytest.raises(factory.InstalledRuntimeFactoryError, match="dispatcher"):
        factory.build_runtime(
            settings=_settings(),
            repository="newicody/projects",
            run_id=cast(str, 123),
            request_payload={},
            runtime_context={},
            created_at="2026-07-17T00:00:00Z",
        )


def test_backend_permission_settings_reject_malformed_boolean() -> None:
    configuration = _configuration()
    service_configuration = {
        "github_research_love_service": {
            "backends": {
                "qdrant_point_write_allowed": "sometimes",
                "qdrant_search_allowed": False,
            }
        }
    }
    with pytest.raises(
        factory.InstalledRuntimeFactoryError,
        match="permission values must be boolean",
    ):
        factory.load_installed_runtime_factory_settings(
            configuration,
            service_configuration=service_configuration,
        )


def test_backend_policy_decision_ref_requires_policy_prefix() -> None:
    configuration = _configuration()
    service_configuration = {
        "github_research_love_service": {
            "backends": {
                "service_policy_decision_id": "decision:openrc",
            }
        }
    }
    with pytest.raises(
        factory.InstalledRuntimeFactoryError,
        match="policy: prefix",
    ):
        factory.load_installed_runtime_factory_settings(
            configuration,
            service_configuration=service_configuration,
        )
