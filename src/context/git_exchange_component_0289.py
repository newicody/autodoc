"""Git artifact watcher and publisher; intake requests are delegated to SDF."""
from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import AsyncGenerator, Mapping
from concurrent.futures import TimeoutError as FutureTimeoutError
from typing import Any

from context.git_exchange_artifact_watcher import (
    GitExchangeArtifactWatcher,
    GitExchangeCopilotOrientationArtifactContext,
    GitExchangeServerPlanArtifactContext,
)
from context.git_exchange_component_models_0289 import (
    GIT_EXCHANGE_COMPONENT_MODEL,
    GIT_EXCHANGE_TYPE_GRAPH,
)
from context.git_exchange_refined_artifact_receiver import (
    GitExchangeRefinedArtifactReceiver,
)
from context.git_exchange_server_processor import GitExchangeServerProcessor
from contracts.component import Component
from contracts.event import Event, EventType
from contracts.local_process import (
    LOCAL_PROCESS_GITHUB_API_READ_OPERATION,
    LOCAL_PROCESS_GITHUB_COPILOT_ORIENTATION_PUBLISH_OPERATION,
    LOCAL_PROCESS_GITHUB_SERVER_CONTEXT_PUBLISH_OPERATION,
    LocalProcessRequest,
)
from contracts.poubelle_intake import (
    POUBELLE_INTAKE_REQUEST_TIMEOUT_SECONDS,
    SDF_POUBELLE_CANDIDATE_KIND,
    SDF_POUBELLE_CANDIDATE_SCHEMA,
    SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
)

_LOG = logging.getLogger("missipy.git_exchange")
_LOCAL_PROCESS_REQUEST_TIMEOUT_SECONDS = 12.0


class GitExchangeComponent(Component):
    """Poll Git artifacts and send verified intake candidates to SDF."""

    __component_type_graph__ = GIT_EXCHANGE_TYPE_GRAPH
    __component_model_spec__ = GIT_EXCHANGE_COMPONENT_MODEL

    name = "component:git-exchange"

    def __init__(
        self,
        *,
        repository: str,
        branch: str,
        interval_seconds: float = 30.0,
    ) -> None:
        if not repository.strip():
            raise ValueError("repository must be non-empty")
        if not branch.strip():
            raise ValueError("branch must be non-empty")
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        self.repository = repository
        self.branch = branch
        self.interval_seconds = interval_seconds
        self._cell_access: Any | None = None
        self._event_loop: asyncio.AbstractEventLoop | None = None
        self._event_loop_thread_id: int | None = None
        self._status = "created"
        self._scan_count = 0
        self._last_scan: Mapping[str, Any] | None = None
        self._errors: list[str] = []
        self.processor = GitExchangeServerProcessor(
            repository=repository,
            branch=branch,
            github_api_json=self._github_api_json,
            publish_server_context=self._publish_server_context_cellular,
            publish_orientation_candidate=self._publish_orientation_candidate_cellular,
        )
        self.refined_artifact_receiver = GitExchangeRefinedArtifactReceiver(
            repository=repository,
        )
        self.watcher = GitExchangeArtifactWatcher(
            repository=repository,
            branch=branch,
            on_initial_artifact=self.processor,
            on_refined_artifact=self.refined_artifact_receiver,
            on_server_plan_context=self._handle_server_plan_context,
            on_copilot_orientation_candidate=self.processor.on_orientation_candidate,
            on_copilot_orientation_artifact=self._handle_copilot_orientation_artifact,
            interval_seconds=interval_seconds,
            github_api_json=self._github_api_json,
            on_error=self._record_error,
            on_scan=self._record_scan,
        )

    def bind_cell_access(self, cell_access: Any) -> None:
        """Receive the proxy-owned cellular facade; never retain a peer component."""
        if not callable(getattr(cell_access, "request_cell", None)):
            raise TypeError("cell_access must expose request_cell()")
        if self._cell_access is not None:
            raise RuntimeError("GitExchange cellular access is already bound")
        self._cell_access = cell_access
        self.processor.bind_cell_access(cell_access)
        self.refined_artifact_receiver.bind_cell_access(cell_access)

    async def initialize(self) -> None:
        self._event_loop = asyncio.get_running_loop()
        self._event_loop_thread_id = threading.get_ident()
        self._status = "ready"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)
        self._status = "running"
        while True:
            try:
                await self.watcher.scan_once()
            except Exception as exc:  # noqa: BLE001 - isolate transient Git failures
                self._record_error(exc)
            self._scan_count += 1
            await asyncio.sleep(self.interval_seconds)

    async def finalize(self) -> None:
        self._status = "stopped"
        self._event_loop = None
        self._event_loop_thread_id = None

    async def context(self) -> dict[str, Any]:
        return {
            "schema": "missipy.git_exchange_component_context.v2",
            "component_ref": self.name,
            "status": self._status,
            "repository": self.repository,
            "branch": self.branch,
            "interval_seconds": self.interval_seconds,
            "scan_count": self._scan_count,
            "last_scan": dict(self._last_scan) if self._last_scan is not None else None,
            "errors": tuple(self._errors[-8:]),
            "observation_errors": tuple(self.processor.observation_errors[-8:]),
            "capabilities": (
                "git.artifact.poll",
                "git.server_context.collect",
                "git.server_context.publish",
                "github.server_response_issue.create",
                "git.copilot_orientation.verify",
                "git.copilot_orientation.retrieve",
                "git.copilot_orientation.persist",
                "sdf.poubelle.intake.candidate.publish",
            ),
        }

    async def _handle_server_plan_context(
        self,
        context: GitExchangeServerPlanArtifactContext,
    ) -> None:
        await self._request_sdf_intake_candidate(
            candidate_kind="legacy_server_plan",
            artifact=context.artifact,
            initial_artifact=context.initial_artifact,
            source_revision=context.source_revision,
        )

    async def _handle_copilot_orientation_artifact(
        self,
        context: GitExchangeCopilotOrientationArtifactContext,
    ) -> None:
        await self._request_sdf_intake_candidate(
            candidate_kind="copilot_orientation",
            artifact=context.artifact,
            server_context=context.server_context,
            source_revision=context.source_revision,
        )

    async def _request_sdf_intake_candidate(
        self,
        *,
        candidate_kind: str,
        artifact: Mapping[str, Any],
        source_revision: str,
        server_context: Mapping[str, Any] | None = None,
        initial_artifact: Mapping[str, Any] | None = None,
    ) -> Mapping[str, Any]:
        """Pass a verified Git artifact candidate to SDF over CELL_MESSAGE."""
        if self._cell_access is None:
            raise RuntimeError("GitExchange cellular access is not bound")
        if candidate_kind == "copilot_orientation":
            if not isinstance(server_context, Mapping) or initial_artifact is not None:
                raise TypeError("orientation candidate requires server_context only")
            predecessor = {"server_context": dict(server_context)}
        elif candidate_kind == "legacy_server_plan":
            if not isinstance(initial_artifact, Mapping) or server_context is not None:
                raise TypeError("legacy candidate requires initial_artifact only")
            predecessor = {"initial_artifact": dict(initial_artifact)}
        else:
            raise ValueError("unsupported Poubelle candidate kind")
        if not isinstance(source_revision, str) or not source_revision.startswith("git-commit:"):
            raise ValueError("candidate source_revision must identify a Git commit")
        response = await self._cell_access.request_cell(
            SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
            {
                "kind": SDF_POUBELLE_CANDIDATE_KIND,
                "schema": SDF_POUBELLE_CANDIDATE_SCHEMA,
                "candidate_kind": candidate_kind,
                "artifact": dict(artifact),
                "source_revision": source_revision,
                **predecessor,
            },
            timeout=POUBELLE_INTAKE_REQUEST_TIMEOUT_SECONDS,
            metadata={
                "operation": SDF_POUBELLE_CANDIDATE_KIND,
                "candidate_kind": candidate_kind,
                "source_revision": source_revision,
                "scheduler_authorization_granted": False,
            },
        )
        if response.source != SDF_RESEARCH_SPECIALIST_COMPONENT_REF or response.dest != self.name:
            raise RuntimeError("SDF candidate acknowledgement source or destination mismatch")
        result = response.payload
        expected_invocation_dispatch = candidate_kind == "copilot_orientation"
        expected_status = (
            "invocation_dispatched"
            if expected_invocation_dispatch
            else "intake_proposed"
        )
        if (
            not isinstance(result, Mapping)
            or result.get("kind") != "sdf.poubelle.intake.ack"
            or result.get("schema") != "missipy.sdf.poubelle_intake_ack.v1"
            or result.get("status") != expected_status
            or result.get("candidate_kind") != candidate_kind
            or result.get("approval_state") != "proposed"
            or result.get("invocation_dispatched") is not expected_invocation_dispatch
            or result.get("readback_verified") is not True
            or result.get("analysis_dispatched") is not False
            or result.get("scheduler_admission_granted") is not False
            or (
                expected_invocation_dispatch
                and (
                    result.get("project_snapshot_readback_verified") is not True
                    or result.get("sdf_invocation_readback_verified") is not True
                    or not isinstance(result.get("sdf_invocation_ref"), str)
                    or not result["sdf_invocation_ref"].startswith(
                        "sdf-intake-invocation:"
                    )
                )
            )
        ):
            raise RuntimeError("SDF did not acknowledge the verified intake handoff")
        return dict(result)

    def _github_api_json(self, endpoint: str) -> Mapping[str, Any]:
        """Read a repository-scoped GitHub REST endpoint through the child cell."""
        request = LocalProcessRequest(
            operation=LOCAL_PROCESS_GITHUB_API_READ_OPERATION,
            endpoint=endpoint,
        )
        return self._request_local_process(request)

    def _publish_server_context_cellular(
        self,
        initial_envelope: Mapping[str, Any],
        component_snapshots: tuple[Mapping[str, Any], ...],
        issue_number: int,
        cycle_ordinal: int,
    ) -> Mapping[str, Any]:
        """Delegate the bounded publisher process to the child LocalProcess cell."""
        request = LocalProcessRequest(
            operation=LOCAL_PROCESS_GITHUB_SERVER_CONTEXT_PUBLISH_OPERATION,
            issue_number=issue_number,
            issue_cycle_ordinal=cycle_ordinal,
            branch=self.branch,
            initial_envelope=initial_envelope,
            component_snapshots=component_snapshots,
        )
        return self._request_local_process(request)

    def _publish_orientation_candidate_cellular(
        self,
        candidate: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        """Delegate orientation verification/publication to the LocalProcess child."""
        request = LocalProcessRequest(
            operation=LOCAL_PROCESS_GITHUB_COPILOT_ORIENTATION_PUBLISH_OPERATION,
            branch=self.branch,
            candidate_envelope=candidate,
        )
        return self._request_local_process(request)

    def _request_local_process(
        self,
        request: LocalProcessRequest,
    ) -> Mapping[str, Any]:
        if self._cell_access is None:
            raise RuntimeError("GitExchange cellular access is not bound")
        if self._event_loop is None or not self._event_loop.is_running():
            raise RuntimeError("GitExchange event loop is not active")
        if threading.get_ident() == self._event_loop_thread_id:
            raise RuntimeError(
                "GitHub local-process bridge must run outside the Scheduler loop"
            )
        future = asyncio.run_coroutine_threadsafe(
            self._cell_access.request_cell(
                "component:local-process",
                request.to_mapping(),
                timeout=_LOCAL_PROCESS_REQUEST_TIMEOUT_SECONDS,
            ),
            self._event_loop,
        )
        try:
            response = future.result(timeout=_LOCAL_PROCESS_REQUEST_TIMEOUT_SECONDS)
        except FutureTimeoutError as exc:
            future.cancel()
            raise TimeoutError("GitHub local-process request timed out") from exc
        payload = getattr(response, "payload", None)
        if not isinstance(payload, Mapping) or payload.get("ok") is not True:
            error = payload.get("error") if isinstance(payload, Mapping) else None
            raise RuntimeError(
                "GitHub local-process request failed"
                + (f": {error}" if isinstance(error, str) else "")
            )
        value = payload.get("result")
        if not isinstance(value, Mapping):
            raise TypeError("GitHub API response must be an object")
        return value

    def _record_error(self, error: Exception) -> None:
        detail = f"{type(error).__name__}: {error}"
        self._errors.append(detail)
        if len(self._errors) > 64:
            del self._errors[:-64]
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


__all__ = ("GitExchangeComponent",)
