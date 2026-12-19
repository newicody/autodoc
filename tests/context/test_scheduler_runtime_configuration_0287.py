from __future__ import annotations

from pathlib import Path

import pytest

from context.scheduler_runtime_configuration_0287 import (
    SchedulerConfigurationError,
    load_scheduler_runtime_settings,
)


def test_scheduler_ini_loads_initial_retry_and_fairness_policies() -> None:
    settings = load_scheduler_runtime_settings()
    assert settings.scheduler_ref == "scheduler:main"
    assert settings.max_admissions_per_cycle == 1
    assert settings.retry_policy.delay_seconds(failed_attempt_number=1) == 2
    assert settings.retry_policy.delay_seconds(failed_attempt_number=2) == 4
    assert settings.retry_policy.delay_seconds(failed_attempt_number=3) == 8
    assert settings.retry_policy.delay_seconds(failed_attempt_number=4) == 16
    assert settings.resource_mode == "capacity-only"
    assert settings.require_resource_inventory


def test_scheduler_configuration_rejects_noncanonical_scheduler_ref(
    tmp_path: Path,
) -> None:
    source = Path(__file__).resolve().parents[2] / "config" / "scheduler.ini"
    content = source.read_text(encoding="utf-8").replace(
        "ref = scheduler:main", "ref = scheduler:alternate", 1
    )
    target = tmp_path / "scheduler.ini"
    target.write_text(content, encoding="utf-8")
    with pytest.raises(SchedulerConfigurationError, match="canonical"):
        load_scheduler_runtime_settings(target)


def test_scheduler_configuration_rejects_non_capacity_only_mode(
    tmp_path: Path,
) -> None:
    source = Path(__file__).resolve().parents[2] / "config" / "scheduler.ini"
    content = source.read_text(encoding="utf-8").replace(
        "mode = capacity-only", "mode = predictive"
    )
    target = tmp_path / "scheduler.ini"
    target.write_text(content, encoding="utf-8")
    with pytest.raises(SchedulerConfigurationError, match="capacity-only"):
        load_scheduler_runtime_settings(target)



def test_scheduler_configuration_exposes_disabled_handler_admission_gate() -> None:
    settings = load_scheduler_runtime_settings()
    assert settings.handler_admission_enabled is False


def test_scheduler_configuration_rejects_handler_admission_until_complete(
    tmp_path: Path,
) -> None:
    source = Path(__file__).resolve().parents[2] / "config" / "scheduler.ini"
    content = source.read_text(encoding="utf-8").replace(
        "enabled = false", "enabled = true", 1
    )
    target = tmp_path / "scheduler.ini"
    target.write_text(content, encoding="utf-8")
    with pytest.raises(SchedulerConfigurationError, match="not fully resolved"):
        load_scheduler_runtime_settings(target)


def test_scheduler_configuration_requires_explicit_handler_admission_gate(
    tmp_path: Path,
) -> None:
    source = Path(__file__).resolve().parents[2] / "config" / "scheduler.ini"
    content = source.read_text(encoding="utf-8").replace(
        "[handler_admission]\n# Reste désactivé tant que les dix contrats timeout/retry, les neuf profils\n# de ressources, les charges de budget et le lecteur READY cellulaire ne sont\n# pas tous résolus et composés. Le chargeur refuse true en l'état.\nenabled = false\n",
        "",
    )
    target = tmp_path / "scheduler.ini"
    target.write_text(content, encoding="utf-8")
    with pytest.raises(SchedulerConfigurationError, match="missing"):
        load_scheduler_runtime_settings(target)
