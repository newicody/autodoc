from __future__ import annotations

import asyncio
import json
import os
import socket
import time
import uuid
from collections import deque
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from contracts.cell import CellState
from contracts.component import Component
from contracts.event import Event, EventType
from contracts.hardware import (
    HardwareAcknowledgement,
    HardwareAvailability,
    HardwareCell,
    HardwareCollectionError,
    HardwareCollectionStatus,
    HardwareFreshness,
    HardwareHistoryRequest,
    HardwareMetric,
    HardwareMetricsRequest,
    HardwareMetricUnit,
    HardwarePhysicalSnapshot,
    HardwareReleaseRequest,
    HardwareResourceKind,
    HardwareSample,
    HardwareSchedulerSnapshot,
    HardwareSnapshotRequest,
)


class HardwareStoreCapacityError(RuntimeError):
    """Raised rather than evicting retained hardware samples silently."""


class LinuxHardwareCollector(Component):
    """Composant de mesure physique Linux, indépendant de KernelTelemetry.

    Les mesures matérielles non fournies par les événements eBPF sont lues ici
    via sysconf et sysfs. Aucune lecture de /proc ni publication automatique :
    les échantillons et cellules restent en mémoire et sont récupérés sur demande.
    """

    COMPONENT_ID = "component:linux-hardware-collector"
    SOURCE_REF = "hardware-source:linux-sysfs-sysconf-v1"
    name = COMPONENT_ID

    def __init__(
        self,
        *,
        sys_root: Path = Path("/sys"),
        interval_seconds: float = 30.0,
        max_history: int = 4096,
    ) -> None:
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        if isinstance(max_history, bool) or not isinstance(max_history, int) or max_history <= 0:
            raise ValueError("max_history must be a positive integer")
        self.sys_root = Path(sys_root)
        self.interval_seconds = interval_seconds
        self.max_history = max_history
        self._history: deque[tuple[int, HardwareSample, tuple[HardwareCell, ...]]] = deque()
        self._acknowledged_sample_ids: set[str] = set()
        host = socket.gethostname() or "unknown-host"
        slug = "".join(
            char.lower() if char.isalnum() or char in "_.-" else "-"
            for char in host
        ).strip("-.")
        self.host_ref = f"host:{slug or 'unknown'}"
        self._last_sample: HardwareSample | None = None
        self._last_cells: tuple[HardwareCell, ...] = ()
        self._last_errors: tuple[str, ...] = ()

    async def initialize(self) -> None:
        # Validate that at least one standard hardware query is available.
        try:
            os.sysconf("SC_PHYS_PAGES")
            os.sysconf("SC_PAGE_SIZE")
        except (ValueError, OSError) as exc:
            self._last_errors = (f"{type(exc).__name__}: {exc}",)

    async def tick(self) -> AsyncGenerator[Event, Any]:
        # Sampling updates local Python memory only; publication is request-driven.
        if False:
            yield Event(EventType.TICK, source=self.COMPONENT_ID)
        while True:
            self.collect()
            await asyncio.sleep(self.interval_seconds)

    async def context(self) -> dict[str, Any]:
        sample = self._last_sample
        return {
            "host_ref": self.host_ref,
            "source_ref": self.SOURCE_REF,
            "interval_seconds": self.interval_seconds,
            "sample_status": sample.status.value if sample else "not_collected",
            "latest_sample": sample.to_dict() if sample else None,
            "metric_count": len(sample.metrics) if sample else 0,
            "resource_cells": len(self._last_cells),
            "retained_samples": len(self._history),
            "pending_samples": len(self._history) - len(self._acknowledged_sample_ids),
            "history_capacity": self.max_history,
            "errors": self._last_errors,
        }

    async def on_cell_message(self, event: Event) -> dict[str, Any]:
        payload = event.payload
        if isinstance(payload, dict):
            kind = payload.get("kind")
            if kind == "hardware.snapshot.request":
                payload = HardwareSnapshotRequest()
            elif kind == "hardware.metrics.request":
                payload = HardwareMetricsRequest()
            elif kind == "hardware.history.request":
                payload = HardwareHistoryRequest(
                    limit=payload.get("limit", 100),
                    pending_only=payload.get("pending_only", True),
                    after_sample_id=payload.get("after_sample_id"),
                    period_seconds=payload.get("period_seconds"),
                    order=payload.get("order", "newest"),
                    max_bytes=payload.get("max_bytes", 1_048_576),
                )
        if isinstance(payload, HardwareSnapshotRequest):
            return {
                "ok": self._last_sample is not None,
                "snapshot": self.snapshot(),
            }
        if isinstance(payload, HardwareMetricsRequest):
            sample = self._last_sample
            return {
                "ok": sample is not None,
                "metrics": [metric.to_dict() for metric in sample.metrics] if sample else [],
                "observed_at": sample.observed_at if sample else None,
            }
        if isinstance(payload, HardwareHistoryRequest):
            request = payload
            records = list(self._history)
            if request.after_sample_id is not None:
                sample_ids = [sample.sample_id for _, sample, _ in records]
                if request.after_sample_id not in sample_ids:
                    records = []
                else:
                    records = records[sample_ids.index(request.after_sample_id) + 1:]
            if request.period_seconds is not None:
                cutoff_ns = time.monotonic_ns() - int(request.period_seconds * 1_000_000_000)
                records = [item for item in records if item[0] >= cutoff_ns]
            if request.pending_only:
                records = [
                    item for item in records
                    if item[1].sample_id not in self._acknowledged_sample_ids
                ]
            if request.order == "newest":
                records.reverse()
            selected: list[tuple[int, HardwareSample, tuple[HardwareCell, ...]]] = []
            samples: list[dict[str, Any]] = []
            cells_payload: list[tuple[dict[str, Any], ...]] = []
            for item in records[:request.limit]:
                sample_mapping = item[1].to_dict()
                cell_mappings = tuple(cell.to_dict() for cell in item[2])
                candidate_samples = [*samples, sample_mapping]
                candidate_cells = [*cells_payload, cell_mappings]
                size = len(json.dumps(
                    {"samples": candidate_samples, "cells": candidate_cells},
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8"))
                if size > request.max_bytes:
                    if not selected:
                        return {
                            "ok": False,
                            "error": "hardware_sample_exceeds_selection_byte_budget",
                            "max_bytes": request.max_bytes,
                        }
                    break
                selected.append(item)
                samples.append(sample_mapping)
                cells_payload.append(cell_mappings)
            return {
                "ok": True,
                "samples": tuple(samples),
                "cells": tuple(cells_payload),
                "selected_count": len(selected),
                "selected_bytes": len(json.dumps(
                    {"samples": samples, "cells": cells_payload},
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")),
                "pending_count": len(self._history) - len(self._acknowledged_sample_ids),
                "retained_count": len(self._history),
            }
        if isinstance(event.payload, HardwareAcknowledgement):
            retained = {sample.sample_id for _, sample, _ in self._history}
            accepted = set(event.payload.sample_ids).intersection(retained)
            before = len(self._acknowledged_sample_ids)
            self._acknowledged_sample_ids.update(accepted)
            return {
                "ok": True,
                "acknowledged_count": len(self._acknowledged_sample_ids) - before,
                "pending_count": len(self._history) - len(self._acknowledged_sample_ids),
            }
        if isinstance(event.payload, HardwareReleaseRequest):
            retained = {sample.sample_id for _, sample, _ in self._history}
            requested = set(event.payload.sample_ids)
            if not requested.issubset(retained) or not requested.issubset(
                self._acknowledged_sample_ids
            ):
                return {
                    "ok": False,
                    "error": "hardware_samples_not_acknowledged",
                    "released_count": 0,
                    "pending_count": len(self._history) - len(self._acknowledged_sample_ids),
                    "retained_count": len(self._history),
                }
            self._history = deque(
                item for item in self._history if item[1].sample_id not in requested
            )
            self._acknowledged_sample_ids.difference_update(requested)
            return {
                "ok": True,
                "released_count": len(requested),
                "pending_count": len(self._history) - len(self._acknowledged_sample_ids),
                "retained_count": len(self._history),
            }
        return {"ok": False, "error": "unsupported_request"}

    def collect(self) -> dict[str, object]:
        observed_at = _utc_now()
        host_slug = self.host_ref.removeprefix("host:")
        cpu_ref = f"resource:{host_slug}:cpu"
        memory_ref = f"resource:{host_slug}:memory"
        metrics: list[HardwareMetric] = []
        errors: list[HardwareCollectionError] = []

        try:
            logical_cpus = os.cpu_count()
            if logical_cpus is not None:
                metrics.append(HardwareMetric(
                    "cpu.logical_count", cpu_ref, logical_cpus,
                    HardwareMetricUnit.COUNT, self.SOURCE_REF,
                ))
            load_averages = os.getloadavg()
            for period, value in zip(("1m", "5m", "15m"), load_averages, strict=True):
                metrics.append(HardwareMetric(
                    f"cpu.load_{period}", cpu_ref, round(value, 3),
                    HardwareMetricUnit.LOAD, self.SOURCE_REF,
                ))
            frequency_path = (
                self.sys_root
                / "devices/system/cpu/cpu0/cpufreq/scaling_cur_freq"
            )
            if frequency_path.is_file():
                frequency_khz = int(frequency_path.read_text(encoding="ascii").strip())
                metrics.append(HardwareMetric(
                    "cpu.frequency_hz", cpu_ref, frequency_khz * 1000,
                    HardwareMetricUnit.HERTZ, self.SOURCE_REF,
                ))
        except (OSError, ValueError) as exc:
            errors.append(HardwareCollectionError(
                self.SOURCE_REF, type(exc).__name__, f"CPU measurement unavailable: {exc}", True,
            ))

        try:
            page_size = int(os.sysconf("SC_PAGE_SIZE"))
            total_pages = int(os.sysconf("SC_PHYS_PAGES"))
            available_pages = int(os.sysconf("SC_AVPHYS_PAGES"))
            total_bytes = total_pages * page_size
            free_bytes = min(total_bytes, available_pages * page_size)
            used_estimate = total_bytes - free_bytes
            metrics.extend((
                HardwareMetric("memory.total", memory_ref, total_bytes, HardwareMetricUnit.BYTES, self.SOURCE_REF),
                HardwareMetric("memory.free", memory_ref, free_bytes, HardwareMetricUnit.BYTES, self.SOURCE_REF),
                HardwareMetric("memory.used_estimate", memory_ref, used_estimate, HardwareMetricUnit.BYTES, self.SOURCE_REF),
                HardwareMetric(
                    "memory.utilization_estimate", memory_ref,
                    round(used_estimate * 100.0 / total_bytes, 3) if total_bytes else 0.0,
                    HardwareMetricUnit.PERCENT, self.SOURCE_REF,
                ),
            ))
        except (ValueError, OSError) as exc:
            errors.append(HardwareCollectionError(
                self.SOURCE_REF, type(exc).__name__, f"Memory measurement unavailable: {exc}", True,
            ))

        for temperature_path in sorted((self.sys_root / "class/thermal").glob("thermal_zone*/temp")):
            try:
                raw = int(temperature_path.read_text(encoding="ascii").strip())
                value = raw / 1000.0
                zone = temperature_path.parent.name.replace("thermal_zone", "")
                metrics.append(HardwareMetric(
                    f"temperature.zone_{zone}", f"resource:{host_slug}:thermal",
                    value, HardwareMetricUnit.CELSIUS, self.SOURCE_REF,
                ))
            except (OSError, ValueError):
                continue

        status = (
            HardwareCollectionStatus.PARTIAL if metrics and errors
            else HardwareCollectionStatus.COMPLETE if metrics
            else HardwareCollectionStatus.ERROR
        )
        sample = HardwareSample(
            sample_id=f"hardware-sample:{uuid.uuid4().hex}",
            host_ref=self.host_ref,
            source_ref=self.SOURCE_REF,
            observed_at=observed_at,
            metrics=tuple(metrics),
            status=status,
            errors=tuple(errors) if errors else (
                () if metrics else (HardwareCollectionError(
                    self.SOURCE_REF, "no_hardware_metrics",
                    "No hardware metric could be collected", True,
                ),)
            ),
        )
        groups = (
            (cpu_ref, HardwareResourceKind.CPU),
            (memory_ref, HardwareResourceKind.MEMORY),
            (f"resource:{host_slug}:thermal", HardwareResourceKind.HOST),
        )
        cells: list[HardwareCell] = []
        for resource_ref, kind in groups:
            resource_metrics = tuple(item for item in metrics if item.resource_ref == resource_ref)
            if not resource_metrics:
                continue
            cells.append(HardwareCell(
                cell_id=f"hardware-cell:{host_slug}:{kind.value}",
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
        if len(self._history) >= self.max_history:
            raise HardwareStoreCapacityError(
                f"hardware sample store is full ({self.max_history} samples)"
            )
        retained_cells = tuple(cells)
        self._history.append((time.monotonic_ns(), sample, retained_cells))
        self._last_sample = sample
        self._last_cells = retained_cells
        self._last_errors = tuple(error.message for error in sample.errors)
        return self.snapshot()

    def snapshot(self) -> dict[str, object]:
        if self._last_sample is None:
            return {"status": "unavailable", "metrics": [], "cells": []}
        return {
            "sample": self._last_sample.to_dict(),
            "cells": [cell.to_dict() for cell in self._last_cells],
        }

    def to_cell_states(self) -> tuple[CellState, ...]:
        sample = self._last_sample
        if sample is None:
            return ()
        states: list[CellState] = []
        for cell in self._last_cells:
            metrics = cell.physical.metrics
            resource_label = cell.resource_ref.rsplit(":", 1)[-1]
            states.append(CellState(
                cell_id=cell.cell_id,
                component_id=self.COMPONENT_ID,
                activity_type=f"hardware.{resource_label}",
                observed_at=sample.observed_at,
                activity={
                    "collection_status": sample.status.value,
                    "cell_lens": {"component_name": f"Ressource matérielle · {resource_label}"},
                    "metrics": [metric.to_dict() for metric in metrics],
                    "collection_errors": [error.to_dict() for error in sample.errors],
                },
                load={
                    metric.metric: {"value": metric.value, "unit": metric.unit.value}
                    for metric in metrics
                },
                capabilities=(
                    "hardware.observe",
                    "hardware.cpu_observation",
                    "hardware.memory_observation",
                ),
                interactions=(
                    {"kind": "hardware-resource-publisher", "target": self.COMPONENT_ID},
                    {"kind": "host-resource-association", "target": cell.host_ref},
                    {"kind": "hardware-source", "target": self.SOURCE_REF},
                ),
                freshness={"state": cell.freshness.value, "observed_at": sample.observed_at},
                provenance={
                    "source_ref": self.SOURCE_REF,
                    "publisher_ref": self.COMPONENT_ID,
                    "host_ref": self.host_ref,
                    "resource_ref": cell.resource_ref,
                    "sample_id": sample.sample_id,
                    "scheduler_capacity_inferred": False,
                    "scheduler_snapshot": cell.scheduler.to_dict(),
                    "measurement_backend": "sysconf+sysfs",
                },
                source_class="hardware",
            ))
        return tuple(states)


def _utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")
