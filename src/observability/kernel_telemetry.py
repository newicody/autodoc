from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Final

from contracts.cell import CellState
from contracts.event import Event, EventType
from kernel.event_bus import EventBus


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


class KernelTelemetry:
    """eBPF/bpftrace gateway from Linux process tracepoints to the EventBus.

    The component observes process lifecycle only. It never signals, starts,
    stops, or otherwise controls a process. CPU and memory sampling remain the
    responsibility of LinuxHardwareCollector.
    """

    COMPONENT_ID: Final[str] = "component:kernel-telemetry"
    CELL_ID: Final[str] = "cell:kernel-telemetry"
    SOURCE_REF: Final[str] = "linux:tracepoints:sched_process"
    TRACE_PROGRAM: Final[str] = """
tracepoint:sched:sched_process_fork
{
    printf("fork\\t%llu\\t%d\\t%d\\t%s\\n",
           nsecs, args->parent_pid, args->child_pid, args->child_comm);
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

    def __init__(self, *, executable: str = "bpftrace") -> None:
        if not executable:
            raise ValueError("executable must be a non-empty path")
        self.executable = executable
        self._process: asyncio.subprocess.Process | None = None
        self._reader_task: asyncio.Task[None] | None = None
        self._stderr_task: asyncio.Task[None] | None = None
        self._event_bus: EventBus | None = None
        self._status = "stopped"
        self._errors: list[str] = []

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

    async def start(self, event_bus: EventBus, *, interval_seconds: float = 30.0) -> None:
        """Attach the configured tracepoints without blocking the Scheduler."""
        del interval_seconds  # eBPF is event-driven; it has no sampling interval.
        if self._reader_task is not None and not self._reader_task.done():
            return
        self._event_bus = event_bus
        self._errors = []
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
            await self._publish_status(event_bus, "unavailable")
            return

        self._status = "running"
        await self._publish_status(event_bus, "running")
        self._reader_task = asyncio.create_task(
            self._read_events(),
            name="missipy-kernel-ebpf-event-reader",
        )
        self._stderr_task = asyncio.create_task(
            self._read_errors(),
            name="missipy-kernel-ebpf-stderr-reader",
        )

    async def stop(self) -> None:
        process = self._process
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
        for task in (self._reader_task, self._stderr_task):
            if task is not None and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        self._reader_task = None
        self._stderr_task = None
        self._process = None
        if self._status != "unavailable":
            self._status = "stopped"
        if self._event_bus is not None:
            await self._publish_status(self._event_bus, self._status)

    async def _read_events(self) -> None:
        process = self._process
        event_bus = self._event_bus
        if process is None or process.stdout is None or event_bus is None:
            return
        try:
            async for raw_line in process.stdout:
                decoded = self.decode_line(raw_line.decode("utf-8", errors="replace"))
                if decoded is not None:
                    await self._publish_process_event(event_bus, decoded)
            return_code = await process.wait()
            if return_code and self._status == "running":
                self._status = "error"
                self._errors.append(f"bpftrace exited with status {return_code}")
                await self._publish_status(event_bus, "error")
        except asyncio.CancelledError:
            raise
        except (OSError, RuntimeError) as exc:
            self._status = "error"
            self._errors.append(f"{type(exc).__name__}: {exc}")
            await self._publish_status(event_bus, "error")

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

    async def _publish_process_event(
        self,
        event_bus: EventBus,
        process_event: KernelProcessEvent,
    ) -> None:
        observed_at = _utc_now()
        state = CellState(
            cell_id=(
                f"cell:linux-process-event:{process_event.pid}:"
                f"{process_event.kernel_timestamp_ns}:{process_event.kind}"
            ),
            component_id=self.COMPONENT_ID,
            activity_type="kernel.process",
            observed_at=observed_at,
            activity={
                "event": process_event.kind,
                "pid": process_event.pid,
                "parent_pid": process_event.parent_pid,
                "command": process_event.command,
                "kernel_timestamp_ns": process_event.kernel_timestamp_ns,
                "cell_lens": {"component_name": "Passerelle eBPF du noyau Linux"},
            },
            load={},
            capabilities=("kernel.process_lifecycle.observe",),
            freshness={"status": "fresh", "observed_at": observed_at},
            provenance={
                "source_ref": self.SOURCE_REF,
                "transport": "bpftrace",
                "tracepoint": f"sched:sched_process_{process_event.kind}",
                "observation_only": True,
                "process_control": False,
            },
            source_class="kernel",
        )
        await event_bus.publish(Event(
            type=EventType.CELL_MESSAGE,
            source=self.COMPONENT_ID,
            dest="*",
            payload=state,
        ))

    async def _publish_status(self, event_bus: EventBus, status: str) -> None:
        observed_at = _utc_now()
        state = CellState(
            cell_id=self.CELL_ID,
            component_id=self.COMPONENT_ID,
            activity_type="kernel.ebpf_gateway",
            observed_at=observed_at,
            activity={
                "status": status,
                "backend": "bpftrace",
                "events": ("fork", "exec", "exit"),
                "errors": tuple(self._errors[-8:]),
                "cell_lens": {"component_name": "Passerelle eBPF du noyau Linux"},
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
        await event_bus.publish(Event(
            type=EventType.CELL_MESSAGE,
            source=self.COMPONENT_ID,
            dest="*",
            payload=state,
        ))


def _utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")
