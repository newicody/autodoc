from __future__ import annotations

from context.scheduler_handler_admission_manifest_0287 import (
    HANDLER_TYPES,
    SchedulerHandlerAdmissionPolicyRefs,
    load_scheduler_handler_admission_manifest,
)


def test_love_handler_admission_manifest_matches_all_ten_declared_policies() -> None:
    entries = load_scheduler_handler_admission_manifest()

    expected = {
        "handler:github-research-love-prepare-first-visit-v1": (
            "timeout-policy:github-research-love-prepare-first-visit-v1",
            "retry-policy:github-research-love-prepare-first-visit-v1",
            "resource-profile:love-first-visit-preparation-v1",
        ),
        "handler:github-research-love-execute-first-specialist-v1": (
            "timeout-policy:github-love-first-specialist-v1",
            "retry-policy:github-love-first-specialist-v1",
            "resource-profile:love-specialist-analysis-v1",
        ),
        "handler:github-research-love-execute-second-specialist-v1": (
            "timeout-policy:github-love-second-specialist-v1",
            "retry-policy:github-love-second-specialist-v1",
            "resource-profile:love-specialist-analysis-v1",
        ),
        "handler:github-research-love-persist-project-two-analyses-v1": (
            "timeout-policy:github-love-persist-project-pair-v1",
            "retry-policy:github-love-persist-project-pair-v1",
            "resource-profile:sql-openvino-qdrant-v1",
        ),
        "handler:github-research-love-recall-two-analyses-v1": (
            "timeout-policy:github-love-recall-pair-v1",
            "retry-policy:github-love-recall-pair-v1",
            "resource-profile:sql-openvino-qdrant-read-v1",
        ),
        "handler:github-research-love-synthesize-liaison-v1": (
            "timeout-policy:github-love-liaison-synthesis-v1",
            "retry-policy:github-love-liaison-synthesis-v1",
            "resource-profile:cpu-memory-synthesis-v1",
        ),
        "handler:github-research-love-build-final-deliverable-v1": (
            "timeout-policy:github-love-final-deliverable-v1",
            "retry-policy:github-love-final-deliverable-v1",
            "resource-profile:sql-final-deliverable-v1",
        ),
        "handler:github-research-love-prepare-publication-v1": (
            "timeout-policy:github-love-publication-plan-v1",
            "retry-policy:github-love-publication-plan-v1",
            "resource-profile:sql-publication-plan-v1",
        ),
        "handler:github-research-love-publish-remote-and-close-v1": (
            "timeout-policy:github-love-publish-and-close-v1",
            "retry-policy:github-love-publish-and-close-v1",
            "resource-profile:github-sql-publication-v1",
        ),
        "handler:github-research-love-verify-closed-cycle-v1": (
            "timeout-policy:github-love-verify-closure-v1",
            "retry-policy:github-love-verify-closure-v1",
            "resource-profile:sql-closure-read-v1",
        ),
    }

    assert len(HANDLER_TYPES) == 10
    assert len(entries) == 10
    assert all(isinstance(entry, SchedulerHandlerAdmissionPolicyRefs) for entry in entries)
    actual = {
        entry.handler_ref: (
            entry.timeout_policy_ref,
            entry.retry_policy_ref,
            entry.resource_profile_ref,
        )
        for entry in entries
    }
    assert actual == expected


def test_love_handler_manifest_does_not_substitute_global_retry_policy() -> None:
    entries = load_scheduler_handler_admission_manifest()

    assert all(
        entry.retry_policy_ref != "retry-policy:initial-exponential"
        for entry in entries
    )
