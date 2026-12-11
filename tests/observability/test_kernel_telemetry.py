from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from typing import Any

import pytest

from contracts.component import Component
from contracts.event import Event, EventType, Request
from contracts.inference import InferenceRequest
from contracts.policy import Decision
from contracts.telemetry import TelemetrySnapshot
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.lifecycle import LifecycleManager
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from observability.kernel_telemetry import KernelTelemetry
from observability.telemetry import SchedulerTelemetry
from runtime.component import ComponentProxy


class TelemetryProbe(Component):
    name = "TelemetryProbe"

    def __init__(self) -> None:
        self.result: Any = None

    async def tick(self) -> AsyncGenerator[Event, Any]:
        self.result = yield Event(EventType.TICK, source=self.name, payload="ping")

    async def context(self) -> dict[str, Any]:
        return {"has_result": self.result is not None}


@pytest.mark.asyncio
async def test_scheduler_telemetry_records_component_roundtrip() -> None:
    registry = Registry()
    bus = EventBus()
    dispatcher = Dispatcher(bus)
    lifecycle = LifecycleManager()
    lifecycle.register_handlers(dispatcher)
    telemetry = SchedulerTelemetry()
    scheduler = Scheduler(
        PriorityQueue(),
        dispatcher,
        bus,
        registry,
        context_interval=60.0,
        telemetry=telemetry,
    )
    component = TelemetryProbe()
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    await proxy.start()
    await proxy.wait()
    await scheduler.shutdown()
    await scheduler_task

    snapshot = telemetry.snapshot(scheduler.queue.qsize())

    assert isinstance(snapshot, TelemetrySnapshot)
    assert snapshot.events_enqueued >= 4
    assert snapshot.events_dequeued >= 4
    assert snapshot.events_dispatched >= 4
    assert snapshot.events_failed == 0
    assert snapshot.max_queue_size >= 1
    assert snapshot.current_queue_size == 0
    assert snapshot.average_queue_latency_ns >= 0
    assert snapshot.average_dispatch_latency_ns >= 0


@pytest.mark.asyncio
async def test_scheduler_telemetry_records_policy_denial_without_queueing() -> None:
    registry = Registry()
    bus = EventBus()
    telemetry = SchedulerTelemetry()
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(bus),
        bus,
        registry,
        context_interval=60.0,
        telemetry=telemetry,
    )
    loop = asyncio.get_running_loop()
    future: asyncio.Future[object] = loop.create_future()
    event = Event(
        EventType.INFERENCE_REQUEST,
        source="probe",
        dest="inference",
        payload=InferenceRequest(prompt="hello", model="forbidden"),
        request=Request(reply=future),
    )

    await scheduler.emit(event)

    decision = future.result()
    snapshot = telemetry.snapshot(scheduler.queue.qsize())

    assert isinstance(decision, Decision)
    assert decision.allowed is False
    assert snapshot.events_denied == 1
    assert snapshot.events_enqueued == 0
    assert snapshot.last_denial_rule == "inference.model.denied"
    assert snapshot.last_event_type == "INFERENCE_REQUEST"


def test_process_lifecycle_events_update_one_stable_cell() -> None:
    component = KernelTelemetry()
    fork = KernelTelemetry.decode_line("fork\t123456\t42\t7\tworker\n")
    execute = KernelTelemetry.decode_line("exec\t123999\t42\t0\t/usr/bin/worker\n")
    exit_event = KernelTelemetry.decode_line("exit\t124500\t42\t0\tworker\n")
    assert fork is not None and execute is not None and exit_event is not None

    process_ref = component._track_process(fork)
    fork_state = component._process_event(fork, process_ref).payload
    component._track_process(execute)
    exec_state = component._process_event(execute, process_ref).payload
    component._track_process(exit_event)
    exit_state = component._process_event(exit_event, process_ref).payload

    assert fork_state.cell_id == exec_state.cell_id == exit_state.cell_id
    assert fork_state.activity["lifecycle_state"] == "running"
    assert exec_state.activity["lifecycle_state"] == "running"
    assert exit_state.activity["lifecycle_state"] == "completed"
    assert 42 not in component._processes


def test_kernel_telemetry_decodes_supported_tracepoint_records() -> None:
    event = KernelTelemetry.decode_line("fork\t123456\t42\t7\tworker\n")
    assert event is not None
    assert event.kind == "fork"
    assert event.kernel_timestamp_ns == 123456
    assert event.pid == 42
    assert event.parent_pid == 7
    assert event.command == "worker"
    assert (
        "nsecs, args->child_pid, args->parent_pid, args->child_comm"
        in KernelTelemetry.TRACE_PROGRAM
    )
    component = KernelTelemetry()
    process_ref = component._track_process(event)
    assert component._processes[42]["pid"] == 42
    assert component._processes[42]["parent_pid"] == 7
    assert component._processes[42]["process_ref"] == process_ref
    exec_event = KernelTelemetry.decode_line("exec\t123999\t42\t0\t/usr/bin/worker\n")
    assert exec_event is not None
    component._track_process(exec_event)
    assert component._processes[42]["parent_pid"] == 7
    assert component._processes[42]["command"] == "/usr/bin/worker"
    assert KernelTelemetry.decode_line("unrelated output") is None


@pytest.mark.asyncio
async def test_kernel_telemetry_is_a_component_with_requestable_context() -> None:
    component = KernelTelemetry(executable="missipy-bpftrace-not-installed")
    await component.initialize()
    context = await component.context()
    assert context["backend"] == "bpftrace"
    assert context["status"] == "unavailable"
    assert context["process_tracking_scope"] == "observed_since_attach"
    await component.finalize()
