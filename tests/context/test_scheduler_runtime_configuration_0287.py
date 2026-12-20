from __future__ import annotations

from pathlib import Path

import pytest

from context.scheduler_handler_admission_manifest_0287 import (
    load_scheduler_handler_admission_manifest,
)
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
    assert settings.handler_admission_policies is None


def test_scheduler_configuration_resolves_explicit_nested_handler_policies(
    tmp_path: Path,
) -> None:
    source = Path(__file__).resolve().parents[2] / "config" / "scheduler.ini"
    content = source.read_text(encoding="utf-8")
    manifest = load_scheduler_handler_admission_manifest()
    lines = ["    [[handlers]]"]
    for index, refs in enumerate(manifest, start=1):
        lines.extend(
            [
                f"        [[[{refs.handler_ref}]]]",
                f"            timeout_policy_ref = {refs.timeout_policy_ref}",
                f"            timeout_seconds = {30 + index}",
                f"            retry_policy_ref = {refs.retry_policy_ref}",
                "            retry_base_delay_seconds = 2",
                "            retry_multiplier = 2",
                "            retry_max_delay_seconds = 120",
                f"            resource_profile_ref = {refs.resource_profile_ref}",
                "            budget_scheduler_steps = 1",
                "            budget_specialist_visits = "
                + ("1" if "specialist" in refs.handler_ref else "0"),
            ]
        )
    lines.append("    [[resource_profiles]]")
    profile_refs = sorted({entry.resource_profile_ref for entry in manifest})
    for profile_ref in profile_refs:
        lines.extend(
            [
                f"        [[[{profile_ref}]]]",
                "            [[[[resource:test-slot]]]]",
                "                amount = 1",
                "                exclusive = false",
            ]
        )
    content = content.replace(
        "enabled = false",
        "enabled = false\n" + "\n".join(lines),
        1,
    )
    target = tmp_path / "scheduler.ini"
    target.write_text(content, encoding="utf-8")

    settings = load_scheduler_runtime_settings(target)

    assert settings.handler_admission_enabled is False
    assert settings.handler_admission_policies is not None
    assert len(settings.handler_admission_policies) == 10
    first = settings.handler_admission_policies[
        "handler:github-research-love-prepare-first-visit-v1"
    ]
    assert first.timeout_seconds == 31
    assert first.budget_charge.scheduler_steps == 1
    assert first.retry_policy.policy_ref == (
        "retry-policy:github-research-love-prepare-first-visit-v1"
    )

    enabled_content = content.replace("enabled = false", "enabled = true", 1)
    enabled_target = tmp_path / "scheduler-enabled.ini"
    enabled_target.write_text(enabled_content, encoding="utf-8")
    with pytest.raises(
        SchedulerConfigurationError,
        match="PostgreSQL READY reader",
    ):
        load_scheduler_runtime_settings(enabled_target)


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
    content = source.read_text(encoding="utf-8").split(
        "\n[handler_admission]",
        maxsplit=1,
    )[0]
    target = tmp_path / "scheduler.ini"
    target.write_text(content, encoding="utf-8")
    with pytest.raises(SchedulerConfigurationError, match="missing"):
        load_scheduler_runtime_settings(target)


def test_scheduler_configuration_rejects_multiple_admissions_per_cycle(
    tmp_path: Path,
) -> None:
    source = Path(__file__).resolve().parents[2] / "config" / "scheduler.ini"
    content = source.read_text(encoding="utf-8").replace(
        "max_admissions_per_cycle = 1",
        "max_admissions_per_cycle = 2",
        1,
    )
    target = tmp_path / "scheduler-multiple-admissions.ini"
    target.write_text(content, encoding="utf-8")
    with pytest.raises(SchedulerConfigurationError, match="between 1 and 1"):
        load_scheduler_runtime_settings(target)
