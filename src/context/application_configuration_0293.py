"""Chargement central des cinq configurations applicatives par main()."""
from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from context.component_definition_compiler import compile_component_definitions
from context.love_installed_runtime_factory_0287 import (
    InstalledRuntimeFactorySettings,
    load_installed_runtime_factory_settings,
)
from context.love_manual_runtime_configuration_0287 import (
    ManualInstalledRuntimeSettings,
    load_manual_installed_runtime_settings,
)
from context.scheduler_runtime_configuration_0287 import (
    SchedulerRuntimeSettings,
    load_scheduler_runtime_settings,
)
from contracts.component_model import ComponentModelSpec
from contracts.component_types import ComponentTypeGraphSpec
from contracts.scheduler import CANONICAL_SCHEDULER_REF

_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_CONFIG_ROOT = _REPOSITORY_ROOT / "config"


class ApplicationConfigurationError(ValueError):
    """Configuration applicative globale absente ou incohérente."""


@dataclass(frozen=True, slots=True)
class ApplicationConfiguration:
    """Contexte unique chargé au point d'entrée Python puis transmis au Scheduler."""

    components: Mapping[str, Any]
    component_type_graphs: Mapping[str, ComponentTypeGraphSpec]
    component_models: Mapping[str, ComponentModelSpec]
    love_installed_runtime: Mapping[str, Any]
    scheduler: SchedulerRuntimeSettings
    language_models: Mapping[str, Any]
    paths: Mapping[str, Any]
    config_root: Path
    components_digest: str
    configuration_digest: str
    manual_runtime_settings: ManualInstalledRuntimeSettings
    runtime_factory_settings: InstalledRuntimeFactorySettings


def _load_configobj(path: Path) -> Any:
    try:
        from configobj import ConfigObj
    except ImportError as exc:
        raise ApplicationConfigurationError(
            "ConfigObj is required; install the root requirements.txt"
        ) from exc
    try:
        return ConfigObj(
            str(path),
            encoding="utf-8",
            interpolation=False,
            list_values=True,
            file_error=True,
        )
    except OSError as exc:
        raise ApplicationConfigurationError(
            f"cannot read application configuration: {path}"
        ) from exc


def _required_section(config: Any, name: str, path: Path) -> Mapping[str, Any]:
    value = config.get(name)
    if not isinstance(value, Mapping) or not value:
        raise ApplicationConfigurationError(
            f"{path.name} requires a non-empty [{name}] section"
        )
    return MappingProxyType(dict(value))


def load_application_configuration(
    config_root: str | Path = _DEFAULT_CONFIG_ROOT,
) -> ApplicationConfiguration:
    """Charge les cinq INI globaux ; à appeler uniquement depuis main()."""
    root = Path(config_root).expanduser()
    if not root.is_absolute():
        root = _REPOSITORY_ROOT / root
    root = root.resolve()
    components_path = root / "components.ini"
    love_runtime_path = root / "love_installed_runtime.ini"
    scheduler_path = root / "scheduler.ini"
    models_path = root / "language_models.ini"
    paths_path = root / "paths.ini"
    components_raw = components_path.read_bytes()
    love_runtime_raw = love_runtime_path.read_bytes()
    scheduler_raw = scheduler_path.read_bytes()
    models_raw = models_path.read_bytes()
    paths_raw = paths_path.read_bytes()
    components_config = _load_configobj(components_path)
    if not components_config:
        raise ApplicationConfigurationError(
            f"{components_path.name} must contain component configuration sections"
        )
    components_mapping = MappingProxyType(dict(components_config))
    _required_section(components_mapping, "laboratories", components_path)
    component_definitions = compile_component_definitions(components_mapping)
    love_runtime_config = _load_configobj(love_runtime_path)
    nested_runtime = love_runtime_config.get("love_installed_runtime")
    runtime_values = (
        nested_runtime
        if isinstance(nested_runtime, Mapping)
        else love_runtime_config
    )
    if not runtime_values:
        raise ApplicationConfigurationError(
            f"{love_runtime_path.name} must contain installed runtime sections"
        )
    normalized_runtime_values = dict(runtime_values)
    # Older local files may retain [openvino]; the selected catalogue entry
    # is the sole source of OpenVINO inference characteristics.
    normalized_runtime_values.pop("openvino", None)
    embedding_values = normalized_runtime_values.get("embedding")
    if isinstance(embedding_values, Mapping):
        normalized_runtime_values["embedding"] = MappingProxyType(
            {
                key: value
                for key, value in embedding_values.items()
                if key != "dimension"
            }
        )
    love_installed_runtime = MappingProxyType(normalized_runtime_values)
    love_runtime_mapping = MappingProxyType(
        {"love_installed_runtime": love_installed_runtime}
    )
    scheduler = load_scheduler_runtime_settings(scheduler_path)
    models_config = _load_configobj(models_path)
    language_models = _required_section(models_config, "models", models_path)
    paths_config = _load_configobj(paths_path)
    paths = _required_section(paths_config, "paths", paths_path)

    configured_model_ref = str(
        love_installed_runtime.get("embedding", {})
        .get("model_ref", "")
    ).strip()
    selected_language_model = next(
        (
            model
            for model in language_models.values()
            if isinstance(model, Mapping)
            and str(model.get("ref", "")).strip() == configured_model_ref
        ),
        None,
    )
    if selected_language_model is None:
        raise ApplicationConfigurationError(
            "love_installed_runtime embedding.model_ref must identify an entry "
            "in language_models.ini [models]"
        )
    manual_runtime_settings = load_manual_installed_runtime_settings(
        love_runtime_mapping,
        paths,
        language_model=selected_language_model,
        config_path=love_runtime_path,
    )
    runtime_factory_settings = load_installed_runtime_factory_settings(
        love_runtime_mapping,
        manual_runtime_settings=manual_runtime_settings,
        config_path=love_runtime_path,
        service_configuration=components_mapping,
    )
    if runtime_factory_settings.scheduler_ref != scheduler.scheduler_ref:
        raise ApplicationConfigurationError(
            "love_installed_runtime.ini [love_installed_runtime][scheduler].scheduler_ref "
            "must match scheduler.ini [scheduler] ref"
        )
    if scheduler.scheduler_ref != CANONICAL_SCHEDULER_REF:
        raise ApplicationConfigurationError(
            f"the active Scheduler B identity is {CANONICAL_SCHEDULER_REF!r}"
        )

    return ApplicationConfiguration(
        components=components_mapping,
        component_type_graphs=component_definitions.type_graphs,
        component_models=component_definitions.models,
        love_installed_runtime=love_installed_runtime,
        scheduler=scheduler,
        language_models=language_models,
        paths=paths,
        config_root=root.resolve(),
        manual_runtime_settings=manual_runtime_settings,
        runtime_factory_settings=runtime_factory_settings,
        components_digest=hashlib.sha256(components_raw).hexdigest(),
        configuration_digest=hashlib.sha256(
            b"".join(
                path.name.encode("utf-8") + b"\0" + raw
                for path, raw in (
                    (components_path, components_raw),
                    (love_runtime_path, love_runtime_raw),
                    (scheduler_path, scheduler_raw),
                    (models_path, models_raw),
                    (paths_path, paths_raw),
                )
            )
        ).hexdigest(),
    )
