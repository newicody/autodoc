"""Build the passive operational report emitted by the Scheduler."""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from typing import Any
import uuid

OPERATIONAL_REPORT_SCHEMA = "missipy.server.operational_report.v1"


def build_operational_report(*, components: dict[str, Any], telemetry: Any,
                             hardware: Any = None, observed_at: str | None = None,
                             cycle_id: str | None = None) -> dict[str, Any]:
    """Build a JSON-compatible report without inferring unknown values."""
    timestamp = observed_at or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return {
        "schema": OPERATIONAL_REPORT_SCHEMA,
        "cycle_id": cycle_id or f"operational-cycle:{uuid.uuid4().hex}",
        "observed_at": timestamp,
        "components": dict(components),
        "kernel_telemetry": _mapping(telemetry),
        "hardware": _mapping(hardware) if hardware is not None else {
            "status": "not_configured",
            "metrics": [],
            "errors": [{"source": "hardware_collector", "error": "collector_not_configured"}],
        },
        "scheduler_capacity_inferred_from_hardware": False,
        "unknown_values_defaulted_to_zero": False,
    }


def _mapping(value: Any) -> Any:
    if is_dataclass(value):
        return asdict(value)
    if hasattr(value, "to_dict") and callable(value.to_dict):
        return value.to_dict()
    if hasattr(value, "to_mapping") and callable(value.to_mapping):
        return value.to_mapping()
    if isinstance(value, dict):
        return dict(value)
    if value is None:
        return None
    return {"value": repr(value)}
