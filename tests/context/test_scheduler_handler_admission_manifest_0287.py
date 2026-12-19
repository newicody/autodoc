from __future__ import annotations

from context.scheduler_handler_admission_manifest_0287 import (
    HANDLER_TYPES,
    SchedulerHandlerAdmissionPolicyRefs,
    load_scheduler_handler_admission_manifest,
)


def test_love_handler_admission_manifest_covers_all_ten_real_handlers() -> None:
    entries = load_scheduler_handler_admission_manifest()

    assert len(HANDLER_TYPES) == 10
    assert len(entries) == 10
    assert all(isinstance(entry, SchedulerHandlerAdmissionPolicyRefs) for entry in entries)
    assert len({entry.handler_ref for entry in entries}) == 10
    assert len({entry.timeout_policy_ref for entry in entries}) == 10
    assert len({entry.retry_policy_ref for entry in entries}) == 10
    assert len({entry.resource_profile_ref for entry in entries}) == 9


def test_love_specialists_share_only_the_declared_analysis_resource_profile() -> None:
    entries = load_scheduler_handler_admission_manifest()
    by_handler = {entry.handler_ref: entry for entry in entries}

    first = by_handler["handler:github-research-love-execute-first-specialist-v1"]
    second = by_handler["handler:github-research-love-execute-second-specialist-v1"]

    assert first.resource_profile_ref == second.resource_profile_ref
    assert first.resource_profile_ref == "resource-profile:love-specialist-analysis-v1"
    assert first.timeout_policy_ref != second.timeout_policy_ref
    assert first.retry_policy_ref != second.retry_policy_ref


def test_love_handler_manifest_does_not_substitute_global_retry_policy() -> None:
    entries = load_scheduler_handler_admission_manifest()

    assert all(
        entry.retry_policy_ref != "retry-policy:initial-exponential"
        for entry in entries
    )
