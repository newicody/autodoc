from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/context/love_installed_runtime_factory_0287.py"
RUNTIME_CONFIG = ROOT / "config/love_installed_runtime.ini"


def test_runtime_config_selects_the_installed_provider_explicitly() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    runtime_config = RUNTIME_CONFIG.read_text(encoding="utf-8")
    provider = (
        "context.love_manual_installed_runtime_provider_0287:"
        "build_installed_runtime_ports"
    )

    assert "factory = " + provider in runtime_config
    assert "DEFAULT_INSTALLED_RUNTIME_PROVIDER" in source
    assert "or DEFAULT_INSTALLED_RUNTIME_PROVIDER" in source
