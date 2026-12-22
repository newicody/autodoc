from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from tools import audit_local_process_cgroup_v2 as audit_module
from tools.audit_local_process_cgroup_v2 import audit_cgroup_v2


def _fake_cgroup_tree(
    tmp_path: Path,
    *,
    parent_processes: str = "",
    process_cgroup_path: str = "/missipy.autodoc/scheduler",
    available_controllers: tuple[str, ...] = ("cpu", "io", "memory", "pids"),
    enabled_controllers: tuple[str, ...] = ("cpu", "io", "memory", "pids"),
    limits: dict[str, str] | None = None,
    local_process_writable: bool = True,
    delegated_controls_writable: bool = False,
) -> Path:
    proc_root = tmp_path / "proc"
    cgroup_root = tmp_path / "sys" / "fs" / "cgroup"
    delegated = cgroup_root / "missipy.autodoc"
    scheduler = delegated / "scheduler"
    local_process = delegated / "local-process"
    process_root = proc_root / "1234"
    process_root.mkdir(parents=True)
    scheduler.mkdir(parents=True)
    local_process.mkdir()
    (proc_root / "filesystems").write_text(
        "nodev cgroup2\n", encoding="utf-8"
    )
    (process_root / "cgroup").write_text(
        f"0::{process_cgroup_path}\n", encoding="utf-8"
    )
    (process_root / "mountinfo").write_text(
        f"29 23 0:26 / {cgroup_root} rw,nosuid,nodev,noexec,relatime "
        "- cgroup2 cgroup rw\n",
        encoding="utf-8",
    )
    (delegated / "cgroup.controllers").write_text(
        " ".join(available_controllers) + "\n", encoding="utf-8"
    )
    (delegated / "cgroup.subtree_control").write_text(
        " ".join(enabled_controllers) + "\n", encoding="utf-8"
    )
    (delegated / "cgroup.type").write_text("domain\n", encoding="utf-8")
    (delegated / "cgroup.procs").write_text(
        parent_processes, encoding="utf-8"
    )
    (scheduler / "cgroup.type").write_text("domain\n", encoding="utf-8")
    scheduler_processes = "1234\n" if (
        process_cgroup_path == "/missipy.autodoc/scheduler"
    ) else ""
    (scheduler / "cgroup.procs").write_text(
        scheduler_processes, encoding="utf-8"
    )
    (local_process / "cgroup.type").write_text(
        "domain\n", encoding="utf-8"
    )
    (local_process / "cgroup.procs").write_text("", encoding="utf-8")
    control_values = limits or {
        "cpu.max": "max 100000\n",
        "memory.max": "max\n",
        "io.max": "",
        "pids.max": "max\n",
    }
    for name in ("cpu.max", "memory.max", "io.max", "pids.max"):
        value = control_values.get(name, "")
        (delegated / name).write_text(value, encoding="utf-8")
        (local_process / name).write_text(value, encoding="utf-8")
    for directory in (delegated, scheduler, local_process):
        os.chmod(directory, 0o555)
    for path in (
        scheduler / "cgroup.procs",
        delegated / "cpu.max",
        delegated / "memory.max",
        delegated / "io.max",
        delegated / "pids.max",
        local_process / "cpu.max",
        local_process / "memory.max",
        local_process / "io.max",
        local_process / "pids.max",
    ):
        os.chmod(path, 0o444)
    os.chmod(delegated / "cgroup.procs", 0o644)
    if delegated_controls_writable:
        os.chmod(delegated / "cgroup.subtree_control", 0o644)
    else:
        os.chmod(delegated / "cgroup.subtree_control", 0o444)
    if not local_process_writable:
        os.chmod(local_process / "cgroup.procs", 0o444)
    return proc_root


def _audit(proc_root: Path, **kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("delegated_cgroup_path", "/missipy.autodoc")
    return audit_cgroup_v2(
        proc_root=proc_root,
        process_id=1234,
        **kwargs,
    )


def test_cgroup_audit_reports_openrc_independent_delegated_tree(
    tmp_path: Path,
) -> None:
    proc_root = _fake_cgroup_tree(tmp_path)
    report = _audit(proc_root)

    assert report["schema"] == "missipy.local_process.cgroup_v2_audit.v2"
    assert report["read_only"] is True
    assert report["ready_for_component_child"] is True
    assert report["delegated_cgroup_path"] == "/missipy.autodoc"
    assert report["scheduler_process_in_expected_cgroup"] is True
    assert report["target_process_listed_in_scheduler_cgroup"] is True
    assert report["parent_has_no_internal_processes"] is True
    assert report["delegated_parent_procs_readable"] is True
    assert report["scheduler_cgroup_procs_readable"] is True
    assert report["local_process_cgroup_procs_readable"] is True
    assert report["local_process_cgroup_procs_writable"] is True
    assert report["delegated_parent_directory_writable"] is False
    assert report["delegated_parent_procs_writable"] is True
    assert report["subtree_control_writable"] is False
    assert report["scheduler_directory_writable"] is False
    assert report["scheduler_cgroup_procs_writable"] is False
    assert report["local_process_directory_writable"] is False
    assert all(
        not details["writable"]
        for details in report["delegated_parent_control_files"].values()
    )
    assert all(
        not details["writable"]
        for details in report["local_process_control_files"].values()
    )
    assert report["resource_limits_configured"] is False
    assert set(report["resource_limit_blockers"]) == {
        f"{scope}:{name}:finite_limit_not_configured"
        for scope in ("delegated-parent", "local-process")
        for name in ("cpu.max", "memory.max", "io.max", "pids.max")
    }


def test_cgroup_audit_blocks_delegated_parent_with_internal_processes(
    tmp_path: Path,
) -> None:
    proc_root = _fake_cgroup_tree(
        tmp_path, parent_processes="9999\n"
    )
    report = _audit(proc_root)

    assert report["ready_for_component_child"] is False
    assert (
        "no_internal_process_constraint:delegated_parent_must_be_empty"
        in report["blockers"]
    )


def test_cgroup_audit_blocks_missing_io_controller(tmp_path: Path) -> None:
    proc_root = _fake_cgroup_tree(
        tmp_path,
        available_controllers=("cpu", "memory", "pids"),
    )
    report = _audit(proc_root)

    assert report["ready_for_component_child"] is False
    assert "required_controllers_unavailable:io" in report["blockers"]


def test_cgroup_audit_blocks_scheduler_left_in_openrc_service_cgroup(
    tmp_path: Path,
) -> None:
    proc_root = _fake_cgroup_tree(
        tmp_path, process_cgroup_path="/openrc.autodoc"
    )
    report = _audit(proc_root)

    assert report["ready_for_component_child"] is False
    assert "scheduler_not_in_expected_cgroup" in report["blockers"]
    assert (
        "audited_process_not_listed_in_scheduler_cgroup"
        in report["blockers"]
    )


def test_cgroup_audit_requires_local_process_membership_write_access(
    tmp_path: Path,
) -> None:
    proc_root = _fake_cgroup_tree(
        tmp_path, local_process_writable=False
    )
    report = _audit(proc_root)

    assert report["ready_for_component_child"] is False
    assert (
        "local_process_cgroup_procs_not_writable_by_audited_user"
        in report["blockers"]
    )


def test_cgroup_audit_distinguishes_placement_from_finite_resource_limits(
    tmp_path: Path,
) -> None:
    proc_root = _fake_cgroup_tree(
        tmp_path,
        limits={
            "cpu.max": "50000 100000\n",
            "memory.max": "1073741824\n",
            "io.max": "259:0 rbps=1048576 wbps=max riops=max wiops=max\n",
            "pids.max": "128\n",
        },
    )
    report = _audit(proc_root)

    assert report["ready_for_component_child"] is True
    assert report["resource_limits_configured"] is True
    assert report["resource_limit_blockers"] == []


def test_cgroup_audit_rejects_mount_root_as_delegated_parent(
    tmp_path: Path,
) -> None:
    proc_root = _fake_cgroup_tree(tmp_path)
    with pytest.raises(ValueError, match="normalized absolute cgroup path"):
        _audit(proc_root, delegated_cgroup_path="/")


def test_cgroup_audit_validates_delegated_path_before_reading_proc(
    tmp_path: Path,
) -> None:
    proc_root = tmp_path / "proc"
    proc_root.mkdir()
    with pytest.raises(ValueError, match="normalized absolute cgroup path"):
        _audit(proc_root, delegated_cgroup_path="/missipy/../openrc")


def test_cgroup_audit_blocks_scheduler_write_access_to_delegation_controls(
    tmp_path: Path,
) -> None:
    proc_root = _fake_cgroup_tree(
        tmp_path, delegated_controls_writable=True
    )
    report = _audit(proc_root)

    assert report["ready_for_component_child"] is False
    assert (
        "delegated_parent_subtree_control_writable_by_scheduler"
        in report["blockers"]
    )


def test_cgroup_audit_refuses_to_verify_permissions_as_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    proc_root = _fake_cgroup_tree(tmp_path)
    monkeypatch.setattr(os, "geteuid", lambda: 0)

    report = _audit(proc_root)

    assert report["ready_for_component_child"] is False
    assert "audit_must_run_as_scheduler_user" in report["blockers"]


def test_cgroup_audit_requires_common_ancestor_migration_access(
    tmp_path: Path,
) -> None:
    proc_root = _fake_cgroup_tree(tmp_path)
    delegated = tmp_path / "sys" / "fs" / "cgroup" / "missipy.autodoc"
    os.chmod(delegated / "cgroup.procs", 0o444)

    report = _audit(proc_root)

    assert report["ready_for_component_child"] is False
    assert (
        "delegated_parent_cgroup_procs_not_writable_by_scheduler"
        in report["blockers"]
    )


def test_cgroup_audit_rejects_scheduler_leaf_migration_access(
    tmp_path: Path,
) -> None:
    proc_root = _fake_cgroup_tree(tmp_path)
    scheduler_procs = (
        tmp_path
        / "sys"
        / "fs"
        / "cgroup"
        / "missipy.autodoc"
        / "scheduler"
        / "cgroup.procs"
    )
    os.chmod(scheduler_procs, 0o644)

    report = _audit(proc_root)

    assert report["ready_for_component_child"] is False
    assert (
        "scheduler_cgroup_procs_writable_by_scheduler"
        in report["blockers"]
    )


@pytest.mark.parametrize(
    ("relative_path", "blocker"),
    (
        (
            Path("missipy.autodoc/cgroup.procs"),
            "delegated_parent_cgroup_procs_not_readable_by_scheduler",
        ),
        (
            Path("missipy.autodoc/scheduler/cgroup.procs"),
            "scheduler_cgroup_procs_not_readable_by_scheduler",
        ),
        (
            Path("missipy.autodoc/local-process/cgroup.procs"),
            "local_process_cgroup_procs_not_readable_by_audited_user",
        ),
    ),
)
def test_cgroup_audit_requires_read_access_to_all_process_lists(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    relative_path: Path,
    blocker: str,
) -> None:
    proc_root = _fake_cgroup_tree(tmp_path)
    unreadable = tmp_path / "sys" / "fs" / "cgroup" / relative_path
    original_access = os.access

    def simulate_unreadable_process_list(
        path: str | os.PathLike[str],
        mode: int,
    ) -> bool:
        if Path(path) == unreadable and mode == os.R_OK:
            return False
        return original_access(path, mode)

    monkeypatch.setattr(
        audit_module.os,
        "access",
        simulate_unreadable_process_list,
    )

    report = _audit(proc_root)

    assert report["ready_for_component_child"] is False
    assert blocker in report["blockers"]



def test_audit_cli_reads_kernel_paths_from_central_configuration() -> None:
    root = Path(__file__).resolve().parents[2]
    source = (root / "tools/audit_local_process_cgroup_v2.py").read_text(
        encoding="utf-8"
    )
    paths = (root / "config/paths.ini").read_text(encoding="utf-8")
    assert "load_application_configuration" in source
    assert "scheduler_cgroup_path" in source
    assert "proc_mount_point" in source
    assert 'os.environ.get("AUTODOC_CGROUP_PATH"' not in source
    assert "scheduler_cgroup_path = /missipy.autodoc" in paths
    assert "proc_mount_point = /proc" in paths
