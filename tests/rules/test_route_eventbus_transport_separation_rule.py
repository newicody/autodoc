from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVENT_BUS = ROOT / "src" / "kernel" / "event_bus.py"
COMPONENT_PROXY = ROOT / "src" / "runtime" / "component_proxy_base.py"
ROUTE_TABLE = ROOT / "src" / "runtime" / "route_generation_table.py"
MEMFD_TRANSPORT = ROOT / "src" / "runtime" / "memfd_fd_transport.py"
ARCHITECTURE = (
    ROOT / "doc" / "architecture"
    / "CONTROLPROXY_ROUTE_GENERATION_SCHEDULER_BINDING.md"
)
RULE = (
    ROOT / "doc" / "history" / "code-rules"
    / "0287_r16_r43_controlproxy_scheduler_adapter_rule.md"
)


def test_local_cellular_transport_uses_the_scheduler_event_bus() -> None:
    bus = EVENT_BUS.read_text(encoding="utf-8")
    proxy = COMPONENT_PROXY.read_text(encoding="utf-8")

    assert "class EventBus" in bus
    assert "EventType.CELL_MESSAGE" in bus
    assert "subscribe_component" in bus
    assert "acquire_data_blocks" in bus
    assert "_prepare_memfd_deliveries" in bus
    assert "scheduler.event_bus.subscribe_component" in proxy
    assert "scheduler.event_bus.acquire_data_blocks" in proxy
    assert "mmap" not in bus.lower()


def test_interprocess_memfd_is_an_adapter_not_an_event_bus_replacement() -> None:
    transport = MEMFD_TRANSPORT.read_text(encoding="utf-8")
    assert "AF_UNIX" in transport
    assert "SOCK_SEQPACKET" in transport
    assert "send_fds" in transport
    assert "recv_fds" in transport
    assert "EventBus remains process-local" in transport


def test_generation_lifecycle_is_not_yet_decoupled_from_mmap() -> None:
    table = ROUTE_TABLE.read_text(encoding="utf-8")
    assert "ring_path" in table
    assert "mmap_status_path" in table
    assert "create_mmap_route_from_decision" in table


def test_architecture_and_code_rule_record_the_migration_boundary() -> None:
    architecture = ARCHITECTURE.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    combined = architecture + "\n" + rule

    for phrase in (
        "EventBus",
        "DataHandle",
        "MemfdDataBlock",
        "SCM_RIGHTS",
        "local au processus",
        "ring mmap",
        "RouteRuntimeManager",
        "Ne pas ajouter de second bus",
    ):
        assert phrase in combined



def test_legacy_ring_transport_is_distinct_from_generation_memfd_binding() -> None:
    ring = (ROOT / "src" / "runtime" / "mmap_fixed_slot_route.py").read_text(
        encoding="utf-8"
    )
    writer = (ROOT / "src" / "runtime" / "route_write_notify_drain.py").read_text(
        encoding="utf-8"
    )
    binding = (ROOT / "src" / "runtime" / "route_memfd_binding.py").read_text(
        encoding="utf-8"
    )
    adapter = (
        ROOT / "src" / "runtime" / "controlproxy_scheduler_adapter.py"
    ).read_text(encoding="utf-8")

    assert "single-process file-backed mmap ring" in ring
    assert "def write_message(" in ring
    assert "def drain(" in ring
    assert "route.write_message(message)" in writer
    assert "notify_after_write" in writer
    assert "send_memfd_fds" in binding
    assert "recv_memfd_fds" in binding
    assert "write_message" not in binding
    assert "bus_event_count=0" in adapter


def test_generation_table_is_the_remaining_mmap_materialization_boundary() -> None:
    table = ROUTE_TABLE.read_text(encoding="utf-8")
    adapter = (ROOT / "src" / "runtime" / "controlproxy_scheduler_adapter.py").read_text(encoding="utf-8")

    assert "create_mmap_route_from_decision" in table
    assert "ring_path=stats.ring_path" in table
    assert "mmap_status_path=stats.status_path" in table
    assert "_generation_runtime_available" in adapter
