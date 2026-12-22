from __future__ import annotations

from pathlib import Path

import pytest

from tools.run_autonomous_scheduler_openrc_0289 import (
    _configured_proc_cgroup_path,
    _repository_root,
    _resolve_configured_path,
    _verify_scheduler_cgroup,
)


def test_scheduler_cgroup_verification_accepts_expected_leaf(
    tmp_path: Path,
) -> None:
    proc_cgroup = tmp_path / "cgroup"
    proc_cgroup.write_text(
        "12:memory:/user.slice\n"
        "0::/missipy.autodoc/scheduler\n",
        encoding="utf-8",
    )

    _verify_scheduler_cgroup(
        "/missipy.autodoc",
        proc_cgroup_path=proc_cgroup,
    )


@pytest.mark.parametrize(
    "membership",
    (
        "0::/openrc.autodoc\n",
        "0::/missipy.autodoc/local-process\n",
        "1:name=systemd:/missipy.autodoc/scheduler\n",
        "2:cpu:/missipy.autodoc/scheduler\n",
    ),
)
def test_scheduler_cgroup_verification_rejects_wrong_or_missing_unified_leaf(
    tmp_path: Path,
    membership: str,
) -> None:
    proc_cgroup = tmp_path / "cgroup"
    proc_cgroup.write_text(membership, encoding="utf-8")

    with pytest.raises(RuntimeError, match="must start in cgroup"):
        _verify_scheduler_cgroup(
            "/missipy.autodoc",
            proc_cgroup_path=proc_cgroup,
        )


@pytest.mark.parametrize(
    "path",
    (
        "/",
        "missipy.autodoc",
        "/missipy.autodoc/../openrc.autodoc",
        "/missipy.autodoc/",
    ),
)
def test_scheduler_cgroup_verification_rejects_invalid_parent_path(
    tmp_path: Path,
    path: str,
) -> None:
    with pytest.raises(ValueError, match="normalized absolute parent path"):
        _verify_scheduler_cgroup(
            path,
            proc_cgroup_path=tmp_path / "missing",
        )


def test_scheduler_cgroup_verification_fails_closed_when_proc_is_unavailable(
    tmp_path: Path,
) -> None:
    with pytest.raises(RuntimeError, match="cannot verify Scheduler"):
        _verify_scheduler_cgroup(
            "/missipy.autodoc",
            proc_cgroup_path=tmp_path / "missing",
        )



def test_scheduler_paths_use_configured_repository_root(tmp_path: Path) -> None:
    root = _repository_root({"repository_root": str(tmp_path)})
    assert root == tmp_path.resolve()
    assert _resolve_configured_path(".var/state/logs/autodoc.log", root) == (
        tmp_path / ".var/state/logs/autodoc.log"
    )


def test_scheduler_proc_cgroup_path_uses_configured_proc_mount(tmp_path: Path) -> None:
    proc_mount = tmp_path / "proc"
    assert _configured_proc_cgroup_path(
        {"proc_mount_point": str(proc_mount)}
    ) == proc_mount / "self/cgroup"

    with pytest.raises(ValueError, match="proc_mount_point must be configured"):
        _configured_proc_cgroup_path({})
    with pytest.raises(ValueError, match="must be absolute"):
        _configured_proc_cgroup_path({"proc_mount_point": "proc"})



def test_scheduler_runner_uses_configured_proc_and_repository_paths() -> None:
    root = Path(__file__).resolve().parents[2]
    source = (
        root / "tools/run_autonomous_scheduler_openrc_0289.py"
    ).read_text(encoding="utf-8")
    assert "proc_cgroup_path=_configured_proc_cgroup_path(application_configuration.paths)" in source
    assert "proc_mount_point" in source
    assert 'Path("/proc/self/cgroup")' not in source
    assert "_repository_root(application_configuration.paths)" in source
    assert "_resolve_configured_path(" in source
