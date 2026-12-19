from pathlib import Path


def test_manual_runtime_binding_preserves_architecture_boundaries() -> None:
    config = Path("config/love_installed_runtime.ini").read_text(encoding="utf-8")
    paths = Path("config/paths.ini").read_text(encoding="utf-8")
    provider = Path(
        "src/context/love_manual_installed_runtime_provider_0287.py"
    ).read_text(encoding="utf-8")
    readiness = Path(
        "src/context/love_manual_runtime_readiness_0287.py"
    ).read_text(encoding="utf-8")

    assert (
        "context.love_manual_installed_runtime_provider_0287:"
        "build_installed_runtime_ports"
    ) in config
    for marker in (
        "database = autodoc",
        "collection = autodoc_context_current",
        "dimension = 384",
        "distance = Cosine",
    ):
        assert marker in config
    password_lines = [
        line.strip()
        for line in config.splitlines()
        if line.strip().startswith("password =")
    ]
    assert len(password_lines) == 1
    assert password_lines[0].startswith("password =")
    assert "password_env = AUTODOC_POSTGRES_PASSWORD" not in config
    assert "openvino_model_dir = /home/eric/model/openvino/multilingual-e5-small" in paths
    assert "password_env = AUTODOC_POSTGRES_PASSWORD" not in config
    assert "from kernel.scheduler import Scheduler" not in provider
    assert "Scheduler(" not in provider
    assert "INSERT " not in readiness
    assert "UPDATE " not in readiness
    assert "DELETE " not in readiness
    assert 'method="GET"' in readiness
    assert "secret_value_serialized" in readiness
