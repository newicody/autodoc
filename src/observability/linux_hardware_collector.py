"""Linux hardware sampling through procfs and autonomous cellular publication."""
from __future__ import annotations

import asyncio
import re
import socket
import uuid
from datetime import UTC, datetime
from pathlib import Path

from contracts.cell import CellState
from contracts.event import Event, EventType
from contracts.hardware import (
    HardwareAvailability,
    HardwareCell,
    HardwareCollectionError,
    HardwareCollectionStatus,
    HardwareFreshness,
    HardwareMetric,
    HardwareMetricUnit,
    HardwarePhysicalSnapshot,
    HardwareResourceKind,
    HardwareSample,
    HardwareSchedulerSnapshot,
)
from kernel.event_bus import EventBus


class LinuxHardwareCollector:
    """Producteur CPU/mémoire Linux ; ne déduit jamais la capacité Scheduler."""

    SOURCE_REF = "hardware-source:linux-procfs-v1"
    COMPONENT_ID = "component:linux-hardware-collector"

    def __init__(self, proc_root: Path = Path("/proc")) -> None:
        self.proc_root = Path(proc_root)
        self._previous_cpu: tuple[int, int] | None = None
        self._last_sample: HardwareSample | None = None
        self._last_cells: tuple[HardwareCell, ...] = ()
        self._publisher_task: asyncio.Task[None] | None = None
        self._publication_errors: list[str] = []
        try:
            hostname = (self.proc_root / "sys/kernel/hostname").read_text(
                encoding="utf-8"
            ).strip()
        except OSError:
            hostname = socket.gethostname() or "unknown-host"
        slug = re.sub(r"[^a-zA-Z0-9_.-]+", "-", hostname).strip("-.").lower() or "unknown"
        self.host_ref = f"host:{slug}"

    def collect(self) -> dict[str, object]:
        observed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        metrics: list[HardwareMetric] = []
        errors: list[HardwareCollectionError] = []
        host_slug = self.host_ref.removeprefix("host:")
        cpu_resource = f"resource:{host_slug}:cpu"
        memory_resource = f"resource:{host_slug}:memory"

        try:
            counters = self._read_cpu_counters()
            if self._previous_cpu is not None:
                previous_total, previous_idle = self._previous_cpu
                total, idle = counters
                delta_total = total - previous_total
                delta_idle = idle - previous_idle
                if delta_total > 0 and 0 <= delta_idle <= delta_total:
                    utilization = (delta_total - delta_idle) * 100.0 / delta_total
                    metrics.append(HardwareMetric(
                        "cpu.utilization", cpu_resource, round(utilization, 3),
                        HardwareMetricUnit.PERCENT, self.SOURCE_REF,
                    ))
                else:
                    errors.append(HardwareCollectionError(
                        self.SOURCE_REF, "cpu_counter_delta_invalid",
                        "CPU counter delta is not usable", True,
                    ))
            else:
                errors.append(HardwareCollectionError(
                    self.SOURCE_REF, "cpu_baseline_pending",
                    "CPU utilization requires a previous procfs sample", True,
                ))
            self._previous_cpu = counters
        except (OSError, ValueError, IndexError) as exc:
            errors.append(HardwareCollectionError(
                self.SOURCE_REF, type(exc).__name__, f"CPU sample unavailable: {exc}", True,
            ))

        try:
            memory = self._read_memory()
            total = memory["MemTotal"]
            available = memory.get("MemAvailable")
            if available is None:
                errors.append(HardwareCollectionError(
                    self.SOURCE_REF, "memavailable_unavailable",
                    "MemAvailable is not exposed by this kernel", False,
                ))
            else:
                used = max(0, total - available)
                metrics.extend((
                    HardwareMetric("memory.total", memory_resource, total, HardwareMetricUnit.BYTES, self.SOURCE_REF),
                    HardwareMetric("memory.available", memory_resource, available, HardwareMetricUnit.BYTES, self.SOURCE_REF),
                    HardwareMetric("memory.used", memory_resource, used, HardwareMetricUnit.BYTES, self.SOURCE_REF),
                    HardwareMetric("memory.utilization", memory_resource,
                                   round(used * 100.0 / total, 3) if total else 0.0,
                                   HardwareMetricUnit.PERCENT, self.SOURCE_REF),
                ))
        except (OSError, ValueError, KeyError) as exc:
            errors.append(HardwareCollectionError(
                self.SOURCE_REF, type(exc).__name__, f"Memory sample unavailable: {exc}", True,
            ))

        if metrics and errors:
            status = HardwareCollectionStatus.PARTIAL
        elif metrics:
            status = HardwareCollectionStatus.COMPLETE
        elif errors:
            status = HardwareCollectionStatus.ERROR
        else:
            status = HardwareCollectionStatus.UNAVAILABLE

        sample = HardwareSample(
            sample_id=f"hardware-sample:{uuid.uuid4().hex}",
            host_ref=self.host_ref,
            source_ref=self.SOURCE_REF,
            observed_at=observed_at,
            metrics=tuple(metrics),
            status=status,
            errors=tuple(errors),
        )
        metric_groups = {
            cpu_resource: (HardwareResourceKind.CPU, tuple(item for item in metrics if item.resource_ref == cpu_resource)),
            memory_resource: (HardwareResourceKind.MEMORY, tuple(item for item in metrics if item.resource_ref == memory_resource)),
        }
        cells: list[HardwareCell] = []
        for resource_ref, (kind, resource_metrics) in metric_groups.items():
            cells.append(HardwareCell(
                cell_id=f"hardware-cell:{self.host_ref.removeprefix('host:')}:{kind.value}",
                host_ref=self.host_ref,
                resource_ref=resource_ref,
                resource_kind=kind,
                observed_at=observed_at,
                freshness=HardwareFreshness.FRESH,
                physical=HardwarePhysicalSnapshot(
                    availability=HardwareAvailability.AVAILABLE if resource_metrics else HardwareAvailability.UNKNOWN,
                    metrics=resource_metrics,
                ),
                scheduler=HardwareSchedulerSnapshot(availability=HardwareAvailability.UNKNOWN),
                source_refs=(self.SOURCE_REF,),
            ))
        self._last_sample = sample
        self._last_cells = tuple(cells)
        return self.snapshot()

    def snapshot(self) -> dict[str, object]:
        if self._last_sample is None:
            return {
                "status": "unavailable",
                "metrics": [],
                "cells": [],
                "errors": [{"source": self.SOURCE_REF, "error": "sample_not_yet_collected"}],
            }
        return {
            "sample": self._last_sample.to_dict(),
            "cells": [cell.to_dict() for cell in self._last_cells],
        }

    def to_cell_states(self) -> tuple[CellState, ...]:
        sample = self._last_sample
        if sample is None:
            return ()
        observed_at = sample.observed_at
        states: list[CellState] = []
        for cell in self._last_cells:
            metrics = cell.physical.metrics
            resource_kind = cell.resource_kind.value
            states.append(CellState(
                cell_id=cell.cell_id,
                component_id=f"{self.COMPONENT_ID}:{cell.host_ref.removeprefix('host:')}",
                activity_type=f"hardware.{resource_kind}",
                observed_at=observed_at,
                activity={
                    "collection_status": sample.status.value,
                    "cell_lens": {
                        "component_name": f"Collecteur matériel Linux · {cell.host_ref.removeprefix('host:')}",
                    },
                    "metrics": [metric.to_dict() for metric in metrics],
                    "collection_errors": [error.to_dict() for error in sample.errors],
                },
                load={metric.metric: {"value": metric.value, "unit": metric.unit.value}
                      for metric in metrics},
                capabilities=("hardware.cpu_observation", "hardware.memory_observation"),
                interactions=(
                    {"kind": "host-resource-association", "target": cell.host_ref},
                    {"kind": "hardware-source", "target": self.SOURCE_REF},
                ),
                freshness={"state": cell.freshness.value, "observed_at": observed_at},
                provenance={
                    "source_ref": self.SOURCE_REF,
                    "host_ref": cell.host_ref,
                    "resource_ref": cell.resource_ref,
                    "sample_id": sample.sample_id,
                    "scheduler_capacity_inferred": False,
                    "scheduler_snapshot": cell.scheduler.to_dict(),
                },
                source_class="hardware",
            ))
        return tuple(states)

    async def publish_cell_states(self, event_bus: EventBus) -> None:
        for state in self.to_cell_states():
            await event_bus.publish(Event(
                type=EventType.CELL_MESSAGE,
                source=state.component_id,
                dest="*",
                payload=state,
            ))

    async def start(self, event_bus: EventBus, *, interval_seconds: float = 30.0) -> None:
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        if self._publisher_task is not None and not self._publisher_task.done():
            return
        self._publication_errors = []
        self._publisher_task = asyncio.create_task(
            self._publish_loop(event_bus, interval_seconds),
            name="missipy-linux-hardware-cell-publisher",
        )

    async def stop(self) -> None:
        task = self._publisher_task
        if task is None:
            return
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        self._publisher_task = None

    async def _publish_loop(self, event_bus: EventBus, interval_seconds: float) -> None:
        while True:
            try:
                await asyncio.to_thread(self.collect)
                await self.publish_cell_states(event_bus)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - isolate sampling/publication failures per cycle
                self._publication_errors.append(f"{type(exc).__name__}: {exc}")
            await asyncio.sleep(interval_seconds)

    @property
    def publication_errors(self) -> tuple[str, ...]:
        return tuple(self._publication_errors)

    def _read_cpu_counters(self) -> tuple[int, int]:
        line = (self.proc_root / "stat").read_text(encoding="ascii").splitlines()[0]
        fields = line.split()
        if not fields or fields[0] != "cpu" or len(fields) < 5:
            raise ValueError("invalid aggregate CPU counters")
        values = [int(value) for value in fields[1:]]
        total = sum(values[:8])
        idle = values[3] + (values[4] if len(values) > 4 else 0)
        return total, idle

    def _read_memory(self) -> dict[str, int]:
        values: dict[str, int] = {}
        for line in (self.proc_root / "meminfo").read_text(encoding="ascii").splitlines():
            key, separator, raw = line.partition(":")
            if not separator:
                continue
            fields = raw.split()
            if fields and fields[0].isdigit():
                values[key] = int(fields[0]) * 1024
        if "MemTotal" not in values:
            raise ValueError("MemTotal is missing from procfs")
        return values
