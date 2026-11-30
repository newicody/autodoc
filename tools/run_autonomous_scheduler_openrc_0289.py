#!/usr/bin/env python3
"""Run the autonomous MissiPy Scheduler core under OpenRC."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
from pathlib import Path
import signal
import sys
from typing import Mapping

ROOT = Path(__file__).resolve().parents[1]
for path in (str(ROOT / "src"), str(ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from context.autonomous_scheduler_openrc_service_0289 import (  # noqa: E402
    AutonomousSchedulerOpenRcService, build_autonomous_scheduler,
)
from context.git_exchange_artifact_watcher import GitExchangeArtifactWatcher  # noqa: E402
from context.git_exchange_server_processor import GitExchangeServerProcessor  # noqa: E402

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
    scheduler = build_autonomous_scheduler()
    repository = os.environ.get("AUTODOC_EXCHANGE_GIT_REPOSITORY", "").strip()
    branch = os.environ.get("AUTODOC_EXCHANGE_GIT_BRANCH", "").strip()
    watcher = None
    if repository and branch:
        processor = GitExchangeServerProcessor(scheduler=scheduler, repository=repository, branch=branch)
        watcher = GitExchangeArtifactWatcher(
            repository=repository, branch=branch, on_initial_artifact=processor,
            interval_seconds=float(os.environ.get("AUTODOC_EXCHANGE_SCAN_INTERVAL_SECONDS", "30")),
            on_error=lambda exc: _LOG.error("%s: %s", type(exc).__name__, exc),
        )
    service = AutonomousSchedulerOpenRcService(scheduler, artifact_watcher=watcher)
    stop_event = asyncio.Event()
    _install_signal_handlers(stop_event)
    receipt = await service.run(stop_event)
    _emit(receipt.to_mapping(), args.format)
    return 0


def main() -> int:
    args = parse_args()
    try:
        return asyncio.run(_run(args))
    except (RuntimeError, TypeError, ValueError) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
