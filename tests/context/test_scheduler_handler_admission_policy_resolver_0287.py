from __future__ import annotations

from copy import deepcopy

import pytest

from context.scheduler_handler_admission_manifest_0287 import (
    load_scheduler_handler_admission_manifest,
)
from context.scheduler_handler_admission_policy_resolver_0287 import (
    SchedulerHandlerAdmissionPolicyResolutionError,
    resolve_scheduler_handler_admission_policies,
)


def _settings() -> tuple[
    dict[str, dict[str, object]],
    dict[str, dict[str, dict[str, object]]],
]:
    manifest = load_scheduler_handler_admission_manifest()
    handlers: dict[str, dict[str, object]] = {}
    profiles: dict[str, dict[str, dict[str, object]]] = {}
    for index, refs in enumerate(manifest, start=1):
        handlers[refs.handler_ref] = {
            "timeout_policy_ref": refs.timeout_policy_ref,
            "timeout_seconds": 30 + index,
            "retry_policy_ref": refs.retry_policy_ref,
            "retry_base_delay_seconds": 2,
            "retry_multiplier": 2,
            "retry_max_delay_seconds": 120,
            "resource_profile_ref": refs.resource_profile_ref,
            "budget_scheduler_steps": 1,
            "budget_specialist_visits": 1 if "specialist" in refs.handler_ref else 0,
        }
        profiles.setdefault(
            refs.resource_profile_ref,
            {
                "resource:test-slot": {
                    "amount": 1,
                    "exclusive": False,
                }
            },
        )
    return handlers, profiles


def _resolve(
    handlers: dict[str, dict[str, object]],
    profiles: dict[str, dict[str, dict[str, object]]],
):
    return resolve_scheduler_handler_admission_policies(
        handler_settings=handlers,
        resource_profile_settings=profiles,
    )


def test_resolver_builds_ten_immutable_policies_and_nine_shared_profiles() -> None:
    handlers, profiles = _settings()

    resolved = _resolve(handlers, profiles)

    assert len(resolved) == 10
    assert len(profiles) == 9
    first = resolved["handler:github-research-love-prepare-first-visit-v1"]
    assert first.timeout_seconds == 31
    assert first.retry_policy.policy_ref == (
        "retry-policy:github-research-love-prepare-first-visit-v1"
    )
    assert first.retry_policy.delay_seconds(failed_attempt_number=2) == 4
    assert first.budget_charge.scheduler_steps == 1
    assert first.resource_profile.requirements[0].resource_ref == "resource:test-slot"

    first_specialist = resolved[
        "handler:github-research-love-execute-first-specialist-v1"
    ]
    second_specialist = resolved[
        "handler:github-research-love-execute-second-specialist-v1"
    ]
    assert first_specialist.resource_profile is second_specialist.resource_profile
    with pytest.raises(TypeError):
        resolved["handler:unexpected"] = first  # type: ignore[index]


def test_resolver_rejects_missing_or_unexpected_handlers_and_profiles() -> None:
    handlers, profiles = _settings()
    missing_handler = deepcopy(handlers)
    missing_handler.pop(next(iter(missing_handler)))
    with pytest.raises(
        SchedulerHandlerAdmissionPolicyResolutionError,
        match="handlers",
    ):
        _resolve(missing_handler, profiles)

    unexpected_profile = deepcopy(profiles)
    unexpected_profile["resource-profile:unlisted"] = {}
    with pytest.raises(
        SchedulerHandlerAdmissionPolicyResolutionError,
        match="resource_profiles",
    ):
        _resolve(handlers, unexpected_profile)


@pytest.mark.parametrize(
    ("field", "replacement", "message"),
    [
        ("timeout_policy_ref", "timeout-policy:unrelated", "timeout_policy_ref"),
        ("retry_policy_ref", "retry-policy:initial-exponential", "retry_policy_ref"),
        ("resource_profile_ref", "resource-profile:unrelated", "resource_profile_ref"),
    ],
)
def test_resolver_requires_descriptor_reference_identity(
    field: str,
    replacement: str,
    message: str,
) -> None:
    handlers, profiles = _settings()
    handler_ref = "handler:github-research-love-prepare-first-visit-v1"
    handlers[handler_ref][field] = replacement

    with pytest.raises(SchedulerHandlerAdmissionPolicyResolutionError, match=message):
        _resolve(handlers, profiles)


def test_resolver_rejects_omitted_and_unknown_policy_fields() -> None:
    handlers, profiles = _settings()
    handler_ref = "handler:github-research-love-prepare-first-visit-v1"
    handlers[handler_ref].pop("timeout_seconds")
    with pytest.raises(
        SchedulerHandlerAdmissionPolicyResolutionError,
        match="timeout_seconds",
    ):
        _resolve(handlers, profiles)

    handlers, profiles = _settings()
    handlers[handler_ref]["implicit_timeout"] = 60
    with pytest.raises(
        SchedulerHandlerAdmissionPolicyResolutionError,
        match="inconnus",
    ):
        _resolve(handlers, profiles)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("timeout_seconds", 0, "timeout_seconds"),
        ("timeout_seconds", True, "timeout_seconds"),
        ("retry_multiplier", 0, "retry_multiplier"),
        ("retry_max_delay_seconds", 1, "max_delay_seconds"),
        ("budget_scheduler_steps", 0, "budget_scheduler_steps"),
        ("budget_specialist_visits", -1, "budget_specialist_visits"),
    ],
)
def test_resolver_rejects_invalid_numeric_policy_values(
    field: str,
    value: object,
    message: str,
) -> None:
    handlers, profiles = _settings()
    handlers[
        "handler:github-research-love-prepare-first-visit-v1"
    ][field] = value

    with pytest.raises(ValueError, match=message):
        _resolve(handlers, profiles)


def test_resolver_requires_explicit_resource_requirement_fields() -> None:
    handlers, profiles = _settings()
    profile_ref = "resource-profile:love-first-visit-preparation-v1"
    profiles[profile_ref]["resource:test-slot"]["exclusive"] = "sometimes"

    with pytest.raises(ValueError, match="exclusive"):
        _resolve(handlers, profiles)

    handlers, profiles = _settings()
    profiles[profile_ref]["resource:test-slot"]["amount"] = 0
    with pytest.raises(ValueError, match="amount"):
        _resolve(handlers, profiles)


def test_resolver_accepts_explicitly_empty_profile_and_configobj_scalars() -> None:
    handlers, profiles = _settings()
    profile_ref = "resource-profile:sql-closure-read-v1"
    profiles[profile_ref] = {}
    handler_ref = "handler:github-research-love-close-cycle-v1"
    handlers[handler_ref]["timeout_seconds"] = "45"
    handlers[handler_ref]["retry_base_delay_seconds"] = "0"
    handlers[handler_ref]["retry_multiplier"] = "1"
    handlers[handler_ref]["retry_max_delay_seconds"] = "0"
    handlers[handler_ref]["budget_scheduler_steps"] = "1"
    handlers[handler_ref]["budget_specialist_visits"] = "0"

    resolved = _resolve(handlers, profiles)

    assert resolved[handler_ref].timeout_seconds == 45
    assert (
        resolved[handler_ref].retry_policy.delay_seconds(failed_attempt_number=3)
        == 0
    )
    assert resolved[handler_ref].resource_profile.requirements == ()
