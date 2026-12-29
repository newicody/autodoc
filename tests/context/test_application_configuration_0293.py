from __future__ import annotations

import shutil
from pathlib import Path

import pytest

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
        "gare",
    }
    assert configuration.components["specialists"]["sdf"] == {
        "ref": "specialist:sdf",
        "component_ref": "component:sdf-research-specialist",
        "laboratory_ref": "laboratory:gare",
        "e5_component_ref": "component:specialist-sdf-e5",
    }
    assert configuration.scheduler.retry_policy.base_delay_seconds == 2
    assert configuration.scheduler.retry_policy.multiplier == 2
    assert configuration.language_models["multilingual-e5-small"]["dimension"] == "384"
    assert configuration.language_models["multilingual-e5-small"]["query_prefix"] == "query:"
    selected_model = configuration.language_models["multilingual-e5-small"]
    assert "dimension" not in configuration.love_installed_runtime["embedding"]
    assert "openvino" not in configuration.love_installed_runtime
    assert (
        configuration.manual_runtime_settings.openvino.device
        == selected_model["device"]
    )
    assert configuration.manual_runtime_settings.openvino.dimension == int(
        selected_model["dimension"]
    )
    assert configuration.manual_runtime_settings.openvino.query_prefix == (
        selected_model["query_prefix"]
    )
    assert configuration.manual_runtime_settings.openvino.passage_prefix == (
        selected_model["passage_prefix"]
    )
    assert configuration.manual_runtime_settings.qdrant.dimension == int(
        selected_model["dimension"]
    )
    assert configuration.runtime_factory_settings.embedding_dimension == int(
        selected_model["dimension"]
    )
    assert configuration.paths["log_file"] == ".var/state/logs/autodoc.log"
    assert "config_root" not in configuration.paths
    assert "state_root" not in configuration.paths
    assert "logs_root" not in configuration.paths
    assert configuration.paths["cell_lens_journal"] == ".var/state/cell-lens/cells.jsonl"
    assert configuration.paths["cell_lens_transport_journal"] == (
        ".var/state/cell-lens/cell-transport.jsonl"
    )
    assert "github_research_love_service" not in configuration.paths
    assert configuration.components["git_exchange"]["scan"]["repository"] == (
        "newicody/projects"
    )
    assert configuration.components["poubelle"]["project_v2"]["id"] == (
        "PVT_kwHOA3ouXM4BdJZr"
    )
    assert configuration.components["poubelle"]["project_v2"]["status_field_id"] == (
        "PVTSSF_lAHOA3ouXM4BdJZrzhXtB6Q"
    )
    assert configuration.paths["cgroup_mount_point"] == "/sys/fs/cgroup"
    assert configuration.paths["python_executable"] == "/home/eric/python/bin/python"
    assert configuration.paths["copilot_executable"] == "copilot"
    assert configuration.components["github_copilot_cli"]["runtime"]["timeout_seconds"] == "180"
    assert configuration.paths["scheduler_cgroup_path"] == "/missipy.autodoc"
    assert configuration.paths["love_installed_runtime"]["openvino_model_dir"]
    assert isinstance(configuration.love_installed_runtime["postgresql"]["password"], str)
    assert configuration.manual_runtime_settings.config_path.endswith(
        "config/love_installed_runtime.ini"
    )
    assert configuration.runtime_factory_settings.qdrant_point_write_allowed is True
    assert configuration.runtime_factory_settings.qdrant_search_allowed is True
    assert configuration.runtime_factory_settings.service_policy_decision_id == (
        "policy:openrc-github-research-scheduler"
    )
    assert len(configuration.components_digest) == 64
    assert len(configuration.configuration_digest) == 64
    assert (configuration.config_root / "components.ini").is_file()
    assert (configuration.config_root / "love_installed_runtime.ini").is_file()
    assert not (configuration.config_root / "config.ini").exists()


def test_relative_openvino_model_paths_are_anchored_to_repository_root(
    tmp_path: Path,
) -> None:
    source = Path(__file__).resolve().parents[2] / "config"
    config_root = tmp_path / "config"
    shutil.copytree(source, config_root)
    repository_root = tmp_path / "repository"
    paths_path = config_root / "paths.ini"
    paths_content = paths_path.read_text(encoding="utf-8")
    paths_content = paths_content.replace(
        "repository_root = .",
        f"repository_root = {repository_root}",
        1,
    )
    paths_content = paths_content.replace(
        "openvino_model_dir = /home/eric/model/openvino/multilingual-e5-small",
        "openvino_model_dir = .var/models/multilingual-e5-small",
        1,
    )
    paths_content = paths_content.replace(
        "openvino_model_xml = /home/eric/model/openvino/multilingual-e5-small/openvino_model.xml",
        "openvino_model_xml = .var/models/multilingual-e5-small/openvino_model.xml",
        1,
    )
    paths_path.write_text(paths_content, encoding="utf-8")

    configuration = load_application_configuration(config_root)

    assert configuration.manual_runtime_settings.openvino.model_dir == str(
        (repository_root / ".var/models/multilingual-e5-small").resolve()
    )
    assert configuration.manual_runtime_settings.openvino.model_xml == str(
        (
            repository_root
            / ".var/models/multilingual-e5-small/openvino_model.xml"
        ).resolve()
    )


def test_application_configuration_accepts_transitional_wrapped_love_runtime(
    tmp_path: Path,
) -> None:
    source = Path(__file__).resolve().parents[2] / "config"
    config_root = tmp_path / "config"
    shutil.copytree(source, config_root)
    runtime_path = config_root / "love_installed_runtime.ini"
    lines = runtime_path.read_text(encoding="utf-8").splitlines()
    first_section = next(
        index
        for index, line in enumerate(lines)
        if line.startswith("[") and line.endswith("]")
    )
    wrapped_body = []
    for line in lines[first_section:]:
        if line.startswith("[") and line.endswith("]"):
            wrapped_body.append(f"    [[{line[1:-1]}]]")
        elif line.startswith("    "):
            wrapped_body.append("    " + line)
        else:
            wrapped_body.append(line)
    runtime_path.write_text(
        "\n".join(
            [*lines[:first_section], "[love_installed_runtime]", *wrapped_body]
        )
        + "\n",
        encoding="utf-8",
    )

    configuration = load_application_configuration(config_root)

    assert configuration.love_installed_runtime["runtime"]["runtime_ref"] == (
        "runtime:love-installed"
    )


def test_application_configuration_rejects_scheduler_identity_drift(
    tmp_path: Path,
) -> None:
    source = Path(__file__).resolve().parents[2] / "config"
    config_root = tmp_path / "config"
    shutil.copytree(source, config_root)
    love_runtime_path = config_root / "love_installed_runtime.ini"
    content = love_runtime_path.read_text(encoding="utf-8").replace(
        "scheduler_ref = scheduler:main",
        "scheduler_ref = scheduler:alternate",
        1,
    )
    love_runtime_path.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError, match="must match scheduler.ini"):
        load_application_configuration(config_root)


def test_split_application_config_examples_and_requirements_are_removed() -> None:
    root = Path(__file__).resolve().parents[2]
    config_root = root / "config"
    obsolete_files = (
        "love_actions_closed_loop.example.ini",
        "love_installed_runtime.example.ini",
        "github_actions_artifact_scan.example.ini",
        "github_artifact_server_fetch.example.ini",
        "github_project_push_frame.example.ini",
        "github_project_v2_query_only.example.ini",
        "github_projects_workflow_dispatch.example.ini",
        "github_research_love_externally_managed_backends.example.env",
        "github_research_love_externally_managed_components.example.env",
        "github_research_love_externally_managed_durable_ports.example.env",
        "github_research_love_externally_managed_postgresql_adapter_boundary.example.env",
        "github_research_love_externally_managed_service.example.env",
    )
    assert all(not (config_root / name).exists() for name in obsolete_files)
    assert all((config_root / name).is_file() for name in (
        "components.ini",
        "love_installed_runtime.ini",
        "scheduler.ini",
        "language_models.ini",
        "paths.ini",
    ))
    assert not (config_root / "config.ini").exists()
    assert (root / "requirements.txt").is_file()
    assert not tuple(config_root.glob("requirements*.txt"))



def test_relative_config_root_is_anchored_to_repository_root(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.chdir(tmp_path)

    configuration = load_application_configuration("config")

    expected = Path(__file__).resolve().parents[2] / "config"
    assert configuration.config_root == expected


def test_language_model_catalogue_controls_runtime_device(tmp_path: Path) -> None:
    source = Path(__file__).resolve().parents[2] / "config"
    config_root = tmp_path / "config"
    shutil.copytree(source, config_root)
    model_catalogue = config_root / "language_models.ini"
    content = model_catalogue.read_text(encoding="utf-8")
    model_catalogue.write_text(
        content.replace("device = CPU", "device = GPU", 1),
        encoding="utf-8",
    )

    configuration = load_application_configuration(config_root)

    assert configuration.language_models["multilingual-e5-small"]["device"] == "GPU"
    assert configuration.manual_runtime_settings.openvino.device == "GPU"



def test_language_model_catalogue_rejects_unsupported_e5_contract(
    tmp_path: Path,
) -> None:
    source = Path(__file__).resolve().parents[2] / "config"
    config_root = tmp_path / "config"
    shutil.copytree(source, config_root)
    model_catalogue = config_root / "language_models.ini"
    content = model_catalogue.read_text(encoding="utf-8")
    model_catalogue.write_text(
        content.replace("pooling = mean", "pooling = cls", 1),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="pooling must be 'mean'"):
        load_application_configuration(config_root)


def test_legacy_openvino_runtime_section_is_ignored_when_catalogue_is_selected(
    tmp_path: Path,
) -> None:
    source = Path(__file__).resolve().parents[2] / "config"
    config_root = tmp_path / "config"
    shutil.copytree(source, config_root)
    runtime_path = config_root / "love_installed_runtime.ini"
    content = runtime_path.read_text(encoding="utf-8")
    # The checkout may contain the operator's legacy [openvino] section.
    # Remove it first so this fixture remains valid with both clean and local INIs.
    filtered_lines = []
    skipping_legacy_openvino = False
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section_depth = len(stripped) - len(stripped.lstrip("["))
            if section_depth == 1:
                skipping_legacy_openvino = stripped == "[openvino]"
                if skipping_legacy_openvino:
                    continue
        if not skipping_legacy_openvino:
            filtered_lines.append(line)
    content = "\n".join(filtered_lines) + "\n"
    content = content.replace(
        "[postgresql]",
        "[openvino]\n"
        "    device = GPU\n"
        "    dimension = 512\n"
        "    query_prefix = legacy-query:\n"
        "    passage_prefix = legacy-passage:\n"
        "[postgresql]",
        1,
    )
    runtime_path.write_text(content, encoding="utf-8")

    configuration = load_application_configuration(config_root)
    selected_model = configuration.language_models["multilingual-e5-small"]

    assert "openvino" not in configuration.love_installed_runtime
    assert (
        configuration.manual_runtime_settings.openvino.device
        == selected_model["device"]
    )
    assert configuration.manual_runtime_settings.openvino.dimension == int(
        selected_model["dimension"]
    )
    assert configuration.manual_runtime_settings.openvino.query_prefix == (
        selected_model["query_prefix"]
    )
    assert configuration.manual_runtime_settings.openvino.passage_prefix == (
        selected_model["passage_prefix"]
    )
