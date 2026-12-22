"""Read and compare Linux process incarnations using boot ID and procfs."""

from __future__ import annotations

import errno
import os
from pathlib import Path

from kernel.linux_process_identity import (
    LinuxProcessIdentity,
    LinuxProcessIdentityError,
)

_DEFAULT_PROC_ROOT = Path("/proc")
_DEFAULT_BOOT_ID_PATH = Path("/proc/sys/kernel/random/boot_id")


class LinuxProcessIdentityReadError(RuntimeError):
    """Raised when a new process identity cannot be read safely."""


def capture_linux_process_identity(
    *,
    proc_root: Path | str = _DEFAULT_PROC_ROOT,
    boot_id_path: Path | str = _DEFAULT_BOOT_ID_PATH,
    pid: int | None = None,
) -> LinuxProcessIdentity:
    """Capture one live process incarnation from Linux kernel metadata."""

    process_id = os.getpid() if pid is None else pid
    if (
        isinstance(process_id, bool)
        or not isinstance(process_id, int)
        or process_id < 1
    ):
        raise LinuxProcessIdentityReadError("pid must be a positive integer")
    try:
        boot_id = Path(boot_id_path).read_text(encoding="ascii").strip().lower()
        if not boot_id:
            raise ValueError("Linux boot ID is empty")
        state, start_time_ticks = _read_process_stat(
            Path(proc_root) / str(process_id) / "stat"
        )
        if state in {"Z", "X"}:
            raise ValueError("cannot register an exited process")
        return LinuxProcessIdentity(
            boot_id=boot_id,
            pid=process_id,
            start_time_ticks=start_time_ticks,
        )
    except (OSError, ValueError, LinuxProcessIdentityError) as exc:
        raise LinuxProcessIdentityReadError(
            f"could not capture Linux process identity ({type(exc).__name__})"
        ) from exc


def linux_process_identity_is_alive(
    identity: LinuxProcessIdentity,
    *,
    proc_root: Path | str = _DEFAULT_PROC_ROOT,
    boot_id_path: Path | str = _DEFAULT_BOOT_ID_PATH,
) -> bool | None:
    """Return False only when kernel metadata proves this incarnation ended.

    None means evidence is unavailable or ambiguous. Callers must retain any
    associated resource reservation in that case.
    """

    if not isinstance(identity, LinuxProcessIdentity):
        raise TypeError("identity must be LinuxProcessIdentity")
    try:
        current_boot_id = (
            Path(boot_id_path).read_text(encoding="ascii").strip().lower()
        )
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


__all__ = (
    "LinuxProcessIdentityReadError",
    "capture_linux_process_identity",
    "linux_process_identity_is_alive",
)
