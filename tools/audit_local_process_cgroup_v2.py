from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path, PurePosixPath
from typing import Any

_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPOSITORY_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from context.application_configuration_0293 import load_application_configuration  # noqa: E402

REQUIRED_CONTROLLERS = ("cpu", "io", "memory", "pids")
SCHEDULER_CGROUP_NAME = "scheduler"
LOCAL_PROCESS_CGROUP_NAME = "local-process"
CONTROL_FILES = ("cpu.max", "memory.max", "io.max", "pids.max")
SCHEMA = "missipy.local_process.cgroup_v2_audit.v2"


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


def _process_ids(path: Path) -> set[int]:
    try:
        return {int(value) for value in path.read_text(encoding="utf-8").split()}
    except (OSError, ValueError):
        return set()


def _validate_cgroup_path(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("delegated_cgroup_path must be a string")
    path = PurePosixPath(value)
    if (
        not path.is_absolute()
        or path == PurePosixPath("/")
        or str(path) != value
        or ".." in path.parts
    ):
        raise ValueError(
            "delegated_cgroup_path must be a normalized absolute cgroup path"
        )
    return value


def _has_finite_limit(name: str, value: str) -> bool:
    if not value:
        return False
    if name == "io.max":
        for line in value.splitlines():
            fields = line.split()
            for field in fields[1:]:
                if "=" in field and field.split("=", 1)[1] != "max":
                    return True
        return False
    return value.split()[0].isdecimal()


def audit_cgroup_v2(
    *,
    proc_root: Path,
    process_id: int | None = None,
    delegated_cgroup_path: str,
) -> dict[str, Any]:
    """Inspect the OpenRC-independent MissiPy cgroup tree without writing.

    Cross-leaf placement requires write access to the delegated parent's
    cgroup.procs as the common ancestor. This permits migration within the
    delegated subtree but not across its boundary.
    """
    delegated_path = _validate_cgroup_path(delegated_cgroup_path)
    if process_id is not None and (
        isinstance(process_id, bool)
        or not isinstance(process_id, int)
        or process_id <= 0
    ):
        raise ValueError("process_id must be a positive integer")

    pid = os.getpid() if process_id is None else process_id
    process_path = proc_root / ("self" if process_id is None else str(pid))
    filesystems = _read(proc_root / "filesystems")
    mountinfo = _read(process_path / "mountinfo")
    process_cgroup = _read(process_path / "cgroup")
    mounts = _cgroup2_mounts(mountinfo)
    unified_path = _unified_cgroup_path(process_cgroup)
    expected_scheduler_path = (
        f"{delegated_path}/{SCHEDULER_CGROUP_NAME}"
    )

    report: dict[str, Any] = {
        "schema": SCHEMA,
        "read_only": True,
        "process_id": pid,
        "delegated_cgroup_path": delegated_path,
        "expected_scheduler_cgroup_path": expected_scheduler_path,
        "unified_cgroup_path": unified_path,
        "cgroup2_supported": "cgroup2" in filesystems,
        "cgroup2_mounts": [
            {"root": root, "mount_point": point} for root, point in mounts
        ],
        "required_controllers": list(REQUIRED_CONTROLLERS),
        "ready_for_component_child": False,
        "resource_limits_configured": False,
        "blockers": [],
        "resource_limit_blockers": [],
    }

    if not report["cgroup2_supported"]:
        report["blockers"].append("cgroup2_not_listed_in_proc_filesystems")
    if not mounts:
        report["blockers"].append("cgroup2_mount_not_found")
    if unified_path is None:
        report["blockers"].append("unified_cgroup_membership_not_found")
    if report["blockers"]:
        return report

    mapped = _map_to_mount(delegated_path, mounts)
    if mapped is None:
        report["blockers"].append(
            "delegated_cgroup_not_under_cgroup2_mount"
        )
        return report

    delegated_parent, mount_point = mapped
    scheduler_cgroup = delegated_parent / SCHEDULER_CGROUP_NAME
    local_process_cgroup = delegated_parent / LOCAL_PROCESS_CGROUP_NAME
    is_mount_root = delegated_parent == Path(mount_point)
    if not delegated_parent.is_dir():
        report["blockers"].append("delegated_parent_cgroup_missing")
        return report

    controllers = set(
        _read(delegated_parent / "cgroup.controllers").split()
    )
    enabled = _enabled_controllers(
        _read(delegated_parent / "cgroup.subtree_control")
    )
    parent_type = _read(delegated_parent / "cgroup.type")
    parent_process_ids = _process_ids(delegated_parent / "cgroup.procs")
    scheduler_process_ids = _process_ids(scheduler_cgroup / "cgroup.procs")
    local_process_ids = _process_ids(local_process_cgroup / "cgroup.procs")
    parent_procs = delegated_parent / "cgroup.procs"
    subtree_control = delegated_parent / "cgroup.subtree_control"
    scheduler_procs = scheduler_cgroup / "cgroup.procs"
    local_process_procs = local_process_cgroup / "cgroup.procs"

    parent_control_files = {
        name: {
            "exists": (delegated_parent / name).is_file(),
            "writable": os.access(delegated_parent / name, os.W_OK),
            "value": _read(delegated_parent / name),
        }
        for name in CONTROL_FILES
    }
    local_process_control_files = {
        name: {
            "exists": (local_process_cgroup / name).is_file(),
            "writable": os.access(local_process_cgroup / name, os.W_OK),
            "value": _read(local_process_cgroup / name),
        }
        for name in CONTROL_FILES
    }
    parent_finite_limits = {
        name: _has_finite_limit(name, details["value"])
        for name, details in parent_control_files.items()
    }
    local_process_finite_limits = {
        name: _has_finite_limit(name, details["value"])
        for name, details in local_process_control_files.items()
    }

    report.update(
        {
            "mount_point": mount_point,
            "delegated_parent_cgroup": str(delegated_parent),
            "scheduler_cgroup": str(scheduler_cgroup),
            "local_process_cgroup": str(local_process_cgroup),
            "available_controllers": sorted(controllers),
            "enabled_controllers_for_children": sorted(enabled),
            "delegated_parent_type": parent_type,
            "delegated_parent_process_count": len(parent_process_ids),
            "scheduler_cgroup_process_count": len(scheduler_process_ids),
            "local_process_cgroup_process_count": len(local_process_ids),
            "target_process_listed_in_scheduler_cgroup": pid
            in scheduler_process_ids,
            "scheduler_process_in_expected_cgroup": (
                unified_path == expected_scheduler_path
            ),
            "delegated_parent_is_mount_root": is_mount_root,
            "delegated_parent_directory_writable": os.access(
                delegated_parent, os.W_OK
            ),
            "delegated_parent_procs_readable": os.access(
                parent_procs, os.R_OK
            ),
            "delegated_parent_procs_writable": os.access(
                parent_procs, os.W_OK
            ),
            "subtree_control_writable": os.access(
                subtree_control, os.W_OK
            ),
            "scheduler_directory_writable": os.access(
                scheduler_cgroup, os.W_OK
            ),
            "scheduler_cgroup_procs_readable": os.access(
                scheduler_procs, os.R_OK
            ),
            "scheduler_cgroup_procs_writable": os.access(
                scheduler_procs, os.W_OK
            ),
            "parent_has_no_internal_processes": not parent_process_ids,
            "local_process_directory_writable": os.access(
                local_process_cgroup, os.W_OK
            ),
            "local_process_cgroup_procs_readable": os.access(
                local_process_procs, os.R_OK
            ),
            "local_process_cgroup_procs_writable": os.access(
                local_process_procs, os.W_OK
            ),
            "delegated_parent_control_files": parent_control_files,
            "local_process_control_files": local_process_control_files,
            "delegated_parent_resource_limits": parent_finite_limits,
            "local_process_resource_limits": local_process_finite_limits,
            "permission_checks_run_as_root": os.geteuid() == 0,
        }
    )

    if os.geteuid() == 0:
        report["blockers"].append("audit_must_run_as_scheduler_user")
    if is_mount_root:
        report["blockers"].append("delegated_parent_must_not_be_mount_root")
    if parent_type != "domain":
        report["blockers"].append("delegated_parent_is_not_domain")
    if parent_process_ids:
        report["blockers"].append(
            "no_internal_process_constraint:delegated_parent_must_be_empty"
        )
    if os.access(delegated_parent, os.W_OK):
        report["blockers"].append(
            "delegated_parent_directory_writable_by_scheduler"
        )
    if not os.access(parent_procs, os.R_OK):
        report["blockers"].append(
            "delegated_parent_cgroup_procs_not_readable_by_scheduler"
        )
    if not os.access(parent_procs, os.W_OK):
        report["blockers"].append(
            "delegated_parent_cgroup_procs_not_writable_by_scheduler"
        )
    if os.access(subtree_control, os.W_OK):
        report["blockers"].append(
            "delegated_parent_subtree_control_writable_by_scheduler"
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
    if not scheduler_cgroup.is_dir() or not scheduler_procs.is_file():
        report["blockers"].append("scheduler_cgroup_missing")
    else:
        if os.access(scheduler_cgroup, os.W_OK):
            report["blockers"].append(
                "scheduler_cgroup_directory_writable_by_scheduler"
            )
        if os.access(scheduler_procs, os.W_OK):
            report["blockers"].append(
                "scheduler_cgroup_procs_writable_by_scheduler"
            )
    if scheduler_cgroup.is_dir() and scheduler_procs.is_file() and not os.access(
        scheduler_procs, os.R_OK
    ):
        report["blockers"].append(
            "scheduler_cgroup_procs_not_readable_by_scheduler"
        )
    if unified_path != expected_scheduler_path:
        report["blockers"].append("scheduler_not_in_expected_cgroup")
    if pid not in scheduler_process_ids:
        report["blockers"].append(
            "audited_process_not_listed_in_scheduler_cgroup"
        )
    if not local_process_cgroup.is_dir() or not local_process_procs.is_file():
        report["blockers"].append("local_process_cgroup_missing")
    else:
        if os.access(local_process_cgroup, os.W_OK):
            report["blockers"].append(
                "local_process_cgroup_directory_writable_by_scheduler"
            )
    if (
        local_process_cgroup.is_dir()
        and local_process_procs.is_file()
        and not os.access(local_process_procs, os.R_OK)
    ):
        report["blockers"].append(
            "local_process_cgroup_procs_not_readable_by_audited_user"
        )
    if (
        local_process_cgroup.is_dir()
        and local_process_procs.is_file()
        and not os.access(local_process_procs, os.W_OK)
    ):
        report["blockers"].append(
            "local_process_cgroup_procs_not_writable_by_audited_user"
        )
    if local_process_cgroup.is_dir() and _read(
        local_process_cgroup / "cgroup.type"
    ) != "domain":
        report["blockers"].append("local_process_cgroup_is_not_domain")
    if any(
        details["writable"]
        for details in parent_control_files.values()
    ):
        report["blockers"].append(
            "delegated_parent_resource_controls_writable_by_scheduler"
        )
    if any(
        details["writable"]
        for details in local_process_control_files.values()
    ):
        report["blockers"].append(
            "local_process_resource_controls_writable_by_scheduler"
        )

    for scope, files, finite in (
        ("delegated-parent", parent_control_files, parent_finite_limits),
        ("local-process", local_process_control_files, local_process_finite_limits),
    ):
        for name in CONTROL_FILES:
            if not files[name]["exists"]:
                report["resource_limit_blockers"].append(
                    f"{scope}:{name}:control_file_missing"
                )
            elif not finite[name]:
                report["resource_limit_blockers"].append(
                    f"{scope}:{name}:finite_limit_not_configured"
                )
    report["resource_limits_configured"] = not report[
        "resource_limit_blockers"
    ]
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
    parser.add_argument("--config-root", type=Path, default=None)
    parser.add_argument("--proc-root", type=Path, default=None)
    parser.add_argument(
        "--cgroup-path",
        default=None,
        help=(
            "Chemin cgroup v2 du parent MissiPy, relatif à la hiérarchie "
            "unifiée et commençant par /."
        ),
    )
    arguments = parser.parse_args()
    application_configuration = (
        load_application_configuration(arguments.config_root)
        if arguments.config_root is not None
        else load_application_configuration()
    )
    paths = application_configuration.paths
    repository_root_value = str(paths.get("repository_root", "")).strip()
    proc_root_value = str(paths.get("proc_mount_point", "")).strip()
    cgroup_path = str(paths.get("scheduler_cgroup_path", "")).strip()
    if not repository_root_value or not proc_root_value or not cgroup_path:
        raise ValueError(
            "paths.ini requires repository_root, proc_mount_point and "
            "scheduler_cgroup_path"
        )
    repository_root = Path(repository_root_value).expanduser()
    if not repository_root.is_absolute():
        repository_root = _REPOSITORY_ROOT / repository_root
    proc_root = arguments.proc_root or Path(proc_root_value)
    proc_root = proc_root.expanduser()
    if not proc_root.is_absolute():
        proc_root = repository_root / proc_root
    print(
        json.dumps(
            audit_cgroup_v2(
                proc_root=proc_root,
                process_id=arguments.pid,
                delegated_cgroup_path=arguments.cgroup_path or cgroup_path,
            ),
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
