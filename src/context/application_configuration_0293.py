"""Chargement central des cinq configurations applicatives par main()."""
from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from context.scheduler_runtime_configuration_0287 import (
    SchedulerRuntimeSettings,
    load_scheduler_runtime_settings,
)

_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_CONFIG_ROOT = _REPOSITORY_ROOT / "config"


class ApplicationConfigurationError(ValueError):
    """Configuration applicative globale absente ou incohérente."""


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType(
            {str(key): _freeze(item) for key, item in value.items()}
        )
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


@dataclass(frozen=True, slots=True)
class ApplicationConfiguration:
    """Contexte unique chargé au point d'entrée Python puis transmis au Scheduler."""

    components: Mapping[str, Any]
    scheduler: SchedulerRuntimeSettings
    language_models: Mapping[str, Any]
    paths: Mapping[str, Any]
    config: Mapping[str, Any]
    config_path: Path
    components_digest: str


def _load_configobj(path: Path) -> Any:
    try:
        from configobj import ConfigObj
    except ImportError as exc:
        raise ApplicationConfigurationError(
            "ConfigObj is required; install config/requirements.txt"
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
    return _freeze(value)


def load_application_configuration(
    config_root: str | Path = _DEFAULT_CONFIG_ROOT,
) -> ApplicationConfiguration:
    """Charge les cinq fichiers globaux ; à appeler dans les points d'entrée Python."""
    root = Path(config_root).expanduser().resolve()
    components_path = root / "components.ini"
    scheduler_path = root / "scheduler.ini"
    models_path = root / "language_models.ini"
    paths_path = root / "paths.ini"
    config_path = root / "config.ini"

    try:
        components_raw = components_path.read_bytes()
    except OSError as exc:
        raise ApplicationConfigurationError(
            f"cannot read application configuration: {components_path}"
        ) from exc
    components_config = _load_configobj(components_path)
    _required_section(components_config, "laboratories", components_path)
    scheduler = load_scheduler_runtime_settings(scheduler_path)
    models_config = _load_configobj(models_path)
    language_models = _required_section(models_config, "models", models_path)
    paths_config = _load_configobj(paths_path)
    paths = _required_section(paths_config, "paths", paths_path)
    application_config = _load_configobj(config_path)
    required_config_sections = (
        "runtime", "manual-runtime", "scheduler", "sql", "projection",
        "embedding", "openvino", "postgresql", "qdrant", "github",
        "love_actions", "github_project_push_frame", "github_artifact_scan",
        "github_artifact_fetch", "github_project_v2", "workflow_dispatch",
        "externally_managed", "git_exchange", "observability",
    )
    for section in required_config_sections:
        _required_section(application_config, section, config_path)

    return ApplicationConfiguration(
        # Keep the [laboratories] root: the composition consumes that section.
        components=_freeze(components_config),
        scheduler=scheduler,
        language_models=language_models,
        paths=paths,
        config=_freeze(application_config),
        config_path=config_path,
        components_digest=hashlib.sha256(components_raw).hexdigest(),
    )
