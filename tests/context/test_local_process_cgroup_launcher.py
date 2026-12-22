from __future__ import annotations

import os
from pathlib import Path

import pytest

from context import local_process_cgroup_launcher


def test_launcher_moves_process_and_verifies_kernel_membership(
    tmp_path: Path,
) -> None:
    cgroup_procs = tmp_path / "local-process" / "cgroup.procs"
    cgroup_procs.parent.mkdir()
    cgroup_procs.write_text("", encoding="ascii")
    proc_cgroup = tmp_path / "proc-self-cgroup"
    proc_cgroup.write_text(
        "0::/missipy.autodoc/local-process\n",
        encoding="ascii",
    )

    local_process_cgroup_launcher.move_process_to_cgroup(
        cgroup_procs,
        "/missipy.autodoc/local-process",
        process_id=8123,
        proc_cgroup_path=proc_cgroup,
    )

    assert cgroup_procs.read_text(encoding="ascii") == "8123\n"


def test_launcher_rejects_unverified_membership(tmp_path: Path) -> None:
    cgroup_procs = tmp_path / "local-process" / "cgroup.procs"
    cgroup_procs.parent.mkdir()
    cgroup_procs.write_text("", encoding="ascii")
    proc_cgroup = tmp_path / "proc-self-cgroup"
    proc_cgroup.write_text("0::/openrc.autodoc\n", encoding="ascii")

    with pytest.raises(RuntimeError, match="expected"):
        local_process_cgroup_launcher.move_process_to_cgroup(
            cgroup_procs,
            "/missipy.autodoc/local-process",
            process_id=8124,
            proc_cgroup_path=proc_cgroup,
        )


def test_launcher_execs_only_after_placement_receipt(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    actions: list[object] = []
    read_fd, write_fd = os.pipe()

    def move(*args: object, **kwargs: object) -> None:
        actions.append("placed")

    def execvpe(file: str, argv: list[str], env: object) -> None:
        actions.append(("exec", file, tuple(argv)))
        raise OSError("test exec boundary")

    monkeypatch.setattr(
        local_process_cgroup_launcher,
        "move_process_to_cgroup",
        move,
    )
    monkeypatch.setattr(local_process_cgroup_launcher.os, "execvpe", execvpe)

    result = local_process_cgroup_launcher.main(
        [
            str(tmp_path / "local-process" / "cgroup.procs"),
            "/missipy.autodoc/local-process",
            str(write_fd),
            "gh",
            "api",
            "graphql",
        ]
    )
    receipt = os.read(read_fd, 1)
    os.close(read_fd)

    assert result == 126
    assert receipt == b"\x01"
    assert actions == [
        "placed",
        ("exec", "gh", ("gh", "api", "graphql")),
    ]


def test_launcher_does_not_exec_when_placement_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    read_fd, write_fd = os.pipe()
    executed = False

    def reject(*args: object, **kwargs: object) -> None:
        raise PermissionError("delegated cgroup.procs is not writable")

    def execvpe(*args: object, **kwargs: object) -> None:
        nonlocal executed
        executed = True

    monkeypatch.setattr(
        local_process_cgroup_launcher,
        "move_process_to_cgroup",
        reject,
    )
    monkeypatch.setattr(local_process_cgroup_launcher.os, "execvpe", execvpe)

    result = local_process_cgroup_launcher.main(
        [
            str(tmp_path / "local-process" / "cgroup.procs"),
            "/missipy.autodoc/local-process",
            str(write_fd),
            "gh",
            "api",
        ]
    )
    receipt = os.read(read_fd, 1)
    os.close(read_fd)

    assert result == 125
    assert receipt == b""
    assert executed is False
    assert "placement failed" in capsys.readouterr().err
