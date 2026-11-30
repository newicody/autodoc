from __future__ import annotations

import asyncio
import inspect
import time
from contextlib import suppress

from context.engine import ContextEngine
from context.handlers import ContextRequestHandler
from contracts.event import Event, EventType
from contracts.policy import Decision
from contracts.scheduler import SchedulerContract
from contracts.telemetry import TelemetryRecorder
from observability.telemetry import KernelTelemetry
from observability.operational_report import build_operational_report
from policy.engine import PolicyEngine

from .dispatcher import Dispatcher
from .event_bus import EventBus
from .queue import PriorityQueue
from .registry import Registry


class Scheduler(SchedulerContract):
    """Interpréteur central du micro-kernel coopératif.

    Le Scheduler ne contient aucune logique métier. Il orchestre la queue,
    délègue les décisions d'autorisation au PolicyEngine, déclenche le contexte
    global, délègue au Dispatcher, alimente la télémétrie kernel et arrête
    proprement les tâches internes.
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
        operational_interval: float = 30.0,
        cell_producer_interval: float | None = None,
        hardware_collector: object | None = None,
        operational_publisher: object | None = None,
    ) -> None:
        self.queue = queue
        self.dispatcher = dispatcher
        self.event_bus = event_bus
        self.registry = registry
        if operational_interval <= 0:
            raise ValueError('operational_interval must be positive')
        effective_cell_interval = (
            operational_interval if cell_producer_interval is None
            else cell_producer_interval
        )
        if effective_cell_interval <= 0:
            raise ValueError('cell_producer_interval must be positive')
        self.context_interval = context_interval
        self.operational_interval = operational_interval
        self.cell_producer_interval = effective_cell_interval
        self.hardware_collector = hardware_collector
        self.operational_publisher = operational_publisher
        self.policy_engine = policy_engine or PolicyEngine()
        self.telemetry: TelemetryRecorder = telemetry if telemetry is not None else KernelTelemetry()
        if EventType.CONTEXT_REQUEST not in self.dispatcher.handlers:
            self.dispatcher.register(
                EventType.CONTEXT_REQUEST,
                ContextRequestHandler(registry),
            )
        self.context_engine = ContextEngine(registry, self, event_bus)
        self._running = False
        self._clock_task: asyncio.Task[None] | None = None
        self._operational_task: asyncio.Task[None] | None = None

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
        try:
            await self._start_cell_producers()
            self._clock_task = asyncio.create_task(
                self._clock(),
                name="missipy-context-clock",
            )
            self._operational_task = asyncio.create_task(
                self._operational_clock(),
                name="missipy-operational-report-clock",
            )
            while self._running:
                _priority, event = await self.queue.get()
                queue_latency_ns = time.monotonic_ns() - event.timestamp_ns
                self.telemetry.record_dequeue(event, self.queue.qsize())
                dispatch_started_ns = time.monotonic_ns()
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
                    await self.dispatcher.dispatch(event)
                    dispatch_latency_ns = time.monotonic_ns() - dispatch_started_ns
                    self.telemetry.record_dispatch_success(
                        event, queue_latency_ns, dispatch_latency_ns, self.queue.qsize(),
                    )
                except BaseException:
                    dispatch_latency_ns = time.monotonic_ns() - dispatch_started_ns
                    self.telemetry.record_dispatch_error(
                        event, queue_latency_ns, dispatch_latency_ns, self.queue.qsize(),
                    )
                    raise
                finally:
                    self.queue.task_done()
        finally:
            await self._finalize()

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

    async def _operational_clock(self) -> None:
        while self._running:
            await asyncio.sleep(self.operational_interval)
            if not self._running:
                break
            try:
                components = await self.context_engine.collector.collect()
            except Exception as exc:
                components = {"context.collector": {"error": "component_collection_failed", "error_type": type(exc).__name__}}
            try:
                hardware = None
                if self.hardware_collector is not None:
                    collect = getattr(self.hardware_collector, "collect", self.hardware_collector)
                    snapshot = getattr(self.hardware_collector, "snapshot", None)
                    if callable(snapshot):
                        hardware = snapshot()
                    else:
                        hardware = collect()
                        if inspect.isawaitable(hardware):
                            hardware = await hardware
                    if hasattr(hardware, "to_dict") and callable(hardware.to_dict):
                        hardware = hardware.to_dict()
            except Exception as exc:
                hardware = {"status": "error", "metrics": [], "errors": [{"source": "hardware_collector", "error_type": type(exc).__name__, "message": str(exc)}]}
            report = build_operational_report(components=components, telemetry=self.telemetry.snapshot(self.queue.qsize()), hardware=hardware)
            publication = {"status": "not_configured"}
            if self.operational_publisher is not None:
                try:
                    publish = getattr(self.operational_publisher, "publish")
                    publication = await asyncio.to_thread(publish, report)
                except Exception as exc:
                    publication = {
                        "status": "error",
                        "error_type": type(exc).__name__,
                        "message": str(exc),
                    }
            report["git_publication"] = publication
            await self.event_bus.publish(Event(EventType.OPERATIONAL_REPORT, source="scheduler", dest="observers", payload=report))

    async def _start_cell_producers(self) -> None:
        for producer in (self.telemetry, self.hardware_collector):
            start = getattr(producer, "start", None)
            if callable(start):
                result = start(self.event_bus, interval_seconds=self.cell_producer_interval)
                if inspect.isawaitable(result):
                    await result

    async def _finalize(self) -> None:
        self._running = False
        for task in (self._clock_task, self._operational_task):
            if task is not None:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
        for producer in (self.hardware_collector, self.telemetry):
            stop = getattr(producer, "stop", None)
            if callable(stop):
                result = stop()
                if inspect.isawaitable(result):
                    await result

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
