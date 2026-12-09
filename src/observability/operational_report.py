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
    component_errors = sum(
        1 for value in components.values()
        if isinstance(value, dict) and ("error" in value or value.get("ok") is False)
    )
    component_count = len(components)
    component_status = (
        "unavailable" if component_count == 0
        else "partial" if component_errors
        else "complete"
    )
    return {
        "schema": OPERATIONAL_REPORT_SCHEMA,
        "cycle_id": cycle_id or f"operational-cycle:{uuid.uuid4().hex}",
        "observed_at": timestamp,
        "component_collection": {
            "status": component_status,
            "components_observed": component_count,
            "components_with_errors": component_errors,
        },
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
    if isinstance(value, type):
        return {"value": repr(value)}
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    # is_dataclass(value) narrows value to DataclassInstance in Pyright.
    # Keep dynamic serializer discovery on an explicitly opaque view so
    # optional protocols remain structural and do not constrain dataclasses.
    serializer_target: Any = value
    serializer = getattr(serializer_target, "to_dict", None)
    if callable(serializer):
        return serializer()
    serializer = getattr(serializer_target, "to_mapping", None)
    if callable(serializer):
        return serializer()
    if isinstance(value, dict):
        return dict(value)
    if value is None:
        return None
    return {"value": repr(value)}
