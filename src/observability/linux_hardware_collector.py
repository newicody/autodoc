"""Linux hardware sampling through procfs; no privileged or optional dependency."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import os
import re
import socket
import uuid

from contracts.hardware import (
    HardwareAvailability, HardwareCell, HardwareCollectionError,
    HardwareCollectionStatus, HardwareFreshness, HardwareMetric,
    HardwareMetricUnit, HardwarePhysicalSnapshot, HardwareResourceKind,
    HardwareSample, HardwareSchedulerSnapshot,
)


class LinuxHardwareCollector:
    """Collect host CPU and memory observations without inferring Scheduler capacity."""

    SOURCE_REF = "hardware-source:linux-procfs-v1"

    def __init__(self, proc_root: Path = Path("/proc")) -> None:
        self.proc_root = Path(proc_root)
        self._previous_cpu: tuple[int, int] | None = None
        hostname = socket.gethostname() or "unknown-host"
        slug = re.sub(r"[^a-zA-Z0-9_.-]+", "-", hostname).strip("-.").lower() or "unknown"
        self.host_ref = f"host:{slug}"

    def collect(self) -> dict[str, object]:
        observed_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        metrics: list[HardwareMetric] = []
        errors: list[HardwareCollectionError] = []
        cpu_resource = "resource:host-cpu"
        memory_resource = "resource:host-memory"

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
                    HardwareMetric("memory.total", memory_resource, total,
                                   HardwareMetricUnit.BYTES, self.SOURCE_REF),
                    HardwareMetric("memory.available", memory_resource, available,
                                   HardwareMetricUnit.BYTES, self.SOURCE_REF),
                    HardwareMetric("memory.used", memory_resource, used,
                                   HardwareMetricUnit.BYTES, self.SOURCE_REF),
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
        cells = []
        for resource_ref, (kind, resource_metrics) in metric_groups.items():
            cells.append(HardwareCell(
                cell_id=f"hardware-cell:{uuid.uuid4().hex}",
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
            ).to_dict())
        return {"sample": sample.to_dict(), "cells": cells}

    def _read_cpu_counters(self) -> tuple[int, int]:
        line = (self.proc_root / "stat").read_text(encoding="ascii").splitlines()[0]
        fields = line.split()
        if not fields or fields[0] != "cpu" or len(fields) < 5:
            raise ValueError("invalid aggregate CPU counters")
        values = [int(value) for value in fields[1:]]
        total = sum(values)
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
