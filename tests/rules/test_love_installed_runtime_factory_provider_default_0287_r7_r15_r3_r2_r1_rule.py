from pathlib import Path

from configobj import ConfigObj

from context.love_installed_runtime_factory_0287 import (
    DEFAULT_INSTALLED_RUNTIME_PROVIDER,
)

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/love_installed_runtime_factory_0287.py"
RUNTIME_CONFIG = ROOT / "config/love_installed_runtime.ini"


def test_runtime_config_selects_the_installed_provider_explicitly() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    runtime_config = ConfigObj(
        str(RUNTIME_CONFIG), encoding="utf-8", interpolation=False
    )
    runtime = runtime_config.get("love_installed_runtime", runtime_config)
    configured_provider = str(runtime.get("provider", {}).get("factory", "")).strip()
    provider = (
        "context.love_manual_installed_runtime_provider_0287:"
        "build_installed_runtime_ports"
    )

    assert DEFAULT_INSTALLED_RUNTIME_PROVIDER == provider
    assert not configured_provider or configured_provider == provider
    assert "or DEFAULT_INSTALLED_RUNTIME_PROVIDER" in source
