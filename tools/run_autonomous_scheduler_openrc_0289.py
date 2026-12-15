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
from context.git_exchange_artifact_watcher import GitExchangeArtifactWatcher
from context.git_exchange_refined_artifact_receiver import (
    GitExchangeRefinedArtifactReceiver,
)
from context.git_exchange_server_processor import GitExchangeServerProcessor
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
    scheduler = build_autonomous_scheduler(
        postgresql_component=postgresql_component
    )
    stop_event = asyncio.Event()
    _install_signal_handlers(stop_event)

    cell_lens = None
    cell_lens_enabled = os.environ.get("AUTODOC_CELL_LENS_ENABLED", "true").strip().lower()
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
                _LOG.info("Cell Lens passif raccordé à l'EventBus canonique: %s", journal_path)
        except Exception as exc:  # noqa: BLE001 - passive Cell Lens startup must not prevent Scheduler startup
            # Observation is deliberately non-blocking for the canonical Scheduler.
            _LOG.exception("Cell Lens passif non démarré: %s", exc)
            cell_lens = None

    repository = os.environ.get("AUTODOC_EXCHANGE_GIT_REPOSITORY", "").strip() or "newicody/projects"
    branch = os.environ.get("AUTODOC_EXCHANGE_GIT_BRANCH", "").strip() or "master"
    watcher = None
    receiver = None
    if repository and branch:
        processor = GitExchangeServerProcessor(
            scheduler=scheduler, repository=repository, branch=branch
        )
        receiver = GitExchangeRefinedArtifactReceiver(repository=repository, scheduler=scheduler)
        watcher = GitExchangeArtifactWatcher(
            repository=repository,
            branch=branch,
            on_initial_artifact=processor,
            on_refined_artifact=receiver,
            on_copilot_orientation_candidate=processor.on_orientation_candidate,
            interval_seconds=float(
                os.environ.get("AUTODOC_EXCHANGE_SCAN_INTERVAL_SECONDS", "30")
            ),
            on_error=lambda exc: _LOG.exception(
                "Échec de lecture/traitement GitHub (%s@%s): %s",
                repository, branch, exc,
            ),
            on_scan=lambda receipt: (
                _LOG.info(
                    "Artefacts Git détectés: dépôt=%s branche=%s commit=%s chemins=%s candidats=%s distribués=%s",
                    receipt["repository"], receipt["branch"], receipt["commit_sha"],
                    receipt["tree_path_count"], receipt["candidate_count"],
                    receipt["dispatched_count"],
                )
                if receipt["candidate_count"] or receipt["dispatched_count"]
                else None
            ),
        )

    _LOG.info(
        "Surveillance Git active: dépôt=%s branche=%s intervalle=%ss",
        repository, branch,
        os.environ.get("AUTODOC_EXCHANGE_SCAN_INTERVAL_SECONDS", "30"),
    )

    # OpenRC lifecycle controls only the Scheduler process. Artifact intake is
    # a sibling application task composed here, not inside the lifecycle class.
    service_task = asyncio.create_task(
        AutonomousSchedulerOpenRcService(scheduler).run(stop_event),
        name="missipy-openrc-scheduler-lifecycle",
    )
    watcher_task = (
        asyncio.create_task(watcher.run(stop_event), name="missipy-git-artifact-intake")
        if watcher is not None else None
    )
    try:
        wait_tasks = (
            (service_task, watcher_task)
            if watcher_task is not None
            else (service_task,)
        )
        done, _pending = await asyncio.wait(
            wait_tasks, return_when=asyncio.FIRST_COMPLETED
        )
        if watcher_task is not None and watcher_task in done and not stop_event.is_set():
            await watcher_task
            raise RuntimeError("Git artifact watcher stopped unexpectedly")
        receipt = await service_task
        _emit(receipt.to_mapping(), args.format)
        return 0
    finally:
        stop_event.set()
        if cell_lens is not None:
            await cell_lens.stop()
            for error in cell_lens.errors:
                _LOG.error("Cell Lens passif: %s", error)
        if watcher_task is not None and not watcher_task.done():
            watcher_task.cancel()
            try:
                await watcher_task
            except asyncio.CancelledError:
                pass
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
