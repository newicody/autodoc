from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from tools import embed_e5


def test_embed_e5_cli_loads_model_directory_from_central_configuration(
    monkeypatch,
) -> None:
    calls: list[list[str]] = []
    config_roots: list[Path | None] = []

    def load_configuration(config_root: Path | None = None):
        config_roots.append(config_root)
        return SimpleNamespace(
            manual_runtime_settings=SimpleNamespace(
                openvino=SimpleNamespace(model_dir="/models/e5")
            )
        )

    monkeypatch.setattr(embed_e5, "load_application_configuration", load_configuration)
    monkeypatch.setattr(
        embed_e5,
        "_e5_main",
        lambda arguments: calls.append(list(arguments)) or 23,
    )

    result = embed_e5.main(("--config-root", "config", "query text"))

    assert result == 23
    assert config_roots == [Path("config")]
    assert calls == [["--model-dir", "/models/e5", "query text"]]


def test_embed_e5_cli_preserves_explicit_model_directory(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fail_if_loaded(*args, **kwargs):
        raise AssertionError("central configuration must not override an explicit model path")

    monkeypatch.setattr(embed_e5, "load_application_configuration", fail_if_loaded)
    monkeypatch.setattr(
        embed_e5,
        "_e5_main",
        lambda arguments: calls.append(list(arguments)) or 0,
    )

    assert embed_e5.main(("--model-dir", "/tmp/e5", "query text")) == 0
    assert calls == [["--model-dir", "/tmp/e5", "query text"]]
