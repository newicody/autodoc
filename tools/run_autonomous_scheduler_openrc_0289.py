#!/usr/bin/env python3
"""Run the autonomous MissiPy Scheduler core under OpenRC."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import signal
import sys
from collections.abc import Mapping
from pathlib import Path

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
from context.love_manual_runtime_configuration_0287 import (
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


async def _run(args: argparse.Namespace) -> int:
    # PostgreSQL is a required autonomous service component. OpenRC checks the
    # external service; this Python boundary validates the protected runtime
    # configuration and the real psycopg connection/authentication.
    settings = load_manual_installed_runtime_settings()
    postgresql_component = LovePostgreSqlAuthorityComponent(
        lambda: open_love_postgresql_authority(settings)
    )
    _LOG.info(
        "Git Exchange enregistré comme composant du Scheduler B: dépôt=%s branche=%s intervalle=%ss",
        repository, branch, scan_interval,
    )

    # OpenRC controls the process; Scheduler B owns the lifecycle of every component.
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
        return asyncio.run(_run(args))
    except (RuntimeError, TypeError, ValueError) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
