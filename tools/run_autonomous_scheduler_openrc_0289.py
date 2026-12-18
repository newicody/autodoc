#!/usr/bin/env python3
"""Run the autonomous MissiPy Scheduler core under OpenRC."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import logging
import os
import signal
import sys
from collections.abc import Mapping
from pathlib import Path, PurePosixPath

from configobj import ConfigObj

ROOT = Path(__file__).resolve().parents[1]
for path in (str(ROOT / "src"), str(ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from context.autonomous_scheduler_cell_lens_0289 import (
    AutonomousSchedulerCellLens0289,
)
from context.autonomous_scheduler_openrc_service_0289 import (
    AutonomousSchedulerOpenRcService,
    build_autonomous_scheduler,
)
from context.configured_laboratory_component_0289 import DEFAULT_COMPONENTS_CONFIG
from context.love_manual_runtime_configuration_0287 import (
    ManualInstalledRuntimeSettings,
    load_manual_installed_runtime_settings,
)
from context.love_postgresql_authority_binding_0287 import (
    open_love_postgresql_authority,
)
from context.love_postgresql_authority_component_0287 import (
    LovePostgreSqlAuthorityComponent,
)

_LOG = logging.getLogger("missipy.git_exchange")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("json", "summary"), default="summary")
    return parser.parse_args()


def _install_signal_handlers(stop_event: asyncio.Event) -> None:
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(signum, stop_event.set)
        except (NotImplementedError, RuntimeError):
            signal.signal(signum, lambda _signum, _frame: stop_event.set())


def _emit(payload: Mapping[str, object], output_format: str) -> None:
    if output_format == "json":
        print(json.dumps(dict(payload), indent=2, sort_keys=True))
    else:
        print(
            "autodoc_scheduler_core_status="
            f"{payload.get('status', 'unknown')} "
            f"scheduler_started={payload.get('scheduler_started', False)} "
            f"scheduler_stopped={payload.get('scheduler_stopped', False)} "
            f"running_after={payload.get('running_after', True)}"
        )


def _verify_scheduler_cgroup(
    delegated_cgroup_path: str,
    *,
    proc_cgroup_path: Path = Path("/proc/self/cgroup"),
) -> None:
    """Fail closed unless this Scheduler already occupies its dedicated leaf."""
    parsed_path = PurePosixPath(delegated_cgroup_path)
    if (
        not parsed_path.is_absolute()
        or parsed_path == PurePosixPath("/")
        or str(parsed_path) != delegated_cgroup_path
        or ".." in parsed_path.parts
    ):
        raise ValueError(
            "AUTODOC_CGROUP_PATH must be a normalized absolute parent path"
        )
    expected = f"{delegated_cgroup_path}/scheduler"
    try:
        lines = proc_cgroup_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise RuntimeError(
            f"cannot verify Scheduler cgroup membership: {exc}"
        ) from exc

    actual = None
    for line in lines:
        fields = line.split(":", 2)
        if len(fields) == 3 and fields[0] == "0" and fields[1] == "":
            actual = fields[2]
            break
    if actual != expected:
        raise RuntimeError(
            f"Scheduler must start in cgroup {expected!r}; "
            f"kernel reports {actual!r}"
        )


async def _run(
    args: argparse.Namespace,
    settings: ManualInstalledRuntimeSettings,
    laboratory_configuration: Mapping[str, object],
    laboratory_config_digest: str,
) -> int:
    delegated_cgroup_path = os.environ.get("AUTODOC_CGROUP_PATH", "").strip()
    if delegated_cgroup_path:
        _verify_scheduler_cgroup(delegated_cgroup_path)

    # PostgreSQL is a required autonomous service component. OpenRC checks the
    # external service; this Python boundary validates the protected runtime
    # configuration and the real psycopg connection/authentication.
    postgresql_component = LovePostgreSqlAuthorityComponent(
        lambda: open_love_postgresql_authority(settings)
    )
    repository = (
        os.environ.get("AUTODOC_EXCHANGE_GIT_REPOSITORY", "").strip()
        or "newicody/projects"
    )
    branch = os.environ.get("AUTODOC_EXCHANGE_GIT_BRANCH", "").strip() or "master"
    scan_interval = float(
        os.environ.get("AUTODOC_EXCHANGE_SCAN_INTERVAL_SECONDS", "30")
    )
    project_v2_id = os.environ.get("AUTODOC_EXCHANGE_PROJECT_V2_ID", "").strip() or None
    status_field_id = (
        os.environ.get("AUTODOC_EXCHANGE_PROJECT_V2_STATUS_FIELD_ID", "").strip()
        or None
    )
    local_process_cgroup_path = (
        f"{delegated_cgroup_path}/local-process"
        if delegated_cgroup_path
        else None
    )
    cgroup_mount_point = (
        os.environ.get("AUTODOC_CGROUP_MOUNT_POINT", "").strip()
        or "/sys/fs/cgroup"
    )
    scheduler = build_autonomous_scheduler(
        postgresql_component=postgresql_component,
        laboratory_configuration=laboratory_configuration,
        laboratory_config_digest=laboratory_config_digest,
        git_exchange_repository=repository,
        git_exchange_branch=branch,
        git_exchange_interval_seconds=scan_interval,
        git_exchange_project_v2_id=project_v2_id,
        git_exchange_project_v2_status_field_id=status_field_id,
        git_exchange_base_revision_ref=settings.base_revision_ref,
        local_process_cgroup_path=local_process_cgroup_path,
        local_process_cgroup_mount_point=cgroup_mount_point,
    )
    stop_event = asyncio.Event()
    _install_signal_handlers(stop_event)

    cell_lens = None
    cell_lens_enabled = os.environ.get(
        "AUTODOC_CELL_LENS_ENABLED", "true"
    ).strip().lower()
    if cell_lens_enabled not in {"0", "false", "no", "off"}:
        root_value = os.environ.get("AUTODOC_ROOT", str(ROOT)).strip()
        journal_value = os.environ.get("AUTODOC_CELL_LENS_JOURNAL_PATH", "").strip()
        transport_value = os.environ.get(
            "AUTODOC_CELL_LENS_TRANSPORT_JOURNAL_PATH", ""
        ).strip()
        journal_path = (
            Path(journal_value)
            if journal_value
            else Path(root_value) / ".var" / "state" / "cell-lens" / "cells.jsonl"
        )
        try:
            cell_lens = AutonomousSchedulerCellLens0289(
                scheduler,
                journal_path,
                transport_journal_path=Path(transport_value) if transport_value else None,
            )
            await cell_lens.start()
            if cell_lens.errors:
                for error in cell_lens.errors:
                    _LOG.error("Cell Lens passif indisponible: %s", error)
            else:
                _LOG.info(
                    "Cell Lens passif raccordé à l'EventBus canonique: %s",
                    journal_path,
                )
        except Exception as exc:  # noqa: BLE001 - passive Cell Lens startup must not prevent Scheduler startup
            _LOG.exception("Cell Lens passif non démarré: %s", exc)
            cell_lens = None

    _LOG.info(
        "Git Exchange enregistré comme composant du Scheduler B: dépôt=%s branche=%s intervalle=%ss",
        repository,
        branch,
        scan_interval,
    )
    service_task = asyncio.create_task(
        AutonomousSchedulerOpenRcService(scheduler).run(stop_event),
        name="missipy-openrc-scheduler-lifecycle",
    )
    try:
        receipt = await service_task
        _emit(receipt.to_mapping(), args.format)
        return 0
    finally:
        stop_event.set()
        if cell_lens is not None:
            await cell_lens.stop()
            for error in cell_lens.errors:
                _LOG.error("Cell Lens passif: %s", error)
        if not service_task.done():
            await service_task


def main() -> int:
    log_path = Path(os.environ.get(
        "AUTODOC_LOG_PATH",
        str(Path(os.environ.get("AUTODOC_ROOT", str(ROOT))) / ".var" / "state" / "logs" / "autodoc.log"),
    )).expanduser()
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
            handlers=[logging.FileHandler(log_path, encoding="utf-8"), logging.StreamHandler(sys.stderr)],
        )
    except OSError as exc:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
            stream=sys.stderr,
        )
        logging.getLogger(__name__).error("Journal de service indisponible %s: %s", log_path, exc)
    args = parse_args()
    try:
        # All application configuration is loaded at this Python entry point.
        # The private love_installed_runtime.ini remains separate and unchanged.
        settings = load_manual_installed_runtime_settings()
        components_bytes = DEFAULT_COMPONENTS_CONFIG.read_bytes()
        components_configuration = ConfigObj(
            str(DEFAULT_COMPONENTS_CONFIG),
            encoding="utf-8",
            interpolation=False,
            list_values=True,
            file_error=True,
        )
        if not isinstance(components_configuration.get("laboratories"), Mapping):
            raise TypeError("components.ini [laboratories] must be a mapping")
        return asyncio.run(_run(
            args,
            settings,
            components_configuration,
            hashlib.sha256(components_bytes).hexdigest(),
        ))
    except (RuntimeError, TypeError, ValueError, OSError) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
