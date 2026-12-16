"""Typed client for the autonomous PostgreSQL cellular component.

Callers use the component's existing cellular request/reply transport. Command
metadata stays small and JSON-compatible; optional bulk inputs and results are
transferred in separate DataHandle-referenced memfd blocks.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator, Mapping
from dataclasses import fields, is_dataclass
from enum import Enum
from typing import Any, Protocol

from contracts.data_handle import DataHandle
from contracts.event import Event
from kernel.scheduler_canonical_continuation import SchedulerDurableGraphSnapshot
from kernel.scheduler_handler_execution_completion import SchedulerHandlerExecutionCommit
from kernel.scheduler_task_admission import (
    SchedulerAdmissionReason,
    SchedulerAdmissionStatus,
    SchedulerTaskAdmissionDecision,
    SchedulerBudgetCharge,
    SchedulerResourceRequirement,
    SchedulerResourceReservation,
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
    """Scheduler's nested cell request surface for small typed operations."""

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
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

    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        *,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> dict[str, Any]:
        """Execute through a component proxy or Scheduler cell boundary.

        Component callers rehydrate a result DataHandle. Scheduler handlers
        receive the already verified JSON result mapping from request_cell().
        """
        if not isinstance(operation, str) or not operation.strip():
            raise ValueError("PostgreSQL operation must be non-empty")
        if not isinstance(arguments, Mapping):
            raise TypeError("PostgreSQL operation arguments must be a mapping")
        if data_handles and not hasattr(self._access, "data_blocks"):
            raise PostgreSqlCellClientError(
                "Scheduler.request_cell does not accept caller-owned data blocks"
            )
        command = {
            "kind": POSTGRESQL_COMMAND_KIND,
            "schema": POSTGRESQL_COMMAND_SCHEMA,
            "operation": operation,
            "arguments": dict(arguments),
        }
        try:
            response = await self._access.request_cell(
                self._destination,
                command,
                timeout=self._timeout,
                metadata={"service": "postgresql", "operation": operation},
                **(
                    {"data_handles": tuple(data_handles)}
                    if hasattr(self._access, "data_blocks")
                    else {}
                ),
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
        return dict(result)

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
                "snapshot": _wire_value(snapshot),
                "promotion": _wire_value(promotion),
                "committed_at": committed_at,
                "actor_ref": actor_ref,
                "cause_ref": cause_ref,
            },
        )
        return decode_scheduler_snapshot(result.get("snapshot"))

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
    ) -> SchedulerTaskLaunchCommit:
        plan_digest = getattr(plan, "plan_digest", None)
        handler_ref = getattr(handler_binding, "handler_ref", None)
        if not isinstance(plan_digest, str) or not isinstance(handler_ref, str):
            raise PostgreSqlCellClientError(
                "le plan d'admission ou le binding du handler est mal formé"
            )
        result = await self.execute(
            "scheduler.task.launch.commit",
            {
                "schema": "missipy.scheduler.task_launch_commit_request.v1",
                "scheduler_ref": scheduler_ref,
                "admission_plan_digest": plan_digest,
                "decision": _wire_value(decision),
                "task_before": _wire_value(task_before),
                "attempt_start": _wire_value(attempt_start),
                "budget_mutation": _wire_value(budget_mutation),
                "reservation": _wire_value(reservation),
                "handler_ref": handler_ref,
                "committed_at": committed_at,
            },
        )
        commit = result.get("commit")
        values = _wire_mapping(commit, "launch commit")
        return SchedulerTaskLaunchCommit(**values)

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
            or not isinstance(getattr(close_receipt, "closed", None), bool)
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
                "schema": "missipy.scheduler.handler_execution_commit_request.v1",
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
                "task_before": _wire_value(ticket.task_running),
                "attempt_before": _wire_value(ticket.attempt),
                "task_after": _wire_value(task_after),
                "attempt_after": _wire_value(attempt_after),
                "transition": _wire_value(transition),
                "result": _wire_value(result_value),
                "failure": _wire_value(failure_value),
                "interruption_kind": (
                    status if interruption is not None else ""
                ),
                "close_succeeded": close_receipt.closed,
                "released_at": released_at,
            },
        )
        values = _wire_mapping(result.get("commit"), "handler execution commit")
        return SchedulerHandlerExecutionCommit(**values)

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


def _wire_value(value: object) -> object:
    """Encode only typed dataclasses/enums and JSON scalar containers."""
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value) and not isinstance(value, type):
        return {
            item.name: _wire_value(getattr(value, item.name))
            for item in fields(value)
        }
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise TypeError("les clés d'un message PostgreSQL doivent être textuelles")
        return {key: _wire_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_wire_value(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(
        f"type non sérialisable dans un message PostgreSQL: {type(value).__name__}"
    )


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
