from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from tools import install_postgresql_schema_0287 as tool


def test_installer_passes_manual_runtime_settings_from_configobj(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    config_root = tmp_path / "config"
    settings = object()
    received = {}

    class Receipt:
        def to_mapping(self) -> dict[str, bool]:
            return {"schema_installed": True}

    def load_configuration(root=None):
        received["config_root"] = root
        return SimpleNamespace(manual_runtime_settings=settings)

    def install_runtime_settings(value):
        received["settings"] = value
        return Receipt()

    monkeypatch.setattr(tool, "load_application_configuration", load_configuration)
    monkeypatch.setattr(
        tool,
        "install_love_postgresql_schema",
        install_runtime_settings,
    )

    exit_code = tool.main(("--config-root", str(config_root)))

    assert exit_code == 0
    assert received["config_root"] == config_root
    assert received["settings"] is settings
    assert json.loads(capsys.readouterr().out) == {"schema_installed": True}


def test_installer_uses_default_application_config_root(
    monkeypatch,
    capsys,
) -> None:
    settings = object()
    received = {}

    class Receipt:
        def to_mapping(self) -> dict[str, bool]:
            return {"schema_installed": True}

    def load_configuration(root=None):
        received["config_root"] = root
        return SimpleNamespace(manual_runtime_settings=settings)

    monkeypatch.setattr(tool, "load_application_configuration", load_configuration)
    monkeypatch.setattr(
        tool,
        "install_love_postgresql_schema",
        lambda value: Receipt() if value is settings else None,
    )

    assert tool.main(()) == 0
    assert received["config_root"] is None
    assert json.loads(capsys.readouterr().out) == {"schema_installed": True}
