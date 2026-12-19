"""Chargement ConfigObj des paramètres initiaux du Scheduler B."""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from contracts.scheduler import CANONICAL_SCHEDULER_REF
from kernel.scheduler_task_admission import (
    SchedulerFairnessPolicy,
    SchedulerRetryPolicy,
)

DEFAULT_SCHEDULER_CONFIG = (
    Path(__file__).resolve().parents[2] / "config" / "scheduler.ini"
)


class SchedulerConfigurationError(ValueError):
    """Configuration Scheduler absente, invalide ou incohérente."""


def _section(config: Any, name: str) -> Any:
    value = config.get(name)
    if not isinstance(value, dict):
        raise SchedulerConfigurationError(f"missing [{name}] section")
    return value


def _integer(section: Any, name: str, *, minimum: int, maximum: int) -> int:
    try:
        value = int(section[name])
    except (KeyError, TypeError, ValueError) as exc:
        raise SchedulerConfigurationError(f"{name} must be an integer") from exc
    if isinstance(section[name], bool) or not minimum <= value <= maximum:
        raise SchedulerConfigurationError(
            f"{name} must be between {minimum} and {maximum}"
        )
    return value


def _number(section: Any, name: str, *, minimum: float, maximum: float) -> float:
    try:
        value = float(section[name])
    except (KeyError, TypeError, ValueError) as exc:
        raise SchedulerConfigurationError(f"{name} must be numeric") from exc
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise SchedulerConfigurationError(
            f"{name} must be between {minimum} and {maximum}"
        )
    return value


@dataclass(frozen=True, slots=True)
class SchedulerRuntimeSettings:
    scheduler_ref: str
    poll_interval_seconds: float
    max_task_steps: int
    max_admissions_per_cycle: int
    retry_policy: SchedulerRetryPolicy
    fairness_policy: SchedulerFairnessPolicy
    resource_mode: str
    require_resource_inventory: bool
    handler_admission_enabled: bool


def load_scheduler_runtime_settings(
    path: str | Path = DEFAULT_SCHEDULER_CONFIG,
) -> SchedulerRuntimeSettings:
    """Charge et valide scheduler.ini sans ouvrir de service ni connexion."""
    try:
        from configobj import ConfigObj
    except ImportError as exc:
        raise SchedulerConfigurationError(
            "ConfigObj is required; install the root requirements.txt"
        ) from exc
    config_path = Path(path)
    try:
        config = ConfigObj(
            str(config_path),
            encoding="utf-8",
            interpolation=False,
            list_values=False,
            file_error=True,
        )
    except OSError as exc:
        raise SchedulerConfigurationError(
            f"cannot read Scheduler configuration: {config_path}"
        ) from exc

    scheduler = _section(config, "scheduler")
    retry = _section(config, "retry")
    fairness = _section(config, "fairness")
    resources = _section(config, "resources")
    handler_admission = _section(config, "handler_admission")
    scheduler_ref = str(scheduler.get("ref", "")).strip()
    if scheduler_ref != CANONICAL_SCHEDULER_REF:
        raise SchedulerConfigurationError(
            f"scheduler.ref must equal the canonical {CANONICAL_SCHEDULER_REF!r}"
        )
    try:
        poll_interval = _number(
            scheduler, "poll_interval_seconds", minimum=0.05, maximum=60.0
        )
        max_task_steps = _integer(
            scheduler, "max_task_steps", minimum=1, maximum=64
        )
        max_admissions = _integer(
            scheduler, "max_admissions_per_cycle", minimum=1, maximum=256
        )
        retry_policy = SchedulerRetryPolicy(
            policy_ref=str(retry["policy_ref"]).strip(),
            base_delay_seconds=_integer(
                retry, "base_delay_seconds", minimum=1, maximum=3600
            ),
            multiplier=_integer(retry, "multiplier", minimum=2, maximum=10),
            max_delay_seconds=_integer(
                retry, "max_delay_seconds", minimum=1, maximum=86400
            ),
        )
        fairness_policy = SchedulerFairnessPolicy(
            policy_ref=str(fairness["policy_ref"]).strip(),
            aging_interval_seconds=_integer(
                fairness, "aging_interval_seconds", minimum=1, maximum=86400
            ),
            aging_priority_points=_integer(
                fairness, "aging_priority_points", minimum=0, maximum=100
            ),
            maximum_priority=_integer(
                fairness, "maximum_priority", minimum=0, maximum=100
            ),
            deadline_boost_window_seconds=_integer(
                fairness, "deadline_boost_window_seconds", minimum=0, maximum=86400
            ),
            deadline_boost_points=_integer(
                fairness, "deadline_boost_points", minimum=0, maximum=100
            ),
        )
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, SchedulerConfigurationError):
            raise
        raise SchedulerConfigurationError(str(exc)) from exc

    admission_value = str(handler_admission.get("enabled", "")).strip().casefold()
    if admission_value not in {"true", "false"}:
        raise SchedulerConfigurationError(
            "handler_admission.enabled must be explicitly true or false"
        )
    handler_admission_enabled = admission_value == "true"
    if handler_admission_enabled:
        raise SchedulerConfigurationError(
            "handler admission cannot be enabled: handler policies, resource "
            "profiles, budget charges and the PostgreSQL READY reader are not "
            "fully resolved and composed"
        )

    resource_mode = str(resources.get("mode", "")).strip()
    if resource_mode != "capacity-only":
        raise SchedulerConfigurationError("resources.mode must be capacity-only")
    inventory_value = str(resources.get("require_inventory", "")).strip().casefold()
    if inventory_value != "true":
        raise SchedulerConfigurationError(
            "resources.require_inventory must remain true in capacity-only mode"
        )
    return SchedulerRuntimeSettings(
        scheduler_ref=scheduler_ref,
        poll_interval_seconds=poll_interval,
        max_task_steps=max_task_steps,
        max_admissions_per_cycle=max_admissions,
        retry_policy=retry_policy,
        fairness_policy=fairness_policy,
        resource_mode=resource_mode,
        require_resource_inventory=True,
        handler_admission_enabled=handler_admission_enabled,
    )
