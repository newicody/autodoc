from __future__ import annotations

import asyncio
import json
import math
import time
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final

from contracts.cell import CellState
from contracts.component import Component
from contracts.event import Event, EventType
from contracts.telemetry import (
    KernelProcessSnapshotRequest,
    KernelTelemetryAcknowledgement,
    KernelTelemetrySelectionRequest,
    KernelTelemetryStatusRequest,
)


class KernelTelemetryCapacityError(RuntimeError):
    """Raised rather than evicting retained kernel observations silently."""


@dataclass(frozen=True, slots=True)
class KernelProcessEvent:
    """Validated process lifecycle event decoded from a Linux tracepoint."""

    kind: str
    kernel_timestamp_ns: int
    pid: int
    parent_pid: int | None
    command: str

    def __post_init__(self) -> None:
        if self.kind not in {"fork", "exec", "exit"}:
            raise ValueError(f"unsupported process event kind: {self.kind!r}")
        if self.kernel_timestamp_ns < 0:
            raise ValueError("kernel_timestamp_ns must not be negative")
        if self.pid <= 0:
            raise ValueError("pid must be positive")
        if self.parent_pid is not None and self.parent_pid < 0:
            raise ValueError("parent_pid must not be negative")
        if not isinstance(self.command, str):
            raise TypeError("command must be a string")


@dataclass(frozen=True, slots=True)
class KernelTelemetryRecord:
    """An accumulated kernel event retained for later cellular selection."""

    event_ref: str
    process_ref: str
    event: KernelProcessEvent
    observed_at: str
    captured_monotonic_ns: int
    initial_interest_score: float


class KernelTelemetry(Component):
    """Observe Linux tracepoints and accumulate events as cellular memory.

    Raw tracepoint events and their cellular representations stay in this
    component's bounded Python memory. A targeted selection request retrieves
    a bounded result set; no tracepoint, batch or status is published automatically.
    """

    COMPONENT_ID: Final[str] = "component:kernel-telemetry"
    CELL_ID: Final[str] = "cell:kernel-telemetry"
    SOURCE_REF: Final[str] = "linux:tracepoints:sched_process"
    TRACE_PROGRAM: Final[str] = """
tracepoint:sched:sched_process_fork
{
    printf("fork\\t%llu\\t%d\\t%d\\t%s\\n",
           nsecs, args->child_pid, args->parent_pid, args->child_comm);
}
tracepoint:sched:sched_process_exec
{
    printf("exec\\t%llu\\t%d\\t0\\t%s\\n",
           nsecs, pid, str(args->filename));
}
tracepoint:sched:sched_process_exit
{
    printf("exit\\t%llu\\t%d\\t0\\t%s\\n",
           nsecs, pid, comm);
}
"""
    EVENT_INITIAL_SCORES: Final[dict[str, float]] = {
        "fork": 0.65,
        "exec": 1.0,
        "exit": 0.85,
    }

    name = COMPONENT_ID

    def __init__(
        self,
        *,
        executable: str = "bpftrace",
        event_half_life_seconds: float = 300.0,
        max_history: int = 8192,
    ) -> None:
        if not executable:
            raise ValueError("executable must be a non-empty path")
        if not math.isfinite(event_half_life_seconds) or event_half_life_seconds <= 0:
            raise ValueError("event_half_life_seconds must be finite and positive")
        if isinstance(max_history, bool) or not isinstance(max_history, int) or max_history <= 0:
            raise ValueError("max_history must be a positive integer")
        self.executable = executable
        self.event_half_life_seconds = event_half_life_seconds
        self.max_history = max_history
        self._process: asyncio.subprocess.Process | None = None
        self._stderr_task: asyncio.Task[None] | None = None
        self._status = "created"
        self._errors: list[str] = []
        self._processes: dict[int, dict[str, Any]] = {}
        self._event_history: dict[str, KernelTelemetryRecord] = {}
        self._acknowledged_event_refs: set[str] = set()

    @property
    def status(self) -> str:
        return self._status

    @property
    def errors(self) -> tuple[str, ...]:
        return tuple(self._errors)

    @property
    def retained_event_count(self) -> int:
        return len(self._event_history)

    @staticmethod
    def decode_line(line: str) -> KernelProcessEvent | None:
        """Decode one tab-delimited bpftrace record; ignore unrelated output."""
        fields = line.rstrip("\r\n").split("\t", 4)
        if len(fields) != 5 or fields[0] not in {"fork", "exec", "exit"}:
            return None
        try:
            kind, timestamp, pid, parent_pid, command = fields
            return KernelProcessEvent(
                kind=kind,
                kernel_timestamp_ns=int(timestamp),
                pid=int(pid),
                parent_pid=int(parent_pid) or None,
                command=command,
            )
        except (TypeError, ValueError):
            return None

    async def initialize(self) -> None:
        self._errors.clear()
        try:
            self._process = await asyncio.create_subprocess_exec(
                self.executable,
                "-q",
                "-e",
                self.TRACE_PROGRAM,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except (FileNotFoundError, PermissionError, OSError) as exc:
            self._status = "unavailable"
            self._errors.append(f"{type(exc).__name__}: {exc}")
            return
        self._status = "running"
        self._stderr_task = asyncio.create_task(
            self._read_errors(), name="missipy-kernel-ebpf-stderr-reader"
        )

    async def tick(self) -> AsyncGenerator[Event, Any]:
        # Keep the BPF reader alive, but never publish status or event batches
        # automatically. Retained records are exposed only through explicit
        # KernelTelemetrySelectionRequest messages.
        if False:
            yield self._status_event()
        while True:
            process = self._process
            if process is None or process.stdout is None:
                await asyncio.sleep(30.0)
                continue
            raw_line = await process.stdout.readline()
            if not raw_line:
                return_code = await process.wait()
                self._status = "error" if return_code else "stopped"
                if return_code:
                    self._errors.append(f"bpftrace exited with status {return_code}")
                return
            decoded = self.decode_line(raw_line.decode("utf-8", errors="replace"))
            if decoded is not None:
                self._accumulate_process_event(decoded)

    async def on_cell_message(self, event: Event) -> dict[str, Any]:
        payload = event.payload
        if isinstance(payload, dict):
            kind = payload.get("kind")
            if kind == "kernel.telemetry.status.request":
                payload = KernelTelemetryStatusRequest()
            elif kind == "kernel.process.snapshot.request":
                payload = KernelProcessSnapshotRequest()
            elif kind == "kernel.telemetry.selection.request":
                payload = KernelTelemetrySelectionRequest(
                    limit=payload.get("limit", 100),
                    minimum_interest_score=payload.get("minimum_interest_score", 0.0),
                    pending_only=payload.get("pending_only", True),
                    after_ref=payload.get("after_ref"),
                    since_monotonic_ns=payload.get("since_monotonic_ns"),
                    period_seconds=payload.get("period_seconds"),
                    max_bytes=payload.get("max_bytes", 1_048_576),
                )
        if isinstance(payload, KernelTelemetryStatusRequest):
            return {
                "ok": True,
                "status": self._status,
                "errors": list(self._errors[-8:]),
                "retained_event_count": self.retained_event_count,
                "active_process_count": len(self._processes),
            }
        if isinstance(payload, KernelProcessSnapshotRequest):
            return {"ok": True, "processes": list(self._processes.values())}
        if isinstance(payload, KernelTelemetrySelectionRequest):
            selection = self.select_events(payload)
            return {"ok": "error" not in selection, **selection}
        if isinstance(payload, KernelTelemetryAcknowledgement):
            return {"ok": True, "acknowledged_count": self.acknowledge_events(payload.event_refs)}
        return {"ok": False, "error": "unsupported_request"}

    async def context(self) -> dict[str, Any]:
        observed_at = _utc_now()
        running = self._status == "running"
        availability = (
            "available" if running
            else "unavailable"
            if self._status in {"unavailable", "error", "stopped"}
            else "unknown"
        )
        return {
            "status": self._status,
            "availability": availability,
            "freshness": {
                "state": "fresh" if running else "unknown",
                "observed_at": observed_at,
            },
            "observed_at": observed_at,
            "backend": "bpftrace",
            "observed_events": ("fork", "exec", "exit"),
            "capabilities": (
                "kernel.tracepoint.observe",
                "kernel.process_lifecycle.observe",
            ),
            "interfaces": (
                "kernel.telemetry.status.request",
                "kernel.process.snapshot.request",
                "kernel.telemetry.selection.request",
            ),
            "available_data": (
                (
                    "process.lifecycle.fork",
                    "process.lifecycle.exec",
                    "process.lifecycle.exit",
                    "process.active_snapshot",
                )
                if running
                else ()
            ),
            "tracked_processes": len(self._processes),
            "retained_events": self.retained_event_count,
            "event_history_capacity": self.max_history,
            "event_publication": "explicit_request_only",
            "event_half_life_seconds": self.event_half_life_seconds,
            "process_tracking_scope": "observed_since_attach",
            "errors": tuple(self._errors[-8:]),
        }

    async def finalize(self) -> None:
        process = self._process
        self._process = None
        if process is not None and process.returncode is None:
            try:
                process.terminate()
            except ProcessLookupError:
                pass
            try:
                await asyncio.wait_for(process.wait(), timeout=2.0)
            except TimeoutError:
                process.kill()
                await process.wait()
        task = self._stderr_task
        self._stderr_task = None
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        self._status = "stopped"

    def _track_process(self, event: KernelProcessEvent) -> str:
        current = self._processes.get(event.pid)
        process_ref = (
            str(current["process_ref"]) if current is not None
            else f"process:linux:{event.pid}:{event.kernel_timestamp_ns}"
        )
        if event.kind == "exit":
            self._processes.pop(event.pid, None)
        else:
            if current is None and len(self._processes) >= self.max_history:
                raise KernelTelemetryCapacityError(
                    f"active process store is full ({self.max_history} processes)"
                )
            parent_pid = (
                event.parent_pid
                if event.parent_pid is not None
                else current.get("parent_pid") if current is not None else None
            )
            self._processes[event.pid] = {
                "process_ref": process_ref,
                "pid": event.pid,
                "parent_pid": parent_pid,
                "command": event.command,
                "last_event": event.kind,
                "kernel_timestamp_ns": event.kernel_timestamp_ns,
            }
        return process_ref

    def _accumulate_process_event(self, event: KernelProcessEvent) -> str:
        event_ref = (
            f"kernel-event:linux:{event.pid}:"
            f"{event.kernel_timestamp_ns}:{event.kind}"
        )
        if event_ref in self._event_history:
            return event_ref
        if len(self._event_history) >= self.max_history:
            raise KernelTelemetryCapacityError(
                f"kernel event store is full ({self.max_history} records)"
            )
        process_ref = self._track_process(event)
        self._event_history[event_ref] = KernelTelemetryRecord(
            event_ref=event_ref,
            process_ref=process_ref,
            event=event,
            observed_at=_utc_now(),
            captured_monotonic_ns=time.monotonic_ns(),
            initial_interest_score=self.EVENT_INITIAL_SCORES[event.kind],
        )
        return event_ref

    def _event_score(
        self,
        record: KernelTelemetryRecord,
        *,
        now_monotonic_ns: int | None = None,
    ) -> tuple[float, float]:
        now_ns = time.monotonic_ns() if now_monotonic_ns is None else now_monotonic_ns
        age_seconds = max(0.0, (now_ns - record.captured_monotonic_ns) / 1_000_000_000)
        score = record.initial_interest_score * (
            0.5 ** (age_seconds / self.event_half_life_seconds)
        )
        return score, age_seconds

    def select_events(
        self,
        request: KernelTelemetrySelectionRequest,
        *,
        now_monotonic_ns: int | None = None,
    ) -> dict[str, Any]:
        """Return a bounded, non-destructive selection of retained event cells."""
        now_ns = time.monotonic_ns() if now_monotonic_ns is None else now_monotonic_ns
        records = list(self._event_history.values())
        if request.after_ref is not None:
            refs = [record.event_ref for record in records]
            if request.after_ref in refs:
                records = records[refs.index(request.after_ref) + 1:]
            else:
                records = []
        if request.since_monotonic_ns is not None:
            records = [
                record for record in records
                if record.captured_monotonic_ns >= request.since_monotonic_ns
            ]
        if request.period_seconds is not None:
            cutoff_ns = now_ns - int(request.period_seconds * 1_000_000_000)
            records = [
                record for record in records
                if record.captured_monotonic_ns >= cutoff_ns
            ]
        selected: list[tuple[float, float, KernelTelemetryRecord]] = []
        for record in records:
            if request.pending_only and record.event_ref in self._acknowledged_event_refs:
                continue
            score, age_seconds = self._event_score(record, now_monotonic_ns=now_ns)
            if score >= request.minimum_interest_score:
                selected.append((score, age_seconds, record))
        selected.sort(
            key=lambda item: (item[2].captured_monotonic_ns, item[2].event.kernel_timestamp_ns),
            reverse=True,
        )
        cells: list[dict[str, Any]] = []
        for score, age_seconds, record in selected[:request.limit]:
            cell = self._event_cell(record, score, age_seconds).to_json_dict()
            candidate = {
                "kind": "kernel.process.events",
                "events": [*cells, cell],
            }
            size = len(
                json.dumps(
                    candidate,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
            )
            if size > request.max_bytes:
                if not cells:
                    return {
                        "error": "event_exceeds_selection_byte_budget",
                        "max_bytes": request.max_bytes,
                    }
                break
            cells.append(cell)
        selected_payload = {
            "kind": "kernel.process.events",
            "events": cells,
        }
        return {
            "events": cells,
            "selected_event_count": len(cells),
            "selected_bytes": len(
                json.dumps(
                    selected_payload,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
            ),
            "pending_event_count": sum(
                ref not in self._acknowledged_event_refs for ref in self._event_history
            ),
            "retained_event_count": self.retained_event_count,
            "active_processes": list(self._processes.values()),
        }

    def acknowledge_events(self, event_refs: tuple[str, ...]) -> int:
        """Mark explicitly transmitted events without deleting retained records."""
        retained = set(self._event_history)
        accepted = {ref for ref in event_refs if ref in retained}
        before = len(self._acknowledged_event_refs)
        self._acknowledged_event_refs.update(accepted)
        return len(self._acknowledged_event_refs) - before

    @staticmethod
    def _process_event_batch(events: list[dict[str, Any]]) -> Event:
        return Event(
            type=EventType.CELL_MESSAGE,
            source=KernelTelemetry.COMPONENT_ID,
            dest="*",
            payload={"kind": "kernel.process.events", "events": tuple(events)},
        )

    def _event_cell(
        self,
        record: KernelTelemetryRecord,
        score: float,
        age_seconds: float,
    ) -> CellState:
        event = record.event
        observed_at = record.observed_at
        return CellState(
            cell_id=f"cell:linux-process-event:{record.event_ref}",
            component_id=self.COMPONENT_ID,
            activity_type="process.event",
            observed_at=observed_at,
            activity={
                "event_ref": record.event_ref,
                "event": event.kind,
                "lifecycle_state": "completed" if event.kind == "exit" else "observed",
                "process_ref": record.process_ref,
                "pid": event.pid,
                "parent_pid": event.parent_pid,
                "command": event.command,
                "kernel_timestamp_ns": event.kernel_timestamp_ns,
                "captured_monotonic_ns": record.captured_monotonic_ns,
                "interest_score": round(score, 6),
                "initial_interest_score": record.initial_interest_score,
                "age_seconds": round(age_seconds, 3),
                "cell_lens": {
                    "component_name": (
                        f"Événement processus · {event.kind} · "
                        f"{event.command or event.pid}"
                    ),
                },
            },
            load={},
            capabilities=("kernel.process_lifecycle.observe",),
            interactions=(
                {"kind": "kernel-process-event", "target": record.process_ref},
            ),
            freshness={
                "status": (
                    "fresh" if age_seconds < self.event_half_life_seconds else "stale"
                ),
                "observed_at": observed_at,
                "age_seconds": round(age_seconds, 3),
                "interest_score": round(score, 6),
            },
            provenance={
                "source_ref": self.SOURCE_REF,
                "publisher_ref": self.COMPONENT_ID,
                "event_ref": record.event_ref,
                "process_ref": record.process_ref,
                "transport": "bpftrace",
                "tracepoint": f"sched:sched_process_{event.kind}",
                "observation_only": True,
                "process_control": False,
            },
            source_class="process",
        )

    def _status_event(self) -> Event:
        observed_at = _utc_now()
        state = CellState(
            cell_id=self.CELL_ID,
            component_id=self.COMPONENT_ID,
            activity_type="kernel.ebpf_gateway",
            observed_at=observed_at,
            activity={
                "status": self._status,
                "backend": "bpftrace",
                "events": ("fork", "exec", "exit"),
                "process_tracking_scope": "observed_since_attach",
                "retained_event_count": self.retained_event_count,
                "event_history_capacity": self.max_history,
                "event_half_life_seconds": self.event_half_life_seconds,
                "errors": tuple(self._errors[-8:]),
                "cell_lens": {"component_name": "KernelTelemetry · passerelle eBPF"},
            },
            load={},
            capabilities=("kernel.tracepoint.observe",),
            freshness={"status": "fresh", "observed_at": observed_at},
            provenance={
                "source_ref": self.SOURCE_REF,
                "observation_only": True,
                "process_control": False,
            },
            source_class="kernel",
        )
        return Event(
            type=EventType.CELL_MESSAGE,
            source=self.COMPONENT_ID,
            dest="*",
            payload=state,
        )

    async def _read_errors(self) -> None:
        process = self._process
        if process is None or process.stderr is None:
            return
        while line := await process.stderr.readline():
            message = line.decode("utf-8", errors="replace").strip()
            if message:
                self._errors.append(message[:1000])
                if len(self._errors) > 32:
                    del self._errors[:-32]


def _utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")
