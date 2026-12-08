from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
import re
import socket
import time
from collections.abc import Callable, Mapping, Sequence
from typing import TypedDict

from contracts.cell import CellState
from contracts.event import Event, EventType
from kernel.event_bus import EventBus


class _ProcessRecord(TypedDict):
    """Validated values parsed from one Linux /proc process record."""

    pid: int
    name: str
    parent_pid: int
    cpu_ticks: int
    start_ticks: int
    thread_count: int
    rss_bytes: int | None
    vms_bytes: int | None


class LinuxProcessCollector:
    """One-shot, read-only /proc process observation; never controls processes.

    Component bindings are optional and must be supplied explicitly by the
    runtime using stable process references. PID/name similarity is never used
    to infer an application component.
    """

    COMPONENT_ID = "component:linux-process-collector"

    def __init__(
        self,
        proc_root: Path = Path("/proc"),
        *,
        component_bindings: Mapping[str, str] | None = None,
        component_refs_by_pid: Mapping[int, Sequence[str]] | None = None,
        component_refs_provider: Callable[[], Mapping[int, Sequence[str]]] | None = None,
        clock=None,
        monotonic_ns=None,
    ) -> None:
        self.proc_root = Path(proc_root)
        self.component_bindings = dict(component_bindings or {})
        self.component_refs_provider = component_refs_provider
        self.component_refs_by_pid = {
            int(pid): tuple(dict.fromkeys(refs))
            for pid, refs in (component_refs_by_pid or {}).items()
        }
        if any(isinstance(pid, bool) or pid <= 0 for pid in self.component_refs_by_pid):
            raise ValueError("component_refs_by_pid keys must be positive PIDs")
        if any(
            not isinstance(ref, str) or not (ref.startswith("component:") or ref.startswith("scheduler:"))
            for refs in self.component_refs_by_pid.values() for ref in refs
        ):
            raise ValueError("component_refs_by_pid values must be typed component or scheduler refs")
        if any(
            not isinstance(process_ref, str)
            or not process_ref.startswith("process:")
            or not isinstance(component_ref, str)
            or not component_ref.startswith("component:")
            for process_ref, component_ref in self.component_bindings.items()
        ):
            raise ValueError("component_bindings must map typed process refs to component refs")
        self._clock = clock or self._utc_now
        self._monotonic_ns = monotonic_ns or time.monotonic_ns
        self._previous: dict[str, tuple[int, int]] = {}
        self._ticks_per_second = int(os.sysconf("SC_CLK_TCK"))
        self._host_ref = self._host_reference()
        self._boot_id = self._boot_identity()

    @staticmethod
    def _utc_now() -> str:
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    def _host_reference(self) -> str:
        try:
            hostname = (self.proc_root / "sys/kernel/hostname").read_text(
                encoding="utf-8"
            ).strip()
        except OSError:
            hostname = socket.gethostname() or "unknown-host"
        slug = re.sub(r"[^a-zA-Z0-9_.-]+", "-", hostname).strip("-.").lower()
        return f"host:{slug or 'unknown'}"

    def _boot_identity(self) -> str:
        try:
            value = (self.proc_root / "sys/kernel/random/boot_id").read_text(
                encoding="ascii"
            ).strip()
        except OSError:
            value = "unknown"
        slug = re.sub(r"[^a-zA-Z0-9_.-]+", "-", value).strip("-.")
        return slug or "unknown"

    def collect(self) -> tuple[CellState, ...]:
        observed_at = self._clock()
        now_ns = self._monotonic_ns()
        states: list[CellState] = []
        current: dict[str, tuple[int, int]] = {}
        bindings = self.component_refs_by_pid
        if self.component_refs_provider is not None:
            supplied = self.component_refs_provider()
            bindings = {
                int(pid): tuple(dict.fromkeys(refs))
                for pid, refs in supplied.items()
            }

        # No component declaration means no /proc scan and no process cells.
        # Stable process_ref declarations remain supported explicitly through
        # component_bindings; PID declarations use the bounded allowlist above.
        if not bindings and not self.component_bindings:
            self._previous = {}
            return ()

        for entry in self.proc_root.iterdir():
            if not entry.name.isdigit() or not entry.is_dir():
                continue
            pid = int(entry.name)
            if (self.component_refs_provider is not None or self.component_refs_by_pid) and pid not in bindings:
                continue
            try:
                parsed = self._read_process(entry)
            except (OSError, ValueError, IndexError):
                # Processes can exit or become inaccessible while /proc is read.
                continue
            pid = parsed["pid"]
            start_ticks = parsed["start_ticks"]
            process_ref = (
                f"process:{self._host_ref.removeprefix('host:')}:"
                f"{self._boot_id}:{pid}:{start_ticks}"
            )
            cpu_ticks = parsed["cpu_ticks"]
            previous = self._previous.get(process_ref)
            cpu_percent = None
            if previous is not None:
                previous_ticks, previous_ns = previous
                elapsed_ns = now_ns - previous_ns
                delta_ticks = cpu_ticks - previous_ticks
                if elapsed_ns > 0 and delta_ticks >= 0:
                    cpu_percent = round(
                        delta_ticks * 100.0 * 1_000_000_000
                        / (self._ticks_per_second * elapsed_ns),
                        3,
                    )
            current[process_ref] = (cpu_ticks, now_ns)

            load = {
                "cpu.utilization": cpu_percent,
                "memory.rss_bytes": parsed["rss_bytes"],
                "memory.vms_bytes": parsed["vms_bytes"],
                "thread_count": parsed["thread_count"],
            }
            binding = self.component_bindings.get(process_ref)
            component_refs = bindings.get(pid, ())
            if binding and binding not in component_refs:
                component_refs = (*component_refs, binding)
            # A Linux process is visible only when a component explicitly
            # declares it through a typed PID binding or process_ref binding.
            if not component_refs:
                continue
            host_slug = self._host_ref.removeprefix("host:")
            interactions = [
                {"kind": "host-resource-association", "target": f"resource:{host_slug}:cpu"},
                {"kind": "host-resource-association", "target": f"resource:{host_slug}:memory"},
            ]
            for component_ref in component_refs:
                interactions.append(
                    {"kind": "virtual-process-component-binding", "target": component_ref}
                )
            states.append(
                CellState(
                    cell_id=f"cell:{process_ref}",
                    component_id=f"{self.COMPONENT_ID}:{self._host_ref.removeprefix('host:')}",
                    activity_type="process",
                    observed_at=observed_at,
                    activity={
                        "name": parsed["name"],
                        "cell_lens": {
                            "component_name": "Collecteur de processus Linux",
                        },
                        "pid": pid,
                        "parent_pid": parsed["parent_pid"],
                        "start_ticks": start_ticks,
                        "cpu_scope": "one_logical_cpu_percent",
                    },
                    load=load,
                    capabilities=("process.observation",),
                    interactions=tuple(interactions),
                    freshness={"status": "fresh", "observed_at": observed_at},
                    provenance={
                        "host_ref": self._host_ref,
                        "boot_id": self._boot_id,
                        "process_ref": process_ref,
                        "component_binding": binding,
                        "component_refs": list(component_refs),
                        "binding_is_explicit": bool(binding or component_refs),
                        "process_scope": "component_declared_only",
                        "cpu_ticks_per_second": self._ticks_per_second,
                    },
                    source_class="process",
                )
            )

        self._previous = current
        return tuple(states)

    async def publish_cell_states(self, event_bus: EventBus) -> int:
        states = self.collect()
        for state in states:
            await event_bus.publish(
                Event(
                    type=EventType.CELL_MESSAGE,
                    source=state.component_id,
                    dest="*",
                    payload=state,
                )
            )
        return len(states)

    def _read_process(self, entry: Path) -> _ProcessRecord:
        raw = (entry / "stat").read_text(encoding="utf-8")
        closing = raw.rfind(")")
        if closing < 0:
            raise ValueError("malformed proc stat command field")
        name = raw[raw.find("(") + 1 : closing]
        fields = raw[closing + 2 :].split()
        if len(fields) < 20:
            raise ValueError("short proc stat record")
        pid = int(entry.name)
        parent_pid = int(fields[1])
        user_ticks = int(fields[11])
        system_ticks = int(fields[12])
        thread_count = int(fields[17])
        start_ticks = int(fields[19])
        status = (entry / "status").read_text(encoding="ascii", errors="replace")
        memory: dict[str, int] = {}
        for line in status.splitlines():
            key, separator, value = line.partition(":")
            if not separator:
                continue
            fields_value = value.split()
            if key in {"VmRSS", "VmSize"} and fields_value:
                memory[key] = int(fields_value[0]) * 1024
        return {
            "pid": pid,
            "name": name,
            "parent_pid": parent_pid,
            "cpu_ticks": user_ticks + system_ticks,
            "start_ticks": start_ticks,
            "thread_count": thread_count,
            "rss_bytes": memory.get("VmRSS"),
            "vms_bytes": memory.get("VmSize"),
        }
