from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "doc" / "history" / "architecture" / "EVENTBUS_DATAPLANE_BOUNDARY_0106.md"
PLAN = ROOT / "doc" / "history" / "architecture" / "CONTROLPROXY_OPERATIONAL_PLAN_0106.md"
CURRENT = ROOT / "doc" / "architecture" / "CELLULAR_MESSAGE_TRANSPORT.md"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_0106_historical_boundary_documents_remain_available() -> None:
    assert DOC.exists()
    assert PLAN.exists()


def test_current_contract_uses_eventbus_for_cellular_transport_and_observation() -> None:
    text = _read(CURRENT)
    required = [
        "`kernel.event_bus.EventBus` is the existing in-process cellular message",
        "and the observation surface",
        "A `CELL_MESSAGE` is delivered to its named destination",
        "broadcast",
        "`EventBus.request()` and `EventBus.reply()` remain low-level transport",
        "A component-to-component request is admitted by the Scheduler",
        "The Scheduler remains the sole orchestration authority",
        "The EventBus does not",
        "become a second Scheduler",
        "The EventBus preserves these references on targeted delivery, broadcast,",
        "request, and reply",
        "OpenRC is not part of message delivery",
    ]
    for phrase in required:
        assert phrase in text


def test_historical_0106_does_not_create_a_second_bus_or_scheduler_command_path() -> None:
    text = _read(DOC) + "\n" + _read(PLAN)
    required = [
        "No ControlProxyBus",
        "No RouteBus",
        "No VisualizationBus",
        "No bus created by ControlProxy",
        "No bus created by RouteRuntimeManager",
        "No bus owned by visualization adapters",
        "No mmap/eventfd command bus",
        "No EventBus as command path",
    ]
    for phrase in required:
        assert phrase in text


def test_route_mmap_remains_separate_from_cellular_message_transport() -> None:
    historical = _read(DOC) + "\n" + _read(PLAN)
    assert "Route mmap/eventfd = data plane, not EventBus" in historical
    assert "RouteRuntimeManager -> mmap/eventfd data plane" in historical
    current = _read(CURRENT)
    assert "Route mmap/eventfd primitives remain a separate route data plane" in current
