"""PostgreSQL authority as an autonomous, request-driven MissiPy component.

Cellular EventBus messages carry typed operation metadata and correlation.
Large request/result bodies travel as DataHandle-referenced memfd blocks.
The component owns the PostgreSQL binding and never exposes its DB-API
connection or executes caller-supplied SQL.
"""
from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator, Callable, Mapping
from typing import Any

from context.context_revision_sql_authority_0287 import (
    ContextArtifactDescriptor,
    ContextAuthorityObject,
    ContextRelation,
    ContextRevision,
    ContextRevisionMembership,
    VectorProjectionMetadata,
)
from context.love_postgresql_authority_binding_0287 import (
    LovePostgreSqlAuthorityBinding,
)
from context.postgresql_cell_client_0287 import (
    decode_scheduler_admission_decision,
    decode_scheduler_attempt,
    decode_scheduler_attempt_start,
    decode_scheduler_budget_mutation,
    decode_scheduler_failure,
    decode_scheduler_graph,
    decode_scheduler_handler_close_receipt,
    decode_scheduler_handler_recovery_candidate,
    decode_scheduler_handler_recovery_reconciliation,
    decode_scheduler_promotion,
    decode_scheduler_reservation,
    decode_scheduler_result,
    decode_scheduler_snapshot,
    decode_scheduler_task,
    decode_scheduler_transition,
    encode_scheduler_execution_commit,
    encode_scheduler_launch_commit,
    encode_scheduler_snapshot,
)
from contracts.component import Component
from contracts.data_handle import DataHandle
from contracts.event import CellMessageResponse, Event, EventType
from kernel.linux_process_identity import LinuxProcessIdentity
from kernel.scheduler_handler_execution import SchedulerHandlerRecoveryStatus
from kernel.scheduler_task_model import SchedulerExecutionBoundary

LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF = (
    "component:love-postgresql-authority"
)


class LovePostgreSqlAuthorityComponent(Component):
    """Own one PostgreSQL binding for the lifetime of its ComponentProxy."""

    name = LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF

    def __init__(
        self,
        binding_factory: Callable[[], LovePostgreSqlAuthorityBinding],
        *,
        idle_interval_seconds: float = 30.0,
    ) -> None:
        if not callable(binding_factory):
            raise TypeError("binding_factory doit être callable")
        if idle_interval_seconds <= 0:
            raise ValueError("idle_interval_seconds doit être positif")
        self._binding_factory = binding_factory
        self._idle_interval_seconds = idle_interval_seconds
        self._binding: LovePostgreSqlAuthorityBinding | None = None
        self._data_blocks: Any | None = None

    @property
    def binding(self) -> LovePostgreSqlAuthorityBinding:
        """Return the initialized binding; fail closed before initialization."""
        binding = self._binding
        if binding is None or binding.closed:
            raise RuntimeError("l'autorité PostgreSQL n'est pas initialisée")
        return binding

    async def initialize(self) -> None:
        if self._binding is not None:
            raise RuntimeError("l'autorité PostgreSQL est déjà initialisée")
        binding = self._binding_factory()
        if not isinstance(binding, LovePostgreSqlAuthorityBinding):
            raise TypeError(
                "binding_factory doit retourner LovePostgreSqlAuthorityBinding"
            )
        if binding.closed:
            raise RuntimeError("la fabrique a retourné un binding déjà fermé")
        self._binding = binding

    async def tick(self) -> AsyncGenerator[Event, Any]:
        # PostgreSQL is request-driven through its typed stores. The component
        # owns the connection but does not poll or publish raw database events.
        if False:
            yield Event(EventType.TICK, source=self.name)
        while True:
            await asyncio.sleep(self._idle_interval_seconds)

    def bind_data_blocks_access(self, access: Any) -> None:
        """Bind the proxy-owned memfd access surface without owning its FDs."""
        if self._data_blocks is not None:
            raise RuntimeError("l'accès memfd PostgreSQL est déjà lié")
        self._data_blocks = access

    async def on_cell_message(self, event: Event) -> CellMessageResponse:
        """Execute one allowlisted SQL operation and return its result via memfd."""
        if self._data_blocks is None:
            raise RuntimeError("le transport memfd PostgreSQL n'est pas lié")
        try:
            if event.dest != self.name:
                raise ValueError("la requête PostgreSQL doit être adressée au composant")
            if not isinstance(event.payload, Mapping):
                raise TypeError("la commande PostgreSQL doit être un objet")
            payload = event.payload
            if payload.get("kind") != "postgresql.command":
                raise ValueError("kind de commande PostgreSQL non pris en charge")
            if payload.get("schema") != "missipy.postgresql.command.v1":
                raise ValueError("schéma de commande PostgreSQL non pris en charge")
            operation = payload.get("operation")
            if not isinstance(operation, str) or not operation:
                raise ValueError("operation PostgreSQL absente")
            arguments = payload.get("arguments", {})
            if not isinstance(arguments, Mapping):
                raise TypeError("arguments PostgreSQL doit être un objet")
            # DB-API stores are synchronous. Keep their work off the
            # cooperative event loop so one SQL request cannot stall sibling
            # components; the component inbox serializes requests on its
            # single owned connection.
            result = await self._execute_operation_without_abandoning_worker(
                operation, arguments, event
            )
            bulk_handle_mapping = result.pop("__memfd_result_handle", None)
            bulk_handle = (
                DataHandle.from_mapping(bulk_handle_mapping)
                if isinstance(bulk_handle_mapping, Mapping)
                else None
            )
            if bulk_handle is not None:
                result["artifact_data_handle"] = bulk_handle.to_mapping()
            encoded = json.dumps(
                result,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ).encode("utf-8")
            handle = self._data_blocks.create(
                encoded,
                content_schema="missipy.postgresql.result.v1",
                zone="postgresql-result",
            )
            response_handles = (handle,)
            if bulk_handle is not None:
                if bulk_handle.handle_id == handle.handle_id:
                    raise RuntimeError("result and artifact handles must be distinct")
                response_handles = (handle, bulk_handle)
            return CellMessageResponse(
                payload={
                    "kind": "postgresql.result",
                    "schema": "missipy.postgresql.result-envelope.v1",
                    "ok": True,
                    "operation": operation,
                    "result_handle_id": handle.handle_id,
                    "result_content_schema": handle.content_schema,
                    "result_size_bytes": handle.size_bytes,
                    "result_hash": handle.hash,
                    "bulk_result_handle_id": (
                        bulk_handle.handle_id if bulk_handle is not None else None
                    ),
                },
                data_handles=response_handles,
            )
        finally:
            for input_handle in event.data_handles:
                self._data_blocks.release(input_handle.handle_id)

    async def _execute_operation_without_abandoning_worker(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        event: Event,
    ) -> dict[str, Any]:
        """Wait for synchronous DB work to quiesce before releasing its inputs."""
        worker = asyncio.create_task(
            asyncio.to_thread(self._execute_operation, operation, arguments, event)
        )
        try:
            return await asyncio.shield(worker)
        except asyncio.CancelledError:
            # Cancelling to_thread's awaiter does not stop its worker thread.
            # Drain it before the caller's finally block releases input blocks.
            # return_exceptions keeps a worker failure from interrupting cleanup.
            drained_worker = asyncio.gather(worker, return_exceptions=True)
            while not drained_worker.done():
                try:
                    await asyncio.shield(drained_worker)
                except asyncio.CancelledError:
                    continue
            raise

    def _execute_operation(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        event: Event,
    ) -> dict[str, Any]:
        """Dispatch only declared SQL operations over existing typed stores."""
        store = self.binding.authority_store
        if operation == "context.object.put":
            self._require_no_input_blocks(event)
            item = ContextAuthorityObject(**dict(arguments))
            return store.put_object(item).to_mapping()
        if operation == "context.object.get":
            self._require_no_input_blocks(event)
            item = store.get_object(self._required_ref(arguments, "object_ref"))
            return {"object": None if item is None else item.to_mapping()}
        if operation == "context.relation.put":
            self._require_no_input_blocks(event)
            item = ContextRelation(**dict(arguments))
            return store.put_relation(item).to_mapping()
        if operation == "context.relation.get":
            self._require_no_input_blocks(event)
            item = store.get_relation(self._required_ref(arguments, "relation_ref"))
            return {"relation": None if item is None else item.to_mapping()}
        if operation == "context.revision.put":
            self._require_no_input_blocks(event)
            raw = dict(arguments)
            memberships = raw.get("memberships")
            if not isinstance(memberships, (list, tuple)):
                raise TypeError("revision memberships must be a sequence")
            raw["memberships"] = tuple(
                ContextRevisionMembership(**dict(item))
                for item in memberships
                if isinstance(item, Mapping)
            )
            if len(raw["memberships"]) != len(memberships):
                raise TypeError("every revision membership must be an object")
            return store.put_revision(ContextRevision(**raw)).to_mapping()
        if operation == "context.revision.get":
            self._require_no_input_blocks(event)
            item = store.get_revision(self._required_ref(arguments, "revision_ref"))
            return {"revision": None if item is None else item.to_mapping()}
        if operation == "context.revision.list":
            self._require_no_input_blocks(event)
            items = store.list_context_revisions(
                self._required_ref(arguments, "context_ref")
            )
            return {"revisions": [item.to_mapping() for item in items]}
        if operation == "context.revision.bundle.read":
            self._require_no_input_blocks(event)
            bundle = store.read_revision_bundle(
                self._required_ref(arguments, "revision_ref")
            )
            return bundle.to_mapping()
        if operation == "context.artifact.descriptor.put":
            self._require_no_input_blocks(event)
            descriptor = ContextArtifactDescriptor(**dict(arguments))
            return store.put_artifact(descriptor).to_mapping()
        if operation == "context.artifact.descriptor.get":
            self._require_no_input_blocks(event)
            descriptor = store.get_artifact(
                self._required_ref(arguments, "artifact_ref")
            )
            return {
                "artifact": (
                    None if descriptor is None else descriptor.to_mapping()
                )
            }
        if operation == "context.artifact.put":
            if len(event.data_handles) != 1:
                raise ValueError("artifact.put exige exactement un bloc memfd")
            handle = event.data_handles[0]
            expected_ref = self._required_ref(arguments, "input_handle_id")
            if handle.handle_id != expected_ref:
                raise ValueError("le bloc memfd ne correspond pas à input_handle_id")
            descriptor_values = dict(arguments)
            descriptor_values.pop("input_handle_id")
            descriptor = ContextArtifactDescriptor(**descriptor_values)
            if handle.content_schema != descriptor.content_schema_ref:
                raise ValueError("le schéma du bloc memfd ne correspond pas à l'artefact")
            if (
                handle.hash != descriptor.content_digest
                or handle.size_bytes != descriptor.byte_count
            ):
                raise ValueError(
                    "le digest ou la taille du bloc memfd ne correspond pas à l'artefact"
                )
            expected_storage_ref = (
                self.binding.artifact_content_store.storage_ref_for_digest(
                    descriptor.content_digest
                )
            )
            if descriptor.storage_ref != expected_storage_ref:
                raise ValueError("storage_ref doit être l'adresse CAS du digest")
            storage_ref = self.binding.artifact_content_store.put_chunks(
                self._data_blocks.iter_chunks(handle.handle_id),
                content_digest=descriptor.content_digest,
                byte_count=descriptor.byte_count,
            )
            if storage_ref != descriptor.storage_ref:
                raise RuntimeError("le stockage CAS a retourné une référence inattendue")
            # The CAS object is durable before PostgreSQL commits its descriptor.
            return store.put_artifact(descriptor).to_mapping()
        if operation == "context.artifact.get":
            self._require_no_input_blocks(event)
            item = store.get_artifact(self._required_ref(arguments, "artifact_ref"))
            if item is None:
                return {"artifact": None}
            handle = self._data_blocks.create_from_chunks(
                self.binding.artifact_content_store.iter_chunks(item),
                content_schema=item.content_schema_ref,
                zone="postgresql-artifact",
            )
            return {
                "artifact": item.to_mapping(),
                "__memfd_result_handle": handle.to_mapping(),
            }
        if operation == "context.vector_projection.put":
            self._require_no_input_blocks(event)
            item = VectorProjectionMetadata(**dict(arguments))
            return store.put_projection(item).to_mapping()
        if operation == "context.vector_projection.get":
            self._require_no_input_blocks(event)
            item = store.get_projection(
                self._required_ref(arguments, "projection_ref")
            )
            return {"projection": None if item is None else item.to_mapping()}
        if operation == "scheduler.task_context.mutation.apply":
            self._require_no_input_blocks(event)
            mutation = arguments.get("mutation")
            state = arguments.get("state")
            scheduler_task_ref = self._required_ref(arguments, "scheduler_task_ref")
            if not isinstance(mutation, Mapping) or not isinstance(state, Mapping):
                raise TypeError("mutation et state doivent être des objets typés")
            mutation_store = self.binding.scheduler_task_context_mutation_store
            if mutation_store is None:
                raise RuntimeError("le store de mutation de contexte n'est pas configuré")
            receipt = mutation_store.apply(mutation, state, scheduler_task_ref)
            return {"receipt": receipt.to_mapping()}
        if operation == "scheduler.command.get":
            self._require_no_input_blocks(event)
            if arguments.get("schema") != "missipy.scheduler.command_get.v1":
                raise ValueError("schéma de lecture de commande non pris en charge")
            command_store = self.binding.scheduler_command_store
            if command_store is None:
                raise RuntimeError("le store de commandes Scheduler n'est pas configuré")
            command = command_store.get_command(
                self._required_ref(arguments, "command_ref")
            )
            if command is not None and not callable(
                getattr(command, "to_mapping", None)
            ):
                raise TypeError("le store doit retourner une commande typée")
            return {
                "command": None if command is None else command.to_mapping()
            }
        if operation == "scheduler.command.claim_or_resume":
            self._require_no_input_blocks(event)
            if arguments.get("schema") != "missipy.scheduler.command_claim_or_resume.v1":
                raise ValueError("schéma de claim/resume Scheduler non pris en charge")
            command_store = self.binding.scheduler_command_store
            if command_store is None:
                raise RuntimeError("le store de commandes Scheduler n'est pas configuré")
            command_ref = command_store.claim_or_resume_active(
                scheduler_ref=self._required_ref(arguments, "scheduler_ref"),
                claimed_at=self._required_ref(arguments, "claimed_at"),
            )
            return {"command_ref": command_ref}
        if operation == "scheduler.continuation.graph.initial.put":
            self._require_no_input_blocks(event)
            if (
                arguments.get("schema")
                != "missipy.scheduler.continuation_graph_initial_put.v1"
            ):
                raise ValueError(
                    "schéma d'enregistrement du graphe initial non pris en charge"
                )
            continuation_store = self.binding.scheduler_continuation_store
            if continuation_store is None:
                raise RuntimeError("le store de continuation Scheduler n'est pas configuré")
            graph = decode_scheduler_graph(arguments.get("graph"))
            register = getattr(continuation_store, "put_initial_graph", None)
            if not callable(register):
                raise RuntimeError(
                    "le store de continuation ne permet pas l'enregistrement initial"
                )
            snapshot = register(
                graph=graph,
                scheduler_ref=self._required_ref(arguments, "scheduler_ref"),
                source_transaction_ref=self._required_ref(
                    arguments,
                    "source_transaction_ref",
                ),
            )
            return {"snapshot": encode_scheduler_snapshot(snapshot)}
        if operation == "scheduler.continuation.snapshot.load":
            self._require_no_input_blocks(event)
            if arguments.get("schema") != "missipy.scheduler.continuation_snapshot_load.v1":
                raise ValueError("schéma de lecture de continuation non pris en charge")
            continuation_store = self.binding.scheduler_continuation_store
            if continuation_store is None:
                raise RuntimeError("le store de continuation Scheduler n'est pas configuré")
            snapshot = continuation_store.load_snapshot(
                command_ref=self._required_ref(arguments, "command_ref"),
                scheduler_ref=self._required_ref(arguments, "scheduler_ref"),
                loaded_at=self._required_ref(arguments, "loaded_at"),
            )
            return {"snapshot": encode_scheduler_snapshot(snapshot)}
        if operation == "scheduler.continuation.promotion.commit":
            self._require_no_input_blocks(event)
            if arguments.get("schema") != "missipy.scheduler.continuation_promotion_commit.v1":
                raise ValueError("schéma de promotion de continuation non pris en charge")
            continuation_store = self.binding.scheduler_continuation_store
            if continuation_store is None:
                raise RuntimeError("le store de continuation Scheduler n'est pas configuré")
            snapshot = decode_scheduler_snapshot(arguments.get("snapshot"))
            promotion = decode_scheduler_promotion(arguments.get("promotion"))
            updated = continuation_store.commit_promotion(
                snapshot=snapshot,
                promotion=promotion,
                committed_at=self._required_ref(arguments, "committed_at"),
                actor_ref=self._required_ref(arguments, "actor_ref"),
                cause_ref=self._required_ref(arguments, "cause_ref"),
            )
            return {"snapshot": encode_scheduler_snapshot(updated)}
        if operation == "scheduler.task.admission.inputs.read":
            self._require_no_input_blocks(event)
            if (
                arguments.get("schema")
                != "missipy.scheduler.task_admission_inputs_read.v1"
            ):
                raise ValueError(
                    "schéma de lecture des entrées d'admission non pris en charge"
                )
            transaction = self.binding.scheduler_task_launch_transaction
            if transaction is None:
                raise RuntimeError("la transaction de lancement Scheduler n'est pas configurée")
            snapshot = transaction.load_task_admission_inputs(
                command_ref=self._required_ref(arguments, "command_ref"),
                scheduler_ref=self._required_ref(arguments, "scheduler_ref"),
            )
            return {"snapshot": snapshot.to_mapping()}
        if operation == "scheduler.task.launch.commit":
            self._require_no_input_blocks(event)
            if arguments.get("schema") not in {
                "missipy.scheduler.task_launch_commit_request.v1",
                "missipy.scheduler.task_launch_commit_request.v2",
            }:
                raise ValueError("schéma de transaction de lancement non pris en charge")
            transaction = self.binding.scheduler_task_launch_transaction
            if transaction is None:
                raise RuntimeError("la transaction de lancement Scheduler n'est pas configurée")
            commit = transaction.commit_launch_cell_request(
                scheduler_ref=self._required_ref(arguments, "scheduler_ref"),
                admission_plan_digest=self._required_ref(
                    arguments, "admission_plan_digest"
                ),
                decision=decode_scheduler_admission_decision(arguments.get("decision")),
                task_before=decode_scheduler_task(arguments.get("task_before")),
                attempt_start=decode_scheduler_attempt_start(
                    arguments.get("attempt_start")
                ),
                budget_mutation=decode_scheduler_budget_mutation(
                    arguments.get("budget_mutation")
                ),
                reservation=decode_scheduler_reservation(arguments.get("reservation")),
                handler_ref=self._required_ref(arguments, "handler_ref"),
                provider_ref=self._optional_ref(arguments, "provider_ref"),
                execution_boundary=SchedulerExecutionBoundary(
                    arguments.get(
                        "execution_boundary",
                        SchedulerExecutionBoundary.IN_PROCESS.value,
                    )
                ),
                committed_at=self._required_ref(arguments, "committed_at"),
                scheduler_process_identity=(
                    LinuxProcessIdentity.from_mapping(
                        arguments.get("scheduler_process_identity")
                    )
                    if arguments.get("scheduler_process_identity") is not None
                    else None
                ),
            )
            return {"commit": encode_scheduler_launch_commit(commit)}
        if operation == "scheduler.handler_execution.recovery.scan":
            self._require_no_input_blocks(event)
            if (
                arguments.get("schema")
                != "missipy.scheduler.handler_execution_recovery_scan.v1"
            ):
                raise ValueError(
                    "schéma d'inventaire de récupération non pris en charge"
                )
            transaction = self.binding.scheduler_handler_execution_transaction
            if transaction is None:
                raise RuntimeError("la transaction de clôture Scheduler n'est pas configurée")
            limit = arguments.get("limit", 100)
            if isinstance(limit, bool) or not isinstance(limit, int):
                raise TypeError("limit doit être un entier")
            command_ref = self._optional_ref(arguments, "command_ref")
            candidates = transaction.scan_running_attempts(
                scheduler_ref=self._required_ref(arguments, "scheduler_ref"),
                command_ref=command_ref or None,
                limit=limit,
            )
            return {
                "schema": "missipy.scheduler.handler_execution_recovery_scan.v1",
                "candidates": [candidate.to_mapping() for candidate in candidates],
            }
        if operation == "scheduler.handler_execution.recovery.commit":
            self._require_no_input_blocks(event)
            if (
                arguments.get("schema")
                != "missipy.scheduler.handler_execution_recovery_commit.v1"
            ):
                raise ValueError(
                    "schéma de réconciliation provider non pris en charge"
                )
            transaction = self.binding.scheduler_handler_execution_transaction
            if transaction is None:
                raise RuntimeError("la transaction de clôture Scheduler n'est pas configurée")
            candidate = decode_scheduler_handler_recovery_candidate(
                arguments.get("candidate")
            )
            reconciliation = decode_scheduler_handler_recovery_reconciliation(
                arguments.get("reconciliation")
            )
            if reconciliation.status is not SchedulerHandlerRecoveryStatus.CLOSED:
                raise ValueError(
                    "seule une fermeture provider prouvée peut être commitée"
                )
            commit = transaction.commit_reconciled_interruption(
                candidate=candidate,
                reconciliation=reconciliation,
                task_before=decode_scheduler_task(arguments.get("task_before")),
                occurred_at=self._required_ref(arguments, "occurred_at"),
                actor_ref=self._required_ref(arguments, "actor_ref"),
            )
            return {"commit": encode_scheduler_execution_commit(commit)}
        if operation == "scheduler.handler_execution.commit":
            self._require_no_input_blocks(event)
            if arguments.get("schema") != "missipy.scheduler.handler_execution_commit_request.v2":
                raise ValueError("schéma de clôture d'exécution non pris en charge")
            transaction = self.binding.scheduler_handler_execution_transaction
            if transaction is None:
                raise RuntimeError("la transaction de clôture Scheduler n'est pas configurée")
            result_value = arguments.get("result")
            failure_value = arguments.get("failure")
            commit = transaction.commit_outcome_cell_request(
                scheduler_ref=self._required_ref(arguments, "scheduler_ref"),
                command_ref=self._required_ref(arguments, "command_ref"),
                task_ref=self._required_ref(arguments, "task_ref"),
                attempt_ref=self._required_ref(arguments, "attempt_ref"),
                reservation_ref=self._required_ref(arguments, "reservation_ref"),
                launch_transaction_ref=self._required_ref(
                    arguments, "launch_transaction_ref"
                ),
                outcome_ref=self._required_ref(arguments, "outcome_ref"),
                outcome_digest=self._required_ref(arguments, "outcome_digest"),
                outcome_status=self._required_ref(arguments, "outcome_status"),
                terminal_ref=self._required_ref(arguments, "terminal_ref"),
                task_before=decode_scheduler_task(arguments.get("task_before")),
                attempt_before=decode_scheduler_attempt(arguments.get("attempt_before")),
                task_after=decode_scheduler_task(arguments.get("task_after")),
                attempt_after=decode_scheduler_attempt(arguments.get("attempt_after")),
                transition=decode_scheduler_transition(arguments.get("transition")),
                result=(
                    decode_scheduler_result(result_value)
                    if result_value is not None
                    else None
                ),
                failure=(
                    decode_scheduler_failure(failure_value)
                    if failure_value is not None
                    else None
                ),
                interruption_kind=str(arguments.get("interruption_kind", "")),
                close_receipt=decode_scheduler_handler_close_receipt(
                    arguments.get("close_receipt")
                ),
                released_at=self._required_ref(arguments, "released_at"),
            )
            return {"commit": encode_scheduler_execution_commit(commit)}
        raise ValueError(f"opération PostgreSQL non autorisée: {operation}")

    @staticmethod
    def _required_ref(arguments: Mapping[str, Any], name: str) -> str:
        value = arguments.get(name)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} doit être une référence non vide")
        return value

    @staticmethod
    def _optional_ref(arguments: Mapping[str, Any], name: str) -> str:
        value = arguments.get(name, "")
        if not isinstance(value, str):
            raise TypeError(f"{name} doit être une chaîne")
        return value

    @staticmethod
    def _require_no_input_blocks(event: Event) -> None:
        if event.data_handles:
            raise ValueError("cette opération n'accepte pas de bloc de données")

    async def context(self) -> dict[str, Any]:
        binding = self._binding
        return {
            "status": (
                "uninitialized"
                if binding is None
                else "closed" if binding.closed else "ready"
            ),
            "authority_ref": (
                binding.receipt.sql_authority_ref if binding is not None else None
            ),
            "connection_owned": binding is not None,
            "connection_closed": binding.closed if binding is not None else None,
            "scheduler_command_store_bound": (
                binding.scheduler_command_store is not None
                if binding is not None
                else False
            ),
            "scheduler_task_launch_transaction_bound": (
                binding.scheduler_task_launch_transaction is not None
                if binding is not None
                else False
            ),
            "cellular_request_transport_bound": self._data_blocks is not None,
            "scheduler_handler_execution_transaction_bound": (
                binding.scheduler_handler_execution_transaction is not None
                if binding is not None
                else False
            ),
            "scheduler_task_context_mutation_store_bound": (
                binding.scheduler_task_context_mutation_store is not None
                if binding is not None
                else False
            ),
        }

    async def finalize(self) -> None:
        binding = self._binding
        self._binding = None
        if binding is not None:
            binding.close()


__all__ = (
    "LOVE_POSTGRESQL_AUTHORITY_COMPONENT_REF",
    "LovePostgreSqlAuthorityComponent",
)
