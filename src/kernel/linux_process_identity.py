"""Immutable identity of one Linux process incarnation."""

from __future__ import annotations

from dataclasses import dataclass


class LinuxProcessIdentityError(ValueError):
    """Raised when an immutable Linux process identity is malformed."""


@dataclass(frozen=True, slots=True)
class LinuxProcessIdentity:
    """Boot ID, PID and procfs start-time ticks uniquely identify an incarnation."""

    boot_id: str
    pid: int
    start_time_ticks: int

    def __post_init__(self) -> None:
        if not isinstance(self.boot_id, str) or not self.boot_id.strip():
            raise LinuxProcessIdentityError("boot_id is required")
        object.__setattr__(self, "boot_id", self.boot_id.strip().lower())
        if (
            isinstance(self.pid, bool)
            or not isinstance(self.pid, int)
            or self.pid < 1
        ):
            raise LinuxProcessIdentityError("pid must be a positive integer")
        if (
            isinstance(self.start_time_ticks, bool)
            or not isinstance(self.start_time_ticks, int)
            or self.start_time_ticks < 1
        ):
            raise LinuxProcessIdentityError(
                "start_time_ticks must be a positive integer"
            )


__all__ = ("LinuxProcessIdentity", "LinuxProcessIdentityError")
