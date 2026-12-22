from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from typing import Any

import pytest

from contracts.component import Component
from contracts.event import Event, EventType, Request
from contracts.inference import InferenceRequest
from contracts.policy import Decision
from contracts.telemetry import (
    KernelTelemetrySelectionRequest,
    TelemetrySnapshot,
)
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.lifecycle import LifecycleManager
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from observability.kernel_telemetry import KernelTelemetry, KernelTelemetryCapacityError
from observability.telemetry import SchedulerTelemetry
from runtime.component import ComponentProxy


class TelemetryProbe(Component):
    name = "component:telemetry-probe"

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


@pytest.mark.asyncio
async def test_scheduler_telemetry_does_not_publish_periodically() -> None:
    bus = EventBus()
    queue = bus.subscribe(EventType.CELL_MESSAGE)
    telemetry = SchedulerTelemetry()
    await telemetry.start(bus, interval_seconds=0.01)
    await asyncio.sleep(0.03)
    assert queue.empty()
    await telemetry.stop()
    bus.unsubscribe(queue, EventType.CELL_MESSAGE)
    bus.close()


def test_process_events_accumulate_without_creating_scheduler_messages() -> None:
    component = KernelTelemetry()
    fork = KernelTelemetry.decode_line("fork\t123456\t42\t7\tworker\n")
    execute = KernelTelemetry.decode_line("exec\t123999\t42\t0\t/usr/bin/worker\n")
    exit_event = KernelTelemetry.decode_line("exit\t124500\t42\t0\tworker\n")
    assert fork is not None and execute is not None and exit_event is not None

    fork_ref = component._accumulate_process_event(fork)
    exec_ref = component._accumulate_process_event(execute)
    exit_ref = component._accumulate_process_event(exit_event)

    assert fork_ref != exec_ref != exit_ref
    assert component.retained_event_count == 3
    assert 42 not in component._processes
    assert list(component._event_history)[-1] == exit_ref


def test_process_event_cells_keep_stable_process_and_distinct_event_ids() -> None:
    component = KernelTelemetry()
    fork = KernelTelemetry.decode_line("fork\t123456\t42\t7\tworker\n")
    execute = KernelTelemetry.decode_line("exec\t123999\t42\t0\t/usr/bin/worker\n")
    exit_event = KernelTelemetry.decode_line("exit\t124500\t42\t0\tworker\n")
    assert fork is not None and execute is not None and exit_event is not None

    component._accumulate_process_event(fork)
    component._accumulate_process_event(execute)
    component._accumulate_process_event(exit_event)
    selected = component.select_events(KernelTelemetrySelectionRequest(limit=10))
    cells = selected["events"]

    assert len(cells) == 3
    assert len({cell["cell_id"] for cell in cells}) == 3
    assert {cell["activity"]["process_ref"] for cell in cells} == {
        "process:linux:42:123456"
    }
    assert {cell["activity"]["event"] for cell in cells} == {"fork", "exec", "exit"}
    assert all(0.0 <= cell["activity"]["interest_score"] <= 1.0 for cell in cells)


def test_event_interest_score_decays_with_age() -> None:
    component = KernelTelemetry(event_half_life_seconds=100.0)
    event = KernelTelemetry.decode_line("exec\t123999\t42\t0\t/usr/bin/worker\n")
    assert event is not None
    component._accumulate_process_event(event)
    record = next(iter(component._event_history.values()))
    initial_score, initial_age = component._event_score(
        record, now_monotonic_ns=record.captured_monotonic_ns
    )
    aged_score, aged_age = component._event_score(
        record,
        now_monotonic_ns=record.captured_monotonic_ns + 100_000_000_000,
    )

    assert initial_age == 0.0
    assert aged_age == 100.0
    assert initial_score == pytest.approx(1.0)
    assert aged_score == pytest.approx(0.5)


def test_event_selection_applies_score_limit_and_explicit_capacity_rejection() -> None:
    component = KernelTelemetry(max_history=2)
    for line in (
        "fork\t100\t42\t7\tworker",
        "exec\t200\t42\t0\tworker",
    ):
        event = KernelTelemetry.decode_line(line)
        assert event is not None
        component._accumulate_process_event(event)

    overflow = KernelTelemetry.decode_line("exit\t300\t42\t0\tworker")
    assert overflow is not None
    with pytest.raises(KernelTelemetryCapacityError):
        component._accumulate_process_event(overflow)

    assert component.retained_event_count == 2
    selected = component.select_events(
        KernelTelemetrySelectionRequest(limit=1, minimum_interest_score=0.8)
    )
    assert selected["selected_event_count"] == 1
    assert selected["events"][0]["activity"]["event"] == "exec"


def test_kernel_telemetry_selection_is_non_destructive_and_acknowledged() -> None:
    component = KernelTelemetry()
    for line in (
        "fork\t100\t42\t7\tworker",
        "exec\t200\t42\t0\tworker",
    ):
        event = KernelTelemetry.decode_line(line)
        assert event is not None
        component._accumulate_process_event(event)

    request = KernelTelemetrySelectionRequest(limit=10, pending_only=True)
    first = component.select_events(request)
    second = component.select_events(request)
    first_events = first["events"]
    second_events = second["events"]
    first_by_ref = {
        item["activity"]["event_ref"]: item for item in first_events
    }
    second_by_ref = {
        item["activity"]["event_ref"]: item for item in second_events
    }
    assert first_by_ref.keys() == second_by_ref.keys()
    for event_ref, first_item in first_by_ref.items():
        second_item = second_by_ref[event_ref]
        assert second_item["observed_at"] == first_item["observed_at"]
        assert (
            second_item["activity"]["initial_interest_score"]
            == first_item["activity"]["initial_interest_score"]
        )
        assert (
            second_item["activity"]["interest_score"]
            <= first_item["activity"]["interest_score"]
        )
    assert component.retained_event_count == 2
    refs = tuple(first_by_ref)
    assert component.acknowledge_events(refs) == 2
    assert component.select_events(request)["events"] == []
    all_events = component.select_events(
        KernelTelemetrySelectionRequest(limit=10, pending_only=False)
    )
    assert all_events["selected_event_count"] == 2


@pytest.mark.asyncio
async def test_kernel_telemetry_tick_does_not_publish_automatically() -> None:
    component = KernelTelemetry(executable="missing-bpftrace")
    generator = component.tick()
    pending_next = asyncio.create_task(generator.__anext__())
    await asyncio.sleep(0.01)
    assert not pending_next.done()
    pending_next.cancel()
    with pytest.raises(asyncio.CancelledError):
        await pending_next
    await generator.aclose()


@pytest.mark.asyncio
async def test_kernel_telemetry_is_a_component_with_requestable_context() -> None:
    component = KernelTelemetry(executable="missipy-bpftrace-not-installed")
    await component.initialize()
    context = await component.context()
    assert context["backend"] == "bpftrace"
    assert context["status"] == "unavailable"
    assert context["availability"] == "unavailable"
    assert context["freshness"]["state"] == "unknown"
    assert context["process_tracking_scope"] == "observed_since_attach"
    assert context["retained_events"] == 0
    assert context["available_data"] == ()
    assert "kernel.process_lifecycle.observe" in context["capabilities"]
    assert "kernel.telemetry.selection.request" in context["interfaces"]
    await component.finalize()


@pytest.mark.asyncio
async def test_kernel_telemetry_context_marks_running_source_fresh() -> None:
    component = KernelTelemetry()
    component._status = "running"

    context = await component.context()

    assert context["availability"] == "available"
    assert context["freshness"]["state"] == "fresh"
    assert context["freshness"]["observed_at"] == context["observed_at"]
    assert context["available_data"] == (
        "process.lifecycle.fork",
        "process.lifecycle.exec",
        "process.lifecycle.exit",
        "process.active_snapshot",
    )




def test_kernel_selection_byte_budget_includes_transport_batch_envelope() -> None:
    import json

    component = KernelTelemetry()
    for line in (
        "fork\t100\t42\t7\tworker",
        "exec\t200\t42\t0\tworker",
    ):
        event = KernelTelemetry.decode_line(line)
        assert event is not None
        component._accumulate_process_event(event)

    selection_now = max(
        record.captured_monotonic_ns for record in component._event_history.values()
    )
    full = component.select_events(
        KernelTelemetrySelectionRequest(limit=10, max_bytes=1_000_000),
        now_monotonic_ns=selection_now,
    )
    newest_cell = full["events"][0]
    one_cell_payload = {
        "kind": "kernel.process.events",
        "events": [newest_cell],
    }
    one_cell_budget = len(
        json.dumps(
            one_cell_payload,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
    )

    selected = component.select_events(
        KernelTelemetrySelectionRequest(limit=10, max_bytes=one_cell_budget),
        now_monotonic_ns=selection_now,
    )

    assert "error" not in selected
    assert selected["selected_event_count"] == 1
    assert selected["selected_bytes"] == one_cell_budget
    assert selected["selected_bytes"] <= one_cell_budget
    assert component.retained_event_count == 2
