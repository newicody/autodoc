"""Git Exchange as a polling component of the canonical Scheduler B."""
from __future__ import annotations

import asyncio
import logging
import subprocess
import threading
from collections.abc import AsyncGenerator, Callable, Mapping
from concurrent.futures import TimeoutError as FutureTimeoutError
from typing import Any

from context.git_exchange_artifact_watcher import (
    GitExchangeArtifactWatcher,
    GitExchangeCopilotOrientationArtifactContext,
    GitExchangeServerPlanArtifactContext,
)
from context.git_exchange_refined_artifact_receiver import (
    GitExchangeRefinedArtifactReceiver,
)
from context.git_exchange_server_plan_project_cellular_intake_0289 import (
    GitExchangeServerPlanProjectCellularIntake,
)
from context.git_exchange_server_processor import GitExchangeServerProcessor
from context.github_issue_project_graphql_lineage_resolver_0289 import (
    GitHubIssueProjectGraphQLLineageResolver,
)
from context.github_project_v2_status_reconciler_0289 import (
    GitHubProjectV2StatusReconciler,
)
from contracts.component import Component
from contracts.event import Event, EventType
from contracts.local_process import (
    LOCAL_PROCESS_GITHUB_API_READ_OPERATION,
    LOCAL_PROCESS_GITHUB_COPILOT_ORIENTATION_PUBLISH_OPERATION,
    LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
    LOCAL_PROCESS_GITHUB_ISSUE_BODY_UPDATE_OPERATION,
    LOCAL_PROCESS_GITHUB_SERVER_CONTEXT_PUBLISH_OPERATION,
    LocalProcessRequest,
)

_LOG = logging.getLogger("missipy.git_exchange")
_LOCAL_PROCESS_REQUEST_TIMEOUT_SECONDS = 12.0


class GitExchangeComponent(Component):
    """Poll Git artifacts, collect server context and intake Copilot proposals."""

    name = "component:git-exchange"

    def __init__(
        self,
        *,
        scheduler: Any,
        repository: str,
        branch: str,
        interval_seconds: float = 30.0,
        run_process: Callable[..., Any] = subprocess.run,
        project_v2_id: str | None = None,
        project_v2_status_field_id: str | None = None,
    ) -> None:
        if not callable(getattr(scheduler, "emit", None)):
            raise TypeError("scheduler must expose emit(Event)")
        if not repository.strip():
            raise ValueError("repository must be non-empty")
        if not branch.strip():
            raise ValueError("branch must be non-empty")
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        if project_v2_id is not None and not project_v2_id.startswith("PVT_"):
            raise ValueError("project_v2_id must be a ProjectV2 node ID")
        if (project_v2_id is None) != (project_v2_status_field_id is None):
            raise ValueError(
                "ProjectV2 ID and explicit Status field ID must be configured together"
            )
        if (
            project_v2_status_field_id is not None
            and not project_v2_status_field_id.startswith("PVTSSF_")
        ):
            raise ValueError(
                "project_v2_status_field_id must identify a ProjectV2 Status field"
            )
        self.scheduler = scheduler
        self.repository = repository
        self.branch = branch
        self.interval_seconds = interval_seconds
        self.project_v2_id = project_v2_id
        self.project_v2_status_field_id = project_v2_status_field_id
        self._run_process = run_process
        self._cell_access: Any | None = None
        self._event_loop: asyncio.AbstractEventLoop | None = None
        self._event_loop_thread_id: int | None = None
        self._status = "created"
        self._scan_count = 0
        self._last_scan: Mapping[str, Any] | None = None
        self._errors: list[str] = []
        self.processor = GitExchangeServerProcessor(
            scheduler=scheduler,
            repository=repository,
            branch=branch,
            run_process=run_process,
            github_api_json=self._github_api_json,
            publish_server_context=self._publish_server_context_cellular,
            publish_orientation_candidate=self._publish_orientation_candidate_cellular,
        )
        self.server_plan_lineage_resolver = GitHubIssueProjectGraphQLLineageResolver(
            repository=repository,
            graphql_query=self._graphql_query,
        )
        self.project_v2_reconciler = (
            GitHubProjectV2StatusReconciler(
                repository=repository, project_id=project_v2_id,
                status_field_id=project_v2_status_field_id, scheduler=scheduler,
                resolve_issue_root=self.server_plan_lineage_resolver.resolve_issue_root,
                graphql_query=self._graphql_query,
                github_api_json=self._github_api_json,
                github_issue_body_update=self._github_issue_body_update,
                run_process=run_process,
            )
            if project_v2_id is not None and project_v2_status_field_id is not None
            else None
        )
        self.project_intake = GitExchangeServerPlanProjectCellularIntake(
            repository=repository,
            scheduler=scheduler,
            lineage_resolver=self.server_plan_lineage_resolver,
            project_id=project_v2_id,
        )
        refined_receiver = GitExchangeRefinedArtifactReceiver(
            repository=repository,
            scheduler=scheduler,
        )
        self.watcher = GitExchangeArtifactWatcher(
            repository=repository,
            branch=branch,
            on_initial_artifact=self.processor,
            on_refined_artifact=refined_receiver,
            on_server_plan_context=self._handle_server_plan_context,
            on_copilot_orientation_candidate=self.processor.on_orientation_candidate,
            on_copilot_orientation_artifact=self._handle_copilot_orientation_artifact,
            interval_seconds=interval_seconds,
            run_process=run_process,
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
            if self.project_v2_reconciler is not None:
                try:
                    await self.project_v2_reconciler.reconcile()
                except Exception as exc:  # noqa: BLE001 - isolate board polling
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
            "project_v2_association": {
                "enabled": self.project_v2_id is not None,
                "project_id": self.project_v2_id,
                "status_field_id": self.project_v2_status_field_id,
                "controls_research_admission": False,
                "status_reconciliation_enabled": self.project_v2_reconciler is not None,
                "last_reconciliation": (
                    dict(self.project_v2_reconciler.last_receipt)
                    if self.project_v2_reconciler is not None
                    and self.project_v2_reconciler.last_receipt is not None else None
                ),
            },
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
                *(
                    (
                        "github.project_v2.status.poll",
                        "github.project_v2.status.persist",
                        "github.issue.context.publish",
                    )
                    if self.project_v2_reconciler is not None else ()
                ),
            ),
        }

    async def _handle_server_plan_context(
        self,
        context: GitExchangeServerPlanArtifactContext,
    ) -> None:
        await self.project_intake(context)

    async def _handle_copilot_orientation_artifact(
        self,
        context: GitExchangeCopilotOrientationArtifactContext,
    ) -> None:
        await self.project_intake.accept_orientation(context)

    def _graphql_query(
        self,
        query: str,
        variables: Mapping[str, object],
    ) -> Mapping[str, Any]:
        """Bridge synchronous GraphQL callers to the child process cell."""
        request = LocalProcessRequest(
            operation=LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
            query=query,
            variables=variables,
        )
        return self._request_local_process(request)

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

    def _github_issue_body_update(self, issue_number: int, body: str) -> Mapping[str, Any]:
        """Update one Issue body in the configured repository through LocalProcess."""
        request = LocalProcessRequest(
            operation=LOCAL_PROCESS_GITHUB_ISSUE_BODY_UPDATE_OPERATION,
            issue_number=issue_number,
            body=body,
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
