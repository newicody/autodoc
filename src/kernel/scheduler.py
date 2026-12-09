from __future__ import annotations

import asyncio
import time
from contextlib import suppress
from datetime import UTC, datetime

from context.engine import ContextEngine
from context.handlers import ContextRequestHandler
from contracts.cell import CellState
from contracts.event import Event, EventType
from contracts.policy import Decision
from contracts.scheduler import SchedulerContract
from contracts.telemetry import TelemetryRecorder
from observability.linux_hardware_collector import LinuxHardwareCollector
from observability.telemetry import KernelTelemetry
from policy.engine import PolicyEngine

from .dispatcher import Dispatcher
from .event_bus import EventBus
from .queue import PriorityQueue
from .registry import Registry

# One canonical description feeds both the live runtime publication and the
# Cell Lens declaration layer. Presence in this tuple is declaration only;
# instantiation is still evidenced exclusively by a real published CellState.
SCHEDULER_RUNTIME_COMPONENT_SPECS: tuple[tuple[str, str, str, str, str], ...] = (
    ("component:dispatcher", "Dispatcher", "dispatcher", "scheduler_component", "scheduler-component"),
    ("component:eventbus", "EventBus", "event_bus", "scheduler_component", "scheduler-component"),
    ("component:priority-queue", "PriorityQueue", "queue", "scheduler_component", "scheduler-component"),
    ("component:registry", "Registry", "registry", "scheduler_component", "scheduler-component"),
    ("component:context-engine", "ContextEngine", "context_engine", "scheduler_component", "scheduler-component"),
    ("component:policy-engine", "PolicyEngine", "policy_engine", "scheduler_component", "scheduler-component"),
    ("component:telemetry", "Telemetry", "telemetry", "scheduler_component", "scheduler-component"),
    ("component:hardware-collector", "HardwareCollector", "hardware_collector", "scheduler_component", "scheduler-component"),
)


class Scheduler(SchedulerContract):
    """Interpréteur central du micro-kernel coopératif.

    Le Scheduler orchestre la queue, les autorisations, le contexte, le
    dispatch et le cycle de vie des producteurs cellulaires qui lui sont
    confiés. Les producteurs restent des composants passifs hors de cette
    autorité d'orchestration.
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
        hardware_collector: LinuxHardwareCollector | None = None,
        cellular_interval: float = 30.0,
        cellular_producers_enabled: bool = True,
    ) -> None:
        self.queue = queue
        self.dispatcher = dispatcher
        self.event_bus = event_bus
        self.registry = registry
        self.context_interval = context_interval
        if cellular_interval <= 0:
            raise ValueError("cellular_interval must be positive")
        self.hardware_collector = hardware_collector
        self.cellular_interval = cellular_interval
        self.cellular_producers_enabled = cellular_producers_enabled
        self.policy_engine = policy_engine or PolicyEngine()
        self.telemetry: TelemetryRecorder = (
            telemetry if telemetry is not None else KernelTelemetry()
        )
        self._cellular_telemetry = (
            self.telemetry if isinstance(self.telemetry, KernelTelemetry) else None
        )
        if EventType.CONTEXT_REQUEST not in self.dispatcher.handlers:
            self.dispatcher.register(
                EventType.CONTEXT_REQUEST,
                ContextRequestHandler(registry),
            )
        self.context_engine = ContextEngine(registry, self, event_bus)
        self._running = False
        self._clock_task: asyncio.Task[None] | None = None
        self._dispatch_count = 0
        self._dispatch_error_count = 0
        self._observation_errors: list[str] = []
        self.received_route_requests: dict[str, Event] = {}
        if EventType.SCHEDULER_ROUTE_REQUEST not in self.dispatcher.handlers:
            self.dispatcher.register(
                EventType.SCHEDULER_ROUTE_REQUEST,
                _SchedulerRouteRequestHandler(self),
            )

    @property
    def running(self) -> bool:
        return self._running

    async def emit(self, event: Event) -> None:
        decision = self.policy_engine.decide(event, self.registry.all().keys())
        if decision.allowed:
            await self.queue.put(event.priority, event)
            self.telemetry.record_enqueue(event, self.queue.qsize())
            return

        await self._deny_event(event, decision)

    async def run(self) -> None:
        self._running = True
        await self._publish_cell_state("running")
        await self._publish_runtime_inventory()
        try:
            await self._start_cellular_producers()
            self._clock_task = asyncio.create_task(
                self._clock(),
                name="missipy-context-clock",
            )
            while self._running:
                _priority, event = await self.queue.get()
                queue_latency_ns = time.monotonic_ns() - event.timestamp_ns
                self.telemetry.record_dequeue(event, self.queue.qsize())
                dispatch_started_ns = time.monotonic_ns()
                await self._publish_cell_state("dispatching", event)
                try:
                    if event.type is EventType.SHUTDOWN:
                        self._running = False
                        await self.event_bus.publish(event)
                        self._resolve_request(event, {"ok": True, "shutdown": True})
                        dispatch_latency_ns = time.monotonic_ns() - dispatch_started_ns
                        self.telemetry.record_dispatch_success(
                            event, queue_latency_ns, dispatch_latency_ns, self.queue.qsize(),
                        )
                        break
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
                        await self.dispatcher.dispatch(event)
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
        source = "scheduler:main"
        event_type = event.type.name.lower() if event is not None else ""
        event_source = event.source if event is not None else ""
        event_destination = event.dest if event is not None else ""
        correlation = event.correlation_id or event.id if event is not None else ""
        state = CellState(
            cell_id="cell:scheduler:main",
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
                type(instance).__name__ if attribute in {"telemetry", "hardware_collector"}
                else label
            )
            await self._publish_runtime_unit_state(
                component_ref, component_name, activity_type, source_class, "ready",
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
                "scheduler_ref": "scheduler:main",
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

    async def _finalize(self) -> None:
        self._running = False
        if self._clock_task is not None:
            self._clock_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._clock_task
        for producer in (self.hardware_collector, self._cellular_telemetry):
            if producer is None:
                continue
            try:
                await producer.stop()
            except Exception as exc:  # noqa: BLE001 - continue stopping remaining producers
                self._observation_errors.append(
                    "cellular producer stop "
                    f"{type(producer).__name__}: {type(exc).__name__}: {exc}"
                )

    async def _start_cellular_producers(self) -> None:
        """Start configured periodic cell publishers under Scheduler authority."""
        if not self.cellular_producers_enabled:
            return
        if self._cellular_telemetry is not None:
            await self._cellular_telemetry.start(
                self.event_bus,
                interval_seconds=self.cellular_interval,
            )
        if self.hardware_collector is not None:
            await self.hardware_collector.start(
                self.event_bus,
                interval_seconds=self.cellular_interval,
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
    """Retain routed input Events for Scheduler-owned follow-up decisions."""

    def __init__(self, scheduler: Scheduler) -> None:
        self.scheduler = scheduler

    async def handle(self, event: Event) -> dict[str, object]:
        key = event.correlation_id or event.id
        self.scheduler.received_route_requests[key] = event
        return {"ok": True, "received": True, "event_id": event.id}
