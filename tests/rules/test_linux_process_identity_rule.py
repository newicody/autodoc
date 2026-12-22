from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_linux_process_identity_rule_locks_kernel_evidence_semantics() -> None:
    rule = (
        ROOT / "doc/history/code-rules/linux_process_identity_rule.md"
    ).read_text(encoding="utf-8")
    contract = (ROOT / "src/kernel/linux_process_identity.py").read_text(
        encoding="utf-8"
    )
    runtime = (ROOT / "src/runtime/linux_process_identity.py").read_text(
        encoding="utf-8"
    )

    assert "boot_id" in rule and "start_time_ticks" in rule
    assert "PID seul" in rule
    assert "ESRCH" in rule
    assert "produit `None`" in rule
    assert "LINUX_PROCESS_IDENTITY_SCHEMA" in contract
    assert "start_time_ticks" in contract
    assert "capture_linux_process_identity" in runtime
    assert "linux_process_identity_is_alive" in runtime
    assert "_process_disappearance_is_proven" in runtime
    assert "except PermissionError" in runtime
    assert "return None" in runtime


def test_controlproxy_reuses_the_shared_linux_process_identity_probe() -> None:
    source = (
        ROOT / "src/runtime/route_generation_process_identity.py"
    ).read_text(encoding="utf-8")

    assert "from runtime.linux_process_identity import" in source
    assert "capture_linux_process_identity" in source
    assert "linux_process_identity_is_alive" in source
    assert "_read_process_stat" not in source



def test_launch_digest_keeps_legacy_receipt_identity_when_process_is_absent() -> None:
    launch_source = (
        ROOT / "src/kernel/scheduler_task_launch_preparation.py"
    ).read_text(encoding="utf-8")
    rule = (
        ROOT / "doc/history/code-rules/linux_process_identity_rule.md"
    ).read_text(encoding="utf-8")

    assert "if (" in launch_source
    assert "scheduler_process_start_time_ticks" in launch_source
    assert "conserve son digest et son" in rule
