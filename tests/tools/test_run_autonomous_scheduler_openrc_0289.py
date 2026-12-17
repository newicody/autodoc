from __future__ import annotations

from pathlib import Path

import pytest

from tools.run_autonomous_scheduler_openrc_0289 import (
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
