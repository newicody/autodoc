from __future__ import annotations

from collections.abc import Sequence

import os
import sys
from pathlib import Path, PurePosixPath


_PLACEMENT_READY = b"\x01"


def _validated_cgroup_path(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("expected_cgroup_path must be text")
    path = PurePosixPath(value)
    if (
        not path.is_absolute()
        or path == PurePosixPath("/")
        or str(path) != value
        or ".." in path.parts
        or path.name != "local-process"
    ):
        raise ValueError(
            "expected_cgroup_path must be a normalized LocalProcess leaf path"
        )
    return value


def _read_self_cgroup(proc_cgroup_path: Path) -> str:
    try:
        lines = proc_cgroup_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise RuntimeError(f"cannot read process cgroup membership: {exc}") from exc
    for line in lines:
        fields = line.split(":", 2)
        if len(fields) == 3 and fields[0] == "0" and fields[1] == "":
            return fields[2]
    raise RuntimeError("unified cgroup v2 membership is missing")


def move_process_to_cgroup(
    cgroup_procs_path: Path,
    expected_cgroup_path: str,
    *,
    process_id: int | None = None,
    proc_cgroup_path: Path = Path("/proc/self/cgroup"),
) -> None:
    """Move this launcher into its leaf and verify the kernel-reported result."""
    expected = _validated_cgroup_path(expected_cgroup_path)
    if (
        not cgroup_procs_path.is_absolute()
        or cgroup_procs_path.name != "cgroup.procs"
        or cgroup_procs_path.parent.name != "local-process"
    ):
        raise ValueError(
            "cgroup_procs_path must target the LocalProcess cgroup.procs"
        )
    pid = os.getpid() if process_id is None else process_id
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        raise ValueError("process_id must be a positive integer")

    descriptor = os.open(
        cgroup_procs_path,
        os.O_WRONLY | getattr(os, "O_CLOEXEC", 0),
    )
    try:
        payload = f"{pid}\n".encode("ascii")
        written = os.write(descriptor, payload)
        if written != len(payload):
            raise OSError("short write while moving process into cgroup")
    finally:
        os.close(descriptor)

    actual = _read_self_cgroup(proc_cgroup_path)
    if actual != expected:
        raise RuntimeError(
            f"kernel reported cgroup {actual!r}, expected {expected!r}"
        )


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if len(arguments) < 4:
        print(
            "LocalProcess cgroup launcher requires cgroup.procs, expected path, "
            "ready fd and a command",
            file=sys.stderr,
        )
        return 125

    cgroup_procs_value, expected_path, ready_fd_value, *command = arguments
    try:
        ready_fd = int(ready_fd_value)
    except ValueError:
        print(
            "LocalProcess cgroup launcher received an invalid ready fd",
            file=sys.stderr,
        )
        return 125
    if ready_fd <= 2 or not command or not command[0]:
        print(
            "LocalProcess cgroup launcher received invalid launch arguments",
            file=sys.stderr,
        )
        return 125

    try:
        move_process_to_cgroup(Path(cgroup_procs_value), expected_path)
        if os.write(ready_fd, _PLACEMENT_READY) != len(_PLACEMENT_READY):
            raise OSError("could not send cgroup placement receipt")
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        print(f"LocalProcess cgroup placement failed: {exc}", file=sys.stderr)
        return 125
    finally:
        try:
            os.close(ready_fd)
        except OSError:
            pass

    try:
        os.execvpe(command[0], command, os.environ)
    except OSError as exc:
        print(f"LocalProcess command exec failed: {exc}", file=sys.stderr)
        return 126
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
