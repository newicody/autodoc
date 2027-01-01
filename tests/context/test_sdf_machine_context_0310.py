from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

from context.sdf_research_specialist_component_0301 import (
    SDFResearchSpecialistComponent,
)
from contracts.event import Event, EventType


class _DataBlocks:
    def __init__(self) -> None:
        self.released: list[str] = []

    @staticmethod
    def create(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("E5 embedding is not part of machine-context discovery")

    @staticmethod
    def read(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("E5 embedding is not part of machine-context discovery")

    def iter_chunks(self, handle_id: str):
        raise KeyError(handle_id)

    def release(self, handle_id: str) -> None:
        self.released.append(handle_id)


class _CellAccess:
    def __init__(self, replies: Mapping[str, object]) -> None:
        self.replies = dict(replies)
        self.calls: list[tuple[str, dict[str, object], dict[str, object]]] = []
        self.data_blocks = _DataBlocks()

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
    ) -> Event:
        del timeout
        self.calls.append((destination, payload, dict(metadata or {})))
        reply = self.replies[destination]
        if isinstance(reply, Exception):
            raise reply
        if not isinstance(reply, Event):
            raise TypeError("test reply must be Event")
        return reply


def _reply(
    source: str,
    payload: dict[str, Any],
    *,
    destination: str = "component:sdf-research-specialist",
) -> Event:
    return Event(
        EventType.CELL_MESSAGE,
        source=source,
        dest=destination,
        correlation_id="cell-correlation:machine-context",
        payload=payload,
    )


def _hardware_reply() -> Event:
    return _reply(
        "component:linux-hardware-collector",
        {
            "ok": True,
            "snapshot": {
                "sample": {
                    "schema": "missipy.hardware_sample.v1",
                    "sample_id": "hardware-sample:machine-context",
                    "host_ref": "host:test-host",
                    "source_ref": "hardware-source:linux-sysfs-sysconf-v1",
                    "observed_at": "2027-01-01T10:00:00Z",
                    "status": "partial",
                    "metrics": [
                        {
                            "metric": "cpu.load.1m",
                            "resource_ref": "resource:test-host:cpu",
                            "source_ref": "hardware-source:linux-sysfs-sysconf-v1",
                            "unit": "load",
                            "value": 0.75,
                        },
                        {
                            "metric": "memory.available",
                            "resource_ref": "resource:test-host:memory",
                            "source_ref": "hardware-source:linux-sysfs-sysconf-v1",
                            "unit": "bytes",
                            "value": 8589934592,
                        },
                    ],
                    "errors": [
                        {
                            "error_type": "temperature_unavailable",
                            "message": "not exported by sysfs",
                            "retryable": True,
                        }
                    ],
                },
                "cells": [],
            },
        },
    )


def _kernel_reply(
    *,
    status: str = "running",
    retained_event_count: int = 7,
    active_process_count: int = 3,
) -> Event:
    return _reply(
        "component:kernel-telemetry",
        {
            "ok": True,
            "status": status,
            "errors": [],
            "retained_event_count": retained_event_count,
            "active_process_count": active_process_count,
        },
    )


def _component(
    replies: Mapping[str, object],
) -> tuple[SDFResearchSpecialistComponent, _CellAccess]:
    component = SDFResearchSpecialistComponent()
    access = _CellAccess(replies)
    component.bind_cell_access(access)
    return component, access


def test_sdf_reads_bounded_machine_summaries_through_existing_cells() -> None:
    hardware_ref = "component:linux-hardware-collector"
    kernel_ref = "component:kernel-telemetry"
    component, access = _component(
        {
            hardware_ref: _hardware_reply(),
            kernel_ref: _kernel_reply(),
        }
    )

    snapshot = asyncio.run(
        component.discover_machine_context(
            invocation_ref="sdf-intake-invocation:machine-context",
            captured_at="2027-01-01T10:01:00Z",
        )
    )

    assert [call[0] for call in access.calls] == [hardware_ref, kernel_ref]
    assert access.calls[0][1] == {"kind": "hardware.snapshot.request"}
    assert access.calls[1][1] == {
        "kind": "kernel.telemetry.status.request"
    }
    assert all(
        call[2]["sdf_invocation_ref"]
        == "sdf-intake-invocation:machine-context"
        for call in access.calls
    )

    hardware = snapshot["hardware"]
    assert isinstance(hardware, Mapping)
    assert hardware["status"] == "partial"
    assert hardware["sample_id"] == "hardware-sample:machine-context"
    assert hardware["metric_count"] == 2
    assert hardware["scheduler_capacity_inferred"] is False
    metrics = hardware["metrics"]
    assert isinstance(metrics, list)
    assert metrics[0]["metric"] == "cpu.load.1m"

    kernel = snapshot["kernel_telemetry"]
    assert isinstance(kernel, Mapping)
    assert kernel["availability"] == "available"
    assert kernel["retained_event_count"] == 7
    assert kernel["active_process_count"] == 3
    assert kernel["raw_process_details_included"] is False
    assert "processes" not in kernel
    assert "command" not in kernel
    assert snapshot["digest"]
    assert (
        asyncio.run(component.context())["machine_context"]["digest"]
        == snapshot["digest"]
    )


def test_missing_hardware_sample_and_kernel_timeout_remain_non_blocking() -> None:
    hardware_ref = "component:linux-hardware-collector"
    kernel_ref = "component:kernel-telemetry"
    component, _access = _component(
        {
            hardware_ref: _reply(
                hardware_ref,
                {
                    "ok": False,
                    "snapshot": {
                        "status": "unavailable",
                        "metrics": [],
                        "cells": [],
                    },
                },
            ),
            kernel_ref: TimeoutError("kernel telemetry timeout"),
        }
    )

    snapshot = asyncio.run(
        component.discover_machine_context(
            invocation_ref="sdf-intake-invocation:machine-context-missing",
            captured_at="2027-01-01T10:02:00Z",
        )
    )

    hardware = snapshot["hardware"]
    kernel = snapshot["kernel_telemetry"]
    assert isinstance(hardware, Mapping)
    assert hardware["status"] == "unavailable"
    assert hardware["reason"] == "no_sample"
    assert isinstance(kernel, Mapping)
    assert kernel["status"] == "unavailable"
    assert kernel["reason"] == "TimeoutError"


def test_invalid_cell_envelopes_and_boolean_counters_fail_closed_per_source() -> None:
    hardware_ref = "component:linux-hardware-collector"
    kernel_ref = "component:kernel-telemetry"
    component, _access = _component(
        {
            hardware_ref: _reply(
                "component:unexpected-hardware-source",
                {"ok": True, "snapshot": {}},
            ),
            kernel_ref: _kernel_reply(retained_event_count=True),
        }
    )

    snapshot = asyncio.run(
        component.discover_machine_context(
            invocation_ref="sdf-intake-invocation:machine-context-invalid",
            captured_at="2027-01-01T10:03:00Z",
        )
    )

    hardware = snapshot["hardware"]
    kernel = snapshot["kernel_telemetry"]
    assert isinstance(hardware, Mapping)
    assert hardware["reason"] == "InvalidCellResponseEnvelope"
    assert isinstance(kernel, Mapping)
    assert kernel["reason"] == "InvalidKernelTelemetryStatus"


def test_malformed_hardware_sample_status_is_not_allowed_to_escape_validation() -> None:
    component, _access = _component(
        {
            "component:linux-hardware-collector": _reply(
                "component:linux-hardware-collector",
                {
                    "ok": True,
                    "snapshot": {
                        "sample": {
                            "schema": "missipy.hardware_sample.v1",
                            "sample_id": "hardware-sample:malformed",
                            "host_ref": "host:test-host",
                            "source_ref": "hardware-source:test",
                            "observed_at": "2027-01-01T10:04:00Z",
                            "status": [],
                            "metrics": [],
                            "errors": [],
                        }
                    },
                },
            ),
            "component:kernel-telemetry": _kernel_reply(),
        }
    )

    snapshot = asyncio.run(
        component.discover_machine_context(
            invocation_ref="sdf-intake-invocation:machine-context-malformed",
            captured_at="2027-01-01T10:04:00Z",
        )
    )

    hardware = snapshot["hardware"]
    assert isinstance(hardware, Mapping)
    assert hardware["status"] == "unavailable"
    assert hardware["reason"] == "InvalidHardwareSample"
