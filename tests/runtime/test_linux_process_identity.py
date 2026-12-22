from __future__ import annotations

from pathlib import Path

import pytest

import runtime.linux_process_identity as identity_module
from kernel.linux_process_identity import (
    LINUX_PROCESS_IDENTITY_SCHEMA,
    LinuxProcessIdentity,
    LinuxProcessIdentityError,
)
from runtime.linux_process_identity import (
    capture_linux_process_identity,
    linux_process_identity_is_alive,
)


def _write_boot_id(path: Path, value: str = "boot-a") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value + "\n", encoding="ascii")


def _write_process_stat(
    proc_root: Path,
    pid: int,
    *,
    state: str = "S",
    start_time_ticks: int = 456,
) -> Path:
    process_dir = proc_root / str(pid)
    process_dir.mkdir(parents=True, exist_ok=True)
    fields = [state, *("0" for _ in range(18)), str(start_time_ticks)]
    path = process_dir / "stat"
    path.write_text(
        f"{pid} (scheduler process ) worker) " + " ".join(fields),
        encoding="ascii",
    )
    return path


def test_linux_process_identity_mapping_is_typed_and_immutable() -> None:
    identity = LinuxProcessIdentity(
        boot_id="BOOT-A",
        pid=123,
        start_time_ticks=456,
    )

    assert identity.boot_id == "boot-a"
    assert identity.to_mapping() == {
        "schema": LINUX_PROCESS_IDENTITY_SCHEMA,
        "boot_id": "boot-a",
        "pid": 123,
        "start_time_ticks": 456,
    }
    assert LinuxProcessIdentity.from_mapping(identity.to_mapping()) == identity
    with pytest.raises(LinuxProcessIdentityError, match="unsupported"):
        LinuxProcessIdentity.from_mapping(
            {
                "schema": "missipy.linux.process_identity.v0",
                "boot_id": "boot-a",
                "pid": 123,
                "start_time_ticks": 456,
            }
        )


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("boot_id", 1),
        ("pid", True),
        ("start_time_ticks", False),
    ),
)
def test_linux_process_identity_mapping_rejects_malformed_field_types(
    field: str,
    value: object,
) -> None:
    raw: dict[str, object] = {
        "schema": LINUX_PROCESS_IDENTITY_SCHEMA,
        "boot_id": "boot-a",
        "pid": 123,
        "start_time_ticks": 456,
    }
    raw[field] = value

    with pytest.raises(LinuxProcessIdentityError):
        LinuxProcessIdentity.from_mapping(raw)


def test_capture_linux_process_identity_reads_boot_pid_and_start_time(
    tmp_path: Path,
) -> None:
    proc_root = tmp_path / "proc"
    boot_id_path = tmp_path / "sys" / "boot_id"
    _write_boot_id(boot_id_path)
    _write_process_stat(proc_root, 123, start_time_ticks=456)

    identity = capture_linux_process_identity(
        proc_root=proc_root,
        boot_id_path=boot_id_path,
        pid=123,
    )

    assert identity == LinuxProcessIdentity(
        boot_id="boot-a",
        pid=123,
        start_time_ticks=456,
    )
    assert linux_process_identity_is_alive(
        identity,
        proc_root=proc_root,
        boot_id_path=boot_id_path,
    ) is True


def test_linux_process_identity_detects_reused_pid_and_reboot(
    tmp_path: Path,
) -> None:
    proc_root = tmp_path / "proc"
    boot_id_path = tmp_path / "sys" / "boot_id"
    _write_boot_id(boot_id_path)
    stat_path = _write_process_stat(proc_root, 123, start_time_ticks=456)
    identity = capture_linux_process_identity(
        proc_root=proc_root,
        boot_id_path=boot_id_path,
        pid=123,
    )

    stat_path.write_text(
        "123 (reused pid) S " + " ".join(["0"] * 18 + ["789"]),
        encoding="ascii",
    )
    assert linux_process_identity_is_alive(
        identity,
        proc_root=proc_root,
        boot_id_path=boot_id_path,
    ) is False

    _write_boot_id(boot_id_path, "boot-b")
    assert linux_process_identity_is_alive(
        identity,
        proc_root=proc_root,
        boot_id_path=boot_id_path,
    ) is False


def test_missing_procfs_entry_requires_kernel_esrch_to_prove_disappearance(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proc_root = tmp_path / "proc"
    boot_id_path = tmp_path / "sys" / "boot_id"
    _write_boot_id(boot_id_path)
    stat_path = _write_process_stat(proc_root, 123)
    identity = capture_linux_process_identity(
        proc_root=proc_root,
        boot_id_path=boot_id_path,
        pid=123,
    )
    stat_path.unlink()

    def process_is_absent(_pid: int, _signal: int) -> None:
        raise ProcessLookupError

    monkeypatch.setattr(identity_module.os, "kill", process_is_absent)
    assert linux_process_identity_is_alive(
        identity,
        proc_root=proc_root,
        boot_id_path=boot_id_path,
    ) is False

    def process_is_hidden(_pid: int, _signal: int) -> None:
        raise PermissionError

    monkeypatch.setattr(identity_module.os, "kill", process_is_hidden)
    assert linux_process_identity_is_alive(
        identity,
        proc_root=proc_root,
        boot_id_path=boot_id_path,
    ) is None


def test_linux_process_identity_refuses_zombie_and_missing_boot_metadata(
    tmp_path: Path,
) -> None:
    proc_root = tmp_path / "proc"
    boot_id_path = tmp_path / "sys" / "boot_id"
    _write_boot_id(boot_id_path)
    _write_process_stat(proc_root, 123, state="Z")

    with pytest.raises(RuntimeError, match="could not capture"):
        capture_linux_process_identity(
            proc_root=proc_root,
            boot_id_path=boot_id_path,
            pid=123,
        )

    _write_process_stat(proc_root, 123)
    identity = capture_linux_process_identity(
        proc_root=proc_root,
        boot_id_path=boot_id_path,
        pid=123,
    )
    boot_id_path.unlink()
    assert linux_process_identity_is_alive(
        identity,
        proc_root=proc_root,
        boot_id_path=boot_id_path,
    ) is None
