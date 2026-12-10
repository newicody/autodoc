from __future__ import annotations

import pytest
from typing import cast

from context.love_imported_actions_runtime_contract_0287 import (
    ImportedActionsRuntimePorts,
)

import context.love_manual_installed_runtime_provider_0287 as provider


def _isolate_provider(monkeypatch) -> None:
    monkeypatch.setattr(provider, "_REGISTERED_PORTS", None)
    monkeypatch.setattr(
        provider,
        "validate_imported_actions_runtime_ports",
        lambda ports: ports,
    )


def test_provider_registers_one_composition_and_preserves_identity(monkeypatch) -> None:
    _isolate_provider(monkeypatch)
    ports = cast(ImportedActionsRuntimePorts, object())
    assert provider.register_installed_runtime_ports(ports) is ports
    assert provider.register_installed_runtime_ports(ports) is ports
    assert provider.get_registered_installed_runtime_ports() is ports


def test_provider_rejects_replacement_by_another_composition(monkeypatch) -> None:
    _isolate_provider(monkeypatch)
    ports = cast(ImportedActionsRuntimePorts, object())
    provider.register_installed_runtime_ports(ports)
    with pytest.raises(
        provider.ManualInstalledRuntimeProviderError,
        match="already registered",
    ):
        provider.register_installed_runtime_ports(
            cast(ImportedActionsRuntimePorts, object())
        )
    assert provider.get_registered_installed_runtime_ports() is ports


def test_provider_clear_requires_exact_owner_and_preserves_registration(monkeypatch) -> None:
    _isolate_provider(monkeypatch)
    ports = cast(ImportedActionsRuntimePorts, object())
    provider.register_installed_runtime_ports(ports)
    with pytest.raises(
        provider.ManualInstalledRuntimeProviderError,
        match="different",
    ):
        provider.clear_installed_runtime_ports_for_shutdown(
            cast(ImportedActionsRuntimePorts, object())
        )
    assert provider.get_registered_installed_runtime_ports() is ports


def test_provider_owner_can_clear_then_register_new_composition(monkeypatch) -> None:
    _isolate_provider(monkeypatch)
    first = cast(ImportedActionsRuntimePorts, object())
    second = cast(ImportedActionsRuntimePorts, object())
    provider.register_installed_runtime_ports(first)
    provider.clear_installed_runtime_ports_for_shutdown(first)
    with pytest.raises(
        provider.ManualInstalledRuntimeProviderError,
        match="no installed",
    ):
        provider.get_registered_installed_runtime_ports()
    assert provider.register_installed_runtime_ports(second) is second


def test_provider_fails_closed_without_live_registered_ports(monkeypatch) -> None:
    monkeypatch.setattr(provider, "_REGISTERED_PORTS", None)
    with pytest.raises(
        provider.ManualInstalledRuntimeProviderError,
        match="no installed",
    ):
        provider.get_registered_installed_runtime_ports()
