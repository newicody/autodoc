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
