from __future__ import annotations

from pathlib import Path

from tools.audit_local_process_cgroup_v2 import audit_cgroup_v2


def _fake_cgroup_tree(tmp_path: Path, *, processes: str = "") -> tuple[Path, Path]:
    proc_root = tmp_path / "proc"
    cgroup_root = tmp_path / "sys" / "fs" / "cgroup"
    current = cgroup_root / "autodoc"
    process_root = proc_root / "1234"
    process_root.mkdir(parents=True)
    current.mkdir(parents=True)
    (proc_root / "filesystems").write_text(
        "nodev cgroup2\n", encoding="utf-8"
    )
    (process_root / "cgroup").write_text(
        "0::/autodoc\n", encoding="utf-8"
    )
    (process_root / "mountinfo").write_text(
        f"29 23 0:26 / {cgroup_root} rw,nosuid,nodev,noexec,relatime "
        "- cgroup2 cgroup rw\n",
        encoding="utf-8",
    )
    (current / "cgroup.controllers").write_text(
        "cpu memory io pids\n", encoding="utf-8"
    )
    (current / "cgroup.subtree_control").write_text(
        "cpu memory io pids\n", encoding="utf-8"
    )
    (current / "cgroup.type").write_text("domain\n", encoding="utf-8")
    (current / "cgroup.procs").write_text(processes, encoding="utf-8")
    for name, value in (
        ("cpu.max", "max 100000\n"),
        ("memory.max", "max\n"),
        ("io.max", ""),
        ("pids.max", "max\n"),
    ):
        (current / name).write_text(value, encoding="utf-8")
    return proc_root, cgroup_root


def test_cgroup_audit_reports_delegated_empty_component_parent(
    tmp_path: Path,
) -> None:
    proc_root, cgroup_root = _fake_cgroup_tree(tmp_path)
    report = audit_cgroup_v2(
        proc_root=proc_root,
        sys_root=cgroup_root,
        process_id=1234,
    )

    assert report["read_only"] is True
    assert report["ready_for_component_child"] is True
    assert report["available_controllers"] == [
        "cpu",
        "io",
        "memory",
        "pids",
    ]
    assert report["enabled_controllers_for_children"] == [
        "cpu",
        "io",
        "memory",
        "pids",
    ]


def test_cgroup_audit_blocks_parent_that_contains_scheduler_process(
    tmp_path: Path,
) -> None:
    proc_root, cgroup_root = _fake_cgroup_tree(tmp_path, processes="1234\n")
    report = audit_cgroup_v2(
        proc_root=proc_root,
        sys_root=cgroup_root,
        process_id=1234,
    )

    assert report["ready_for_component_child"] is False
    assert any(
        item.startswith("no_internal_process_constraint")
        for item in report["blockers"]
    )


def test_cgroup_audit_blocks_missing_io_controller(tmp_path: Path) -> None:
    proc_root, cgroup_root = _fake_cgroup_tree(tmp_path)
    current = cgroup_root / "autodoc"
    (current / "cgroup.controllers").write_text(
        "cpu memory pids\n", encoding="utf-8"
    )

    report = audit_cgroup_v2(
        proc_root=proc_root,
        sys_root=cgroup_root,
        process_id=1234,
    )

    assert report["ready_for_component_child"] is False
    assert "required_controllers_unavailable:io" in report["blockers"]
