from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESOLVER = (
    ROOT
    / "src/context/scheduler_handler_admission_policy_resolver_0287.py"
)
MANIFEST = ROOT / "src/context/scheduler_handler_admission_manifest_0287.py"
RULE = (
    ROOT
    / "doc/history/code-rules/0287_r16_r30_scheduler_task_admission_rule.md"
)
SCHEDULER_CONFIG = ROOT / "config/scheduler.ini"
RUNTIME_CONFIG = ROOT / "src/context/scheduler_runtime_configuration_0287.py"


def test_handler_policy_resolver_is_manifest_bound_and_fail_closed() -> None:
    resolver = RESOLVER.read_text(encoding="utf-8")
    manifest = MANIFEST.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    scheduler = SCHEDULER_CONFIG.read_text(encoding="utf-8")
    runtime = RUNTIME_CONFIG.read_text(encoding="utf-8")

    assert "load_scheduler_handler_admission_manifest()" in resolver
    assert "expected_count=10" in resolver
    assert "expected_count=9" in resolver
    assert "MappingProxyType(resolved)" in resolver
    assert "SchedulerRetryPolicy(" in resolver
    assert "SchedulerResourceProfile(" in resolver
    assert "SchedulerBudgetCharge(" in resolver
    assert "timeout_policy_ref diverge" in resolver
    assert "retry_policy_ref diverge" in resolver
    assert "resource_profile_ref diverge" in resolver
    assert "initial-exponential" not in resolver
    assert "HANDLER_TYPES" in manifest
    assert "Le résolveur d'admission" in rule
    assert "enabled = false" in scheduler
    assert "resolve_scheduler_handler_admission_policies(" in runtime
    assert "handler_admission_policies=handler_admission_policies" in runtime
    assert "not fully resolved and composed" in runtime


def test_handler_policy_resolver_has_no_runtime_side_effects() -> None:
    resolver = RESOLVER.read_text(encoding="utf-8")
    for forbidden in (
        "EventBus",
        "Dispatcher",
        "asyncio",
        "json.loads",
        "json.dumps",
        "SchedulerTaskAdmissionPlanner(",
        "SchedulerTaskLaunchTransaction",
        "connect(",
        "execute(",
    ):
        assert forbidden not in resolver
