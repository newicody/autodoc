"""Independent Scheduler B component owning GitHub Issue intake."""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import AsyncGenerator, Mapping
from concurrent.futures import TimeoutError as FutureTimeoutError
from typing import Any

from context.git_exchange_artifact_watcher import (
    GitExchangeCopilotOrientationArtifactContext,
    GitExchangeServerPlanArtifactContext,
)
from context.github_issue_project_graphql_lineage_resolver_0289 import (
    GitHubIssueProjectGraphQLLineageResolver,
)
from context.github_project_v2_status_reconciler_0289 import (
    GitHubProjectV2StatusReconciler,
)
from context.poubelle_intake_processor_0308 import PoubelleIntakeProcessor
from contracts.component import Component
from contracts.event import CellMessageResponse, Event, EventType
from contracts.local_process import (
    LOCAL_PROCESS_GITHUB_API_READ_OPERATION,
    LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
    LOCAL_PROCESS_GITHUB_ISSUE_BODY_UPDATE_OPERATION,
    LocalProcessRequest,
)
from contracts.poubelle_intake import (
    GIT_EXCHANGE_COMPONENT_REF,
    POUBELLE_CANDIDATE_KINDS,
    POUBELLE_COMPONENT_REF,
    POUBELLE_INTAKE_PARAMETERS_SCHEMA,
    POUBELLE_INTAKE_REQUEST_KIND,
    POUBELLE_INTAKE_REQUEST_SCHEMA,
    POUBELLE_INTAKE_RESULT_KIND,
    POUBELLE_INTAKE_RESULT_SCHEMA,
    SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
    build_poubelle_intake_request_ref,
)
from contracts.sdf_intake_invocation_0301 import (
    SDF_INTAKE_INVOCATION_ACK_KIND,
    SDF_INTAKE_INVOCATION_ACK_SCHEMA,
    SDF_INTAKE_INVOCATION_COMMAND_KIND,
    SDF_INTAKE_INVOCATION_COMMAND_SCHEMA,
    SDF_INTAKE_INVOCATION_STATES,
)

_LOG = logging.getLogger("missipy.poubelle")
_LOCAL_PROCESS_REQUEST_TIMEOUT_SECONDS = 12.0


class PoubelleComponentError(RuntimeError):
    """Raised when Poubelle cannot persist or dispatch a verified intake."""


class PoubelleComponent(Component):
    """Own GitHub Issue lineage, intake persistence and ProjectV2 status projection."""

    name = POUBELLE_COMPONENT_REF

    def __init__(
        self,
        *,
        repository: str,
        base_revision_ref: str,
        project_v2_id: str | None = None,
        project_v2_status_field_id: str | None = None,
        interval_seconds: float = 30.0,
    ) -> None:
        if not isinstance(repository, str) or not repository.strip() or "/" not in repository:
            raise ValueError("repository must be a non-empty owner/name value")
        if (
            not isinstance(base_revision_ref, str)
            or not base_revision_ref.startswith("context-revision:")
        ):
            raise ValueError("base_revision_ref must be a context-revision reference")
        if (
            isinstance(interval_seconds, bool)
            or not isinstance(interval_seconds, (int, float))
            or interval_seconds <= 0
        ):
            raise ValueError("interval_seconds must be positive")
        if project_v2_id is not None and not project_v2_id.startswith("PVT_"):
            raise ValueError("project_v2_id must be a ProjectV2 node ID")
        if (project_v2_id is None) != (project_v2_status_field_id is None):
            raise ValueError("ProjectV2 ID and Status field ID must be configured together")
        if (
            project_v2_status_field_id is not None
            and not project_v2_status_field_id.startswith("PVTSSF_")
        ):
            raise ValueError("project_v2_status_field_id must identify a Status field")

        self.repository = repository.strip()
        self.base_revision_ref = base_revision_ref
        self.project_v2_id = project_v2_id
        self.project_v2_status_field_id = project_v2_status_field_id
        self.interval_seconds = float(interval_seconds)
        self._cell_access: Any | None = None
        self._event_loop: asyncio.AbstractEventLoop | None = None
        self._event_loop_thread_id: int | None = None
        self._status = "created"
        self._intake_count = 0
        self._last_intake_receipt: Mapping[str, object] | None = None
        self._last_sdf_invocation_ack: Mapping[str, object] | None = None
        self._last_reconciliation: Mapping[str, object] | None = None
        self._errors: list[str] = []

        self.lineage_resolver = GitHubIssueProjectGraphQLLineageResolver(
            repository=self.repository,
            graphql_query=self._graphql_query,
        )
        self.project_v2_reconciler = (
            GitHubProjectV2StatusReconciler(
                repository=self.repository,
                project_id=project_v2_id,
                status_field_id=project_v2_status_field_id,
                resolve_issue_root=self.lineage_resolver.resolve_issue_root,
                graphql_query=self._graphql_query,
                github_api_json=self._github_api_json,
                github_issue_body_update=self._github_issue_body_update,
            )
            if project_v2_id is not None and project_v2_status_field_id is not None
            else None
        )
        self.intake_processor = PoubelleIntakeProcessor(
            repository=self.repository,
            lineage_resolver=self.lineage_resolver,
            project_id=project_v2_id,
            issue_reader=self._github_api_json,
            base_revision_ref=self.base_revision_ref,
        )

    def bind_cell_access(self, cell_access: Any) -> None:
        """Bind Poubelle's own proxy-scoped cellular client."""
        if not callable(getattr(cell_access, "request_cell", None)):
            raise TypeError("cell_access must expose request_cell()")
        if not callable(getattr(cell_access, "emit_event", None)):
            raise TypeError("cell_access must expose emit_event()")
        data_blocks = getattr(cell_access, "data_blocks", None)
        if (
            not callable(getattr(data_blocks, "create", None))
            or not callable(getattr(data_blocks, "release", None))
        ):
            raise TypeError(
                "cell_access must expose create() and release() for data-block access"
            )
        if self._cell_access is not None:
            raise RuntimeError("Poubelle cellular access is already bound")
        self._cell_access = cell_access
        self.intake_processor.bind_cell_access(cell_access)
        if self.project_v2_reconciler is not None:
            self.project_v2_reconciler.bind_cell_access(cell_access)

    async def initialize(self) -> None:
        self._event_loop = asyncio.get_running_loop()
        self._event_loop_thread_id = threading.get_ident()
        self._status = "ready"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)
        self._status = "running"
        while True:
            if self.project_v2_reconciler is not None:
                try:
                    self._last_reconciliation = await self.project_v2_reconciler.reconcile()
                except Exception as exc:  # noqa: BLE001 - isolate projection failures
                    self._record_error(exc)
            await asyncio.sleep(self.interval_seconds)

    async def finalize(self) -> None:
        self._status = "stopped"
        self._event_loop = None
        self._event_loop_thread_id = None

    async def context(self) -> dict[str, Any]:
        return {
            "schema": "missipy.poubelle_component_context.v1",
            "component_ref": self.name,
            "status": self._status,
            "repository": self.repository,
            "base_revision_ref": self.base_revision_ref,
            "intake_count": self._intake_count,
            "last_intake_receipt": (
                dict(self._last_intake_receipt)
                if self._last_intake_receipt is not None
                else None
            ),
            "last_sdf_invocation_ack": (
                dict(self._last_sdf_invocation_ack)
                if self._last_sdf_invocation_ack is not None
                else None
            ),
            "project_v2_association": {
                "enabled": self.project_v2_id is not None,
                "project_id": self.project_v2_id,
                "status_field_id": self.project_v2_status_field_id,
                "controls_research_admission": False,
                "status_reconciliation_enabled": self.project_v2_reconciler is not None,
                "last_reconciliation": (
                    dict(self._last_reconciliation)
                    if self._last_reconciliation is not None
                    else None
                ),
            },
            "errors": tuple(self._errors[-8:]),
            "capabilities": (
                "github.issue.intake",
                "github.issue.lineage.verify",
                "github.issue.read",
                "github.intake.persist",
                "github.project_v2.status.reconcile",
            ),
        }

    async def on_cell_message(self, event: Event) -> CellMessageResponse:
        if self._cell_access is None:
            raise RuntimeError("Poubelle cellular access is not bound")
        if event.dest != self.name:
            raise ValueError("Poubelle request targets another component")
        operation = event.metadata.get("operation")
        if operation == SDF_INTAKE_INVOCATION_ACK_KIND:
            if event.source != SDF_RESEARCH_SPECIALIST_COMPONENT_REF:
                raise PermissionError(
                    "SDF invocation acknowledgements must originate from SDF"
                )
            payload = event.payload
            invocation_ref = (
                payload.get("invocation_ref")
                if isinstance(payload, Mapping)
                else None
            )
            if (
                event.request is not None
                or not isinstance(payload, Mapping)
                or payload.get("kind") != SDF_INTAKE_INVOCATION_ACK_KIND
                or payload.get("schema") != SDF_INTAKE_INVOCATION_ACK_SCHEMA
                or not isinstance(invocation_ref, str)
                or not invocation_ref.startswith("sdf-intake-invocation:")
                or event.correlation_id != invocation_ref
                or event.metadata.get("invocation_ref") != invocation_ref
                or not isinstance(payload.get("status"), str)
                or payload.get("status") not in SDF_INTAKE_INVOCATION_STATES
                or not isinstance(payload.get("status_revision_ref"), str)
                or not payload["status_revision_ref"].startswith("context-revision:")
                or isinstance(payload.get("status_sequence"), bool)
                or not isinstance(payload.get("status_sequence"), int)
                or payload["status_sequence"] < 1
                or payload.get("readback_verified") is not True
                or not isinstance(payload.get("analysis_started"), bool)
                or payload.get("scheduler_admission_granted") is not False
                or event.metadata.get("scheduler_authorization_granted") is not False
            ):
                raise ValueError("SDF invocation acknowledgement is invalid or uncorrelated")
            self._last_sdf_invocation_ack = dict(payload)
            return CellMessageResponse(
                payload={
                    "kind": "poubelle.sdf.invocation.ack.received",
                    "invocation_ref": invocation_ref,
                    "recorded": True,
                }
            )
        if event.source != GIT_EXCHANGE_COMPONENT_REF:
            raise PermissionError(
                "Poubelle intake requests must originate from GitExchange"
            )
        if operation != POUBELLE_INTAKE_REQUEST_KIND:
            raise PermissionError("Poubelle request lacks its declared operation")
        payload = event.payload
        if (
            not isinstance(payload, Mapping)
            or payload.get("kind") != POUBELLE_INTAKE_REQUEST_KIND
            or payload.get("schema") != POUBELLE_INTAKE_REQUEST_SCHEMA
        ):
            raise ValueError("unsupported Poubelle intake request")
        candidate_kind = payload.get("candidate_kind")
        source_revision = payload.get("source_revision")
        if (
            not isinstance(candidate_kind, str)
            or candidate_kind not in POUBELLE_CANDIDATE_KINDS
            or not isinstance(source_revision, str)
            or not source_revision.startswith("git-commit:")
            or event.metadata.get("candidate_kind") != candidate_kind
            or event.metadata.get("source_revision") != source_revision
        ):
            raise ValueError("Poubelle candidate identity or source revision is invalid")
        parameters = payload.get("parameters")
        analysis_enabled = candidate_kind == "copilot_orientation"
        if (
            not isinstance(parameters, Mapping)
            or parameters.get("schema") != POUBELLE_INTAKE_PARAMETERS_SCHEMA
            or parameters.get("approval_state") != "proposed"
            or parameters.get("require_human_approval") is not False
            or parameters.get("analysis_enabled") is not analysis_enabled
            or parameters.get("scheduler_admission_enabled") is not False
        ):
            raise PermissionError(
                "Poubelle requires proposed intake without human approval, "
                "analysis enabled only for Copilot orientation, and Scheduler admission disabled"
            )
        request_ref = payload.get("request_ref")
        artifact = payload.get("artifact")
        if not isinstance(artifact, Mapping):
            raise TypeError("Poubelle request must carry a Git artifact")
        if (
            not isinstance(request_ref, str)
            or not request_ref.strip()
            or event.metadata.get("request_ref") != request_ref
        ):
            raise ValueError("Poubelle request_ref must be present and correlated")
        if request_ref != build_poubelle_intake_request_ref(
            str(candidate_kind), artifact, source_revision,
        ):
            raise ValueError("Poubelle request_ref does not match the candidate identity")
        if candidate_kind == "copilot_orientation":
            predecessor = payload.get("server_context")
            if not isinstance(predecessor, Mapping):
                raise TypeError("orientation intake requires its exact server_context")
            result = await self.intake_processor.accept_orientation(
                GitExchangeCopilotOrientationArtifactContext(
                    artifact=artifact,
                    server_context=predecessor,
                    source_revision=source_revision,
                )
            )
        else:
            predecessor = payload.get("initial_artifact")
            if not isinstance(predecessor, Mapping):
                raise TypeError("legacy plan intake requires its initial artifact")
            result = await self.intake_processor(
                GitExchangeServerPlanArtifactContext(
                    artifact=artifact,
                    initial_artifact=predecessor,
                    source_revision=source_revision,
                )
            )

        if (
            not isinstance(result, Mapping)
            or result.get("status") != "proposed"
            or result.get("approval_state") != "proposed"
            or result.get("readback_verified") is not True
            or result.get("project_snapshot_readback_verified") is not True
            or result.get("analysis_dispatched") is not False
            or result.get("scheduler_authorization_granted") is not False
        ):
            raise PoubelleComponentError(
                "Poubelle did not return a verified proposal receipt"
            )

        if candidate_kind == "copilot_orientation":
            command = result.get("sdf_invocation_command")
            invocation_ref = (
                command.get("invocation_ref")
                if isinstance(command, Mapping)
                else None
            )
            request = command.get("request") if isinstance(command, Mapping) else None
            authoritative_issue = (
                command.get("authoritative_issue")
                if isinstance(command, Mapping)
                else None
            )
            if (
                not isinstance(command, Mapping)
                or command.get("kind") != SDF_INTAKE_INVOCATION_COMMAND_KIND
                or command.get("schema") != SDF_INTAKE_INVOCATION_COMMAND_SCHEMA
                or not isinstance(invocation_ref, str)
                or not invocation_ref.startswith("sdf-intake-invocation:")
                or not isinstance(request, Mapping)
                or request.get("invocation_ref") != invocation_ref
                or request.get("intake_ref") != result.get("intake_ref")
                or request.get("intake_revision_ref") != result.get("intake_revision_ref")
                or not isinstance(authoritative_issue, Mapping)
                or result.get("sdf_invocation_ref") != invocation_ref
                or result.get("sdf_invocation_readback_verified") is not True
            ):
                raise PoubelleComponentError(
                    "Poubelle SDF invocation command failed durable identity checks"
                )
            published_handles = await self._cell_access.emit_event(
                Event(
                    type=EventType.CELL_MESSAGE,
                    source=self.name,
                    dest=SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
                    payload=dict(command),
                    correlation_id=invocation_ref,
                    metadata={
                        "operation": SDF_INTAKE_INVOCATION_COMMAND_KIND,
                        "invocation_ref": invocation_ref,
                        "intake_ref": request.get("intake_ref"),
                        "work_package_ref": request.get("work_package_ref"),
                        "authoritative_request_digest": request.get(
                            "authoritative_request_digest"
                        ),
                        "scheduler_authorization_granted": False,
                    },
                )
            )
            for handle in published_handles:
                self._cell_access.data_blocks.release(handle.handle_id)
            result = {
                **{
                    key: value
                    for key, value in result.items()
                    if key != "sdf_invocation_command"
                },
                "invocation_dispatched": True,
            }
        else:
            if any(
                key in result
                for key in (
                    "sdf_invocation_command",
                    "sdf_invocation_ref",
                    "sdf_invocation_readback_verified",
                )
            ):
                raise PoubelleComponentError(
                    "legacy server-plan intake cannot dispatch an SDF invocation"
                )
            result = {**dict(result), "invocation_dispatched": False}

        receipt = {
            "kind": POUBELLE_INTAKE_RESULT_KIND,
            "schema": POUBELLE_INTAKE_RESULT_SCHEMA,
            "request_ref": request_ref,
            "candidate_kind": candidate_kind,
            **dict(result),
        }
        self._intake_count += 1
        self._last_intake_receipt = receipt
        return CellMessageResponse(payload=receipt)

    def _graphql_query(
        self,
        query: str,
        variables: Mapping[str, object],
    ) -> Mapping[str, Any]:
        request = LocalProcessRequest(
            operation=LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
            query=query,
            variables=variables,
        )
        return self._request_local_process(request)

    def _github_api_json(self, endpoint: str) -> Mapping[str, Any]:
        request = LocalProcessRequest(
            operation=LOCAL_PROCESS_GITHUB_API_READ_OPERATION,
            endpoint=endpoint,
        )
        return self._request_local_process(request)

    def _github_issue_body_update(
        self,
        issue_number: int,
        body: str,
    ) -> Mapping[str, Any]:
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
            raise RuntimeError("Poubelle cellular access is not bound")
        if self._event_loop is None or not self._event_loop.is_running():
            raise RuntimeError("Poubelle event loop is not active")
        if threading.get_ident() == self._event_loop_thread_id:
            raise RuntimeError("Poubelle LocalProcess bridge must run outside the Scheduler loop")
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
            raise TimeoutError("Poubelle LocalProcess request timed out") from exc
        response_payload = getattr(response, "payload", None)
        if (
            not isinstance(response_payload, Mapping)
            or response_payload.get("ok") is not True
        ):
            detail = response_payload.get("error") if isinstance(response_payload, Mapping) else None
            raise RuntimeError(
                "Poubelle LocalProcess request failed"
                + (f": {detail}" if isinstance(detail, str) else "")
            )
        result = response_payload.get("result")
        if not isinstance(result, Mapping):
            raise TypeError("GitHub API response must be an object")
        return result

    def _record_error(self, error: Exception) -> None:
        detail = f"{type(error).__name__}: {error}"
        self._errors.append(detail)
        if len(self._errors) > 64:
            del self._errors[:-64]
        _LOG.exception("Poubelle operation failed for %s: %s", self.repository, error)


__all__ = ("PoubelleComponent", "PoubelleComponentError")
