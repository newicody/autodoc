from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

REQUIRED_CONTROLLERS = ("cpu", "memory", "io", "pids")
SCHEMA = "missipy.local_process.cgroup_v2_audit.v1"


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _unescape_mount_field(value: str) -> str:
    return (
        value.replace("\\040", " ")
        .replace("\\011", "\t")
        .replace("\\012", "\n")
        .replace("\\134", "\\")
    )


def _cgroup2_mounts(mountinfo: str) -> tuple[tuple[str, str], ...]:
    mounts: list[tuple[str, str]] = []
    for line in mountinfo.splitlines():
        fields = line.split()
        try:
            separator = fields.index("-")
        except ValueError:
            continue
        if len(fields) <= separator + 2 or fields[separator + 1] != "cgroup2":
            continue
        mounts.append(
            (
                _unescape_mount_field(fields[3]),
                _unescape_mount_field(fields[4]),
            )
        )
    return tuple(mounts)


def _unified_cgroup_path(value: str) -> str | None:
    for line in value.splitlines():
        fields = line.split(":", 2)
        if len(fields) == 3 and fields[0] == "0" and fields[1] == "":
            return fields[2]
    return None


def _enabled_controllers(value: str) -> set[str]:
    enabled: set[str] = set()
    for item in value.split():
        if item.startswith("-"):
            enabled.discard(item[1:])
        elif item.startswith("+"):
            enabled.add(item[1:])
        else:
            enabled.add(item)
    return enabled


def _map_to_mount(
    cgroup_path: str,
    mounts: tuple[tuple[str, str], ...],
) -> tuple[Path, str] | None:
    requested = Path(cgroup_path.lstrip("/"))
    candidates: list[tuple[int, Path, str]] = []
    for mount_root, mount_point in mounts:
        root = Path(mount_root.lstrip("/"))
        try:
            relative = requested.relative_to(root)
        except ValueError:
            continue
        candidates.append(
            (len(root.parts), Path(mount_point) / relative, mount_point)
        )
    if not candidates:
        return None
    _, current_path, mount_point = max(candidates, key=lambda item: item[0])
    return current_path, mount_point


def audit_cgroup_v2(
    *,
    proc_root: Path = Path("/proc"),
    sys_root: Path = Path("/sys/fs/cgroup"),
    process_id: int | None = None,
) -> dict[str, Any]:
    """Inspect cgroup v2 delegation without changing any cgroup state."""
    pid = os.getpid() if process_id is None else process_id
    process_path = proc_root / ("self" if process_id is None else str(pid))
    filesystems = _read(proc_root / "filesystems")
    mountinfo = _read(process_path / "mountinfo")
    process_cgroup = _read(process_path / "cgroup")
    mounts = _cgroup2_mounts(mountinfo)
    unified_path = _unified_cgroup_path(process_cgroup)

    report: dict[str, Any] = {
        "schema": SCHEMA,
        "read_only": True,
        "process_id": pid,
        "cgroup2_supported": "cgroup2" in filesystems,
        "cgroup2_mounts": [
            {"root": root, "mount_point": point} for root, point in mounts
        ],
        "unified_cgroup_path": unified_path,
        "required_controllers": list(REQUIRED_CONTROLLERS),
        "ready_for_component_child": False,
        "blockers": [],
    }
    if not report["cgroup2_supported"]:
        report["blockers"].append("cgroup2_not_listed_in_proc_filesystems")
    if not mounts:
        report["blockers"].append("cgroup2_mount_not_found")
    if unified_path is None:
        report["blockers"].append("unified_cgroup_membership_not_found")
    if report["blockers"]:
        return report

    mapped = _map_to_mount(unified_path, mounts)
    if mapped is None:
        report["blockers"].append("process_cgroup_not_under_cgroup2_mount")
        return report

    current_path, mount_point = mapped
    if not current_path.exists() and mount_point == str(sys_root):
        # The default is only a fallback for mountinfo paths seen on common
        # Linux layouts. The actual mount path remains authoritative.
        current_path = sys_root / Path(unified_path.lstrip("/"))
    controllers = set(_read(current_path / "cgroup.controllers").split())
    enabled = _enabled_controllers(_read(current_path / "cgroup.subtree_control"))
    cgroup_type = _read(current_path / "cgroup.type")
    process_entries = _read(current_path / "cgroup.procs").split()
    try:
        process_ids = {int(value) for value in process_entries}
    except ValueError:
        process_ids = set()
    is_mount_root = current_path == Path(mount_point)
    has_internal_processes = bool(process_ids)
    subtree_control = current_path / "cgroup.subtree_control"

    report.update(
        {
            "mount_point": mount_point,
            "current_cgroup": str(current_path),
            "available_controllers": sorted(controllers),
            "enabled_controllers_for_children": sorted(enabled),
            "cgroup_type": cgroup_type,
            "current_cgroup_process_count": len(process_ids),
            "current_process_listed": pid in process_ids,
            "is_cgroup2_mount_root": is_mount_root,
            "subtree_control_writable": os.access(subtree_control, os.W_OK),
            "parent_has_no_internal_processes": is_mount_root
            or not has_internal_processes,
            "control_files": {
                name: {
                    "exists": (current_path / name).is_file(),
                    "writable": os.access(current_path / name, os.W_OK),
                    "value": _read(current_path / name),
                }
                for name in (
                    "cpu.max",
                    "memory.max",
                    "io.max",
                    "pids.max",
                )
            },
        }
    )

    missing = sorted(set(REQUIRED_CONTROLLERS) - controllers)
    disabled = sorted(set(REQUIRED_CONTROLLERS) - enabled)
    if missing:
        report["blockers"].append(
            "required_controllers_unavailable:" + ",".join(missing)
        )
    if disabled:
        report["blockers"].append(
            "required_controllers_not_enabled:" + ",".join(disabled)
        )
    if cgroup_type != "domain":
        report["blockers"].append("current_cgroup_is_not_domain")
    if has_internal_processes and not is_mount_root:
        report["blockers"].append(
            "no_internal_process_constraint:move_scheduler_to_a_leaf_cgroup"
        )
    if not os.access(subtree_control, os.W_OK):
        report["blockers"].append("subtree_control_not_writable")
    report["ready_for_component_child"] = not report["blockers"]
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect cgroup v2 delegation without changing host state."
    )
    parser.add_argument(
        "--pid",
        type=int,
        help="PID du Scheduler à auditer (par défaut : processus courant).",
    )
    arguments = parser.parse_args()
    print(
        json.dumps(
            audit_cgroup_v2(process_id=arguments.pid),
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
