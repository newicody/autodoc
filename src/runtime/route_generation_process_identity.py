"""Kernel-verifiable process identity for route-generation consumer references.

The identity is evidence that a consumer reference belongs to one exact Linux
process incarnation. PID alone is insufficient because the kernel can reuse it;
boot ID plus /proc start-time ticks distinguish process reuse and host reboot.
"""

from __future__ import annotations

import errno
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROUTE_GENERATION_CONSUMER_PROCESS_IDENTITY_SCHEMA = (
    "missipy.controlproxy.route_generation_consumer_process_identity.v1"
)
_DEFAULT_PROC_ROOT = Path("/proc")
_DEFAULT_BOOT_ID_PATH = Path("/proc/sys/kernel/random/boot_id")


class RouteGenerationProcessIdentityError(RuntimeError):
    """Raised when the kernel cannot provide a trustworthy process identity."""


@dataclass(frozen=True, slots=True)
class RouteGenerationConsumerProcessIdentity:
    """Identity of the process that owns one route-generation consumer lease."""

    consumer_id: str
    boot_id: str
    pid: int
    start_time_ticks: int

    def __post_init__(self) -> None:
        _validate_consumer_id(self.consumer_id)
        if not isinstance(self.boot_id, str) or not self.boot_id.strip():
            raise RouteGenerationProcessIdentityError("boot_id is required")
        object.__setattr__(self, "boot_id", self.boot_id.strip().lower())
        if (
            isinstance(self.pid, bool)
            or not isinstance(self.pid, int)
            or self.pid < 1
        ):
            raise RouteGenerationProcessIdentityError("pid must be a positive integer")
        if (
            isinstance(self.start_time_ticks, bool)
            or not isinstance(self.start_time_ticks, int)
            or self.start_time_ticks < 1
        ):
            raise RouteGenerationProcessIdentityError(
                "start_time_ticks must be a positive integer"
            )

    def to_mapping(self) -> dict[str, Any]:
        return {
            "schema": ROUTE_GENERATION_CONSUMER_PROCESS_IDENTITY_SCHEMA,
            "consumer_id": self.consumer_id,
            "boot_id": self.boot_id,
            "pid": self.pid,
            "start_time_ticks": self.start_time_ticks,
        }

    @classmethod
    def from_mapping(
        cls,
        raw: object,
    ) -> RouteGenerationConsumerProcessIdentity:
        if not isinstance(raw, dict):
            raise RouteGenerationProcessIdentityError(
                "consumer process identity must be an object"
            )
        if raw.get("schema") != ROUTE_GENERATION_CONSUMER_PROCESS_IDENTITY_SCHEMA:
            raise RouteGenerationProcessIdentityError(
                "unsupported route-generation consumer process identity schema"
            )
        consumer_id = raw.get("consumer_id")
        boot_id = raw.get("boot_id")
        pid = raw.get("pid")
        start_time_ticks = raw.get("start_time_ticks")
        if not isinstance(consumer_id, str) or not isinstance(boot_id, str):
            raise RouteGenerationProcessIdentityError(
                "consumer_id and boot_id must be strings"
            )
        if (
            isinstance(pid, bool)
            or not isinstance(pid, int)
            or isinstance(start_time_ticks, bool)
            or not isinstance(start_time_ticks, int)
        ):
            raise RouteGenerationProcessIdentityError(
                "pid and start_time_ticks must be integers"
            )
        return cls(
            consumer_id=consumer_id,
            boot_id=boot_id,
            pid=pid,
            start_time_ticks=start_time_ticks,
        )


def capture_route_generation_consumer_process_identity(
    consumer_id: str,
    *,
    proc_root: Path | str = _DEFAULT_PROC_ROOT,
    boot_id_path: Path | str = _DEFAULT_BOOT_ID_PATH,
    pid: int | None = None,
) -> RouteGenerationConsumerProcessIdentity:
    """Capture the current process incarnation from Linux procfs."""

    _validate_consumer_id(consumer_id)
    process_id = os.getpid() if pid is None else pid
    if (
        isinstance(process_id, bool)
        or not isinstance(process_id, int)
        or process_id < 1
    ):
        raise RouteGenerationProcessIdentityError("pid must be a positive integer")
    try:
        boot_id = Path(boot_id_path).read_text(encoding="ascii").strip().lower()
    except OSError as exc:
        raise RouteGenerationProcessIdentityError(
            f"could not read Linux boot ID: {exc}"
        ) from exc
    if not boot_id:
        raise RouteGenerationProcessIdentityError("Linux boot ID is empty")
    try:
        state, start_time_ticks = _read_process_stat(
            Path(proc_root) / str(process_id) / "stat"
        )
    except (OSError, ValueError) as exc:
        raise RouteGenerationProcessIdentityError(
            f"could not read process identity for PID {process_id}: {exc}"
        ) from exc
    if state in {"Z", "X"}:
        raise RouteGenerationProcessIdentityError(
            "cannot register a consumer for an exited process"
        )
    return RouteGenerationConsumerProcessIdentity(
        consumer_id=consumer_id,
        boot_id=boot_id,
        pid=process_id,
        start_time_ticks=start_time_ticks,
    )


def route_generation_process_identity_is_alive(
    identity: RouteGenerationConsumerProcessIdentity,
    *,
    proc_root: Path | str = _DEFAULT_PROC_ROOT,
    boot_id_path: Path | str = _DEFAULT_BOOT_ID_PATH,
) -> bool | None:
    """Return False only when kernel process metadata proves this incarnation ended.

    A missing procfs entry is cross-checked with kill(pid, 0) so hidepid or
    permission restrictions cannot be mistaken for process death. None means
    the kernel evidence is unavailable or ambiguous. Callers must
    retain the consumer reference in that case; uncertainty never authorizes
    generation cleanup.
    """

    if not isinstance(identity, RouteGenerationConsumerProcessIdentity):
        raise TypeError("identity must be RouteGenerationConsumerProcessIdentity")
    try:
        current_boot_id = Path(boot_id_path).read_text(encoding="ascii").strip().lower()
    except OSError:
        return None
    if not current_boot_id:
        return None
    if current_boot_id != identity.boot_id:
        return False

    stat_path = Path(proc_root) / str(identity.pid) / "stat"
    try:
        state, start_time_ticks = _read_process_stat(stat_path)
    except FileNotFoundError:
        return False if _process_disappearance_is_proven(identity.pid) else None
    except (OSError, ValueError):
        return None
    if state in {"Z", "X"}:
        return False
    return start_time_ticks == identity.start_time_ticks


def _process_disappearance_is_proven(pid: int) -> bool:
    """Use the kernel signal check to distinguish ESRCH from hidden procfs."""

    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    except OSError as exc:
        return exc.errno == errno.ESRCH
    return False


def _read_process_stat(path: Path) -> tuple[str, int]:
    """Parse state and field 22 while allowing ')' inside the process name."""

    raw = path.read_text(encoding="ascii")
    closing = raw.rfind(")")
    if closing < 0:
        raise ValueError("malformed /proc/<pid>/stat command field")
    fields = raw[closing + 1 :].split()
    if len(fields) <= 19:
        raise ValueError("malformed /proc/<pid>/stat fields")
    state = fields[0]
    try:
        start_time_ticks = int(fields[19])
    except ValueError as exc:
        raise ValueError("invalid /proc/<pid>/stat start time") from exc
    if not state or start_time_ticks < 1:
        raise ValueError("invalid /proc/<pid>/stat process identity")
    return state, start_time_ticks


def _validate_consumer_id(value: str) -> None:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 128
        or any(
            char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-"
            for char in value
        )
    ):
        raise RouteGenerationProcessIdentityError(
            "consumer_id must be a valid generation-consumer identifier"
        )


__all__ = (
    "ROUTE_GENERATION_CONSUMER_PROCESS_IDENTITY_SCHEMA",
    "RouteGenerationConsumerProcessIdentity",
    "RouteGenerationProcessIdentityError",
    "capture_route_generation_consumer_process_identity",
    "route_generation_process_identity_is_alive",
)
