"""Typed client for the autonomous PostgreSQL cellular component.

Callers use the component's existing cellular request/reply transport. Command
metadata stays small and JSON-compatible; optional bulk inputs and results are
transferred in separate DataHandle-referenced memfd blocks.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, cast

from context.context_revision_sql_authority_0287 import (
    CONTEXT_AUTHORITY_OBJECT_SCHEMA,
    CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    ContextAuthorityObject,
    ContextRevision,
    ContextRevisionMembership,
)
from context.github_research_scheduler_command_0287 import (
    GitHubResearchSchedulerCommand,
    decode_github_research_scheduler_command,
)
from context.scheduler_task_launch_sql_authority_0287 import (
    SchedulerTaskAdmissionSqlSnapshot,
)
from contracts.component_hierarchy import ComponentHierarchy
from contracts.data_handle import DataHandle
from contracts.event import Event
from contracts.sdf_specialist_recovery import SDFSearchCheckpoint
from contracts.sdf_specialist_recovery_codec import (
    sdf_canonical_json_bytes,
    sdf_canonical_mapping_digest,
    sdf_search_checkpoint_from_mapping,
    sdf_search_checkpoint_to_mapping,
)
from contracts.specialist_e5_profile import (
    SPECIALIST_E5_PROFILE_SCHEMA,
    E5EmbeddingSpace,
    SpecialistE5Profile,
)
from contracts.specialist_memory_space import (
    SPECIALIST_MEMORY_SPACE_SCHEMA,
    SpecialistMemorySpace,
)
from kernel.linux_process_identity import LinuxProcessIdentity
from kernel.scheduler_canonical_continuation import SchedulerDurableGraphSnapshot
from kernel.scheduler_handler_execution import (
    SCHEDULER_HANDLER_RECOVERY_CANDIDATE_SCHEMA,
    SCHEDULER_HANDLER_RECOVERY_RECONCILIATION_SCHEMA,
    SchedulerHandlerCloseReceipt,
    SchedulerHandlerRecoveryCandidate,
    SchedulerHandlerRecoveryReconciliation,
    SchedulerHandlerRecoveryStatus,
)
from kernel.scheduler_handler_execution_completion import (
    SchedulerHandlerExecutionCommit,
)
from kernel.scheduler_task_admission import (
    SchedulerAdmissionReason,
    SchedulerAdmissionStatus,
    SchedulerBudgetCharge,
    SchedulerResourceRequirement,
    SchedulerResourceReservation,
    SchedulerTaskAdmissionDecision,
)
from kernel.scheduler_task_graph import (
    SchedulerTaskBarrier,
    SchedulerTaskBarrierKind,
    SchedulerTaskBranchCondition,
    SchedulerTaskBranchGate,
    SchedulerTaskBranchMode,
    SchedulerTaskBranchRule,
    SchedulerTaskGraph,
    SchedulerTaskGraphPromotion,
    SchedulerTaskReadiness,
    SchedulerTaskReadinessPlan,
)
from kernel.scheduler_task_launch_preparation import (
    SchedulerCommandBudgetMutation,
    SchedulerTaskLaunchCommit,
)
from kernel.scheduler_task_model import (
    SchedulerExecutionBoundary,
    SchedulerTask,
    SchedulerTaskAttempt,
    SchedulerTaskAttemptStart,
    SchedulerTaskAttemptState,
    SchedulerTaskDependency,
    SchedulerTaskDependencyKind,
    SchedulerTaskFailure,
    SchedulerTaskMutation,
    SchedulerTaskResult,
    SchedulerTaskState,
    SchedulerTaskTransition,
)

POSTGRESQL_COMMAND_KIND = "postgresql.command"
POSTGRESQL_COMMAND_SCHEMA = "missipy.postgresql.command.v1"
POSTGRESQL_RESULT_KIND = "postgresql.result"
POSTGRESQL_RESULT_ENVELOPE_SCHEMA = "missipy.postgresql.result-envelope.v1"
POSTGRESQL_RESULT_CONTENT_SCHEMA = "missipy.postgresql.result.v1"
POSTGRESQL_AUTHORITY_COMPONENT_REF = "component:love-postgresql-authority"


class PostgreSqlCellDataAccess(Protocol):
    """Data-block operations exposed by the component cell access facade."""

    def read(self, handle_id: str) -> bytes: ...

    def iter_chunks(self, handle_id: str) -> Iterator[bytes]: ...

    def release(self, handle_id: str) -> None: ...


class PostgreSqlCellAccess(Protocol):
    """Component-proxy cellular access with memfd-backed response blocks."""

    data_blocks: PostgreSqlCellDataAccess

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> Event: ...


class PostgreSqlSchedulerCellAccess(Protocol):
    """Scheduler's nested cell request surface for typed control and bulk data."""

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
        data_payload: bytes | None = None,
        data_handle_id: str | None = None,
        data_content_schema: str | None = None,
        data_zone: str = "scheduler-input",
    ) -> dict[str, object]: ...


class PostgreSqlCellClientError(RuntimeError):
    """A PostgreSQL cellular request failed or violated its typed contract."""


class PostgreSqlCellClient:
    """Issue allowlisted PostgreSQL operations without exposing SQL internals."""

    def __init__(
        self,
        access: PostgreSqlCellAccess | PostgreSqlSchedulerCellAccess,
        *,
        destination: str = POSTGRESQL_AUTHORITY_COMPONENT_REF,
        timeout: float = 10.0,
    ) -> None:
        if not isinstance(destination, str) or not destination.strip():
            raise ValueError("PostgreSQL component destination must be non-empty")
        if timeout <= 0:
            raise ValueError("PostgreSQL cellular timeout must be positive")
        self._access = access
        self._destination = destination
        self._timeout = timeout

    @property
    def supports_artifact_streams(self) -> bool:
        """Whether this client has component-scoped memfd data-block access."""
        return getattr(self._access, "data_blocks", None) is not None

    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        *,
        data_handles: tuple[DataHandle, ...] = (),
        data_payload: bytes | None = None,
        data_handle_id: str | None = None,
        data_content_schema: str | None = None,
        data_zone: str = "postgresql-input",
    ) -> dict[str, Any]:
        """Execute through a component proxy or Scheduler cell boundary.

        Component callers rehydrate a result DataHandle. Scheduler handlers
        receive the already verified JSON result mapping from request_cell().
        """
        if not isinstance(operation, str) or not operation.strip():
            raise ValueError("PostgreSQL operation must be non-empty")
        if not isinstance(arguments, Mapping):
            raise TypeError("PostgreSQL operation arguments must be a mapping")
        has_component_data_blocks = hasattr(self._access, "data_blocks")
        if data_handles and not has_component_data_blocks:
            raise PostgreSqlCellClientError(
                "Scheduler.request_cell does not accept caller-owned data blocks"
            )
        if data_payload is None:
            if data_handle_id is not None or data_content_schema is not None:
                raise PostgreSqlCellClientError(
                    "data_handle_id and data_content_schema require data_payload"
                )
        else:
            if has_component_data_blocks:
                raise PostgreSqlCellClientError(
                    "bulk payloads must enter through the canonical "
                    "Scheduler cell boundary"
                )
            if operation != "context.artifact.put":
                raise PostgreSqlCellClientError(
                    "Scheduler bulk input is reserved for context.artifact.put"
                )
            if (
                not isinstance(data_payload, bytes)
                or len(data_payload) > 8 * 1024 * 1024
                or not isinstance(data_handle_id, str)
                or not data_handle_id.startswith("block:")
                or not isinstance(data_content_schema, str)
                or not data_content_schema.startswith("missipy.")
                or not isinstance(data_zone, str)
                or not data_zone.strip()
            ):
                raise PostgreSqlCellClientError(
                    "Scheduler bulk payload metadata is incomplete or invalid"
                )
        if data_handles and data_payload is not None:
            raise PostgreSqlCellClientError(
                "component DataHandles and Scheduler bulk payloads "
                "are mutually exclusive"
            )
        command = {
            "kind": POSTGRESQL_COMMAND_KIND,
            "schema": POSTGRESQL_COMMAND_SCHEMA,
            "operation": operation,
            "arguments": dict(arguments),
        }
        try:
            request_metadata: dict[str, object] = {
                "service": "postgresql",
                "operation": operation,
            }
            if has_component_data_blocks:
                response = await cast(PostgreSqlCellAccess, self._access).request_cell(
                    self._destination,
                    command,
                    timeout=self._timeout,
                    metadata=request_metadata,
                    data_handles=tuple(data_handles),
                )
            elif data_payload is not None:
                response = await cast(
                    PostgreSqlSchedulerCellAccess,
                    self._access,
                ).request_cell(
                    self._destination,
                    command,
                    timeout=self._timeout,
                    metadata=request_metadata,
                    data_payload=data_payload,
                    data_handle_id=data_handle_id,
                    data_content_schema=data_content_schema,
                    data_zone=data_zone,
                )
            else:
                response = await cast(
                    PostgreSqlSchedulerCellAccess,
                    self._access,
                ).request_cell(
                    self._destination,
                    command,
                    timeout=self._timeout,
                    metadata=request_metadata,
                )
        except (TimeoutError, PermissionError, ValueError, RuntimeError) as exc:
            raise PostgreSqlCellClientError(
                f"PostgreSQL cellular operation failed: {type(exc).__name__}"
            ) from exc

        if isinstance(response, Mapping):
            return self._decode_scheduler_response(response, operation)

        try:
            envelope = response.payload
            if not isinstance(envelope, Mapping):
                raise PostgreSqlCellClientError(
                    "PostgreSQL response envelope must be an object"
                )
            if envelope.get("ok") is not True:
                error = envelope.get("error", "postgresql_operation_failed")
                raise PostgreSqlCellClientError(
                    f"PostgreSQL operation rejected: {error}"
                )
            if (
                envelope.get("kind") != POSTGRESQL_RESULT_KIND
                or envelope.get("schema") != POSTGRESQL_RESULT_ENVELOPE_SCHEMA
                or envelope.get("operation") != operation
            ):
                raise PostgreSqlCellClientError(
                    "PostgreSQL response envelope does not match the command"
                )

            handle_id = envelope.get("result_handle_id")
            if not isinstance(handle_id, str) or not response.data_handles:
                raise PostgreSqlCellClientError(
                    "PostgreSQL response must reference a result block"
                )
            result_handle = response.data_handles[0]
            if (
                result_handle.handle_id != handle_id
                or result_handle.content_schema != POSTGRESQL_RESULT_CONTENT_SCHEMA
                or result_handle.content_schema != envelope.get("result_content_schema")
                or result_handle.size_bytes != envelope.get("result_size_bytes")
                or result_handle.hash != envelope.get("result_hash")
            ):
                raise PostgreSqlCellClientError(
                    "PostgreSQL result metadata does not match its memfd block"
                )

            raw = self._access.data_blocks.read(handle_id)
            digest = "sha256:" + hashlib.sha256(raw).hexdigest()
            if len(raw) != result_handle.size_bytes or digest != result_handle.hash:
                raise PostgreSqlCellClientError(
                    "PostgreSQL result block failed size or digest verification"
                )
            try:
                result = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise PostgreSqlCellClientError(
                    "PostgreSQL result block is not valid UTF-8 JSON"
                ) from exc
            if not isinstance(result, dict):
                raise PostgreSqlCellClientError(
                    "PostgreSQL result block must decode to an object"
                )

            bulk_handle_id = envelope.get("bulk_result_handle_id")
            if operation == "context.artifact.get" and result.get("artifact") is not None:
                if len(response.data_handles) != 2 or not isinstance(bulk_handle_id, str):
                    raise PostgreSqlCellClientError(
                        "artifact.get must return its raw content in a second memfd block"
                    )
                bulk_handle = response.data_handles[1]
                declared = result.get("artifact_data_handle")
                if not isinstance(declared, Mapping):
                    raise PostgreSqlCellClientError(
                        "artifact.get result is missing its DataHandle metadata"
                    )
                if (
                    bulk_handle.handle_id != bulk_handle_id
                    or declared.get("handle_id") != bulk_handle.handle_id
                    or declared.get("content_schema") != bulk_handle.content_schema
                    or declared.get("size_bytes") != bulk_handle.size_bytes
                    or declared.get("hash") != bulk_handle.hash
                    or bulk_handle.content_schema != result["artifact"].get("content_schema_ref")
                    or bulk_handle.size_bytes != result["artifact"].get("byte_count")
                    or bulk_handle.hash != result["artifact"].get("content_digest")
                ):
                    raise PostgreSqlCellClientError(
                        "artifact descriptor does not match its raw memfd block"
                    )
                result["artifact_data_handle"] = bulk_handle.to_mapping()
                retained_handle_id = bulk_handle.handle_id
            else:
                if len(response.data_handles) != 1 or bulk_handle_id is not None:
                    raise PostgreSqlCellClientError(
                        "unexpected additional PostgreSQL result blocks"
                    )
                retained_handle_id = None
            return result
        finally:
            for handle in response.data_handles:
                if handle.handle_id != locals().get("retained_handle_id"):
                    self._release_quietly(handle.handle_id)

    @staticmethod
    def _decode_scheduler_response(
        response: Mapping[str, object],
        operation: str,
    ) -> dict[str, Any]:
        """Validate Scheduler's decoded service envelope and result object."""
        if response.get("ok") is not True:
            error = response.get("error", "postgresql_operation_failed")
            raise PostgreSqlCellClientError(
                f"PostgreSQL operation rejected: {error}"
            )
        if (
            response.get("kind") != POSTGRESQL_RESULT_KIND
            or response.get("schema") != POSTGRESQL_RESULT_ENVELOPE_SCHEMA
            or response.get("operation") != operation
        ):
            raise PostgreSqlCellClientError(
                "PostgreSQL response envelope does not match the command"
            )
        result = response.get("result")
        if not isinstance(result, Mapping):
            raise PostgreSqlCellClientError(
                "Scheduler PostgreSQL response must contain a result object"
            )
        values = dict(result)
        if "artifact_data_bytes" in values:
            artifact = values.get("artifact")
            handle = values.get("artifact_data_handle")
            raw = values.get("artifact_data_bytes")
            if (
                operation != "context.artifact.get"
                or not isinstance(artifact, Mapping)
                or not isinstance(handle, Mapping)
                or not isinstance(raw, bytes)
                or handle.get("content_schema") != artifact.get("content_schema_ref")
                or handle.get("size_bytes") != len(raw)
                or handle.get("hash") != artifact.get("content_digest")
                or "sha256:" + hashlib.sha256(raw).hexdigest()
                != artifact.get("content_digest")
            ):
                raise PostgreSqlCellClientError(
                    "Scheduler bulk artifact content failed its descriptor or digest check"
                )
        return values

    async def get_command(
        self,
        command_ref: str,
    ) -> GitHubResearchSchedulerCommand | None:
        """Read one typed command through the PostgreSQL component cell."""
        if not isinstance(command_ref, str) or not command_ref.strip():
            raise ValueError("command_ref doit être une référence non vide")
        result = await self.execute(
            "scheduler.command.get",
            {
                "schema": "missipy.scheduler.command_get.v1",
                "command_ref": command_ref,
            },
        )
        raw_command = result.get("command")
        if raw_command is None:
            return None
        try:
            return decode_github_research_scheduler_command(raw_command)
        except (TypeError, ValueError, RuntimeError) as exc:
            raise PostgreSqlCellClientError(
                f"commande Scheduler PostgreSQL invalide ({type(exc).__name__})"
            ) from exc

    async def claim_or_resume_active(
        self,
        *,
        scheduler_ref: str,
        claimed_at: str,
    ) -> str | None:
        result = await self.execute(
            "scheduler.command.claim_or_resume",
            {
                "schema": "missipy.scheduler.command_claim_or_resume.v1",
                "scheduler_ref": scheduler_ref,
                "claimed_at": claimed_at,
            },
        )
        command_ref = result.get("command_ref")
        if command_ref is not None and not isinstance(command_ref, str):
            raise PostgreSqlCellClientError("command_ref SQL mal typé")
        return command_ref

    async def load_snapshot(
        self,
        *,
        command_ref: str,
        scheduler_ref: str,
        loaded_at: str,
    ) -> SchedulerDurableGraphSnapshot:
        result = await self.execute(
            "scheduler.continuation.snapshot.load",
            {
                "schema": "missipy.scheduler.continuation_snapshot_load.v1",
                "command_ref": command_ref,
                "scheduler_ref": scheduler_ref,
                "loaded_at": loaded_at,
            },
        )
        snapshot = result.get("snapshot")
        return decode_scheduler_snapshot(snapshot)

    async def put_initial_graph(
        self,
        *,
        graph: SchedulerTaskGraph,
        scheduler_ref: str,
        source_transaction_ref: str,
    ) -> SchedulerDurableGraphSnapshot:
        """Register and read back an initial graph through PostgreSQL CELL_MESSAGE."""
        if not isinstance(graph, SchedulerTaskGraph):
            raise TypeError("graph doit être SchedulerTaskGraph")
        result = await self.execute(
            "scheduler.continuation.graph.initial.put",
            {
                "schema": "missipy.scheduler.continuation_graph_initial_put.v1",
                "graph": encode_scheduler_graph(graph),
                "scheduler_ref": scheduler_ref,
                "source_transaction_ref": source_transaction_ref,
            },
        )
        return decode_scheduler_snapshot(result.get("snapshot"))

    async def commit_promotion(
        self,
        *,
        snapshot: SchedulerDurableGraphSnapshot,
        promotion: SchedulerTaskGraphPromotion,
        committed_at: str,
        actor_ref: str,
        cause_ref: str,
    ) -> SchedulerDurableGraphSnapshot:
        result = await self.execute(
            "scheduler.continuation.promotion.commit",
            {
                "schema": "missipy.scheduler.continuation_promotion_commit.v1",
                "snapshot": encode_scheduler_snapshot(snapshot),
                "promotion": encode_scheduler_promotion(promotion),
                "committed_at": committed_at,
                "actor_ref": actor_ref,
                "cause_ref": cause_ref,
            },
        )
        return decode_scheduler_snapshot(result.get("snapshot"))

    async def load_task_admission_inputs(
        self,
        *,
        command_ref: str,
        scheduler_ref: str,
    ) -> SchedulerTaskAdmissionSqlSnapshot:
        """Read command-owned budget and resource inventory via the SQL component."""

        result = await self.execute(
            "scheduler.task.admission.inputs.read",
            {
                "schema": "missipy.scheduler.task_admission_inputs_read.v1",
                "command_ref": command_ref,
                "scheduler_ref": scheduler_ref,
            },
        )
        return SchedulerTaskAdmissionSqlSnapshot.from_mapping(
            result.get("snapshot")
        )

    async def commit_launch(
        self,
        *,
        scheduler_ref: str,
        plan: object,
        decision: object,
        task_before: SchedulerTask,
        attempt_start: SchedulerTaskAttemptStart,
        budget_mutation: SchedulerCommandBudgetMutation,
        reservation: SchedulerResourceReservation,
        handler_binding: object,
        committed_at: str,
        scheduler_process_identity: LinuxProcessIdentity | None = None,
    ) -> SchedulerTaskLaunchCommit:
        if scheduler_process_identity is not None and not isinstance(
            scheduler_process_identity, LinuxProcessIdentity
        ):
            raise PostgreSqlCellClientError(
                "scheduler_process_identity doit être LinuxProcessIdentity"
            )
        plan_digest = getattr(plan, "plan_digest", None)
        handler_ref = getattr(handler_binding, "handler_ref", None)
        descriptor = getattr(handler_binding, "descriptor", None)
        policy = getattr(descriptor, "execution_policy", None)
        provider_ref = getattr(policy, "provider_ref", None)
        execution_boundary = getattr(policy, "execution_boundary", None)
        if (
            not isinstance(plan_digest, str)
            or not isinstance(handler_ref, str)
            or not isinstance(provider_ref, str)
            or not isinstance(execution_boundary, SchedulerExecutionBoundary)
        ):
            raise PostgreSqlCellClientError(
                "le plan d'admission ou le binding d'exécution est mal formé"
            )
        result = await self.execute(
            "scheduler.task.launch.commit",
            {
                "schema": "missipy.scheduler.task_launch_commit_request.v2",
                "scheduler_ref": scheduler_ref,
                "admission_plan_digest": plan_digest,
                "decision": encode_scheduler_admission_decision(decision),
                "task_before": encode_scheduler_task(task_before),
                "attempt_start": encode_scheduler_attempt_start(attempt_start),
                "budget_mutation": encode_scheduler_budget_mutation(budget_mutation),
                "reservation": encode_scheduler_reservation(reservation),
                "handler_ref": handler_ref,
                "provider_ref": provider_ref,
                "execution_boundary": execution_boundary.value,
                "scheduler_process_identity": (
                    scheduler_process_identity.to_mapping()
                    if scheduler_process_identity is not None
                    else None
                ),
                "committed_at": committed_at,
            },
        )
        commit = result.get("commit")
        values = _wire_mapping(commit, "launch commit")
        return SchedulerTaskLaunchCommit(**values)

    async def scan_running_attempts(
        self,
        *,
        scheduler_ref: str,
        command_ref: str | None = None,
        limit: int = 100,
    ) -> tuple[SchedulerHandlerRecoveryCandidate, ...]:
        """Read a bounded inventory without authorizing recovery or release."""
        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or not 1 <= limit <= 256
        ):
            raise PostgreSqlCellClientError("limit doit être compris entre 1 et 256")
        if command_ref is not None and (
            not isinstance(command_ref, str)
            or not command_ref.startswith("scheduler-command:")
            or command_ref == "scheduler-command:"
            or any(character.isspace() for character in command_ref)
        ):
            raise PostgreSqlCellClientError("command_ref Scheduler mal formé")
        arguments: dict[str, object] = {
            "schema": "missipy.scheduler.handler_execution_recovery_scan.v1",
            "scheduler_ref": scheduler_ref,
            "limit": limit,
        }
        if command_ref is not None:
            arguments["command_ref"] = command_ref
        result = await self.execute(
            "scheduler.handler_execution.recovery.scan",
            arguments,
        )
        if (
            result.get("schema")
            != "missipy.scheduler.handler_execution_recovery_scan.v1"
        ):
            raise PostgreSqlCellClientError(
                "schéma d'inventaire de récupération invalide"
            )
        raw_candidates = result.get("candidates")
        if not isinstance(raw_candidates, (list, tuple)) or len(raw_candidates) > limit:
            raise PostgreSqlCellClientError("candidates d'inventaire mal formés")
        return tuple(
            decode_scheduler_handler_recovery_candidate(item)
            for item in raw_candidates
        )

    async def commit_reconciled_interruption(
        self,
        *,
        candidate: SchedulerHandlerRecoveryCandidate,
        reconciliation: SchedulerHandlerRecoveryReconciliation,
        task_before: SchedulerTask,
        occurred_at: str,
        actor_ref: str,
    ) -> SchedulerHandlerExecutionCommit:
        """Commit provider-confirmed closure through the PostgreSQL cell."""
        if not isinstance(candidate, SchedulerHandlerRecoveryCandidate):
            raise PostgreSqlCellClientError("candidate de reprise non typée")
        if not isinstance(reconciliation, SchedulerHandlerRecoveryReconciliation):
            raise PostgreSqlCellClientError("réconciliation provider non typée")
        if not isinstance(task_before, SchedulerTask):
            raise PostgreSqlCellClientError("task_before doit être SchedulerTask")
        if (
            reconciliation.attempt_ref != candidate.attempt_ref
            or reconciliation.provider_ref != candidate.provider_ref
            or reconciliation.execution_boundary != candidate.execution_boundary
            or reconciliation.status is not SchedulerHandlerRecoveryStatus.CLOSED
            or task_before.task_ref != candidate.task_ref
            or task_before.command_ref != candidate.command_ref
        ):
            raise PostgreSqlCellClientError(
                "les identités de la réconciliation ne correspondent pas à la candidate"
            )
        result = await self.execute(
            "scheduler.handler_execution.recovery.commit",
            {
                "schema": "missipy.scheduler.handler_execution_recovery_commit.v1",
                "candidate": candidate.to_mapping(),
                "reconciliation": reconciliation.to_mapping(),
                "task_before": encode_scheduler_task(task_before),
                "occurred_at": occurred_at,
                "actor_ref": actor_ref,
            },
        )
        try:
            return SchedulerHandlerExecutionCommit(
                **_wire_mapping(result.get("commit"), "recovery execution commit")
            )
        except (TypeError, ValueError) as exc:
            raise PostgreSqlCellClientError(
                f"reçu de réconciliation SQL invalide ({type(exc).__name__})"
            ) from exc

    async def commit_outcome(
        self,
        *,
        outcome: object,
        released_at: str,
    ) -> SchedulerHandlerExecutionCommit:
        lease = getattr(outcome, "lease", None)
        created = getattr(lease, "created", None)
        ticket = getattr(created, "ticket", None)
        if ticket is None:
            raise PostgreSqlCellClientError("l'issue ne référence pas son ticket")
        completion = getattr(outcome, "completion", None)
        failure_outcome = getattr(outcome, "failure_outcome", None)
        interruption = getattr(outcome, "interruption", None)
        terminal = completion or failure_outcome or interruption
        if terminal is None:
            raise PostgreSqlCellClientError("l'issue ne contient aucun bundle terminal")
        result_value = getattr(completion, "result", None)
        failure_value = getattr(failure_outcome, "failure", None)
        transition = getattr(terminal, "transition", None)
        task_after = getattr(terminal, "task", None)
        attempt_after = getattr(terminal, "attempt", None)
        close_receipt = getattr(outcome, "close_receipt", None)
        status = getattr(getattr(outcome, "status", None), "value", None)
        if (
            transition is None
            or task_after is None
            or attempt_after is None
            or not isinstance(status, str)
            or not isinstance(close_receipt, SchedulerHandlerCloseReceipt)
        ):
            raise PostgreSqlCellClientError("l'issue terminale est incomplète")
        terminal_ref = (
            result_value.result_ref
            if result_value is not None
            else failure_value.failure_ref
            if failure_value is not None
            else transition.transition_ref
        )
        result = await self.execute(
            "scheduler.handler_execution.commit",
            {
                "schema": "missipy.scheduler.handler_execution_commit_request.v2",
                "scheduler_ref": ticket.scheduler_ref,
                "command_ref": ticket.task_running.command_ref,
                "task_ref": ticket.task_running.task_ref,
                "attempt_ref": ticket.attempt.attempt_ref,
                "reservation_ref": ticket.reservation.reservation_ref,
                "launch_transaction_ref": ticket.launch_commit.transaction_ref,
                "outcome_ref": getattr(outcome, "outcome_ref", ""),
                "outcome_digest": getattr(outcome, "outcome_digest", ""),
                "outcome_status": status,
                "terminal_ref": terminal_ref,
                "task_before": encode_scheduler_task(ticket.task_running),
                "attempt_before": encode_scheduler_attempt(ticket.attempt),
                "task_after": encode_scheduler_task(task_after),
                "attempt_after": encode_scheduler_attempt(attempt_after),
                "transition": encode_scheduler_transition(transition),
                "result": (encode_scheduler_result(result_value) if result_value is not None else None),
                "failure": (encode_scheduler_failure(failure_value) if failure_value is not None else None),
                "interruption_kind": (
                    status if interruption is not None else ""
                ),
                "close_receipt": encode_scheduler_handler_close_receipt(close_receipt),
                "released_at": released_at,
            },
        )
        values = _wire_mapping(result.get("commit"), "handler execution commit")
        return SchedulerHandlerExecutionCommit(**values)

    async def put_sdf_checkpoint(
        self,
        checkpoint: SDFSearchCheckpoint,
    ) -> dict[str, object]:
        """Persist one immutable SDF checkpoint using the existing SQL authority.

        The context object is written first; the revision is the durable commit
        marker. If a process stops between those writes, an exact retry reuses
        the same object and completes the missing revision. No parallel store,
        SQL connection, or schema is introduced.
        """
        if not isinstance(checkpoint, SDFSearchCheckpoint):
            raise PostgreSqlCellClientError(
                "checkpoint doit être SDFSearchCheckpoint"
            )
        payload = sdf_search_checkpoint_to_mapping(checkpoint)
        payload_digest = "sha256:" + sdf_canonical_mapping_digest(payload)
        payload_bytes = sdf_canonical_json_bytes(payload)
        if "sha256:" + hashlib.sha256(payload_bytes).hexdigest() != payload_digest:
            raise PostgreSqlCellClientError("digest canonique du checkpoint incohérent")

        run_digest = checkpoint.run_identity.run_ref.removeprefix("sdf-run:")
        object_ref = f"sdf-checkpoint-object:{run_digest}:{checkpoint.sequence}"
        revision_ref = f"context-revision:sdf-run-{run_digest}:{checkpoint.sequence}"
        expected_previous_revision = (
            f"context-revision:sdf-run-{run_digest}:{checkpoint.sequence - 1}"
            if checkpoint.sequence > 1
            else None
        )
        if checkpoint.previous_revision_ref != expected_previous_revision:
            raise PostgreSqlCellClientError(
                "la révision précédente du checkpoint SDF "
                "n'est pas la séquence attendue"
            )
        context_ref = f"context:sdf-run-{run_digest}"
        object_value = ContextAuthorityObject(
            schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
            object_ref=object_ref,
            object_kind="sdf_search_checkpoint",
            content_schema_ref=checkpoint.schema,
            content_digest=payload_digest,
            title=(
                f"SDF checkpoint {checkpoint.run_identity.run_ref} "
                f"#{checkpoint.sequence}"
            ),
            body=payload_bytes.decode("utf-8"),
            media_type="application/json",
            byte_count=len(payload_bytes),
            metadata={
                "run_ref": checkpoint.run_identity.run_ref,
                "checkpoint_ref": checkpoint.checkpoint_ref,
                "sequence": checkpoint.sequence,
                "payload_digest": payload_digest,
            },
        )
        object_result = await self.execute(
            "context.object.put", object_value.to_mapping()
        )
        if object_result.get("entity_ref") != object_ref:
            raise PostgreSqlCellClientError("objet SQL SDF non confirmé")

        root_candidate = next(
            candidate for candidate in checkpoint.candidates if candidate.depth == 0
        )
        revision = ContextRevision(
            schema=CONTEXT_REVISION_SCHEMA,
            revision_ref=revision_ref,
            context_ref=context_ref,
            parent_revision_refs=(
                (checkpoint.previous_revision_ref,)
                if checkpoint.previous_revision_ref is not None
                else ()
            ),
            memberships=(
                ContextRevisionMembership(
                    schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                    object_ref=object_ref,
                    state="active",
                ),
            ),
            validation_status="proposed",
            significance="material",
            evidence_refs=checkpoint.run_identity.evidence_refs,
            created_at=root_candidate.created_at,
            metadata={
                "run_ref": checkpoint.run_identity.run_ref,
                "checkpoint_ref": checkpoint.checkpoint_ref,
                "sequence": checkpoint.sequence,
                "checkpoint_digest": payload_digest,
            },
        )
        revision_result = await self.execute(
            "context.revision.put", revision.to_mapping()
        )
        if revision_result.get("entity_ref") != revision_ref:
            raise PostgreSqlCellClientError("révision SQL SDF non confirmée")

        bundle = await self.execute(
            "context.revision.bundle.read", {"revision_ref": revision_ref}
        )
        raw_revision = bundle.get("revision")
        raw_objects = bundle.get("objects")
        if (
            not isinstance(raw_revision, Mapping)
            or not isinstance(raw_objects, list)
        ):
            raise PostgreSqlCellClientError("readback du checkpoint SDF incomplet")
        matching = [
            item for item in raw_objects
            if (
                isinstance(item, Mapping)
                and item.get("object_ref") == object_ref
            )
        ]
        if len(matching) != 1 or dict(matching[0]) != object_value.to_mapping():
            raise PostgreSqlCellClientError(
                "readback SQL de l'objet checkpoint SDF divergent"
            )
        if dict(raw_revision) != revision.to_mapping():
            raise PostgreSqlCellClientError(
                "readback SQL de la révision SDF divergent"
            )
        body = matching[0].get("body")
        if not isinstance(body, str) or body.encode("utf-8") != payload_bytes:
            raise PostgreSqlCellClientError("contenu SQL du checkpoint SDF divergent")
        return {
            "run_ref": checkpoint.run_identity.run_ref,
            "checkpoint_ref": checkpoint.checkpoint_ref,
            "object_ref": object_ref,
            "revision_ref": revision_ref,
            "payload_digest": payload_digest,
            "idempotent_readback": True,
        }

    async def get_sdf_checkpoint(
        self,
        *,
        run_ref: str,
        sequence: int,
    ) -> SDFSearchCheckpoint | None:
        """Reload and verify one SDF checkpoint from its SQL revision bundle."""
        if (
            not isinstance(run_ref, str)
            or not run_ref.startswith("sdf-run:")
        ):
            raise PostgreSqlCellClientError("run_ref SDF mal formé")
        if (
            isinstance(sequence, bool)
            or not isinstance(sequence, int)
            or sequence < 1
        ):
            raise PostgreSqlCellClientError("sequence SDF doit être un entier positif")
        run_digest = run_ref.removeprefix("sdf-run:")
        revision_ref = f"context-revision:sdf-run-{run_digest}:{sequence}"
        revision_result = await self.execute(
            "context.revision.get", {"revision_ref": revision_ref}
        )
        raw_revision_record = revision_result.get("revision")
        if raw_revision_record is None:
            return None
        if not isinstance(raw_revision_record, Mapping):
            raise PostgreSqlCellClientError("révision SQL SDF mal formée")
        bundle = await self.execute(
            "context.revision.bundle.read", {"revision_ref": revision_ref}
        )
        raw_revision = bundle.get("revision")
        if not isinstance(raw_revision, Mapping) or dict(raw_revision) != dict(
            raw_revision_record
        ):
            raise PostgreSqlCellClientError("révision et bundle SQL SDF divergents")
        metadata = raw_revision.get("metadata")
        if not isinstance(metadata, Mapping) or metadata.get("run_ref") != run_ref:
            raise PostgreSqlCellClientError("lignée de révision SDF incohérente")
        raw_objects = bundle.get("objects")
        if not isinstance(raw_objects, list):
            raise PostgreSqlCellClientError("objets de révision SDF mal formés")
        expected_ref = f"sdf-checkpoint-object:{run_digest}:{sequence}"
        matching = [
            item for item in raw_objects
            if (
                isinstance(item, Mapping)
                and item.get("object_ref") == expected_ref
            )
        ]
        if len(matching) != 1:
            raise PostgreSqlCellClientError("objet du checkpoint SDF absent ou ambigu")
        item = matching[0]
        body = item.get("body")
        digest = item.get("content_digest")
        if not isinstance(body, str) or not isinstance(digest, str):
            raise PostgreSqlCellClientError("contenu du checkpoint SDF incomplet")
        try:
            payload = json.loads(body)
            if not isinstance(payload, Mapping):
                raise TypeError("checkpoint payload must be an object")
            actual_digest = "sha256:" + sdf_canonical_mapping_digest(payload)
            if (
                "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()
                != digest
            ):
                raise ValueError("stored body digest mismatch")
            if actual_digest != digest:
                raise ValueError("stored canonical digest mismatch")
            checkpoint = sdf_search_checkpoint_from_mapping(payload)
        except (TypeError, ValueError, KeyError) as exc:
            raise PostgreSqlCellClientError(
                f"checkpoint SDF SQL invalide ({type(exc).__name__})"
            ) from exc
        memberships = raw_revision.get("memberships")
        expected_membership = {
            "schema": CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
            "object_ref": expected_ref,
            "state": "active",
            "replacement_ref": None,
        }
        if (
            checkpoint.run_identity.run_ref != run_ref
            or checkpoint.sequence != sequence
            or metadata.get("checkpoint_ref") != checkpoint.checkpoint_ref
            or metadata.get("checkpoint_digest") != digest
            or raw_revision.get("revision_ref") != revision_ref
            or raw_revision.get("context_ref") != f"context:sdf-run-{run_digest}"
            or checkpoint.previous_revision_ref
            != (
                f"context-revision:sdf-run-{run_digest}:{sequence - 1}"
                if sequence > 1
                else None
            )
            or item.get("content_schema_ref") != checkpoint.schema
            or item.get("object_kind") != "sdf_search_checkpoint"
            or item.get("byte_count") != len(body.encode("utf-8"))
            or raw_revision.get("parent_revision_refs")
            != (
                [f"context-revision:sdf-run-{run_digest}:{sequence - 1}"]
                if sequence > 1
                else []
            )
            or memberships != [expected_membership]
        ):
            raise PostgreSqlCellClientError("identité du checkpoint SDF divergente")
        return checkpoint

    async def get_latest_sdf_checkpoint(
        self,
        *,
        run_ref: str,
    ) -> SDFSearchCheckpoint | None:
        """Find the highest contiguous, committed checkpoint for one SDF run."""
        if not isinstance(run_ref, str) or not run_ref.startswith("sdf-run:"):
            raise PostgreSqlCellClientError("run_ref SDF mal formé")
        run_digest = run_ref.removeprefix("sdf-run:")
        context_ref = f"context:sdf-run-{run_digest}"
        listed = await self.execute(
            "context.revision.list", {"context_ref": context_ref}
        )
        raw_revisions = listed.get("revisions")
        if not isinstance(raw_revisions, list):
            raise PostgreSqlCellClientError("liste des révisions SDF mal formée")

        revisions_by_sequence: dict[int, Mapping[str, object]] = {}
        for raw_revision in raw_revisions:
            if not isinstance(raw_revision, Mapping):
                raise PostgreSqlCellClientError("révision listée SDF mal formée")
            metadata = raw_revision.get("metadata")
            if not isinstance(metadata, Mapping) or metadata.get("run_ref") != run_ref:
                raise PostgreSqlCellClientError(
                    "la liste contient une révision SDF étrangère"
                )
            sequence = metadata.get("sequence")
            if (
                isinstance(sequence, bool)
                or not isinstance(sequence, int)
                or sequence < 1
            ):
                raise PostgreSqlCellClientError("séquence de révision SDF invalide")
            expected_revision_ref = (
                f"context-revision:sdf-run-{run_digest}:{sequence}"
            )
            if (
                raw_revision.get("revision_ref") != expected_revision_ref
                or raw_revision.get("context_ref") != context_ref
                or metadata.get("checkpoint_ref")
                != f"sdf-search-checkpoint:{run_digest}:{sequence}"
                or not isinstance(metadata.get("checkpoint_digest"), str)
            ):
                raise PostgreSqlCellClientError("lignée de révision SDF divergente")
            previous_ref = (
                f"context-revision:sdf-run-{run_digest}:{sequence - 1}"
                if sequence > 1
                else None
            )
            if raw_revision.get("parent_revision_refs") != (
                [previous_ref] if previous_ref is not None else []
            ):
                raise PostgreSqlCellClientError(
                    "chaîne des révisions SDF non contiguë"
                )
            if sequence in revisions_by_sequence:
                raise PostgreSqlCellClientError(
                    "séquence de révision SDF dupliquée"
                )
            revisions_by_sequence[sequence] = raw_revision

        if not revisions_by_sequence:
            return None
        latest_sequence = max(revisions_by_sequence)
        if set(revisions_by_sequence) != set(range(1, latest_sequence + 1)):
            raise PostgreSqlCellClientError(
                "la chaîne des checkpoints SDF contient une séquence manquante"
            )
        checkpoint = await self.get_sdf_checkpoint(
            run_ref=run_ref,
            sequence=latest_sequence,
        )
        if checkpoint is None:
            raise PostgreSqlCellClientError(
                "la dernière révision SDF ne possède pas de checkpoint lisible"
            )
        latest_metadata = revisions_by_sequence[latest_sequence]["metadata"]
        if (
            not isinstance(latest_metadata, Mapping)
            or latest_metadata.get("checkpoint_ref") != checkpoint.checkpoint_ref
        ):
            raise PostgreSqlCellClientError(
                "le dernier checkpoint SDF ne correspond pas à sa révision"
            )
        return checkpoint

    async def put_specialist_memory_space(
        self,
        memory_space: SpecialistMemorySpace,
        profiles: Sequence[SpecialistE5Profile],
        *,
        created_at: str,
        provenance_refs: Sequence[str],
    ) -> dict[str, object]:
        """Persist one immutable memory-space definition using the existing SQL authority.

        Space and E5-profile definitions are ordinary typed context objects.
        Their revision is the durable commit marker; a readback verifies the
        complete object set before a receipt is returned. A changed definition
        must use a new memory_space_ref rather than mutating an existing one.
        """
        if not isinstance(memory_space, SpecialistMemorySpace):
            raise TypeError("memory_space doit être SpecialistMemorySpace")
        if memory_space.owner_specialist_ref is None:
            raise PostgreSqlCellClientError(
                "memory-space persistence requires one specialist owner"
            )
        if memory_space.owner_scientist_ref is not None:
            raise PostgreSqlCellClientError(
                "owner_scientist_ref requires a separately verified identity binding"
            )
        _require_specialist_memory_space_writer(
            self._access,
            memory_space.owner_specialist_ref,
        )
        values = tuple(profiles)
        memory_space.validate_profiles(values)
        if not isinstance(created_at, str) or not created_at.strip():
            raise ValueError("created_at must not be empty")
        provenance = tuple(provenance_refs)
        if not provenance or any(
            not isinstance(item, str) or not item.strip() for item in provenance
        ):
            raise ValueError("provenance_refs must contain typed references")
        if len(provenance) != len(set(provenance)):
            raise ValueError("provenance_refs must be unique")

        by_ref = {profile.profile_ref: profile for profile in values}
        ordered_profiles = tuple(
            by_ref[profile_ref] for profile_ref in memory_space.profile_refs
        )
        objects = _specialist_memory_space_objects(memory_space, ordered_profiles)
        context_ref, revision_ref = _specialist_memory_space_revision_refs(
            memory_space.memory_space_ref
        )
        revision = _specialist_memory_space_revision(
            memory_space,
            objects,
            context_ref=context_ref,
            revision_ref=revision_ref,
            created_at=created_at,
            provenance_refs=provenance,
        )

        for item in objects:
            result = await self.execute("context.object.put", item.to_mapping())
            if result.get("entity_ref") != item.object_ref:
                raise PostgreSqlCellClientError(
                    "objet SQL d'espace mémoire non confirmé"
                )
        revision_result = await self.execute(
            "context.revision.put", revision.to_mapping()
        )
        if revision_result.get("entity_ref") != revision_ref:
            raise PostgreSqlCellClientError(
                "révision SQL d'espace mémoire non confirmée"
            )

        snapshot = await self.get_specialist_memory_space(
            memory_space.memory_space_ref
        )
        if snapshot is None:
            raise PostgreSqlCellClientError(
                "readback SQL de l'espace mémoire absent"
            )
        if (
            snapshot.memory_space != memory_space
            or snapshot.profiles != ordered_profiles
            or snapshot.revision.to_mapping() != revision.to_mapping()
        ):
            raise PostgreSqlCellClientError(
                "readback SQL de l'espace mémoire divergent"
            )
        return {
            "memory_space_ref": memory_space.memory_space_ref,
            "context_ref": context_ref,
            "revision_ref": revision_ref,
            "memory_space_digest": _specialist_memory_json_digest(
                memory_space.to_mapping()
            ),
            "profile_refs": list(memory_space.profile_refs),
            "provenance_refs": list(provenance),
            "validation_status": revision.validation_status,
            "idempotent_readback": True,
        }

    async def get_specialist_memory_space(
        self,
        memory_space_ref: str,
    ) -> SpecialistMemorySpaceSqlSnapshot | None:
        """Read and verify a memory-space definition and its complete E5 profile set."""
        if (
            not isinstance(memory_space_ref, str)
            or not memory_space_ref.startswith("specialist-memory-space:")
            or not memory_space_ref.removeprefix("specialist-memory-space:").strip()
        ):
            raise PostgreSqlCellClientError("memory_space_ref mal formé")
        context_ref, revision_ref = _specialist_memory_space_revision_refs(
            memory_space_ref
        )
        revision_result = await self.execute(
            "context.revision.get", {"revision_ref": revision_ref}
        )
        raw_revision_record = revision_result.get("revision")
        if raw_revision_record is None:
            return None
        if not isinstance(raw_revision_record, Mapping):
            raise PostgreSqlCellClientError("révision SQL d'espace mémoire mal formée")
        bundle = await self.execute(
            "context.revision.bundle.read", {"revision_ref": revision_ref}
        )
        raw_revision = bundle.get("revision")
        if not isinstance(raw_revision, Mapping) or dict(raw_revision) != dict(
            raw_revision_record
        ):
            raise PostgreSqlCellClientError(
                "révision et bundle SQL d'espace mémoire divergents"
            )
        raw_objects = bundle.get("objects")
        if not isinstance(raw_objects, list):
            raise PostgreSqlCellClientError(
                "objets SQL de l'espace mémoire mal formés"
            )
        indexed_objects: dict[str, Mapping[str, object]] = {}
        for raw in raw_objects:
            if not isinstance(raw, Mapping):
                raise PostgreSqlCellClientError(
                    "objet SQL d'espace mémoire mal typé"
                )
            object_ref = raw.get("object_ref")
            if not isinstance(object_ref, str) or object_ref in indexed_objects:
                raise PostgreSqlCellClientError(
                    "référence d'objet SQL d'espace mémoire absente ou dupliquée"
                )
            indexed_objects[object_ref] = raw

        raw_space_object = indexed_objects.get(memory_space_ref)
        if raw_space_object is None:
            raise PostgreSqlCellClientError(
                "objet SQL de définition de l'espace mémoire absent"
            )
        space_payload = _specialist_memory_object_payload(
            raw_space_object,
            expected_ref=memory_space_ref,
            expected_kind="specialist_memory_space",
            expected_schema=SPECIALIST_MEMORY_SPACE_SCHEMA,
        )
        try:
            memory_space = SpecialistMemorySpace.from_mapping(space_payload)
        except (KeyError, TypeError, ValueError) as exc:
            raise PostgreSqlCellClientError(
                f"contrat SQL d'espace mémoire invalide ({type(exc).__name__})"
            ) from exc
        if memory_space.memory_space_ref != memory_space_ref:
            raise PostgreSqlCellClientError(
                "identité de l'espace mémoire SQL divergente"
            )

        expected_object_refs = {memory_space_ref, *memory_space.profile_refs}
        if set(indexed_objects) != expected_object_refs:
            raise PostgreSqlCellClientError(
                "le bundle SQL ne contient pas exactement l'espace et ses profils"
            )
        profiles: list[SpecialistE5Profile] = []
        for profile_ref in memory_space.profile_refs:
            raw_profile = indexed_objects.get(profile_ref)
            if raw_profile is None:
                raise PostgreSqlCellClientError(
                    "profil E5 SQL déclaré mais absent du bundle"
                )
            profile_payload = _specialist_memory_object_payload(
                raw_profile,
                expected_ref=profile_ref,
                expected_kind="specialist_e5_profile",
                expected_schema=SPECIALIST_E5_PROFILE_SCHEMA,
            )
            try:
                profile = _specialist_e5_profile_from_mapping(profile_payload)
            except (KeyError, TypeError, ValueError) as exc:
                raise PostgreSqlCellClientError(
                    f"profil E5 SQL invalide ({type(exc).__name__})"
                ) from exc
            if profile.profile_ref != profile_ref:
                raise PostgreSqlCellClientError(
                    "identité du profil E5 SQL divergente"
                )
            profiles.append(profile)
        ordered_profiles = tuple(profiles)
        try:
            memory_space.validate_profiles(ordered_profiles)
            revision = _specialist_memory_revision_from_mapping(raw_revision)
        except (KeyError, TypeError, ValueError) as exc:
            raise PostgreSqlCellClientError(
                f"espace mémoire ou révision SQL invalide ({type(exc).__name__})"
            ) from exc

        expected_objects = _specialist_memory_space_objects(
            memory_space, ordered_profiles
        )
        for expected in expected_objects:
            raw = indexed_objects.get(expected.object_ref)
            if raw is None or dict(raw) != expected.to_mapping():
                raise PostgreSqlCellClientError(
                    "readback SQL d'un objet d'espace mémoire divergent"
                )
        expected_revision = _specialist_memory_space_revision(
            memory_space,
            expected_objects,
            context_ref=context_ref,
            revision_ref=revision_ref,
            created_at=revision.created_at,
            provenance_refs=revision.evidence_refs,
        )
        if (
            revision.to_mapping() != expected_revision.to_mapping()
            or revision.validation_status != "accepted"
            or revision.context_ref != context_ref
            or revision.revision_ref != revision_ref
        ):
            raise PostgreSqlCellClientError(
                "lignée, validation ou provenance SQL de l'espace mémoire divergente"
            )
        return SpecialistMemorySpaceSqlSnapshot(
            memory_space=memory_space,
            profiles=ordered_profiles,
            revision=revision,
            memory_space_digest=_specialist_memory_json_digest(
                memory_space.to_mapping()
            ),
            provenance_refs=revision.evidence_refs,
        )

    def iter_artifact_chunks(self, handle_id: str) -> Iterator[bytes]:
        """Stream a retained artifact result block without materializing it."""
        data_blocks = getattr(self._access, "data_blocks", None)
        if data_blocks is None:
            raise PostgreSqlCellClientError(
                "artifact streams require component-level cellular access"
            )
        return data_blocks.iter_chunks(handle_id)

    def release_artifact(self, handle_id: str) -> None:
        """Release a retained artifact block after its consumer has finished."""
        data_blocks = getattr(self._access, "data_blocks", None)
        if data_blocks is None:
            raise PostgreSqlCellClientError(
                "artifact blocks require component-level cellular access"
            )
        data_blocks.release(handle_id)

    def _release_quietly(self, handle_id: str) -> None:
        try:
            self._access.data_blocks.release(handle_id)
        except KeyError:
            pass


@dataclass(frozen=True, slots=True)
class SpecialistMemorySpaceSqlSnapshot:
    """Verified readback of one durable specialist memory-space revision."""

    memory_space: SpecialistMemorySpace
    profiles: tuple[SpecialistE5Profile, ...]
    revision: ContextRevision
    memory_space_digest: str
    provenance_refs: tuple[str, ...]


def _require_specialist_memory_space_writer(
    access: object,
    owner_specialist_ref: str,
) -> None:
    """Require the SQL caller to be the owner specialist or its registered child."""
    component_ref = getattr(access, "component_ref", None)
    specialist_ref_for = getattr(access, "specialist_ref_for", None)
    try:
        hierarchy = getattr(access, "component_hierarchy", None)
    except (AttributeError, ValueError) as exc:
        raise PostgreSqlCellClientError(
            "memory-space writer has no validated component hierarchy"
        ) from exc
    if (
        not isinstance(component_ref, str)
        or not callable(specialist_ref_for)
        or not isinstance(hierarchy, ComponentHierarchy)
    ):
        raise PostgreSqlCellClientError(
            "memory-space persistence requires registered component identity access"
        )
    try:
        hierarchy.placement_for(component_ref)
        ancestors = hierarchy.ancestors_of(component_ref)
    except KeyError as exc:
        raise PostgreSqlCellClientError(
            "memory-space writer is not registered in ComponentHierarchy"
        ) from exc
    ancestry_refs = (
        component_ref,
        *(placement.component_ref for placement in ancestors),
    )
    if not any(
        specialist_ref_for(reference) == owner_specialist_ref
        for reference in ancestry_refs
    ):
        raise PostgreSqlCellClientError(
            "memory-space writer is not a child of its declared owner specialist"
        )


def _specialist_memory_space_identity(memory_space_ref: str) -> str:
    return hashlib.sha256(memory_space_ref.encode("utf-8")).hexdigest()[:32]


def _specialist_memory_space_revision_refs(
    memory_space_ref: str,
) -> tuple[str, str]:
    identity = _specialist_memory_space_identity(memory_space_ref)
    return (
        f"context:specialist-memory-space-{identity}",
        f"context-revision:specialist-memory-space-{identity}:v1",
    )


def _specialist_memory_json_bytes(value: Mapping[str, object]) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _specialist_memory_json_digest(value: Mapping[str, object]) -> str:
    return "sha256:" + hashlib.sha256(_specialist_memory_json_bytes(value)).hexdigest()


def _specialist_memory_space_objects(
    memory_space: SpecialistMemorySpace,
    profiles: Sequence[SpecialistE5Profile],
) -> tuple[ContextAuthorityObject, ...]:
    values: list[ContextAuthorityObject] = []
    definitions: tuple[
        tuple[str, str, Mapping[str, object], Mapping[str, object]], ...
    ] = (
        (
            memory_space.memory_space_ref,
            "specialist_memory_space",
            memory_space.to_mapping(),
            {
                "memory_space_ref": memory_space.memory_space_ref,
                "object_role": "memory_space_definition",
                "profile_refs": list(memory_space.profile_refs),
            },
        ),
        *(
            (
                profile.profile_ref,
                "specialist_e5_profile",
                profile.to_mapping(),
                {
                    "profile_ref": profile.profile_ref,
                    "specialist_ref": profile.specialist_ref,
                    "memory_type": profile.memory_type,
                    "embedding_space_ref": profile.embedding_space_ref,
                },
            )
            for profile in profiles
        ),
    )
    for object_ref, object_kind, payload, metadata in definitions:
        body = _specialist_memory_json_bytes(payload)
        schema = payload.get("schema")
        if not isinstance(schema, str) or not schema:
            raise PostgreSqlCellClientError(
                "schéma d'objet mémoire absent de son contrat"
            )
        values.append(
            ContextAuthorityObject(
                schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
                object_ref=object_ref,
                object_kind=object_kind,
                content_schema_ref=schema,
                content_digest="sha256:" + hashlib.sha256(body).hexdigest(),
                title=object_ref,
                body=body.decode("utf-8"),
                media_type="application/json",
                byte_count=len(body),
                metadata=metadata,
            )
        )
    return tuple(values)


def _specialist_memory_space_revision(
    memory_space: SpecialistMemorySpace,
    objects: Sequence[ContextAuthorityObject],
    *,
    context_ref: str,
    revision_ref: str,
    created_at: str,
    provenance_refs: Sequence[str],
) -> ContextRevision:
    return ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=revision_ref,
        context_ref=context_ref,
        parent_revision_refs=(),
        memberships=tuple(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=item.object_ref,
                state="active",
            )
            for item in objects
        ),
        validation_status="accepted",
        significance="material",
        evidence_refs=tuple(provenance_refs),
        producer_specialist_ref=memory_space.owner_specialist_ref,
        created_at=created_at,
        metadata={
            "memory_space_ref": memory_space.memory_space_ref,
            "memory_space_digest": _specialist_memory_json_digest(
                memory_space.to_mapping()
            ),
            "profile_refs": list(memory_space.profile_refs),
            "provenance_refs": list(provenance_refs),
        },
    )


def _specialist_memory_object_payload(
    raw: Mapping[str, object],
    *,
    expected_ref: str,
    expected_kind: str,
    expected_schema: str,
) -> dict[str, object]:
    body = raw.get("body")
    digest = raw.get("content_digest")
    if (
        raw.get("object_ref") != expected_ref
        or raw.get("object_kind") != expected_kind
        or raw.get("content_schema_ref") != expected_schema
        or not isinstance(body, str)
        or not isinstance(digest, str)
        or raw.get("byte_count") != len(body.encode("utf-8"))
        or "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest() != digest
    ):
        raise PostgreSqlCellClientError(
            "objet SQL d'espace mémoire : référence, schéma, taille ou digest invalide"
        )
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        raise PostgreSqlCellClientError(
            "corps JSON d'un objet mémoire SQL invalide"
        ) from exc
    if not isinstance(payload, dict):
        raise PostgreSqlCellClientError(
            "corps d'un objet mémoire SQL non structuré"
        )
    if _specialist_memory_json_bytes(payload) != body.encode("utf-8"):
        raise PostgreSqlCellClientError(
            "corps d'un objet mémoire SQL non canonique"
        )
    return payload


def _specialist_e5_profile_from_mapping(
    value: Mapping[str, object],
) -> SpecialistE5Profile:
    raw_embedding = value.get("embedding_space")
    if not isinstance(raw_embedding, Mapping):
        raise TypeError("embedding_space must be an object")
    embedding_space = E5EmbeddingSpace(**dict(raw_embedding))
    return SpecialistE5Profile(
        profile_ref=cast(str, value["profile_ref"]),
        specialist_ref=cast(str, value["specialist_ref"]),
        instance_ref=cast(str, value["instance_ref"]),
        memory_type=cast(Any, value["memory_type"]),
        embedding_space=embedding_space,
        profile_version=cast(str, value.get("profile_version", "1")),
        schema=cast(str, value.get("schema", SPECIALIST_E5_PROFILE_SCHEMA)),
    )


def _specialist_memory_revision_from_mapping(
    value: Mapping[str, object],
) -> ContextRevision:
    memberships = value.get("memberships")
    if not isinstance(memberships, (list, tuple)) or not all(
        isinstance(item, Mapping) for item in memberships
    ):
        raise TypeError("revision memberships must be a sequence of objects")
    raw = dict(value)
    raw["memberships"] = tuple(
        ContextRevisionMembership(**dict(item)) for item in memberships
    )
    for name in ("parent_revision_refs", "evidence_refs"):
        items = raw.get(name, ())
        if not isinstance(items, (list, tuple)):
            raise TypeError(f"{name} must be a sequence")
        raw[name] = tuple(items)
    return ContextRevision(**raw)


def encode_scheduler_task(task: SchedulerTask) -> dict[str, object]:
    """Encode the versioned task contract using its declared fields only."""
    if not isinstance(task, SchedulerTask):
        raise TypeError("task doit être SchedulerTask")
    return {
        "task_ref": task.task_ref,
        "command_ref": task.command_ref,
        "task_kind_ref": task.task_kind_ref,
        "capability_ref": task.capability_ref,
        "contract_version": task.contract_version,
        "state": task.state.value,
        "state_version": task.state_version,
        "initial_priority": task.initial_priority,
        "effective_priority": task.effective_priority,
        "max_attempts": task.max_attempts,
        "attempt_count": task.attempt_count,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
        "parent_task_ref": task.parent_task_ref,
        "retry_not_before": task.retry_not_before,
        "dependencies": [
            {"task_ref": item.task_ref, "kind": item.kind.value}
            for item in task.dependencies
        ],
        "context_refs": list(task.context_refs),
        "evidence_refs": list(task.evidence_refs),
        "task_digest": task.task_digest,
    }


def encode_scheduler_transition(
    transition: SchedulerTaskTransition,
) -> dict[str, object]:
    if not isinstance(transition, SchedulerTaskTransition):
        raise TypeError("transition doit être SchedulerTaskTransition")
    return {
        "transition_ref": transition.transition_ref,
        "task_ref": transition.task_ref,
        "from_state": transition.from_state.value,
        "to_state": transition.to_state.value,
        "state_version": transition.state_version,
        "occurred_at": transition.occurred_at,
        "actor_ref": transition.actor_ref,
        "cause_ref": transition.cause_ref,
        "transition_digest": transition.transition_digest,
    }


def encode_scheduler_attempt(
    attempt: SchedulerTaskAttempt,
) -> dict[str, object]:
    if not isinstance(attempt, SchedulerTaskAttempt):
        raise TypeError("attempt doit être SchedulerTaskAttempt")
    return {
        "attempt_ref": attempt.attempt_ref,
        "task_ref": attempt.task_ref,
        "number": attempt.number,
        "state": attempt.state.value,
        "handler_ref": attempt.handler_ref,
        "capability_ref": attempt.capability_ref,
        "contract_version": attempt.contract_version,
        "provider_ref": attempt.provider_ref,
        "execution_boundary": attempt.execution_boundary.value,
        "started_at": attempt.started_at,
        "deadline_at": attempt.deadline_at,
        "finished_at": attempt.finished_at,
        "result_ref": attempt.result_ref,
        "failure_ref": attempt.failure_ref,
    }


def encode_scheduler_graph(graph: SchedulerTaskGraph) -> dict[str, object]:
    if not isinstance(graph, SchedulerTaskGraph):
        raise TypeError("graph doit être SchedulerTaskGraph")
    return {
        "graph_ref": graph.graph_ref,
        "command_ref": graph.command_ref,
        "graph_version": graph.graph_version,
        "created_at": graph.created_at,
        "updated_at": graph.updated_at,
        "tasks": [encode_scheduler_task(item) for item in graph.tasks],
        "barriers": [
            {
                "barrier_ref": item.barrier_ref,
                "target_task_ref": item.target_task_ref,
                "member_task_refs": list(item.member_task_refs),
                "kind": item.kind.value,
            }
            for item in graph.barriers
        ],
        "branch_gates": [
            {
                "gate_ref": item.gate_ref,
                "target_task_ref": item.target_task_ref,
                "mode": item.mode.value,
                "rules": [
                    {
                        "source_task_ref": rule.source_task_ref,
                        "condition": rule.condition.value,
                    }
                    for rule in item.rules
                ],
            }
            for item in graph.branch_gates
        ],
        "graph_digest": graph.graph_digest,
    }


def encode_scheduler_snapshot(
    snapshot: SchedulerDurableGraphSnapshot,
) -> dict[str, object]:
    if not isinstance(snapshot, SchedulerDurableGraphSnapshot):
        raise TypeError("snapshot doit être SchedulerDurableGraphSnapshot")
    return {
        "command_ref": snapshot.command_ref,
        "scheduler_ref": snapshot.scheduler_ref,
        "durable_revision": snapshot.durable_revision,
        "loaded_at": snapshot.loaded_at,
        "graph": encode_scheduler_graph(snapshot.graph),
        "source_transaction_ref": snapshot.source_transaction_ref,
        "snapshot_digest": snapshot.snapshot_digest,
    }


def encode_scheduler_promotion(
    promotion: SchedulerTaskGraphPromotion,
) -> dict[str, object]:
    if not isinstance(promotion, SchedulerTaskGraphPromotion):
        raise TypeError("promotion doit être SchedulerTaskGraphPromotion")
    return {
        "graph": encode_scheduler_graph(promotion.graph),
        "plan": {
            "graph_ref": promotion.plan.graph_ref,
            "graph_version": promotion.plan.graph_version,
            "evaluations": [
                {
                    "task_ref": item.task_ref,
                    "ready": item.ready,
                    "dependency_blocked": item.dependency_blocked,
                    "retry_backoff_active": item.retry_backoff_active,
                    "barrier_refs_blocking": list(item.barrier_refs_blocking),
                    "branch_gate_refs_blocking": list(
                        item.branch_gate_refs_blocking
                    ),
                }
                for item in promotion.plan.evaluations
            ],
            "ready_task_refs": list(promotion.plan.ready_task_refs),
            "plan_digest": promotion.plan.plan_digest,
        },
        "mutations": [
            {
                "task": encode_scheduler_task(item.task),
                "transition": encode_scheduler_transition(item.transition),
            }
            for item in promotion.mutations
        ],
        "changed": promotion.changed,
    }


def encode_scheduler_reservation(
    reservation: SchedulerResourceReservation,
) -> dict[str, object]:
    if not isinstance(reservation, SchedulerResourceReservation):
        raise TypeError("reservation doit être SchedulerResourceReservation")
    return {
        "reservation_ref": reservation.reservation_ref,
        "task_ref": reservation.task_ref,
        "profile_ref": reservation.profile_ref,
        "requirements": [
            {
                "resource_ref": item.resource_ref,
                "amount": item.amount,
                "exclusive": item.exclusive,
            }
            for item in reservation.requirements
        ],
        "reserved_at": reservation.reserved_at,
        "expires_at": reservation.expires_at,
        "reservation_digest": reservation.reservation_digest,
    }


def encode_scheduler_admission_decision(
    decision: SchedulerTaskAdmissionDecision,
) -> dict[str, object]:
    if not isinstance(decision, SchedulerTaskAdmissionDecision):
        raise TypeError("decision doit être SchedulerTaskAdmissionDecision")
    return {
        "task_ref": decision.task_ref,
        "status": decision.status.value,
        "reason": decision.reason.value,
        "effective_priority": decision.effective_priority,
        "attempt_deadline_at": decision.attempt_deadline_at,
        "retry_not_before": decision.retry_not_before,
        "reservation": (
            encode_scheduler_reservation(decision.reservation)
            if decision.reservation is not None
            else None
        ),
        "research_assessment_ref": decision.research_assessment_ref,
        "research_portfolio_plan_ref": decision.research_portfolio_plan_ref,
    }


def encode_scheduler_attempt_start(
    start: SchedulerTaskAttemptStart,
) -> dict[str, object]:
    if not isinstance(start, SchedulerTaskAttemptStart):
        raise TypeError("start doit être SchedulerTaskAttemptStart")
    return {
        "task": encode_scheduler_task(start.task),
        "attempt": encode_scheduler_attempt(start.attempt),
        "transition": encode_scheduler_transition(start.transition),
    }


def encode_scheduler_budget_mutation(
    mutation: SchedulerCommandBudgetMutation,
) -> dict[str, object]:
    if not isinstance(mutation, SchedulerCommandBudgetMutation):
        raise TypeError("mutation doit être SchedulerCommandBudgetMutation")
    return {
        "budget_ref": mutation.budget_ref,
        "command_ref": mutation.command_ref,
        "scheduler_steps_before": mutation.scheduler_steps_before,
        "scheduler_steps_after": mutation.scheduler_steps_after,
        "specialist_visits_before": mutation.specialist_visits_before,
        "specialist_visits_after": mutation.specialist_visits_after,
        "charge": {
            "scheduler_steps": mutation.charge.scheduler_steps,
            "specialist_visits": mutation.charge.specialist_visits,
        },
        "mutation_digest": mutation.mutation_digest,
    }


def encode_scheduler_result(result: SchedulerTaskResult) -> dict[str, object]:
    if not isinstance(result, SchedulerTaskResult):
        raise TypeError("result doit être SchedulerTaskResult")
    return {
        "result_ref": result.result_ref,
        "task_ref": result.task_ref,
        "attempt_ref": result.attempt_ref,
        "result_type_ref": result.result_type_ref,
        "completed_at": result.completed_at,
        "evidence_refs": list(result.evidence_refs),
        "result_digest": result.result_digest,
    }


def encode_scheduler_failure(failure: SchedulerTaskFailure) -> dict[str, object]:
    if not isinstance(failure, SchedulerTaskFailure):
        raise TypeError("failure doit être SchedulerTaskFailure")
    return {
        "failure_ref": failure.failure_ref,
        "task_ref": failure.task_ref,
        "attempt_ref": failure.attempt_ref,
        "error_type": failure.error_type,
        "message": failure.message,
        "retryable": failure.retryable,
        "failed_at": failure.failed_at,
        "evidence_refs": list(failure.evidence_refs),
        "failure_digest": failure.failure_digest,
    }


def encode_scheduler_launch_commit(
    commit: SchedulerTaskLaunchCommit,
) -> dict[str, object]:
    if not isinstance(commit, SchedulerTaskLaunchCommit):
        raise TypeError("commit doit être SchedulerTaskLaunchCommit")
    return {
        "schema": commit.schema,
        "transaction_ref": commit.transaction_ref,
        "scheduler_ref": commit.scheduler_ref,
        "command_ref": commit.command_ref,
        "task_ref": commit.task_ref,
        "attempt_ref": commit.attempt_ref,
        "reservation_ref": commit.reservation_ref,
        "admission_plan_digest": commit.admission_plan_digest,
        "task_state_version": commit.task_state_version,
        "scheduler_steps_after": commit.scheduler_steps_after,
        "specialist_visits_after": commit.specialist_visits_after,
        "committed_at": commit.committed_at,
        "commit_digest": commit.commit_digest,
        "scheduler_process_boot_id": commit.scheduler_process_boot_id,
        "scheduler_process_pid": commit.scheduler_process_pid,
        "scheduler_process_start_time_ticks": (
            commit.scheduler_process_start_time_ticks
        ),
    }


def encode_scheduler_handler_close_receipt(
    receipt: SchedulerHandlerCloseReceipt,
) -> dict[str, object]:
    if not isinstance(receipt, SchedulerHandlerCloseReceipt):
        raise TypeError("receipt doit être SchedulerHandlerCloseReceipt")
    return {
        "schema": "missipy.scheduler.handler_close_receipt.v1",
        "attempt_ref": receipt.attempt_ref,
        "provider_ref": receipt.provider_ref,
        "execution_boundary": receipt.execution_boundary.value,
        "execution_ref": receipt.execution_ref,
        "closed": receipt.closed,
        "provider_proof_ref": receipt.provider_proof_ref,
        "provider_proof_digest": receipt.provider_proof_digest,
        "error_type": receipt.error_type,
        "error_message": receipt.error_message,
    }


def decode_scheduler_handler_close_receipt(
    value: object,
) -> SchedulerHandlerCloseReceipt:
    raw = _wire_mapping(value, "provider closure receipt")
    if raw.get("schema") != "missipy.scheduler.handler_close_receipt.v1":
        raise PostgreSqlCellClientError("schéma de reçu de fermeture non pris en charge")
    try:
        boundary = SchedulerExecutionBoundary(raw.get("execution_boundary"))
        return SchedulerHandlerCloseReceipt(
            attempted=True,
            closed=raw.get("closed"),
            provider_ref=raw.get("provider_ref", ""),
            execution_boundary=boundary,
            attempt_ref=raw.get("attempt_ref", ""),
            execution_ref=raw.get("execution_ref", ""),
            provider_proof_ref=raw.get("provider_proof_ref", ""),
            provider_proof_digest=raw.get("provider_proof_digest", ""),
            error_type=raw.get("error_type", ""),
            error_message=raw.get("error_message", ""),
        )
    except (TypeError, ValueError) as exc:
        raise PostgreSqlCellClientError(
            f"reçu de fermeture provider invalide: {exc}"
        ) from exc


def decode_scheduler_handler_recovery_reconciliation(
    value: object,
) -> SchedulerHandlerRecoveryReconciliation:
    raw = _wire_mapping(value, "provider recovery reconciliation")
    if raw.get("schema") != SCHEDULER_HANDLER_RECOVERY_RECONCILIATION_SCHEMA:
        raise PostgreSqlCellClientError(
            "schéma de réconciliation provider non pris en charge"
        )
    try:
        return SchedulerHandlerRecoveryReconciliation(
            attempt_ref=raw["attempt_ref"],
            provider_ref=raw.get("provider_ref", ""),
            execution_boundary=raw["execution_boundary"],
            status=SchedulerHandlerRecoveryStatus(raw["status"]),
            provider_proof_ref=raw.get("provider_proof_ref", ""),
            provider_proof_digest=raw.get("provider_proof_digest", ""),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise PostgreSqlCellClientError(
            f"réconciliation provider invalide ({type(exc).__name__})"
        ) from exc


def decode_scheduler_handler_recovery_candidate(
    value: object,
) -> SchedulerHandlerRecoveryCandidate:
    raw = _wire_mapping(value, "orphaned handler execution candidate")
    if raw.get("schema") != SCHEDULER_HANDLER_RECOVERY_CANDIDATE_SCHEMA:
        raise PostgreSqlCellClientError(
            "schéma de candidat de récupération non pris en charge"
        )
    fields = (
        "launch_transaction_ref",
        "scheduler_ref",
        "command_ref",
        "task_ref",
        "attempt_ref",
        "reservation_ref",
        "provider_ref",
        "execution_boundary",
        "attempt_number",
        "handler_ref",
        "capability_ref",
        "contract_version",
        "started_at",
        "deadline_at",
        "attempt_state",
        "task_state",
        "task_state_version",
        "task_digest",
        "reservation_status",
        "command_state",
        "claimed_by",
        "scheduler_process_boot_id",
        "scheduler_process_pid",
        "scheduler_process_start_time_ticks",
    )
    try:
        values = {name: raw[name] for name in fields if name in raw}
        values.setdefault("scheduler_process_boot_id", "")
        values.setdefault("scheduler_process_pid", 0)
        values.setdefault("scheduler_process_start_time_ticks", 0)
        return SchedulerHandlerRecoveryCandidate(**values)
    except (KeyError, TypeError, ValueError) as exc:
        raise PostgreSqlCellClientError(
            f"candidat de récupération invalide: {exc}"
        ) from exc


def encode_scheduler_execution_commit(
    commit: SchedulerHandlerExecutionCommit,
) -> dict[str, object]:
    if not isinstance(commit, SchedulerHandlerExecutionCommit):
        raise TypeError("commit doit être SchedulerHandlerExecutionCommit")
    return {
        "schema": commit.schema,
        "transaction_ref": commit.transaction_ref,
        "scheduler_ref": commit.scheduler_ref,
        "command_ref": commit.command_ref,
        "task_ref": commit.task_ref,
        "attempt_ref": commit.attempt_ref,
        "reservation_ref": commit.reservation_ref,
        "outcome_ref": commit.outcome_ref,
        "task_state": commit.task_state,
        "task_state_version": commit.task_state_version,
        "released_at": commit.released_at,
        "close_succeeded": commit.close_succeeded,
        "provider_ref": commit.provider_ref,
        "execution_boundary": commit.execution_boundary,
        "close_execution_ref": commit.close_execution_ref,
        "provider_proof_ref": commit.provider_proof_ref,
        "provider_proof_digest": commit.provider_proof_digest,
        "close_error_type": commit.close_error_type,
        "close_error_message": commit.close_error_message,
        "commit_digest": commit.commit_digest,
    }


def _wire_mapping(value: object, label: str) -> dict[str, Any]:
    if not isinstance(value, Mapping) or any(
        not isinstance(key, str) for key in value
    ):
        raise PostgreSqlCellClientError(f"{label} doit être un objet")
    return dict(value)


def decode_scheduler_task(value: object) -> SchedulerTask:
    raw = _wire_mapping(value, "SchedulerTask")
    dependencies = raw.get("dependencies")
    if not isinstance(dependencies, (list, tuple)):
        raise PostgreSqlCellClientError("dependencies doit être une séquence")
    raw["dependencies"] = tuple(
        SchedulerTaskDependency(
            task_ref=str(_wire_mapping(item, "task dependency")["task_ref"]),
            kind=SchedulerTaskDependencyKind(
                _wire_mapping(item, "task dependency")["kind"]
            ),
        )
        for item in dependencies
    )
    raw["state"] = SchedulerTaskState(raw["state"])
    raw["retry_not_before"] = raw.get("retry_not_before", "")
    raw["context_refs"] = tuple(raw.get("context_refs", ()))
    raw["evidence_refs"] = tuple(raw.get("evidence_refs", ()))
    return SchedulerTask(**raw)


def decode_scheduler_transition(value: object) -> SchedulerTaskTransition:
    raw = _wire_mapping(value, "SchedulerTaskTransition")
    raw["from_state"] = SchedulerTaskState(raw["from_state"])
    raw["to_state"] = SchedulerTaskState(raw["to_state"])
    return SchedulerTaskTransition(**raw)


def decode_scheduler_attempt(value: object) -> SchedulerTaskAttempt:
    raw = _wire_mapping(value, "SchedulerTaskAttempt")
    raw["state"] = SchedulerTaskAttemptState(raw["state"])
    raw["provider_ref"] = raw.get("provider_ref", "")
    raw["execution_boundary"] = SchedulerExecutionBoundary(
        raw.get("execution_boundary", SchedulerExecutionBoundary.IN_PROCESS.value)
    )
    return SchedulerTaskAttempt(**raw)


def decode_scheduler_graph(value: object) -> SchedulerTaskGraph:
    raw = _wire_mapping(value, "SchedulerTaskGraph")
    tasks = raw.get("tasks")
    barriers = raw.get("barriers")
    gates = raw.get("branch_gates")
    if not all(isinstance(item, (list, tuple)) for item in (tasks, barriers, gates)):
        raise PostgreSqlCellClientError("collections du graphe Scheduler mal formées")
    raw["tasks"] = tuple(decode_scheduler_task(item) for item in tasks)
    raw["barriers"] = tuple(
        SchedulerTaskBarrier(
            barrier_ref=item["barrier_ref"],
            target_task_ref=item["target_task_ref"],
            member_task_refs=tuple(item["member_task_refs"]),
            kind=SchedulerTaskBarrierKind(item["kind"]),
        )
        for item in (_wire_mapping(entry, "barrier") for entry in barriers)
    )
    raw["branch_gates"] = tuple(
        SchedulerTaskBranchGate(
            gate_ref=item["gate_ref"],
            target_task_ref=item["target_task_ref"],
            mode=SchedulerTaskBranchMode(item["mode"]),
            rules=tuple(
                SchedulerTaskBranchRule(
                    source_task_ref=rule["source_task_ref"],
                    condition=SchedulerTaskBranchCondition(rule["condition"]),
                )
                for rule in item["rules"]
            ),
        )
        for item in (_wire_mapping(entry, "branch gate") for entry in gates)
    )
    return SchedulerTaskGraph(**raw)


def decode_scheduler_snapshot(value: object) -> SchedulerDurableGraphSnapshot:
    raw = _wire_mapping(value, "SchedulerDurableGraphSnapshot")
    return SchedulerDurableGraphSnapshot.create(
        command_ref=raw["command_ref"],
        scheduler_ref=raw["scheduler_ref"],
        durable_revision=raw["durable_revision"],
        loaded_at=raw["loaded_at"],
        graph=decode_scheduler_graph(raw["graph"]),
        source_transaction_ref=raw.get("source_transaction_ref", ""),
    )


def decode_scheduler_promotion(value: object) -> SchedulerTaskGraphPromotion:
    raw = _wire_mapping(value, "SchedulerTaskGraphPromotion")
    plan_raw = _wire_mapping(raw["plan"], "SchedulerTaskReadinessPlan")
    evaluations = tuple(
        SchedulerTaskReadiness(
            task_ref=item["task_ref"],
            ready=item["ready"],
            dependency_blocked=item["dependency_blocked"],
            barrier_refs_blocking=tuple(item["barrier_refs_blocking"]),
            branch_gate_refs_blocking=tuple(item["branch_gate_refs_blocking"]),
            retry_backoff_active=item.get("retry_backoff_active", False),
        )
        for item in (
            _wire_mapping(entry, "SchedulerTaskReadiness")
            for entry in plan_raw["evaluations"]
        )
    )
    plan = SchedulerTaskReadinessPlan(
        graph_ref=plan_raw["graph_ref"],
        graph_version=plan_raw["graph_version"],
        evaluations=evaluations,
        ready_task_refs=tuple(plan_raw["ready_task_refs"]),
        plan_digest=plan_raw["plan_digest"],
    )
    mutations = tuple(
        SchedulerTaskMutation(
            task=decode_scheduler_task(item["task"]),
            transition=decode_scheduler_transition(item["transition"]),
        )
        for item in (
            _wire_mapping(entry, "SchedulerTaskMutation")
            for entry in raw["mutations"]
        )
    )
    return SchedulerTaskGraphPromotion(
        graph=decode_scheduler_graph(raw["graph"]),
        plan=plan,
        mutations=mutations,
        changed=raw["changed"],
    )


def decode_scheduler_reservation(value: object) -> SchedulerResourceReservation:
    raw = _wire_mapping(value, "SchedulerResourceReservation")
    requirements = raw.get("requirements")
    if not isinstance(requirements, (list, tuple)):
        raise PostgreSqlCellClientError("reservation requirements mal formées")
    raw["requirements"] = tuple(
        SchedulerResourceRequirement(**_wire_mapping(item, "resource requirement"))
        for item in requirements
    )
    return SchedulerResourceReservation(**raw)


def decode_scheduler_admission_decision(value: object):
    raw = _wire_mapping(value, "SchedulerTaskAdmissionDecision")
    raw["status"] = SchedulerAdmissionStatus(raw["status"])
    raw["reason"] = SchedulerAdmissionReason(raw["reason"])
    raw["reservation"] = (
        decode_scheduler_reservation(raw["reservation"])
        if raw.get("reservation") is not None
        else None
    )
    return SchedulerTaskAdmissionDecision(**raw)


def decode_scheduler_attempt_start(value: object) -> SchedulerTaskAttemptStart:
    raw = _wire_mapping(value, "SchedulerTaskAttemptStart")
    return SchedulerTaskAttemptStart(
        task=decode_scheduler_task(raw["task"]),
        attempt=decode_scheduler_attempt(raw["attempt"]),
        transition=decode_scheduler_transition(raw["transition"]),
    )


def decode_scheduler_budget_mutation(value: object) -> SchedulerCommandBudgetMutation:
    raw = _wire_mapping(value, "SchedulerCommandBudgetMutation")
    charge = _wire_mapping(raw["charge"], "SchedulerBudgetCharge")
    raw["charge"] = SchedulerBudgetCharge(**charge)
    return SchedulerCommandBudgetMutation(**raw)


def decode_scheduler_result(value: object) -> SchedulerTaskResult:
    raw = _wire_mapping(value, "SchedulerTaskResult")
    raw["evidence_refs"] = tuple(raw["evidence_refs"])
    return SchedulerTaskResult(**raw)


def decode_scheduler_failure(value: object) -> SchedulerTaskFailure:
    raw = _wire_mapping(value, "SchedulerTaskFailure")
    raw["evidence_refs"] = tuple(raw["evidence_refs"])
    return SchedulerTaskFailure(**raw)


__all__ = (
    "POSTGRESQL_AUTHORITY_COMPONENT_REF",
    "POSTGRESQL_COMMAND_KIND",
    "POSTGRESQL_COMMAND_SCHEMA",
    "POSTGRESQL_RESULT_CONTENT_SCHEMA",
    "POSTGRESQL_RESULT_ENVELOPE_SCHEMA",
    "POSTGRESQL_RESULT_KIND",
    "PostgreSqlCellClient",
    "PostgreSqlCellClientError",
)
