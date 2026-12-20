from __future__ import annotations

from pathlib import Path

import pytest

import runtime.linux_process_identity as linux_process_identity_module
from runtime.route_generation_process_identity import (
    RouteGenerationConsumerProcessIdentity,
    RouteGenerationProcessIdentityError,
    capture_route_generation_consumer_process_identity,
    route_generation_process_identity_is_alive,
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
    # A ')' inside comm is legal; parsing must use the final closing parenthesis.
    fields = [state, *(["0"] * 18), str(start_time_ticks)]
    path = process_dir / "stat"
    path.write_text(
        f"{pid} (route consumer ) worker) " + " ".join(fields),
        encoding="ascii",
    )
    return path


def test_process_identity_captures_boot_pid_and_process_start_time(
    tmp_path: Path,
) -> None:
    proc_root = tmp_path / "proc"
    boot_id_path = tmp_path / "sys" / "boot_id"
    _write_boot_id(boot_id_path)
    _write_process_stat(proc_root, 123, start_time_ticks=456)

    identity = capture_route_generation_consumer_process_identity(
        "component:reader",
        proc_root=proc_root,
        boot_id_path=boot_id_path,
        pid=123,
    )

    assert identity == RouteGenerationConsumerProcessIdentity(
        consumer_id="component:reader",
        boot_id="boot-a",
        pid=123,
        start_time_ticks=456,
    )
    assert route_generation_process_identity_is_alive(
        identity,
        proc_root=proc_root,
        boot_id_path=boot_id_path,
    ) is True
    assert RouteGenerationConsumerProcessIdentity.from_mapping(
        identity.to_mapping()
    ) == identity


def test_process_identity_detects_pid_reuse_by_start_time(tmp_path: Path) -> None:
    proc_root = tmp_path / "proc"
    boot_id_path = tmp_path / "sys" / "boot_id"
    _write_boot_id(boot_id_path)
    stat_path = _write_process_stat(proc_root, 123, start_time_ticks=456)
    identity = capture_route_generation_consumer_process_identity(
        "component:reader",
        proc_root=proc_root,
        boot_id_path=boot_id_path,
        pid=123,
    )

    stat_path.write_text(
        "123 (reused pid) S " + " ".join(["0"] * 18 + ["789"]),
        encoding="ascii",
    )

    assert route_generation_process_identity_is_alive(
        identity,
        proc_root=proc_root,
        boot_id_path=boot_id_path,
    ) is False


def test_process_identity_detects_host_reboot(tmp_path: Path) -> None:
    proc_root = tmp_path / "proc"
    boot_id_path = tmp_path / "sys" / "boot_id"
    _write_boot_id(boot_id_path, "boot-before")
    _write_process_stat(proc_root, 123, start_time_ticks=456)
    identity = capture_route_generation_consumer_process_identity(
        "component:reader",
        proc_root=proc_root,
        boot_id_path=boot_id_path,
        pid=123,
    )

    _write_boot_id(boot_id_path, "boot-after")

    assert route_generation_process_identity_is_alive(
        identity,
        proc_root=proc_root,
        boot_id_path=boot_id_path,
    ) is False


def test_process_identity_proves_disappearance_when_pid_is_absent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proc_root = tmp_path / "proc"
    boot_id_path = tmp_path / "sys" / "boot_id"
    _write_boot_id(boot_id_path)
    _write_process_stat(proc_root, 123)
    identity = capture_route_generation_consumer_process_identity(
        "component:reader",
        proc_root=proc_root,
        boot_id_path=boot_id_path,
        pid=123,
    )
    (proc_root / "123" / "stat").unlink()

    def process_is_absent(_pid: int, _signal: int) -> None:
        raise ProcessLookupError

    monkeypatch.setattr(linux_process_identity_module.os, "kill", process_is_absent)

    assert route_generation_process_identity_is_alive(
        identity,
        proc_root=proc_root,
        boot_id_path=boot_id_path,
    ) is False


def test_process_identity_retains_reference_when_procfs_evidence_is_unavailable(
    tmp_path: Path,
) -> None:
    proc_root = tmp_path / "proc"
    boot_id_path = tmp_path / "sys" / "boot_id"
    _write_boot_id(boot_id_path)
    _write_process_stat(proc_root, 123)
    identity = capture_route_generation_consumer_process_identity(
        "component:reader",
        proc_root=proc_root,
        boot_id_path=boot_id_path,
        pid=123,
    )
    boot_id_path.unlink()

    assert route_generation_process_identity_is_alive(
        identity,
        proc_root=proc_root,
        boot_id_path=boot_id_path,
    ) is None


def test_process_identity_refuses_to_register_a_zombie(tmp_path: Path) -> None:
    proc_root = tmp_path / "proc"
    boot_id_path = tmp_path / "sys" / "boot_id"
    _write_boot_id(boot_id_path)
    _write_process_stat(proc_root, 123, state="Z")

    with pytest.raises(RouteGenerationProcessIdentityError, match="exited process"):
        capture_route_generation_consumer_process_identity(
            "component:reader",
            proc_root=proc_root,
            boot_id_path=boot_id_path,
            pid=123,
        )


def test_process_identity_does_not_confuse_hidden_procfs_pid_with_death(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proc_root = tmp_path / "proc"
    boot_id_path = tmp_path / "sys" / "boot_id"
    _write_boot_id(boot_id_path)
    _write_process_stat(proc_root, 123)
    identity = capture_route_generation_consumer_process_identity(
        "component:reader",
        proc_root=proc_root,
        boot_id_path=boot_id_path,
        pid=123,
    )
    (proc_root / "123" / "stat").unlink()

    def process_is_inaccessible(_pid: int, _signal: int) -> None:
        raise PermissionError

    monkeypatch.setattr(
        linux_process_identity_module.os,
        "kill",
        process_is_inaccessible,
    )

    assert route_generation_process_identity_is_alive(
        identity,
        proc_root=proc_root,
        boot_id_path=boot_id_path,
    ) is None
