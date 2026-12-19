"""Chargement central des cinq configurations applicatives par main()."""
from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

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

_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_CONFIG_ROOT = _REPOSITORY_ROOT / "config"


class ApplicationConfigurationError(ValueError):
    """Configuration applicative globale absente ou incohérente."""


@dataclass(frozen=True, slots=True)
class ApplicationConfiguration:
    """Contexte unique chargé au point d'entrée Python puis transmis au Scheduler."""

    components: Mapping[str, Any]
    scheduler: SchedulerRuntimeSettings
    language_models: Mapping[str, Any]
    paths: Mapping[str, Any]
    config: Mapping[str, Any]
    config_root: Path
    components_digest: str
    config_digest: str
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
    scheduler_path = root / "scheduler.ini"
    models_path = root / "language_models.ini"
    paths_path = root / "paths.ini"
    config_path = root / "config.ini"

    components_raw = components_path.read_bytes()
    config_raw = config_path.read_bytes()
    components_config = _load_configobj(components_path)
    _required_section(components_config, "laboratories", components_path)
    scheduler = load_scheduler_runtime_settings(scheduler_path)
    models_config = _load_configobj(models_path)
    language_models = _required_section(models_config, "models", models_path)
    paths_config = _load_configobj(paths_path)
    paths = _required_section(paths_config, "paths", paths_path)
    central_config = _load_configobj(config_path)
    if not central_config:
        raise ApplicationConfigurationError(
            f"{config_path.name} must contain application configuration sections"
        )

    config_mapping = MappingProxyType(dict(central_config))
    configured_model_ref = str(
        central_config.get("love_installed_runtime", {})
        .get("embedding", {})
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
        config_mapping,
        paths,
        language_model=selected_language_model,
        config_path=config_path,
    )
    runtime_factory_settings = load_installed_runtime_factory_settings(
        config_mapping,
        manual_runtime_settings=manual_runtime_settings,
        config_path=config_path,
        service_configuration=config_mapping,
    )

    return ApplicationConfiguration(
        components=MappingProxyType(dict(components_config)),
        scheduler=scheduler,
        language_models=language_models,
        paths=paths,
        config=config_mapping,
        config_root=root.resolve(),
        manual_runtime_settings=manual_runtime_settings,
        runtime_factory_settings=runtime_factory_settings,
        components_digest=hashlib.sha256(components_raw).hexdigest(),
        config_digest=hashlib.sha256(config_raw).hexdigest(),
    )
