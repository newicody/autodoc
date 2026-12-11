from __future__ import annotations

import asyncio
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
    KernelTelemetrySelectionRequest,
    KernelTelemetryStatusRequest,
)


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

    Raw tracepoint events stay inside this component. Selected cellular
    observations are returned only when another component requests them;
    individual kernel events are never forwarded to Scheduler.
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
        if event_half_life_seconds <= 0:
            raise ValueError("event_half_life_seconds must be positive")
        if max_history <= 0:
            raise ValueError("max_history must be positive")
        self.executable = executable
        self.event_half_life_seconds = event_half_life_seconds
        self.max_history = max_history
        self._process: asyncio.subprocess.Process | None = None
        self._stderr_task: asyncio.Task[None] | None = None
        self._status = "created"
        self._errors: list[str] = []
        self._processes: dict[int, dict[str, Any]] = {}
        self._event_history: dict[str, KernelTelemetryRecord] = {}
        self._python_observations: list[dict[str, Any]] = []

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
        # Publish component availability once. Tracepoint events are accumulated
        # locally and do not enter Scheduler's queue one by one.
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
                yield self._status_event()
                return
            decoded = self.decode_line(raw_line.decode("utf-8", errors="replace"))
            if decoded is not None:
                self._accumulate_process_event(decoded)

    async def on_cell_message(self, event: Event) -> dict[str, Any]:
        payload = event.payload
        if isinstance(payload, dict) and payload.get("kind") == "python.execution.observations":
            observations = payload.get("observations", ())
            accepted = 0
            if isinstance(observations, (tuple, list)):
                accepted = self._accumulate_python_observations(observations)
            return {"ok": True, "accepted": accepted}
        if isinstance(payload, KernelTelemetryStatusRequest):
            return {
                "ok": True,
                "status": self._status,
                "errors": list(self._errors[-8:]),
                "retained_event_count": self.retained_event_count,
                "python_observation_count": len(self._python_observations),
                "active_process_count": len(self._processes),
            }
        if isinstance(payload, KernelProcessSnapshotRequest):
            return {"ok": True, "processes": list(self._processes.values())}
        if isinstance(payload, KernelTelemetrySelectionRequest):
            return {"ok": True, **self.select_events(payload)}
        return {"ok": False, "error": "unsupported_request"}

    async def context(self) -> dict[str, Any]:
        return {
            "status": self._status,
            "backend": "bpftrace",
            "observed_events": ("fork", "exec", "exit"),
            "tracked_processes": len(self._processes),
            "retained_events": self.retained_event_count,
            "python_observations": len(self._python_observations),
            "event_history_capacity": self.max_history,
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
        process_ref = self._track_process(event)
        event_ref = (
            f"kernel-event:linux:{event.pid}:"
            f"{event.kernel_timestamp_ns}:{event.kind}"
        )
        self._event_history[event_ref] = KernelTelemetryRecord(
            event_ref=event_ref,
            process_ref=process_ref,
            event=event,
            observed_at=_utc_now(),
            captured_monotonic_ns=time.monotonic_ns(),
            initial_interest_score=self.EVENT_INITIAL_SCORES[event.kind],
        )
        while len(self._event_history) > self.max_history:
            self._event_history.pop(next(iter(self._event_history)))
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
        """Return the highest-scoring retained event cells for an artefact."""
        selected: list[tuple[float, float, KernelTelemetryRecord]] = []
        for record in self._event_history.values():
            score, age_seconds = self._event_score(
                record, now_monotonic_ns=now_monotonic_ns
            )
            if score >= request.minimum_interest_score:
                selected.append((score, age_seconds, record))
        selected.sort(
            key=lambda item: (item[0], item[2].event.kernel_timestamp_ns),
            reverse=True,
        )
        cells = [
            self._event_cell(record, score, age_seconds).to_json_dict()
            for score, age_seconds, record in selected[:request.limit]
        ]
        python_events = self._select_python_events(request)
        return {
            "events": cells,
            "selected_event_count": len(cells),
            "selected_python_event_count": len(python_events),
            "retained_event_count": self.retained_event_count,
            "active_processes": list(self._processes.values()),
            "python_events": python_events,
        }

    def _accumulate_python_observations(self, observations: Any) -> int:
        accepted = 0
        for observation in observations:
            if not isinstance(observation, dict):
                continue
            required = ("observation_ref", "kind", "component_ref", "execution_ref")
            if any(not isinstance(observation.get(key), str) for key in required):
                continue
            observed_at_ns = observation.get("observed_at_ns")
            if isinstance(observed_at_ns, bool) or not isinstance(observed_at_ns, int):
                continue
            record = dict(observation)
            record["captured_monotonic_ns"] = time.monotonic_ns()
            record["captured_at"] = _utc_now()
            self._python_observations.append(record)
            accepted += 1
        if len(self._python_observations) > self.max_history:
            del self._python_observations[:-self.max_history]
        return accepted

    def _select_python_events(
        self,
        request: KernelTelemetrySelectionRequest,
    ) -> list[dict[str, Any]]:
        now_ns = time.monotonic_ns()
        selected: list[tuple[float, dict[str, Any]]] = []
        for record in self._python_observations:
            age = max(0.0, (now_ns - record["captured_monotonic_ns"]) / 1_000_000_000)
            score = 0.9 * (0.5 ** (age / self.event_half_life_seconds))
            if score >= request.minimum_interest_score:
                selected.append((score, record))
        selected.sort(key=lambda item: (item[0], item[1]["observed_at_ns"]), reverse=True)
        cells: list[dict[str, Any]] = []
        for score, record in selected[:request.limit]:
            age = max(0.0, (now_ns - record["captured_monotonic_ns"]) / 1_000_000_000)
            interactions = [
                {
                    "kind": "creates" if record["kind"] == "object.create" else "python-execution",
                    "target": record.get("object_ref") or record["execution_ref"],
                }
            ]
            if record.get("parent_execution_ref"):
                interactions.append(
                    {"kind": "nested-in-execution", "target": record["parent_execution_ref"]}
                )
            cells.append(
                CellState(
                    cell_id=f"cell:python-execution:{record['observation_ref']}",
                    component_id=record["component_ref"],
                    activity_type="python.execution",
                    observed_at=record["captured_at"],
                    activity={
                        "observation_ref": record["observation_ref"],
                        "event": record["kind"],
                        "execution_ref": record["execution_ref"],
                        "parent_execution_ref": record.get("parent_execution_ref"),
                        "function_ref": record.get("function_ref"),
                        "object_ref": record.get("object_ref"),
                        "attribute": record.get("attribute"),
                        "outcome": record.get("outcome"),
                        "duration_ns": record.get("duration_ns", 0),
                        "interest_score": round(score, 6),
                        "age_seconds": round(age, 3),
                    },
                    load={},
                    capabilities=("python.execution.observe",),
                    interactions=tuple(interactions),
                    freshness={
                        "status": "fresh" if age < self.event_half_life_seconds else "stale",
                        "age_seconds": round(age, 3),
                        "interest_score": round(score, 6),
                    },
                    provenance={
                        "source_ref": "python:component-proxy-native-hooks",
                        "publisher_ref": self.COMPONENT_ID,
                        "observation_ref": record["observation_ref"],
                        "component_ref": record["component_ref"],
                    },
                    source_class="python",
                ).to_json_dict()
            )
        return cells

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
