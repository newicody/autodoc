from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "doc" / "history" / "architecture" / "CONTROLPROXY_PUMP_TICK.md"
MODULE = ROOT / "src" / "runtime" / "controlproxy_pump.py"
SEQUENCE = ROOT / "doc" / "history" / "architecture" / "REAL_IMPLEMENTATION_SEQUENCE_0081.md"
ROUTE_TEST = ROOT / "tests" / "test_controlproxy_pump.py"


def _read(path: Path) -> str:
    assert path.exists(), f"missing file: {path}"
    return path.read_text(encoding="utf-8")


def test_controlproxy_pump_is_an_importable_non_mutating_observer() -> None:
    module = _read(MODULE)
    documentation = _read(DOC)
    for phrase in (
        "read-only compatibility observer",
        "RouteRuntimeManager",
        "publish_bus",
        "never writes mmap files",
        "never materializes or publishes routes",
    ):
        assert phrase in module
    assert "materialize_active_route" not in module
    assert "publish_pump_result_to_bus" not in module
    assert "event.bus.jsonl" not in module
    assert "context.bus.jsonl" not in module
    for phrase in (
        "authorized Scheduler route adapter",
        "single RouteRuntimeManager",
        "read-only with respect to route lifecycle",
        "file-backed bus",
        "lease",
    ):
        assert phrase in documentation


def test_pump_observation_does_not_bypass_the_generation_runtime() -> None:
    module = _read(MODULE)
    route_test = _read(ROUTE_TEST)
    assert "materialize_active_route" not in module
    assert "test_controlproxy_pump_defers_missing_routes_to_scheduler" in route_test
    assert "test_controlproxy_pump_defers_update_to_generation_manager" in route_test
    assert "test_controlproxy_pump_defers_delete_to_generation_manager" in route_test


def test_real_implementation_sequence_marks_0084_as_legacy_observation() -> None:
    text = _read(SEQUENCE)
    assert "0084 ControlProxy pump/tick" in text
    assert "no service, no OpenRC, no resident daemon" in text
    assert "read-only observation seam" in text
