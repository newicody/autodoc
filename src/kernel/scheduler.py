from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
import uuid
from collections.abc import Mapping
from contextlib import suppress
from datetime import UTC, datetime
from typing import Any, ClassVar

from context.engine import ContextEngine
from context.handlers import ContextRequestHandler
from contracts.cell import CellState
from contracts.component_hierarchy import ComponentResourceBudget
from contracts.event import (
    SCHEDULER_CLOCK_TICK_SCHEMA,
    SCHEDULER_CLOCK_TICK_SOURCE,
    Event,
    EventType,
    Request,
)
from contracts.lifecycle import ComponentState
from contracts.policy import Decision
from contracts.scheduler import (
    CANONICAL_SCHEDULER_REF,
    SCHEDULER_RUNTIME_COMPONENT_SPECS,
    SchedulerContract,
)
from contracts.telemetry import NullTelemetry, TelemetryRecorder
from policy.engine import PolicyEngine
from runtime.component_proxy_base import JSON_MESSAGE_ENVELOPE, JSON_MESSAGE_SCHEMA
from runtime.memfd_data_block import MemfdDataBlock

from .dispatcher import Dispatcher, Handler
from .event_bus import EventBus
from .queue import PriorityQueue
from .registry import Registry
from .scheduler_handler_catalog import (
    SchedulerHandlerBinding,
    SchedulerHandlerCatalog,
)


class LiveSpecialistComponentResolutionError(RuntimeError):
    """Raised when no unique live Gare component satisfies a specialist request."""


class Scheduler(SchedulerContract):
    """Interpréteur central du micro-kernel coopératif.

    Le Scheduler orchestre la queue, les autorisations, le contexte, le
    dispatch et le cycle de vie des ComponentProxy inscrits dans son Registry.
    SchedulerTelemetry reste un recorder interne des opérations du noyau.
    """

    SHUTDOWN_PRIORITY = 1_000_000

    def __init__(
        self,
        queue: PriorityQueue,
        dispatcher: Dispatcher,
        event_bus: EventBus,
        registry: Registry,
        context_interval: float = 1.0,
        policy_engine: PolicyEngine | None = None,
        telemetry: TelemetryRecorder | None = None,
        cellular_interval: float = 30.0,
        cellular_producers_enabled: bool = True,
        handler_catalog: SchedulerHandlerCatalog | None = None,
    ) -> None:
        self.queue = queue
        self.dispatcher = dispatcher
        self.event_bus = event_bus
        self.registry = registry
        self.context_interval = context_interval
        if cellular_interval <= 0:
            raise ValueError("cellular_interval must be positive")
        self.cellular_interval = cellular_interval
        self.cellular_producers_enabled = cellular_producers_enabled
        if handler_catalog is not None and not isinstance(
            handler_catalog, SchedulerHandlerCatalog
        ):
            raise TypeError("handler_catalog must be SchedulerHandlerCatalog")
        self._handler_catalog = (
            handler_catalog
            if handler_catalog is not None
            else SchedulerHandlerCatalog()
        )
        self.policy_engine = policy_engine or PolicyEngine()
        self.telemetry: TelemetryRecorder = telemetry if telemetry is not None else NullTelemetry()
        if EventType.CONTEXT_REQUEST not in self.dispatcher.handlers:
            self.dispatcher.register(
                EventType.CONTEXT_REQUEST,
                ContextRequestHandler(registry),
            )
        self.context_engine = ContextEngine(registry, self, event_bus)
        self._running = False
        self._shutdown_pending = False
        self._clock_task: asyncio.Task[None] | None = None
        self._dispatch_count = 0
        self._dispatch_error_count = 0
        self._observation_errors: list[str] = []
        self.received_route_requests: dict[str, Event] = {}
        self._cell_identity = CANONICAL_SCHEDULER_REF
        self._cell_message_queue: asyncio.Queue[Event] | None = None
        self._scheduler_route_request_handler = _SchedulerRouteRequestHandler(self)
        if EventType.SCHEDULER_ROUTE_REQUEST not in self.dispatcher.handlers:
            self.dispatcher.register(
                EventType.SCHEDULER_ROUTE_REQUEST,
                self._scheduler_route_request_handler,
            )
        self.received_research_proposals: dict[str, dict[str, object]] = {}
        self._scheduler_research_proposal_handler = (
            _SchedulerResearchProposalHandler(self)
        )
        if EventType.SCHEDULER_RESEARCH_PROPOSAL not in self.dispatcher.handlers:
            self.dispatcher.register(
                EventType.SCHEDULER_RESEARCH_PROPOSAL,
                self._scheduler_research_proposal_handler,
            )

        self.received_sdf_research_reports: dict[str, dict[str, object]] = {}
        self._scheduler_sdf_research_report_handler = (
            _SchedulerSDFResearchReportHandler(self)
        )
        if EventType.SDF_RESEARCH_REPORT not in self.dispatcher.handlers:
            self.dispatcher.register(
                EventType.SDF_RESEARCH_REPORT,
                self._scheduler_sdf_research_report_handler,
            )

    def bind_route_request_handler(self, handler: Handler) -> str:
        """Delegate specialized route requests through the Scheduler-owned handler."""

        if not callable(getattr(handler, "handle", None)):
            raise TypeError("route request handler must expose handle()")
        current = self.dispatcher.handlers.get(EventType.SCHEDULER_ROUTE_REQUEST)
        if current is not self._scheduler_route_request_handler:
            raise RuntimeError(
                "Scheduler route handler slot is not owned by the default Scheduler handler"
            )
        return self._scheduler_route_request_handler.bind(handler)

    def configure_context_interval(self, interval: float) -> None:
        """Configure the Scheduler-owned clock before its run loop starts."""

        if self._running or self._clock_task is not None:
            raise RuntimeError("context interval cannot change after Scheduler startup")
        if (
            isinstance(interval, bool)
            or not isinstance(interval, (int, float))
            or not interval > 0
        ):
            raise ValueError("context interval must be a positive number")
        self.context_interval = float(interval)

    @property
    def running(self) -> bool:
        return self._running

    @property
    def handler_catalog(self) -> SchedulerHandlerCatalog:
        """Return the immutable catalogue composed for this Scheduler."""
        return self._handler_catalog

    def resolve_handler_binding(
        self,
        *,
        command_type: type[Any],
        capability_ref: str,
        contract_version: int,
    ) -> SchedulerHandlerBinding:
        """Resolve the exact static handler key without instantiation or admission."""
        return self._handler_catalog.resolve(
            command_type=command_type,
            capability_ref=capability_ref,
            contract_version=contract_version,
        )

    def effective_component_resource_budget(
        self, component_ref: str
    ) -> ComponentResourceBudget:
        """Resolve the inherited resource envelope for one registered component.

        The Scheduler is the policy-facing authority for this lookup. The
        Registry remains the sole owner of component placement and ancestry.
        The returned shares are relative limits; they do not prove OS-level
        enforcement by cgroups.
        """
        if component_ref not in self.registry.all():
            raise KeyError(component_ref)
        return self.registry.hierarchy.effective_resource_budget_for(component_ref)

    async def resolve_live_specialist_component(
        self,
        *,
        specialist_ref: str,
        capability: str,
        input_contract_ref: str,
        output_contract_ref: str,
        laboratory_ref: str | None = None,
        timeout: float = 5.0,
    ) -> str:
        """Resolve the live component executing a capability owned by a specialist.

        The specialist descriptor declares the requested capability, its I/O
        contracts and the independent standard component that supplies it.
        Scheduler B verifies the live owner and executor through its canonical
        Registry and cellular path. The executor keeps its own component
        identity; it does not claim ownership by the requesting specialist.
        The returned component reference is runtime-only.
        """

        def require_ref(name: str, value: object, prefix: str) -> None:
            if (
                not isinstance(value, str)
                or not value.startswith(prefix)
                or not value[len(prefix):]
                or any(character.isspace() for character in value)
            ):
                raise ValueError(f"{name} must be a non-empty {prefix} reference")

        def declares(values: object, reference: str) -> bool:
            return isinstance(values, (tuple, list)) and reference in values

        require_ref("specialist_ref", specialist_ref, "specialist:")
        require_ref("input_contract_ref", input_contract_ref, "contract:")
        require_ref("output_contract_ref", output_contract_ref, "contract:")
        if laboratory_ref is not None:
            require_ref("laboratory_ref", laboratory_ref, "laboratory:")
        if (
            not isinstance(capability, str)
            or re.fullmatch(r"[a-z][a-z0-9_.-]*", capability) is None
        ):
            raise ValueError("capability must be a normalized capability identifier")
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not timeout > 0
        ):
            raise ValueError("timeout must be a positive number")
        if not self.running:
            raise LiveSpecialistComponentResolutionError(
                "the canonical Scheduler must be running before "
                "live specialist capability resolution"
            )

        owners = []
        for owner_ref, owner_proxy in self.registry.all().items():
            if owner_proxy.portable_specialist_ref != specialist_ref:
                continue
            descriptor = owner_proxy.portable_specialist_descriptor
            descriptor_metadata = (
                descriptor.get("metadata")
                if isinstance(descriptor, Mapping)
                else None
            )
            if (
                not isinstance(descriptor, Mapping)
                or descriptor.get("specialist_ref") != specialist_ref
                or descriptor.get("availability") not in {"declared", "ready"}
                or not isinstance(descriptor_metadata, Mapping)
                or descriptor_metadata.get("component_ref") != owner_ref
            ):
                continue
            owners.append((owner_ref, owner_proxy, descriptor))

        if len(owners) != 1:
            raise LiveSpecialistComponentResolutionError(
                "the specialist owner descriptor is absent or ambiguous: "
                f"{specialist_ref}"
            )
        _, owner_proxy, descriptor = owners[0]
        if owner_proxy.state is not ComponentState.RUNNING:
            raise LiveSpecialistComponentResolutionError(
                f"the specialist owner is not running: {specialist_ref}"
            )
        if (
            not declares(
                descriptor.get("accepted_input_contract_refs"),
                input_contract_ref,
            )
            or not declares(
                descriptor.get("produced_output_contract_refs"),
                output_contract_ref,
            )
        ):
            raise LiveSpecialistComponentResolutionError(
                "the specialist descriptor does not declare the requested I/O contracts"
            )

        capability_descriptors = descriptor.get("capabilities")

        def declares_capability(item: object) -> bool:
            if not isinstance(item, Mapping):
                return False
            metadata = item.get("metadata")
            executor_capabilities = (
                metadata.get("executor_capabilities")
                if isinstance(metadata, Mapping)
                else None
            )
            aliases = (
                tuple(name for name in executor_capabilities.split(";") if name)
                if isinstance(executor_capabilities, str)
                else ()
            )
            return item.get("capability") == capability or capability in aliases

        matches = (
            [
                item
                for item in capability_descriptors
                if isinstance(item, Mapping)
                and declares_capability(item)
                and declares(
                    item.get("accepted_input_contract_refs"),
                    input_contract_ref,
                )
                and declares(
                    item.get("produced_output_contract_refs"),
                    output_contract_ref,
                )
            ]
            if isinstance(capability_descriptors, (tuple, list))
            else []
        )
        if len(matches) != 1:
            raise LiveSpecialistComponentResolutionError(
                "the specialist does not declare exactly one matching capability: "
                f"{specialist_ref} / {capability}"
            )

        capability_metadata = matches[0].get("metadata")
        if not isinstance(capability_metadata, Mapping):
            raise LiveSpecialistComponentResolutionError(
                "the specialist capability has no executor metadata"
            )
        if (
            capability_metadata.get("declaring_specialist_ref") != specialist_ref
            or capability_metadata.get("dispatch_boundary")
            != "scheduler.cell_message"
        ):
            raise LiveSpecialistComponentResolutionError(
                "the capability is not explicitly owned and dispatched by Scheduler B"
            )
        raw_executor_capabilities = capability_metadata.get("executor_capabilities")
        executor_capabilities = (
            tuple(name for name in raw_executor_capabilities.split(";") if name)
            if isinstance(raw_executor_capabilities, str)
            else ()
        )
        if (
            raw_executor_capabilities is not None
            and (
                not executor_capabilities
                or len(set(executor_capabilities)) != len(executor_capabilities)
            )
        ):
            raise LiveSpecialistComponentResolutionError(
                "the grouped capability has an invalid executor capability list"
            )
        component_ref = capability_metadata.get("executor_component_ref")
        if (
            not isinstance(component_ref, str)
            or not component_ref.startswith("component:")
            or any(character.isspace() for character in component_ref)
        ):
            raise LiveSpecialistComponentResolutionError(
                "the capability has no valid executor_component_ref"
            )
        declared_laboratory_ref = capability_metadata.get(
            "executor_laboratory_ref"
        )
        if laboratory_ref is not None and declared_laboratory_ref != laboratory_ref:
            raise LiveSpecialistComponentResolutionError(
                "the requested laboratory does not match the capability executor"
            )

        proxy = self.registry.get(component_ref)
        if proxy is None or proxy.state is not ComponentState.RUNNING:
            raise LiveSpecialistComponentResolutionError(
                f"no running capability executor confirmed: {component_ref}"
            )
        try:
            response = await self.request_cell(
                component_ref,
                {"kind": "component.context.request"},
                timeout=float(timeout),
            )
        except Exception as exc:
            raise LiveSpecialistComponentResolutionError(
                f"live capability executor context request failed for "
                f"{component_ref}: {type(exc).__name__}"
            ) from exc

        context = response.get("context")
        component = (
            context.get("component") if isinstance(context, Mapping) else None
        )
        capabilities = (
            component.get("capabilities") if isinstance(component, Mapping) else ()
        )
        context_laboratory_ref = (
            component.get("execution_laboratory_ref")
            if isinstance(component, Mapping)
            else None
        )
        if (
            response.get("ok") is not True
            or not isinstance(context, Mapping)
            or context.get("proxy_state") != ComponentState.RUNNING.name
            or proxy.state is not ComponentState.RUNNING
            or not isinstance(component, Mapping)
            or component.get("component_ref") != component_ref
            or not isinstance(capabilities, (tuple, list))
            or (
                capability not in capabilities
                and capability != matches[0].get("capability")
                and capability not in executor_capabilities
            )
            or any(
                declared_capability not in capabilities
                for declared_capability in executor_capabilities
            )
            or (
                declared_laboratory_ref is not None
                and context_laboratory_ref != declared_laboratory_ref
            )
        ):
            raise LiveSpecialistComponentResolutionError(
                "the running component did not confirm the declared capability: "
                f"{specialist_ref} / {capability} -> {component_ref}"
            )
        return component_ref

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
    ) -> dict[str, object]:
        """Request a component through the existing correlated memfd cell path.

        This is a nested Scheduler service call: policy is checked here, while
        the request/reply transport remains EventBus + CELL_MESSAGE + memfd.
        It deliberately does not enqueue a second Scheduler dispatch while the
        current handler is awaiting the service response.
        """
        if not isinstance(destination, str) or not destination:
            raise ValueError("destination must be a non-empty component reference")
        if not isinstance(payload, dict):
            raise TypeError("cell request payload must be a JSON object")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        if data_payload is None:
            if data_handle_id is not None or data_content_schema is not None:
                raise ValueError(
                    "data_handle_id and data_content_schema require data_payload"
                )
        else:
            if not isinstance(data_payload, bytes):
                raise TypeError("data_payload must be bytes")
            if (
                not isinstance(data_handle_id, str)
                or not data_handle_id.startswith("block:")
                or not isinstance(data_content_schema, str)
                or not data_content_schema.strip()
            ):
                raise ValueError(
                    "data_payload requires a block: handle id and a content schema"
                )
            if not isinstance(data_zone, str) or not data_zone.strip():
                raise ValueError("data_zone must be non-empty")
        if self._cell_message_queue is None:
            self._cell_message_queue = self.event_bus.subscribe_component(
                self._cell_identity
            )

        encoded = json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
        request_id = uuid.uuid4().hex
        block = MemfdDataBlock.create(
            encoded,
            handle_id=f"block:scheduler-request-{request_id}",
            content_schema=JSON_MESSAGE_SCHEMA,
            producer=self._cell_identity,
            zone="scheduler",
        )
        data_block: MemfdDataBlock | None = None
        try:
            if data_payload is not None:
                assert data_handle_id is not None
                assert data_content_schema is not None
                data_block = MemfdDataBlock.create(
                    data_payload,
                    handle_id=data_handle_id,
                    content_schema=data_content_schema,
                    producer=self._cell_identity,
                    zone=data_zone,
                )
        except Exception:
            block.close()
            raise

        supplied_blocks = (block,) if data_block is None else (block, data_block)
        loop = asyncio.get_running_loop()
        future: asyncio.Future[Event] = loop.create_future()
        event = Event(
            type=EventType.CELL_MESSAGE,
            source=self._cell_identity,
            dest=destination,
            payload={"kind": JSON_MESSAGE_ENVELOPE},
            correlation_id=request_id,
            request=Request(reply=future, timeout=timeout),
            metadata=metadata or {},
            data_handles=tuple(item.handle for item in supplied_blocks),
        )
        decision = self.policy_engine.decide(event, self.registry.all().keys())
        if not decision.allowed:
            for item in supplied_blocks:
                item.close()
            raise PermissionError(f"Scheduler denied cellular request: {decision}")
        try:
            await self.event_bus.publish(event, data_blocks=supplied_blocks)
        finally:
            for item in supplied_blocks:
                item.close()

        try:
            response = await asyncio.wait_for(future, timeout=timeout)
        except TimeoutError as primary_error:
            if not future.done():
                future.cancel()
            try:
                self.event_bus.cancel_data_delivery(
                    event,
                    consumer_id=destination,
                )
            except Exception as cleanup_error:  # noqa: BLE001 - preserve timeout
                primary_error.add_note(
                    f"cell request cleanup after timeout failed: {cleanup_error!r}"
                )
            raise
        except asyncio.CancelledError as primary_error:
            if not future.done():
                future.cancel()
            try:
                self.event_bus.cancel_data_delivery(
                    event,
                    consumer_id=destination,
                )
            except Exception as cleanup_error:  # noqa: BLE001 - preserve cancellation
                primary_error.add_note(
                    f"cell request cleanup after cancellation failed: {cleanup_error!r}"
                )
            raise

        consumer = self.event_bus.acquire_data_blocks(
            response,
            consumer_id=self._cell_identity,
        )
        try:
            blocks = consumer.blocks
            json_blocks = tuple(
                item for item in blocks
                if item.handle.content_schema == JSON_MESSAGE_SCHEMA
            )
            result_blocks = tuple(
                item for item in blocks
                if item.handle.content_schema != JSON_MESSAGE_SCHEMA
            )
            if len(json_blocks) != 1:
                raise ValueError(
                    "Scheduler service replies require exactly one JSON envelope block"
                )
            envelope = json.loads(json_blocks[0].read_bytes().decode("utf-8"))
            if not isinstance(envelope, dict):
                raise TypeError("Scheduler service envelope must decode to an object")

            result_handle_id = envelope.get("result_handle_id")
            bulk_result_handle_id = envelope.get("bulk_result_handle_id")
            if result_handle_id is None:
                if result_blocks or bulk_result_handle_id is not None:
                    raise ValueError(
                        "unreferenced binary result blocks in service reply"
                    )
                return envelope
            if not isinstance(result_handle_id, str):
                raise TypeError("service reply must identify its JSON result block")
            expected_handle_ids = {result_handle_id}
            if bulk_result_handle_id is not None:
                if (
                    not isinstance(bulk_result_handle_id, str)
                    or bulk_result_handle_id == result_handle_id
                    or envelope.get("operation") != "context.artifact.get"
                ):
                    raise ValueError("service bulk result reference is invalid")
                expected_handle_ids.add(bulk_result_handle_id)
            blocks_by_id = {
                item.handle.handle_id: item
                for item in result_blocks
            }
            if (
                len(blocks_by_id) != len(result_blocks)
                or set(blocks_by_id) != expected_handle_ids
            ):
                raise ValueError(
                    "service reply blocks do not match their declared references"
                )
            result_block = blocks_by_id[result_handle_id]
            result_handle = result_block.handle
            if (
                result_handle.content_schema != envelope.get("result_content_schema")
                or result_handle.size_bytes != envelope.get("result_size_bytes")
                or result_handle.hash != envelope.get("result_hash")
            ):
                raise ValueError(
                    "service result metadata does not match its memfd block"
                )
            result = json.loads(result_block.read_bytes().decode("utf-8"))
            if not isinstance(result, dict):
                raise TypeError("Scheduler service result must decode to an object")
            if bulk_result_handle_id is not None:
                bulk_block = blocks_by_id[bulk_result_handle_id]
                bulk_handle = bulk_block.handle
                artifact = result.get("artifact")
                declared = result.get("artifact_data_handle")
                if (
                    not isinstance(artifact, dict)
                    or not isinstance(declared, dict)
                    or bulk_handle.storage != "memfd"
                    or declared.get("handle_id") != bulk_result_handle_id
                    or declared.get("content_schema") != bulk_handle.content_schema
                    or declared.get("size_bytes") != bulk_handle.size_bytes
                    or declared.get("hash") != bulk_handle.hash
                    or artifact.get("content_schema_ref") != bulk_handle.content_schema
                    or artifact.get("byte_count") != bulk_handle.size_bytes
                    or artifact.get("content_digest") != bulk_handle.hash
                ):
                    raise ValueError(
                        "service bulk artifact metadata does not match its memfd block"
                    )
                if bulk_handle.size_bytes > 8 * 1024 * 1024:
                    raise ValueError(
                        "service bulk artifact exceeds the Scheduler cell response limit"
                    )
                bulk_bytes = bulk_block.read_bytes()
                if (
                    len(bulk_bytes) != bulk_handle.size_bytes
                    or "sha256:" + hashlib.sha256(bulk_bytes).hexdigest()
                    != artifact.get("content_digest")
                ):
                    raise ValueError(
                        "service bulk artifact bytes failed digest verification"
                    )
                result["artifact_data_bytes"] = bulk_bytes
            elif "artifact_data_handle" in result:
                raise ValueError(
                    "artifact descriptor is missing its declared bulk result block"
                )
            return {**envelope, "result": result}
        finally:
            consumer.close()

    async def emit(
        self,
        event: Event,
        *,
        data_blocks: tuple[MemfdDataBlock, ...] = (),
    ) -> None:
        """Admit an event and retain its memfd blocks through dispatch."""
        decision = self.policy_engine.decide(event, self.registry.all().keys())
        if decision.allowed:
            supplied = tuple(data_blocks)
            if supplied and event.type is not EventType.CELL_MESSAGE:
                raise ValueError(
                    "memfd data blocks can only accompany CELL_MESSAGE events"
                )
            if supplied and not event.data_handles:
                raise ValueError(
                    "memfd data blocks require Event.data_handles references"
                )
            if supplied:
                if any(not isinstance(block, MemfdDataBlock) for block in supplied):
                    raise TypeError("data_blocks must contain MemfdDataBlock instances")
                expected = {handle.handle_id: handle for handle in event.data_handles}
                actual = {block.handle.handle_id: block.handle for block in supplied}
                if (
                    len(expected) != len(event.data_handles)
                    or len(actual) != len(supplied)
                    or expected != actual
                ):
                    raise ValueError(
                        "data_blocks must match every Event.data_handles reference"
                    )
            owned: list[MemfdDataBlock] = []
            try:
                for block in supplied:
                    owned.append(block.duplicate())
                await self.queue.put(
                    event.priority,
                    event,
                    data_blocks=tuple(owned),
                )
            except Exception as primary_error:
                for block in owned:
                    try:
                        block.close()
                    except Exception as cleanup_error:  # noqa: BLE001
                        # Preserve the admission failure while closing all owned FDs.
                        primary_error.add_note(
                            "queued memfd rollback cleanup also failed: "
                            f"{cleanup_error!r}"
                        )
                raise
            self.telemetry.record_enqueue(event, self.queue.qsize())
            return

        await self._deny_event(event, decision)

    async def run(self) -> None:
        self._running = True
        await self._publish_cell_state("running")
        await self._publish_runtime_inventory()
        try:
            await self._start_scheduler_telemetry()
            for proxy in self.registry.all().values():
                await proxy.start()
            self._clock_task = asyncio.create_task(
                self._clock(),
                name="missipy-context-clock",
            )
            while self._running:
                if self._shutdown_pending and self.queue.qsize() == 0:
                    self._running = False
                    break
                _priority, event, data_blocks = await self.queue.get_with_data()
                queue_latency_ns = time.monotonic_ns() - event.timestamp_ns
                self.telemetry.record_dequeue(event, self.queue.qsize())
                dispatch_started_ns = time.monotonic_ns()
                await self._publish_cell_state("dispatching", event)
                try:
                    if event.type is EventType.SHUTDOWN:
                        await self.event_bus.publish(event)
                        self._resolve_request(event, {"ok": True, "shutdown": True})
                        if self._clock_task is not None:
                            self._clock_task.cancel()
                            with suppress(asyncio.CancelledError):
                                await self._clock_task
                            self._clock_task = None
                        await self._stop_registered_components()
                        self._shutdown_pending = True
                        dispatch_latency_ns = time.monotonic_ns() - dispatch_started_ns
                        self.telemetry.record_dispatch_success(
                            event, queue_latency_ns, dispatch_latency_ns, self.queue.qsize(),
                        )
                        continue
                    handler_ref = (
                        self._handler_component_ref(event.type)
                        if event.type in self.dispatcher.handlers else None
                    )
                    await self._publish_runtime_unit_state(
                        "component:dispatcher", "Dispatcher", "scheduler_component",
                        "scheduler-component", "running",
                    )
                    if handler_ref is not None:
                        await self._publish_runtime_unit_state(
                            handler_ref, f"Handler {event.type.name}", "scheduler_handler",
                            "scheduler-handler", "running",
                        )
                    try:
                        await self.dispatcher.dispatch(event, data_blocks=data_blocks)
                    finally:
                        if handler_ref is not None:
                            await self._publish_runtime_unit_state(
                                handler_ref, f"Handler {event.type.name}", "scheduler_handler",
                                "scheduler-handler", "ready",
                            )
                        await self._publish_runtime_unit_state(
                            "component:dispatcher", "Dispatcher", "scheduler_component",
                            "scheduler-component", "ready",
                        )
                    self._dispatch_count += 1
                    dispatch_latency_ns = time.monotonic_ns() - dispatch_started_ns
                    self.telemetry.record_dispatch_success(
                        event, queue_latency_ns, dispatch_latency_ns, self.queue.qsize(),
                    )
                except BaseException:
                    self._dispatch_error_count += 1
                    dispatch_latency_ns = time.monotonic_ns() - dispatch_started_ns
                    self.telemetry.record_dispatch_error(
                        event, queue_latency_ns, dispatch_latency_ns, self.queue.qsize(),
                    )
                    raise
                finally:
                    self.queue.task_done()
                    for block in data_blocks:
                        try:
                            block.close()
                        except OSError as cleanup_error:
                            self._observation_errors.append(
                                "memfd dispatch cleanup failed for "
                                f"{event.id}: {cleanup_error}"
                            )
                    await self._publish_cell_state(
                        "stopping" if event.type is EventType.SHUTDOWN else "running",
                        event,
                    )
        finally:
            await self._finalize()
            await self._publish_cell_state("stopped")


    async def _publish_cell_state(
        self,
        status: str,
        event: Event | None = None,
    ) -> None:
        """Publish the Scheduler's state to passive EventBus observers only.

        CELL_MESSAGE is retained as the existing Cell Lens state envelope, but
        the destination is deliberately not a broadcast: component inboxes
        must receive only messages addressed to them. EventBus observers still
        receive the publication independently of its cellular destination.
        Publication failures are isolated from Scheduler decisions.
        """
        observed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        source = CANONICAL_SCHEDULER_REF
        event_type = event.type.name.lower() if event is not None else ""
        event_source = event.source if event is not None else ""
        event_destination = event.dest if event is not None else ""
        correlation = event.correlation_id or event.id if event is not None else ""
        state = CellState(
            cell_id=f"cell:{CANONICAL_SCHEDULER_REF}",
            component_id=source,
            activity_type="scheduler",
            observed_at=observed_at,
            activity={
                "status": status,
                "last_event_type": event_type,
                "last_event_source": event_source,
                "last_event_destination": event_destination,
                "dispatch_count": self._dispatch_count,
                "dispatch_error_count": self._dispatch_error_count,
                "cell_lens": {
                    "component_name": "Scheduler canonique",
                },
            },
            load={
                "queue_depth": self.queue.qsize(),
                "registered_components": len(self.registry.all()),
            },
            capabilities=("task.admission", "task.selection", "task.dispatch", "task.orchestration"),
            interactions=tuple(
                {"kind": "scheduler-dispatch-participant", "target": target}
                for target in dict.fromkeys((event_source, event_destination))
                if target and target not in {source, "*", "all", "broadcast"}
            ),
            freshness={"status": "fresh", "observed_at": observed_at},
            provenance={
                "scheduler_ref": source,
                "event_id": event.id if event is not None else "",
                "observation_only": True,
                "logical_capacity_authority": True,
                "physical_capacity_inferred": False,
            },
            task_id=str(correlation),
            source_class="scheduler",
        )
        try:
            await self.event_bus.publish(
                Event(
                    EventType.CELL_MESSAGE,
                    source=source,
                    dest="observer:cell-lens",
                    payload=state,
                    correlation_id=str(correlation),
                )
            )
        except Exception as exc:  # noqa: BLE001 - observation failure must not stop scheduling
            self._observation_errors.append(f"{type(exc).__name__}: {exc}")

    @staticmethod
    def _handler_component_ref(event_type: EventType) -> str:
        return f"handler:dispatcher:{event_type.name.lower()}"

    async def _publish_runtime_inventory(self) -> None:
        """Publish the real kernel objects and registered handlers once at startup.

        This is an observation snapshot, not a second registry: every entry is
        read directly from the canonical Scheduler composition. Optional
        components are omitted when they are not present.
        """
        for component_ref, label, attribute, activity_type, source_class in SCHEDULER_RUNTIME_COMPONENT_SPECS:
            instance = getattr(self, attribute, None)
            if instance is None:
                continue
            component_name = (
                type(instance).__name__ if attribute == "telemetry" else label
            )
            await self._publish_runtime_unit_state(
                component_ref, component_name, activity_type, source_class, "ready",
            )
        for component_ref, proxy in self.registry.all().items():
            component_name = type(getattr(proxy, "_real", proxy)).__name__
            await self._publish_runtime_unit_state(
                component_ref, component_name, "component", "component", "ready",
            )
        for event_type in sorted(self.dispatcher.handlers, key=lambda item: item.name):
            handler = self.dispatcher.handlers[event_type]
            await self._publish_runtime_unit_state(
                self._handler_component_ref(event_type),
                type(handler).__name__,
                "scheduler_handler", "scheduler-handler", "ready",
            )

    async def _publish_runtime_unit_state(
        self,
        component_ref: str,
        component_name: str,
        activity_type: str,
        source_class: str,
        status: str,
    ) -> None:
        observed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        state = CellState(
            cell_id=f"cell:{component_ref}",
            component_id=component_ref,
            activity_type=activity_type,
            observed_at=observed_at,
            activity={
                "status": status,
                "lifecycle_state": "running" if status == "running" else "ready",
                "cell_lens": {"component_name": component_name},
                "owner": "scheduler",
            },
            load={},
            capabilities=("scheduler.runtime_component.observe",),
            freshness={"status": "fresh", "observed_at": observed_at},
            provenance={
                "scheduler_ref": CANONICAL_SCHEDULER_REF,
                "runtime_instance": True,
                "observation_only": True,
            },
            source_class=source_class,
        )
        try:
            await self.event_bus.publish(
                Event(
                    EventType.CELL_MESSAGE,
                    # Each runtime object is the source of its own state.
                    # The passive bridge validates source == state.component_id.
                    source=component_ref,
                    dest="observer:cell-lens",
                    payload=state,
                )
            )
        except Exception as exc:  # noqa: BLE001 - observation failure must not stop scheduling
            self._observation_errors.append(f"{type(exc).__name__}: {exc}")

    async def shutdown(self) -> None:
        await self.emit(
            Event(
                EventType.SHUTDOWN,
                source="kernel",
                dest="scheduler",
                priority=self.SHUTDOWN_PRIORITY,
            )
        )

    async def _clock(self) -> None:
        while self._running:
            await asyncio.sleep(self.context_interval)
            if self.registry.all():
                await self.context_engine.execute_tick()
                self.telemetry.record_context_tick(self.queue.qsize())
            # Love (and any other explicitly registered tick consumer) runs
            # through the canonical Scheduler queue. Awaiting the correlated
            # reply coalesces ticks: a slow cycle cannot accumulate stale ticks.
            if EventType.TICK in self.dispatcher.handlers:
                await self._dispatch_clock_tick()

    async def _dispatch_clock_tick(self) -> None:
        reply: asyncio.Future[object] = (
            asyncio.get_running_loop().create_future()
        )
        event = Event(
            type=EventType.TICK,
            source=SCHEDULER_CLOCK_TICK_SOURCE,
            dest="scheduler",
            payload={"schema": SCHEDULER_CLOCK_TICK_SCHEMA},
            correlation_id=uuid.uuid4().hex,
            request=Request(reply=reply),
        )
        await self.emit(event)
        try:
            result = await reply
        except asyncio.CancelledError:
            if not reply.done():
                reply.cancel()
            raise
        if isinstance(result, Decision) and not result.allowed:
            raise PermissionError(
                f"Scheduler clock tick was denied: {result.reason_code}"
            )

    async def _finalize(self) -> None:
        self._running = False
        if self._clock_task is not None:
            self._clock_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._clock_task
        await self._stop_registered_components()
        if self._cell_message_queue is not None:
            self.event_bus.unsubscribe_component(self._cell_identity)
            self._cell_message_queue = None
        try:
            await self.telemetry.stop()
        except Exception as exc:  # noqa: BLE001 - telemetry cleanup is isolated
            self._observation_errors.append(
                f"SchedulerTelemetry stop: {type(exc).__name__}: {exc}"
            )

    async def _start_scheduler_telemetry(self) -> None:
        """Start Scheduler's own recorder; ordinary components use ComponentProxy."""
        if self.cellular_producers_enabled:
            await self.telemetry.start(
                self.event_bus,
                interval_seconds=self.cellular_interval,
            )

    async def _stop_registered_components(self) -> None:
        """Stop Registry components through their canonical ComponentProxy."""
        for proxy in reversed(tuple(self.registry.all().values())):
            try:
                await proxy.stop()
            except Exception as exc:  # noqa: BLE001 - continue stopping sibling components
                self._observation_errors.append(
                    f"component stop {proxy.name}: {type(exc).__name__}: {exc}"
                )

    async def _deny_event(self, event: Event, decision: Decision) -> None:
        self.telemetry.record_policy_denied(event, decision, self.queue.qsize())
        await self.event_bus.publish(
            Event(
                EventType.POLICY_DENIED,
                source="policy.engine",
                dest=event.source,
                payload=decision,
                priority=event.priority,
                correlation_id=event.id,
            )
        )
        self._resolve_request(event, decision)

    @staticmethod
    def _resolve_request(event: Event, result: object) -> None:
        if event.request and event.request.reply and not event.request.reply.done():
            event.request.reply.set_result(result)


class _SchedulerRouteRequestHandler:
    """Retain routed input Events and optionally delegate to a specialized handler."""

    def __init__(self, scheduler: Scheduler) -> None:
        self.scheduler = scheduler
        self._delegate: Handler | None = None

    def bind(self, handler: Handler) -> str:
        if self._delegate is handler or self._delegate == handler:
            return "replay"
        if self._delegate is not None:
            raise ValueError("a different Scheduler route handler is already bound")
        self._delegate = handler
        return "registered"

    async def handle(self, event: Event) -> object:
        key = event.correlation_id or event.id
        self.scheduler.received_route_requests[key] = event
        if self._delegate is not None:
            return await self._delegate.handle(event)
        return {"ok": True, "received": True, "event_id": event.id}



class _SchedulerSDFResearchReportHandler:
    """Verify and durably retain an intake-anchored SDF report, without admission."""

    def __init__(self, scheduler: Scheduler) -> None:
        self.scheduler = scheduler

    async def handle(self, event: Event) -> object:
        from context.postgresql_cell_client_0287 import PostgreSqlCellClient
        from context.sdf_intake_invocation_persistence_0301 import (
            load_sdf_intake_invocation_cellular,
        )
        from context.sdf_scheduler_report_handoff_0311 import (
            persist_sdf_scheduler_report_receipt_cellular,
        )
        from contracts.sdf_intake_invocation_0301 import (
            SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
        )
        from contracts.sdf_scheduler_report_0311 import (
            build_sdf_scheduler_report_submission,
            sdf_scheduler_report_submission_from_mapping,
        )
        from experts.sdf_research_specialist import (
            sdf_research_result_from_finished_checkpoint,
        )

        if event.dest != "scheduler":
            raise ValueError("SDF report must target the canonical Scheduler")
        if event.source != SDF_RESEARCH_SPECIALIST_COMPONENT_REF:
            raise PermissionError("SDF report source is not the registered SDF component")
        try:
            source_proxy = self.scheduler.registry.get(
                SDF_RESEARCH_SPECIALIST_COMPONENT_REF
            )
        except KeyError as exc:
            raise PermissionError(
                "SDF report source is not registered in Scheduler B"
            ) from exc
        if (
            source_proxy.name != SDF_RESEARCH_SPECIALIST_COMPONENT_REF
            or source_proxy.state is not ComponentState.RUNNING
        ):
            raise PermissionError(
                "SDF report source proxy is not running in Scheduler B"
            )
        if not isinstance(event.payload, Mapping):
            raise TypeError("SDF report submission payload must be a mapping")
        submission = sdf_scheduler_report_submission_from_mapping(event.payload)
        if event.correlation_id != submission.submission_ref:
            raise ValueError("SDF report correlation does not match its submission")
        for field_name, expected in (
            ("schema", submission.schema),
            ("submission_ref", submission.submission_ref),
            ("payload_digest", submission.payload_digest),
        ):
            if event.metadata.get(field_name) != expected:
                raise ValueError(
                    f"SDF report metadata does not match {field_name}"
                )

        client = PostgreSqlCellClient(self.scheduler)
        checkpoint = await client.get_latest_sdf_checkpoint(
            run_ref=submission.run_ref
        )
        if (
            checkpoint is None
            or checkpoint.sequence != submission.checkpoint_sequence
            or checkpoint.checkpoint_ref != submission.checkpoint_ref
            or checkpoint.stage != "finished"
        ):
            raise ValueError(
                "SDF report is not backed by the latest committed terminal checkpoint"
            )

        result = sdf_research_result_from_finished_checkpoint(checkpoint)
        invocation = await load_sdf_intake_invocation_cellular(
            client,
            submission.invocation_ref,
        )
        identity = checkpoint.run_identity
        root_candidates = tuple(
            item for item in checkpoint.candidates if item.depth == 0
        )
        if (
            len(root_candidates) != 1
            or invocation.intake_ref != identity.intake_ref
            or invocation.intake_revision_ref != identity.intake_revision_ref
            or invocation.work_package_ref != identity.work_package_ref
            or invocation.authoritative_request_ref != identity.authoritative_request_ref
            or invocation.authoritative_request_digest
            != identity.authoritative_request_digest
            or invocation.source_proposal_ref != identity.source_proposal_ref
            or invocation.scientist_ref != identity.scientist_ref
            or invocation.created_at != checkpoint.started_at
            or invocation.subject_artifact_ref not in root_candidates[0].evidence_refs
        ):
            raise ValueError(
                "SDF report checkpoint does not match its durable intake invocation"
            )
        expected_submission = build_sdf_scheduler_report_submission(
            invocation_ref=invocation.invocation_ref,
            checkpoint=checkpoint,
            report=result.report,
        )
        if expected_submission.to_mapping() != dict(event.payload):
            raise ValueError(
                "SDF report notification does not match the SQL-rehydrated report"
            )

        receipt = await persist_sdf_scheduler_report_receipt_cellular(
            client,
            expected_submission,
        )
        stored = expected_submission.to_mapping()
        previous = self.scheduler.received_sdf_research_reports.get(
            expected_submission.submission_ref
        )
        if previous is not None and previous != stored:
            raise ValueError("SDF report replay conflicts with its verified submission")
        self.scheduler.received_sdf_research_reports[
            expected_submission.submission_ref
        ] = stored
        return {
            "schema": "missipy.scheduler.sdf_research_report_ack.v1",
            "status": receipt.status,
            "submission_ref": expected_submission.submission_ref,
            "run_ref": expected_submission.run_ref,
            "report_ref": expected_submission.report_ref,
            "checkpoint_ref": expected_submission.checkpoint_ref,
            "receipt_ref": receipt.receipt_ref,
            "receipt_revision_ref": receipt.revision_ref,
            "readback_verified": receipt.readback_verified,
            "proposal_only": True,
            "execution_authorized": False,
            "scheduler_admission_performed": False,
            "candidate_graph_created": False,
            "specialist_execution_started": False,
        }


class _SchedulerResearchProposalHandler:
    """Retain a SQL-backed, non-authoritative GitExchange proposal."""

    _SOURCE_BY_ROLE: ClassVar[dict[str, str]] = {
        "copilot_server_plan": "git-exchange.copilot-server-plan",
        "copilot_orientation": "git-exchange.copilot-orientation",
    }

    def __init__(self, scheduler: Scheduler) -> None:
        self.scheduler = scheduler

    async def handle(self, event: Event) -> object:
        payload = event.payload
        if not isinstance(payload, Mapping):
            raise TypeError("research proposal payload must be a mapping")
        if event.dest != "scheduler":
            raise ValueError("research proposal must target the canonical Scheduler")
        if payload.get("schema") != "missipy.scheduler.research_proposal.v1":
            raise ValueError("unsupported Scheduler research proposal schema")

        role = payload.get("role")
        if not isinstance(role, str) or self._SOURCE_BY_ROLE.get(role) != event.source:
            raise ValueError("research proposal source does not match its role")

        repository = payload.get("repository")
        if (
            not isinstance(repository, str)
            or re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) is None
        ):
            raise ValueError("research proposal repository must use owner/name form")

        artifact_ref = payload.get("artifact_ref")
        if (
            not isinstance(artifact_ref, str)
            or not artifact_ref.startswith(f"git-artifact:{repository}:")
            or not artifact_ref.split(":", 2)[-1]
        ):
            raise ValueError("research proposal artifact_ref must identify a Git artifact")
        if event.correlation_id != artifact_ref:
            raise ValueError("research proposal correlation must match artifact_ref")

        digest = payload.get("payload_digest")
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            raise ValueError("research proposal payload_digest must be a lowercase SHA-256")

        issue_pattern = rf"github-frame:{re.escape(repository)}/issues/[1-9][0-9]*"
        for field_name in ("root_issue_ref", "source_issue_ref", "result_issue_ref"):
            value = payload.get(field_name)
            if not isinstance(value, str) or re.fullmatch(issue_pattern, value) is None:
                raise ValueError(f"{field_name} must identify an Issue in the repository")

        cycle_ordinal = payload.get("cycle_ordinal")
        if (
            isinstance(cycle_ordinal, bool)
            or not isinstance(cycle_ordinal, int)
            or cycle_ordinal <= 0
        ):
            raise ValueError("research proposal cycle_ordinal must be positive")

        source_revision = payload.get("source_revision")
        if (
            not isinstance(source_revision, str)
            or re.fullmatch(r"git-commit:[0-9a-f]{40}", source_revision) is None
        ):
            raise ValueError("research proposal source_revision must be a full Git commit")

        for field_name, prefix in (
            ("durable_project_ref", "research-project:"),
            ("durable_snapshot_ref", "research-project-snapshot:"),
            ("durable_revision_ref", "context-revision:"),
        ):
            value = payload.get(field_name)
            if not isinstance(value, str) or not value.startswith(prefix):
                raise ValueError(f"{field_name} must use {prefix}")

        if (
            payload.get("proposal_only") is not True
            or payload.get("execution_authorized") is not False
            or payload.get("approval_state") != "proposed"
        ):
            raise ValueError("research proposal must remain non-authoritative")

        for field_name, expected in (
            ("schema", "missipy.scheduler.research_proposal.v1"),
            ("artifact_ref", artifact_ref),
            ("payload_digest", digest),
            ("repository", repository),
            ("role", role),
            ("proposal_only", True),
            ("execution_authorized", False),
            ("durable_project_ref", payload["durable_project_ref"]),
            ("durable_snapshot_ref", payload["durable_snapshot_ref"]),
            ("durable_revision_ref", payload["durable_revision_ref"]),
        ):
            if event.metadata.get(field_name) != expected:
                raise ValueError(f"research proposal metadata mismatch: {field_name}")

        item = dict(payload)
        previous = self.scheduler.received_research_proposals.get(artifact_ref)
        if previous is not None:
            if previous != item:
                raise ValueError("research proposal replay conflicts with the stored artifact")
            status = "replay"
        else:
            self.scheduler.received_research_proposals[artifact_ref] = item
            status = "recorded"

        return {
            "schema": "missipy.scheduler.research_proposal_receipt.v1",
            "status": status,
            "artifact_ref": artifact_ref,
            "payload_digest": digest,
            "durable_project_ref": payload["durable_project_ref"],
            "durable_snapshot_ref": payload["durable_snapshot_ref"],
            "durable_revision_ref": payload["durable_revision_ref"],
            "proposal_only": True,
            "execution_authorized": False,
            "scheduler_admission_performed": False,
            "specialist_execution_started": False,
        }
