from contracts.telemetry import TelemetrySnapshot
from observability.operational_report import build_operational_report


def test_operational_report_keeps_unknown_hardware_explicit():
    report = build_operational_report(
        components={"worker": {"state": "running"}},
        telemetry=TelemetrySnapshot(events_dispatched=3),
        observed_at="2026-11-30T12:00:00Z",
        cycle_id="operational-cycle:test",
    )

    assert report["schema"] == "missipy.server.operational_report.v1"
    assert report["kernel_telemetry"]["events_dispatched"] == 3
    assert report["component_collection"]["status"] == "complete"
    assert report["component_collection"]["components_observed"] == 1
    assert report["hardware"]["status"] == "not_configured"
    assert report["scheduler_capacity_inferred_from_hardware"] is False
    assert report["unknown_values_defaulted_to_zero"] is False
