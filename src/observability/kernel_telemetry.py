from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final

from contracts.cell import CellState
from contracts.component import Component
from contracts.event import Event, EventType
from contracts.telemetry import (
    KernelProcessSnapshotRequest,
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


class KernelTelemetry(Component):
    """MissiPy component using eBPF/bpftrace to observe Linux kernel events.

    All publications are yielded to ComponentProxy and admitted by Scheduler.
    The component never controls processes and never accesses procfs.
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

    name = COMPONENT_ID

    def __init__(self, *, executable: str = "bpftrace") -> None:
        if not executable:
            raise ValueError("executable must be a non-empty path")
        self.executable = executable
        self._process: asyncio.subprocess.Process | None = None
        self._stderr_task: asyncio.Task[None] | None = None
        self._status = "created"
        self._errors: list[str] = []
        self._processes: dict[int, dict[str, Any]] = {}

    @property
    def status(self) -> str:
        return self._status

    @property
    def errors(self) -> tuple[str, ...]:
        return tuple(self._errors)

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
                process_ref = self._track_process(decoded)
                yield self._process_event(decoded, process_ref)

    async def on_cell_message(self, event: Event) -> dict[str, Any]:
        payload = event.payload
        if isinstance(payload, KernelTelemetryStatusRequest):
            return {"ok": True, "status": self._status, "errors": list(self._errors[-8:])}
        if isinstance(payload, KernelProcessSnapshotRequest):
            return {"ok": True, "processes": list(self._processes.values())}
        return {"ok": False, "error": "unsupported_request"}

    async def context(self) -> dict[str, Any]:
        return {
            "status": self._status,
            "backend": "bpftrace",
            "observed_events": ("fork", "exec", "exit"),
            "tracked_processes": len(self._processes),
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

    def _process_event(
        self,
        process_event: KernelProcessEvent,
        process_ref: str,
    ) -> Event:
        observed_at = _utc_now()
        state = CellState(
            cell_id=(
                f"cell:linux-process-event:{process_event.pid}:"
                f"{process_event.kernel_timestamp_ns}:{process_event.kind}"
            ),
            component_id=self.COMPONENT_ID,
            activity_type="process",
            observed_at=observed_at,
            activity={
                "event": process_event.kind,
                "name": process_event.command,
                "process_ref": process_ref,
                "pid": process_event.pid,
                "parent_pid": process_event.parent_pid,
                "command": process_event.command,
                "kernel_timestamp_ns": process_event.kernel_timestamp_ns,
                "cell_lens": {
                    "component_name": (
                        f"Processus Linux · {process_event.command or process_event.pid}"
                    )
                },
            },
            load={},
            capabilities=("kernel.process_lifecycle.observe",),
            interactions=(
                {"kind": "kernel-process-publisher", "target": self.COMPONENT_ID},
            ),
            freshness={"status": "fresh", "observed_at": observed_at},
            provenance={
                "source_ref": self.SOURCE_REF,
                "publisher_ref": self.COMPONENT_ID,
                "process_ref": process_ref,
                "transport": "bpftrace",
                "tracepoint": f"sched:sched_process_{process_event.kind}",
                "observation_only": True,
                "process_control": False,
            },
            source_class="process",
        )
        return Event(
            type=EventType.CELL_MESSAGE,
            source=self.COMPONENT_ID,
            dest="*",
            payload=state,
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
        try:
            while line := await process.stderr.readline():
                message = line.decode("utf-8", errors="replace").strip()
                if message:
                    self._errors.append(message[:1000])
                    if len(self._errors) > 32:
                        del self._errors[:-32]
        except asyncio.CancelledError:
            raise


def _utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")
