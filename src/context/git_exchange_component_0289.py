"""Git Exchange as a cooperative component of the canonical Scheduler B."""

from __future__ import annotations

import asyncio
import logging
import subprocess
from collections.abc import AsyncGenerator, Callable, Mapping
from typing import Any

from context.git_exchange_artifact_watcher import GitExchangeArtifactWatcher
from context.git_exchange_refined_artifact_receiver import (
    GitExchangeRefinedArtifactReceiver,
)
from context.git_exchange_server_processor import GitExchangeServerProcessor
from contracts.component import Component
from contracts.event import Event, EventType

_LOG = logging.getLogger("missipy.git_exchange")


class GitExchangeComponent(Component):
    """Own Git artifact intake and server-side processing in Scheduler B."""

    name = "component:git-exchange"

    def __init__(
        self,
        *,
        scheduler: Any,
        repository: str,
        branch: str,
        interval_seconds: float = 30.0,
        run_process: Callable[..., Any] = subprocess.run,
    ) -> None:
        if not callable(getattr(scheduler, "emit", None)):
            raise TypeError("scheduler must expose emit(Event)")
        self.scheduler = scheduler
        self.repository = repository
        self.branch = branch
        self.interval_seconds = interval_seconds
        self._status = "created"
        self._scan_count = 0
        self._last_scan: Mapping[str, Any] | None = None
        self._errors: list[str] = []
        self.processor = GitExchangeServerProcessor(
            scheduler=scheduler,
            repository=repository,
            branch=branch,
            run_process=run_process,
        )
        receiver = GitExchangeRefinedArtifactReceiver(
            repository=repository,
            scheduler=scheduler,
        )
        self.watcher = GitExchangeArtifactWatcher(
            repository=repository,
            branch=branch,
            on_initial_artifact=self.processor,
            on_refined_artifact=receiver,
            on_copilot_orientation_candidate=self.processor.on_orientation_candidate,
            interval_seconds=interval_seconds,
            run_process=run_process,
            on_error=self._record_error,
            on_scan=self._record_scan,
        )

    async def initialize(self) -> None:
        self._status = "ready"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)
        self._status = "running"
        while True:
            try:
                await self.watcher.scan_once()
            except Exception as exc:  # noqa: BLE001 - a transient Git failure must not stop Scheduler siblings
                self._record_error(exc)
            self._scan_count += 1
            await asyncio.sleep(self.interval_seconds)

    async def finalize(self) -> None:
        self._status = "stopped"

    async def context(self) -> dict[str, Any]:
        return {
            "schema": "missipy.git_exchange_component_context.v1",
            "component_ref": self.name,
            "status": self._status,
            "repository": self.repository,
            "branch": self.branch,
            "interval_seconds": self.interval_seconds,
            "scan_count": self._scan_count,
            "last_scan": dict(self._last_scan) if self._last_scan is not None else None,
            "processed_artifact_count": len(self.watcher._processed),
            "errors": tuple(self._errors[-8:]),
            "observation_errors": tuple(self.processor.observation_errors[-8:]),
            "capabilities": (
                "git.artifact.observe",
                "git.server_context.collect",
                "git.server_context.publish",
                "git.copilot_orientation.verify",
                "git.copilot_proposal.receive",
            ),
        }

    def _record_error(self, error: Exception) -> None:
        detail = f"{type(error).__name__}: {error}"
        self._errors.append(detail)
        _LOG.exception(
            "Échec de lecture/traitement GitHub (%s@%s): %s",
            self.repository,
            self.branch,
            error,
        )

    def _record_scan(self, receipt: Mapping[str, Any]) -> None:
        self._last_scan = dict(receipt)
        if receipt.get("candidate_count") or receipt.get("dispatched_count"):
            _LOG.info(
                "Artefacts Git détectés: dépôt=%s branche=%s commit=%s chemins=%s candidats=%s distribués=%s",
                receipt.get("repository"),
                receipt.get("branch"),
                receipt.get("commit_sha"),
                receipt.get("tree_path_count"),
                receipt.get("candidate_count"),
                receipt.get("dispatched_count"),
            )
