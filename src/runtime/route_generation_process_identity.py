"""Kernel-verifiable process identity for route-generation consumer references.

The low-level boot-ID/PID/start-time observation is shared with Scheduler
recovery through runtime.linux_process_identity. This module retains the
route-generation wire schema and compatibility surface.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kernel.linux_process_identity import LinuxProcessIdentity
from runtime.linux_process_identity import (
    capture_linux_process_identity,
    linux_process_identity_is_alive,
)

ROUTE_GENERATION_CONSUMER_PROCESS_IDENTITY_SCHEMA = (
    "missipy.controlproxy.route_generation_consumer_process_identity.v1"
)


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
    proc_root: Path | str = Path("/proc"),
    boot_id_path: Path | str = Path("/proc/sys/kernel/random/boot_id"),
    pid: int | None = None,
) -> RouteGenerationConsumerProcessIdentity:
    """Capture the current process incarnation from Linux procfs."""

    _validate_consumer_id(consumer_id)
    try:
        identity = capture_linux_process_identity(
            proc_root=proc_root,
            boot_id_path=boot_id_path,
            pid=pid,
        )
    except RuntimeError as exc:
        cause = exc.__cause__
        if isinstance(cause, ValueError) and str(cause) == (
            "cannot register an exited process"
        ):
            raise RouteGenerationProcessIdentityError(
                "cannot register exited process"
            ) from exc
        raise RouteGenerationProcessIdentityError(
            f"could not capture process identity ({type(exc).__name__})"
        ) from exc
    return RouteGenerationConsumerProcessIdentity(
        consumer_id=consumer_id,
        boot_id=identity.boot_id,
        pid=identity.pid,
        start_time_ticks=identity.start_time_ticks,
    )


def route_generation_process_identity_is_alive(
    identity: RouteGenerationConsumerProcessIdentity,
    *,
    proc_root: Path | str = Path("/proc"),
    boot_id_path: Path | str = Path("/proc/sys/kernel/random/boot_id"),
) -> bool | None:
    """Return False only when kernel metadata proves this incarnation ended."""

    if not isinstance(identity, RouteGenerationConsumerProcessIdentity):
        raise TypeError("identity must be RouteGenerationConsumerProcessIdentity")
    return linux_process_identity_is_alive(
        LinuxProcessIdentity(
            boot_id=identity.boot_id,
            pid=identity.pid,
            start_time_ticks=identity.start_time_ticks,
        ),
        proc_root=proc_root,
        boot_id_path=boot_id_path,
    )


def _validate_consumer_id(value: str) -> None:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 128
        or any(
            char
            not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-"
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
