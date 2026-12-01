from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "doc" / "history" / "architecture" / "EVENTBUS_DATAPLANE_BOUNDARY_0106.md"
PLAN = ROOT / "doc" / "history" / "architecture" / "CONTROLPROXY_OPERATIONAL_PLAN_0106.md"
DOT = ROOT / "doc" / "docs" / "architecture" / "runtime" / "96_eventbus_dataplane_boundary.dot"
MANIFEST = ROOT / "doc" / "manifests" / "MANIFEST_0106_CHANGED_FILES.md"
CURRENT = ROOT / "doc" / "architecture" / "CELLULAR_MESSAGE_TRANSPORT.md"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_0106_historical_boundary_documents_remain_available() -> None:
    assert DOC.exists()
    assert PLAN.exists()
    assert DOT.exists()
    assert MANIFEST.exists()


def test_current_contract_uses_eventbus_for_cellular_transport_and_observation() -> None:
    text = _read(CURRENT)
    required = [
        "`kernel.event_bus.EventBus` is the existing in-process cellular message",
        "and the observation surface",
        "A `CELL_MESSAGE` is delivered to its named destination",
        "broadcast",
        "`EventBus.request()`",
        "`EventBus.reply()`",
        "Scheduler remains the sole orchestration authority",
        "EventBus does not become a second Scheduler",
        "EventBus preserves these references on targeted delivery, broadcast,",
        "request, and reply",
        "OpenRC is not part of message delivery",
    ]
    for phrase in required:
        assert phrase in text


def test_historical_0106_does_not_create_a_second_bus_or_scheduler_command_path() -> None:
    text = _read(DOC) + "\n" + _read(PLAN) + "\n" + _read(MANIFEST)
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


def test_0106_keeps_route_mmap_as_separate_data_plane() -> None:
    text = _read(DOC) + "\n" + _read(PLAN)
    assert "Route mmap/eventfd = data plane, not EventBus" in text
    assert "RouteRuntimeManager -> mmap/eventfd data plane" in text
    current = _read(CURRENT)
    assert "Route mmap/eventfd primitives remain a separate route data plane" in current


def test_0106_graph_keeps_route_data_plane_separate() -> None:
    dot = _read(DOT)
    required = [
        "cluster_kernel_command_path",
        "cluster_runtime_dataplane",
        "cluster_observation",
        "cluster_context_projection",
        "mmap fixed-slot route",
        "eventfd / pipe notifier",
        "forbidden: command",
        "forbidden: bus",
    ]
    for phrase in required:
        assert phrase in dot


def test_0106_no_runtime_or_kernel_files_added_to_historical_manifest() -> None:
    manifest = _read(MANIFEST)
    forbidden_paths = [
        "src/kernel/",
        "src/policy/",
        "src/runtime/",
        "tests/runtime/",
    ]
    for path in forbidden_paths:
        assert path not in manifest
