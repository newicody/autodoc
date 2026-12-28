#!/usr/bin/env python3
"""Run the autonomous MissiPy Scheduler core under OpenRC."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import signal
import sys
from collections.abc import Mapping
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for path in (str(ROOT / "src"), str(ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from context.application_configuration_0293 import (
    ApplicationConfiguration,
    load_application_configuration,
)
from context.autonomous_scheduler_cell_lens_0289 import (
    AutonomousSchedulerCellLens0289,
)
from context.autonomous_scheduler_openrc_service_0289 import (
    AutonomousSchedulerOpenRcService,
    build_autonomous_scheduler,
    build_specialist_memory_qdrant_component,
)
from context.love_manual_runtime_configuration_0287 import (
    ManualInstalledRuntimeSettings,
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


def _repository_root(paths: Mapping[str, Any]) -> Path:
    value = str(paths.get("repository_root", "")).strip()
    if not value:
        raise ValueError("paths.ini [paths].repository_root is required")
    root = Path(value).expanduser()
    return (root if root.is_absolute() else ROOT / root).resolve()


def _resolve_configured_path(value: str, repository_root: Path) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else (repository_root / path).resolve()


def _configured_proc_cgroup_path(paths: Mapping[str, Any]) -> Path:
    value = str(paths.get("proc_mount_point", "")).strip()
    if not value:
        raise ValueError("proc_mount_point must be configured in paths.ini")
    mount_point = Path(value).expanduser()
    if not mount_point.is_absolute():
        raise ValueError("proc_mount_point must be absolute")
    return mount_point / "self" / "cgroup"


def _verify_scheduler_cgroup(
    delegated_cgroup_path: str,
    *,
    proc_cgroup_path: Path,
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
            "scheduler_cgroup_path must be a normalized absolute parent path"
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
    application_configuration: ApplicationConfiguration,
) -> int:
    delegated_cgroup_path = str(
        application_configuration.paths.get("scheduler_cgroup_path", "")
    ).strip()
    if not delegated_cgroup_path:
        raise ValueError("scheduler_cgroup_path must be configured in paths.ini")
    _verify_scheduler_cgroup(
        delegated_cgroup_path,
        proc_cgroup_path=_configured_proc_cgroup_path(application_configuration.paths),
    )

    # PostgreSQL is a required autonomous service component. OpenRC checks the
    # external service; this Python boundary validates the protected runtime
    # configuration and the real psycopg connection/authentication.
    postgresql_component = LovePostgreSqlAuthorityComponent(
        lambda: open_love_postgresql_authority(settings)
    )
    specialist_memory_qdrant_component = (
        build_specialist_memory_qdrant_component(application_configuration)
    )
    exchange = application_configuration.components.get("git_exchange", {})
    exchange_scan = exchange.get("scan", {}) if isinstance(exchange, Mapping) else {}
    repository = str(exchange_scan.get("repository", "newicody/projects")).strip()
    branch = str(exchange_scan.get("branch", "master")).strip()
    scan_interval = float(exchange_scan.get("interval_seconds", 30))
    poubelle_settings = application_configuration.components.get("poubelle", {})
    poubelle_project_v2 = (
        poubelle_settings.get("project_v2", {})
        if isinstance(poubelle_settings, Mapping)
        else {}
    )
    project_v2_id = (
        str(poubelle_project_v2.get("id", "")).strip() or None
        if isinstance(poubelle_project_v2, Mapping)
        else None
    )
    status_field_id = (
        str(poubelle_project_v2.get("status_field_id", "")).strip() or None
        if isinstance(poubelle_project_v2, Mapping)
        else None
    )
    local_process_cgroup_path = (
        f"{delegated_cgroup_path}/local-process"
        if delegated_cgroup_path
        else None
    )
    cgroup_mount_point = str(application_configuration.paths["cgroup_mount_point"])
    scheduler = build_autonomous_scheduler(
        postgresql_component=postgresql_component,
        specialist_memory_qdrant_component=specialist_memory_qdrant_component,
        application_configuration=application_configuration,
        git_exchange_repository=repository,
        git_exchange_branch=branch,
        git_exchange_interval_seconds=scan_interval,
        poubelle_project_v2_id=project_v2_id,
        poubelle_project_v2_status_field_id=status_field_id,
        poubelle_base_revision_ref=settings.base_revision_ref,
        local_process_cgroup_path=local_process_cgroup_path,
        local_process_cgroup_mount_point=cgroup_mount_point,
    )
    stop_event = asyncio.Event()
    _install_signal_handlers(stop_event)

    cell_lens = None
    observability = application_configuration.components.get("observability", {})
    cell_lens_settings = observability.get("cell_lens", {}) if isinstance(observability, Mapping) else {}
    cell_lens_enabled = str(cell_lens_settings.get("enabled", True)).strip().casefold() not in {"0", "false", "no", "off"}
    if cell_lens_enabled:
        repository_root = _repository_root(application_configuration.paths)
        journal_value = str(application_configuration.paths.get("cell_lens_journal", "")).strip()
        transport_value = str(application_configuration.paths.get("cell_lens_transport_journal", "")).strip()
        if not journal_value or not transport_value:
            raise ValueError(
                "cell_lens_journal and cell_lens_transport_journal must both be configured in paths.ini"
            )
        journal_path = _resolve_configured_path(journal_value, repository_root)
        transport_path = _resolve_configured_path(transport_value, repository_root)
        try:
            cell_lens = AutonomousSchedulerCellLens0289(
                scheduler,
                journal_path,
                transport_journal_path=transport_path,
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
    args = parse_args()
    try:
        # All five global ConfigObj files are loaded once at the Python entry point.
        application_configuration = load_application_configuration()
        settings = application_configuration.manual_runtime_settings
        repository_root = _repository_root(application_configuration.paths)
        log_path = _resolve_configured_path(
            str(application_configuration.paths["log_file"]),
            repository_root,
        )
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            logging.basicConfig(
                level=logging.INFO,
                format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                handlers=[
                    logging.FileHandler(log_path, encoding="utf-8"),
                    logging.StreamHandler(sys.stderr),
                ],
            )
        except OSError as exc:
            logging.basicConfig(
                level=logging.INFO,
                format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                stream=sys.stderr,
            )
            logging.getLogger(__name__).error(
                "Journal de service indisponible %s: %s", log_path, exc
            )
        return asyncio.run(_run(args, settings, application_configuration))
    except (RuntimeError, TypeError, ValueError, OSError, KeyError) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
