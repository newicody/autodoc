from __future__ import annotations

from context.application_configuration_0293 import load_application_configuration


def test_application_configuration_loads_all_five_global_ini_files() -> None:
    configuration = load_application_configuration()

    assert set(configuration.components["laboratories"]) == {
        "drawing",
        "mathematics",
        "mechanical-analytical",
        "music",
        "physics",
        "rendering-production",
        "schematics",
        "technical-drawing",
        "video",
    }
    assert configuration.scheduler.retry_policy.base_delay_seconds == 2
    assert configuration.scheduler.retry_policy.multiplier == 2
    assert configuration.language_models["multilingual-e5-small"]["dimension"] == "384"
    assert configuration.language_models["multilingual-e5-small"]["query_prefix"] == "query:"
    assert configuration.paths["log_file"] == ".var/state/logs/autodoc.log"
    assert configuration.paths["cgroup_mount_point"] == "/sys/fs/cgroup"
    assert configuration.paths["love_installed_runtime"]["openvino_model_dir"]
    assert configuration.config["love_installed_runtime"]["postgresql"]["password"] == ""
    assert configuration.runtime_factory_settings.qdrant_point_write_allowed is True
    assert configuration.runtime_factory_settings.qdrant_search_allowed is True
    assert len(configuration.components_digest) == 64
    assert len(configuration.config_digest) == 64
