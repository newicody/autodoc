"""Immutable identity of one Linux process incarnation."""

from __future__ import annotations

from dataclasses import dataclass


LINUX_PROCESS_IDENTITY_SCHEMA = "missipy.linux.process_identity.v1"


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

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": LINUX_PROCESS_IDENTITY_SCHEMA,
            "boot_id": self.boot_id,
            "pid": self.pid,
            "start_time_ticks": self.start_time_ticks,
        }

    @classmethod
    def from_mapping(cls, value: object) -> LinuxProcessIdentity:
        if not isinstance(value, dict):
            raise LinuxProcessIdentityError("process identity must be an object")
        if value.get("schema") != LINUX_PROCESS_IDENTITY_SCHEMA:
            raise LinuxProcessIdentityError("unsupported process identity schema")
        boot_id = value.get("boot_id")
        pid = value.get("pid")
        start_time_ticks = value.get("start_time_ticks")
        if not isinstance(boot_id, str):
            raise LinuxProcessIdentityError("boot_id must be a string")
        if isinstance(pid, bool) or not isinstance(pid, int):
            raise LinuxProcessIdentityError("pid must be an integer")
        if (
            isinstance(start_time_ticks, bool)
            or not isinstance(start_time_ticks, int)
        ):
            raise LinuxProcessIdentityError(
                "start_time_ticks must be an integer"
            )
        return cls(
            boot_id=boot_id,
            pid=pid,
            start_time_ticks=start_time_ticks,
        )


__all__ = (
    "LINUX_PROCESS_IDENTITY_SCHEMA",
    "LinuxProcessIdentity",
    "LinuxProcessIdentityError",
)
