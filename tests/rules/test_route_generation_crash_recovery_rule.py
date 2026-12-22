from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT_IO = ROOT / "src" / "contracts" / "report_io.py"
TABLE = ROOT / "src" / "runtime" / "route_generation_table.py"
LIFECYCLE = ROOT / "src" / "runtime" / "route_generation_lifecycle.py"
MANAGER = ROOT / "src" / "runtime" / "route_runtime_manager.py"
ADAPTER = ROOT / "src" / "runtime" / "controlproxy_scheduler_adapter.py"
LEASE = ROOT / "src" / "runtime" / "controlproxy_route_lease.py"
ACTIVE_ROUTES = ROOT / "src" / "runtime" / "controlproxy_active_routes.py"
ARCH = ROOT / "doc" / "architecture" / "CONTROLPROXY_ROUTE_GENERATION_SCHEDULER_BINDING.md"
CODE_RULE = ROOT / "doc" / "history" / "code-rules" / "0287_r16_r43_controlproxy_scheduler_adapter_rule.md"
PROCESS_IDENTITY = ROOT / "src" / "runtime" / "route_generation_process_identity.py"
MEMFD_CONSUMER = ROOT / "src" / "runtime" / "route_generation_memfd.py"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_controlfs_generation_commit_is_durable_and_single_authority() -> None:
    report_io = _read(REPORT_IO)
    table = _read(TABLE)
    assert "os.fsync(temp_file.fileno())" in report_io
    assert "os.fsync(directory_fd)" in report_io
    assert "durable=True" in table
    assert "generation_state.json" in table
    assert "generation_state.json is the commit point" in _read(LIFECYCLE)


def test_interrupted_generation_artifacts_fail_closed_or_recover_under_existing_lock() -> None:
    table = _read(TABLE)
    lifecycle = _read(LIFECYCLE)
    manager = _read(MANAGER)
    adapter = _read(ADAPTER)
    assert "_discard_uncommitted_generation_artifacts" in table
    assert "reconcile_route_generation_status_projections" in lifecycle
    assert "reconcile_generation_status_projections" in manager
    assert "manager.reconcile_generation_status_projections" in adapter
    assert "acquire_route_generation_lock" in lifecycle


def test_controlfs_lease_and_route_projections_request_durable_writes() -> None:
    assert "durable=True" in _read(LEASE)
    assert "durable=True" in _read(ADAPTER)
    assert "durable=True" in _read(ACTIVE_ROUTES)


def test_generation_replay_validates_metadata_without_requiring_mmap_artifacts() -> None:
    adapter = _read(ADAPTER)
    table = _read(TABLE)
    assert "_validate_generation_runtime_binding" in adapter
    assert "_generation_runtime_available" not in adapter
    assert "_ensure_missing_generation_can_be_replaced" not in adapter
    assert "ring_path=None" in table
    assert "/dev/shm" in _read(CODE_RULE)


def test_recovery_keeps_scheduler_and_eventbus_authorities_unchanged() -> None:
    text = _read(MANAGER) + "\n" + _read(ADAPTER) + "\n" + _read(ARCH)
    assert "Scheduler B" in text
    assert "EventBus" in text
    manager = _read(MANAGER)
    for forbidden in ("EventBus(", "PriorityQueue(", "Dispatcher(", "Thread("):
        assert forbidden not in manager


def test_crash_recovery_code_rule_preserves_runtime_and_postgresql_boundaries() -> None:
    rule = _read(CODE_RULE)
    assert "seul état opérationnel" in rule
    assert "remplacement de PostgreSQL" in rule
    assert "next_generation" in rule
    assert "Les références de consommateurs ne sont jamais effacées" in rule
    normalized_rule = " ".join(rule.split())
    assert "ni Scheduler, ni EventBus" in normalized_rule


def test_consumer_reconciliation_requires_kernel_proof_before_releasing_references() -> None:
    process_identity = _read(PROCESS_IDENTITY)
    memfd_consumer = _read(MEMFD_CONSUMER)
    lifecycle = _read(LIFECYCLE)
    manager = _read(MANAGER)
    adapter = _read(ADAPTER)
    rule = _read(CODE_RULE)

    assert "boot_id" in process_identity
    assert "start_time_ticks" in process_identity
    assert "/proc" in process_identity
    assert "os.kill(pid, 0)" in process_identity
    assert "errno.ESRCH" in process_identity
    assert "capture_route_generation_consumer_process_identity" in memfd_consumer
    assert "reconcile_abandoned_route_generation_consumers" in lifecycle
    assert "route_generation_process_identity_is_alive" in lifecycle
    assert "unverified_consumer_refs" in lifecycle
    assert "reconcile_abandoned_consumers" in manager
    assert "_ensure_missing_generation_can_be_replaced" not in adapter
    assert "reconcile_abandoned_consumers" in adapter
    assert "nouvelle requête Scheduler distincte" in rule
    assert "référence historique sans identité" in rule
