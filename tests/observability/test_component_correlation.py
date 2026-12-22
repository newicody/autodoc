from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncGenerator
from typing import Any

import pytest

from contracts.component import Component
from contracts.event import Event, EventType
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from observability.component_correlation import (
    ComponentCorrelation,
    ComponentCorrelationCapacityError,
)
from observability.kernel_telemetry import KernelProcessEvent, KernelTelemetry
from runtime.component import ComponentProxy


@pytest.mark.asyncio
async def test_component_correlation_joins_python_and_kernel_observations() -> None:
    component = ComponentCorrelation(correlation_window_seconds=5.0)
    python_message = Event(
        EventType.CELL_MESSAGE,
        source="component:worker",
        dest="*",
        payload={
            "kind": "python.execution.observations",
            "observations": [{
                "observation_ref": "python-execution:worker-1",
                "kind": "coroutine.enter",
                "component_ref": "component:worker",
                "execution_ref": "execution:worker-1",
                "observed_at_ns": 100,
            }],
        },
    )
    kernel_message = Event(
        EventType.CELL_MESSAGE,
        source="component:kernel-telemetry",
        dest="*",
        payload={
            "kind": "kernel.process.events",
            "events": [{
                "cell_id": "cell:linux-process-event:kernel-event:linux:42:100:exec",
                "observed_at": "2026-12-12T00:00:00Z",
                "activity": {
                    "event_ref": "kernel-event:linux:42:100:exec",
                    "process_ref": "process:linux:42:100",
                    "pid": 42,
                    "event": "exec",
                    "kernel_timestamp_ns": 99_000_000_100,
                    "captured_monotonic_ns": 101,
                },
            }],
        },
    )

    python_result = await component.on_cell_message(python_message)
    kernel_result = await component.on_cell_message(kernel_message)
    context = await component.context()

    assert python_result == {"ok": True, "accepted": 1}
    assert kernel_result == {"ok": True, "accepted": 1}
    assert context["correlations"] == 1
    correlation = component._correlations[0]
    assert correlation["component_ref"] == "component:worker"
    assert correlation["process_ref"] == "process:linux:42:100"
    assert correlation["relation"] == "temporal_candidate"
    assert correlation["temporal_delta_ns"] == 1


@pytest.mark.asyncio
async def test_component_correlation_deduplicates_replayed_observations() -> None:
    component = ComponentCorrelation()
    message = Event(
        EventType.CELL_MESSAGE,
        source="component:worker",
        dest="*",
        payload={
            "kind": "python.execution.observations",
            "observations": [{
                "observation_ref": "python-execution:stable",
                "kind": "attribute.write",
                "component_ref": "component:worker",
                "execution_ref": "execution:stable",
            }],
        },
    )

    first = await component.on_cell_message(message)
    second = await component.on_cell_message(message)

    assert first["accepted"] == 1
    assert second["accepted"] == 0
    assert (await component.context())["python_observations"] == 1


@pytest.mark.asyncio
async def test_event_bus_delivers_python_and_bpf_cells_to_correlation_proxy() -> None:
    registry = Registry()
    event_bus = EventBus()
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(event_bus),
        event_bus,
        registry,
        context_interval=60.0,
    )

    correlation = ComponentCorrelation(correlation_window_seconds=5.0)
    correlation_proxy = ComponentProxy(correlation, scheduler)
    registry.register(correlation_proxy.name, correlation_proxy)
    await correlation_proxy.start()

    python_event = Event(
        EventType.CELL_MESSAGE,
        source="component:worker",
        dest="*",
        payload={
            "kind": "python.execution.observations",
            "observations": [{
                "observation_ref": "python-execution:eventbus-1",
                "kind": "coroutine.enter",
                "component_ref": "component:worker",
                "execution_ref": "execution:eventbus-1",
                "observed_at_ns": time.monotonic_ns(),
            }],
        },
    )
    kernel = KernelTelemetry()
    kernel_process_event = KernelProcessEvent(
        kind="exec",
        kernel_timestamp_ns=10_500,
        pid=91,
        parent_pid=1,
        command="/usr/bin/worker",
    )
    kernel._accumulate_process_event(kernel_process_event)
    kernel_record = next(iter(kernel._event_history.values()))
    python_event.payload["observations"][0]["observed_at_ns"] = (
        kernel_record.captured_monotonic_ns - 500
    )
    score, age = kernel._event_score(
        kernel_record,
        now_monotonic_ns=kernel_record.captured_monotonic_ns,
    )
    kernel_event = kernel._process_event_batch([
        kernel._event_cell(kernel_record, score, age).to_json_dict()
    ])

    await event_bus.publish(python_event)
    await event_bus.publish(kernel_event)
    assert correlation_proxy._cell_message_queue is not None
    await asyncio.wait_for(correlation_proxy._cell_message_queue.join(), timeout=1.0)

    context = await correlation_proxy.context()
    assert context["component"]["python_observations"] == 1
    assert context["component"]["kernel_events"] == 1
    assert context["component"]["correlations"] == 1
    correlation_item = correlation._correlations[0]
    assert correlation_item["process_ref"] == kernel_record.process_ref
    assert correlation_item["temporal_delta_ns"] == 500

    await correlation_proxy.stop()
    event_bus.close()



class CompletionObservationProbe(Component):
    name = "component:completion-probe"

    def __init__(self, destination: str) -> None:
        self.destination = destination

    async def tick(self) -> AsyncGenerator[Event, Any]:
        yield Event(
            EventType.CELL_MESSAGE,
            source=self.name,
            dest=self.destination,
            payload={"kind": "probe.completion"},
        )

    async def context(self) -> dict[str, Any]:
        return {"ready": True}


@pytest.mark.asyncio
async def test_component_proxy_can_transmit_one_bounded_batch_at_completion() -> None:
    registry = Registry()
    event_bus = EventBus()
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(event_bus),
        event_bus,
        registry,
        context_interval=60.0,
    )
    correlation = ComponentCorrelation()
    correlation_proxy = ComponentProxy(correlation, scheduler)
    worker_proxy = ComponentProxy(
        CompletionObservationProbe(correlation.COMPONENT_ID),
        scheduler,
        execution_observation_destination=correlation.COMPONENT_ID,
        publish_observations_on_completion=True,
        completion_batch_limit=32,
        completion_batch_max_bytes=32_768,
    )
    registry.register(correlation_proxy.name, correlation_proxy)
    registry.register(worker_proxy.name, worker_proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    async with asyncio.timeout(2.0):
        while worker_proxy._tick_task is None:
            await asyncio.sleep(0)
    await worker_proxy.wait()

    assert correlation._python_observations
    # Completion performs exactly one bounded batch; it must not drain the
    # producer's remaining observations implicitly.
    assert 0 < worker_proxy._execution_recorder.acknowledged_count <= 32
    assert (
        worker_proxy._execution_recorder.pending_count
        == len(worker_proxy._execution_recorder)
        - worker_proxy._execution_recorder.acknowledged_count
    )
    assert worker_proxy._last_observation_transmission_error is None

    await scheduler.shutdown()
    await scheduler_task


class PassiveCorrelationProbe(Component):
    name = "component:correlation-probe"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        await asyncio.Event().wait()
        yield Event(EventType.TICK, source=self.name)

    async def context(self) -> dict[str, Any]:
        return {"ready": True}


@pytest.mark.asyncio
async def test_component_proxy_transmits_execution_observations_only_on_request() -> None:
    registry = Registry()
    event_bus = EventBus()
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(event_bus),
        event_bus,
        registry,
        context_interval=60.0,
    )
    correlation = ComponentCorrelation()
    correlation_proxy = ComponentProxy(correlation, scheduler)
    worker_proxy = ComponentProxy(PassiveCorrelationProbe(), scheduler)
    registry.register(correlation_proxy.name, correlation_proxy)
    registry.register(worker_proxy.name, worker_proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    async def wait_for_inboxes() -> None:
        while (
            correlation_proxy._cell_message_queue is None
            or worker_proxy._cell_message_queue is None
        ):
            await asyncio.sleep(0.01)

    await asyncio.wait_for(wait_for_inboxes(), timeout=2.0)
    await worker_proxy.context()

    assert not correlation._python_observations
    result = await worker_proxy.transmit_execution_observations(
        correlation_proxy.name,
        limit=100,
        max_bytes=65_536,
    )
    assert result["ok"] is True
    assert result["transmitted_count"] > 0
    assert result["acknowledged_count"] == result["transmitted_count"]
    assert correlation._python_observations
    assert all(
        item["component_ref"] == worker_proxy.name
        for item in correlation._python_observations
    )
    assert worker_proxy._execution_recorder.pending_count == 0

    await scheduler.shutdown()
    await scheduler_task


def test_component_correlation_results_are_retrievable_and_acknowledged() -> None:
    component = ComponentCorrelation()
    component._accept_python_observations([{
        "observation_ref": "python-execution:stored",
        "kind": "coroutine.enter",
        "component_ref": "component:worker",
        "execution_ref": "execution:stored",
        "observed_at_ns": 20_000,
    }])
    component._accept_kernel_events([{
        "event_ref": "kernel-event:stored",
        "process_ref": "process:linux:17:20000",
        "pid": 17,
        "kernel_timestamp_ns": 20_001,
        "captured_monotonic_ns": 20_001,
    }])

    selected = component.select_correlations(limit=10, pending_only=True)
    repeated = component.select_correlations(limit=10, pending_only=True)
    assert isinstance(selected, tuple)
    assert isinstance(repeated, tuple)
    assert len(selected) == 1
    assert selected == repeated
    assert selected[0]["relation"] == "temporal_candidate"
    assert component.acknowledge_correlations(
        [selected[0]["correlation_ref"]]
    ) == 1
    assert component.select_correlations(limit=10, pending_only=True) == ()
    assert len(component.select_correlations(limit=10, pending_only=False)) == 1


@pytest.mark.asyncio
async def test_component_correlation_release_requires_acknowledged_results() -> None:
    component = ComponentCorrelation()
    component._accept_python_observations([{
        "observation_ref": "python:release",
        "component_ref": "component:worker",
        "execution_ref": "execution:release",
        "observed_at_ns": 100,
    }])
    component._accept_kernel_events([{
        "event_ref": "kernel:release",
        "process_ref": "process:release",
        "pid": 7,
        "captured_monotonic_ns": 101,
    }])
    correlation_ref = component._correlations[0]["correlation_ref"]

    refused = await component.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="component:consumer",
        dest=component.COMPONENT_ID,
        payload={
            "kind": "component.correlation.release",
            "correlation_refs": [correlation_ref],
            "python_observation_refs": ["python:release"],
            "kernel_event_refs": ["kernel:release"],
        },
    ))
    assert refused == {"ok": False, "error": "correlation_not_acknowledged"}
    assert len(component._correlations) == 1
    assert len(component._python_observations) == 1
    assert len(component._kernel_events) == 1

    await component.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="component:consumer",
        dest=component.COMPONENT_ID,
        payload={
            "kind": "component.correlation.acknowledge",
            "correlation_refs": [correlation_ref],
        },
    ))
    released = await component.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="component:consumer",
        dest=component.COMPONENT_ID,
        payload={
            "kind": "component.correlation.release",
            "correlation_refs": [correlation_ref],
            "python_observation_refs": ["python:release"],
            "kernel_event_refs": ["kernel:release"],
        },
    ))
    assert released["ok"] is True
    assert released["released_correlations"] == 1
    assert released["released_python_observations"] == 1
    assert released["released_kernel_events"] == 1
    assert not component._correlations
    assert not component._python_observations
    assert not component._kernel_events


@pytest.mark.asyncio
async def test_component_correlation_source_release_waits_for_dependent_acknowledgements() -> None:
    component = ComponentCorrelation()
    component._accept_python_observations([{
        "observation_ref": "python:source",
        "component_ref": "component:worker",
        "execution_ref": "execution:source",
        "observed_at_ns": 100,
    }])
    component._accept_kernel_events([{
        "event_ref": "kernel:source",
        "process_ref": "process:source",
        "pid": 8,
        "captured_monotonic_ns": 101,
    }])
    correlation_ref = component._correlations[0]["correlation_ref"]

    refused = await component.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="component:consumer",
        dest=component.COMPONENT_ID,
        payload={
            "kind": "component.correlation.release",
            "python_observation_refs": ["python:source"],
        },
    ))
    assert refused == {
        "ok": False,
        "error": "source_has_unacknowledged_correlations",
    }

    component.acknowledge_correlations([correlation_ref])
    released = await component.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="component:consumer",
        dest=component.COMPONENT_ID,
        payload={
            "kind": "component.correlation.release",
            "python_observation_refs": ["python:source"],
        },
    ))
    assert released["ok"] is True
    assert released["released_python_observations"] == 1
    assert not component._python_observations
    assert len(component._correlations) == 1


def test_component_correlation_python_batch_capacity_rejection_is_atomic() -> None:
    component = ComponentCorrelation(max_history=2)
    component._accept_python_observations([{
        "observation_ref": "python:retained",
        "component_ref": "component:worker",
        "execution_ref": "execution:retained",
        "observed_at_ns": 10,
    }])

    with pytest.raises(ComponentCorrelationCapacityError):
        component._accept_python_observations([
            {
                "observation_ref": "python:new-1",
                "component_ref": "component:worker",
                "execution_ref": "execution:new-1",
                "observed_at_ns": 20,
            },
            {
                "observation_ref": "python:new-2",
                "component_ref": "component:worker",
                "execution_ref": "execution:new-2",
                "observed_at_ns": 30,
            },
        ])

    assert [item["observation_ref"] for item in component._python_observations] == [
        "python:retained"
    ]
    assert component._seen_observations == {"python:retained"}


def test_component_correlation_kernel_batch_result_capacity_rejection_is_atomic() -> None:
    component = ComponentCorrelation(max_history=2)
    component._accept_python_observations([
        {
            "observation_ref": "python:one",
            "component_ref": "component:worker",
            "execution_ref": "execution:one",
            "observed_at_ns": 100,
        },
        {
            "observation_ref": "python:two",
            "component_ref": "component:worker",
            "execution_ref": "execution:two",
            "observed_at_ns": 200,
        },
    ])

    with pytest.raises(ComponentCorrelationCapacityError):
        component._accept_kernel_events([
            {
                "event_ref": "kernel:one",
                "process_ref": "process:one",
                "pid": 1,
                "kernel_timestamp_ns": 110,
                "captured_monotonic_ns": 110,
            },
            {
                "event_ref": "kernel:two",
                "process_ref": "process:two",
                "pid": 2,
                "kernel_timestamp_ns": 210,
                "captured_monotonic_ns": 210,
            },
        ])

    assert len(component._kernel_events) == 0
    assert not component._seen_kernel_events
    assert not component._correlations


def test_component_correlation_python_batch_result_capacity_rejection_is_atomic() -> None:
    component = ComponentCorrelation(max_history=2)
    component._accept_kernel_events([
        {
            "event_ref": "kernel:one",
            "process_ref": "process:one",
            "pid": 1,
            "kernel_timestamp_ns": 100,
            "captured_monotonic_ns": 100,
        },
        {
            "event_ref": "kernel:two",
            "process_ref": "process:two",
            "pid": 2,
            "kernel_timestamp_ns": 200,
            "captured_monotonic_ns": 200,
        },
    ])

    with pytest.raises(ComponentCorrelationCapacityError):
        component._accept_python_observations([
            {
                "observation_ref": "python:one",
                "component_ref": "component:worker",
                "execution_ref": "execution:one",
                "observed_at_ns": 110,
            },
            {
                "observation_ref": "python:two",
                "component_ref": "component:worker",
                "execution_ref": "execution:two",
                "observed_at_ns": 210,
            },
        ])

    assert len(component._python_observations) == 0
    assert not component._seen_observations
    assert not component._correlations


class BroadcastCorrelationCollector(Component):
    name = "component:broadcast-correlation-collector"

    def __init__(self) -> None:
        self.received: asyncio.Queue[Event] = asyncio.Queue()

    async def tick(self) -> AsyncGenerator[Event, Any]:
        await asyncio.Event().wait()
        yield Event(EventType.TICK, source=self.name)

    async def on_cell_message(self, event: Event) -> dict[str, Any]:
        await self.received.put(event)
        return {"ok": True}

    async def context(self) -> dict[str, Any]:
        return {"ready": True}


@pytest.mark.asyncio
async def test_component_correlation_answers_broadcast_selection_non_destructively() -> None:
    registry = Registry()
    event_bus = EventBus()
    scheduler = Scheduler(
        PriorityQueue(),
        Dispatcher(event_bus),
        event_bus,
        registry,
        context_interval=60.0,
    )
    correlation = ComponentCorrelation(correlation_window_seconds=5.0)
    correlation_proxy = ComponentProxy(correlation, scheduler)
    collector_component = BroadcastCorrelationCollector()
    collector_proxy = ComponentProxy(collector_component, scheduler)
    registry.register(correlation_proxy.name, correlation_proxy)
    registry.register(collector_proxy.name, collector_proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    await correlation_proxy.start()
    await collector_proxy.start()
    correlation._accept_python_observations([{
        "observation_ref": "python:broadcast-correlation",
        "component_ref": "component:worker",
        "execution_ref": "execution:broadcast-correlation",
        "observed_at_ns": 100,
    }])
    correlation._accept_kernel_events([{
        "event_ref": "kernel:broadcast-correlation",
        "process_ref": "process:broadcast-correlation",
        "pid": 42,
        "captured_monotonic_ns": 101,
    }])
    retained_ref = correlation._correlations[0]["correlation_ref"]

    request = Event(
        EventType.CELL_MESSAGE,
        source=collector_proxy.name,
        dest="broadcast",
        payload={
            "kind": "component.correlation.selection.request",
            "limit": 10,
            "pending_only": True,
            "order": "oldest",
            "max_bytes": 4096,
        },
        correlation_id="collection:correlations:001",
    )
    await scheduler.emit(request)
    response = await asyncio.wait_for(
        collector_component.received.get(),
        timeout=1.0,
    )

    assert response.source == correlation_proxy.name
    assert response.dest == collector_proxy.name
    assert response.correlation_id == request.correlation_id
    assert response.metadata["in_reply_to"] == request.id
    assert response.payload["kind"] == "component.correlation.selection"
    assert response.payload["ok"] is True
    assert response.payload["selected_count"] == 1
    assert response.payload["correlations"][0]["correlation_ref"] == retained_ref
    assert response.payload["selected_bytes"] <= 4096
    assert correlation.select_correlations(limit=10, pending_only=True)[0][
        "correlation_ref"
    ] == retained_ref

    oversized_request = Event(
        EventType.CELL_MESSAGE,
        source=collector_proxy.name,
        dest="broadcast",
        payload={
            "kind": "component.correlation.selection.request",
            "limit": 10,
            "pending_only": True,
            "max_bytes": 1,
        },
        correlation_id="collection:correlations:002",
    )
    await scheduler.emit(oversized_request)
    oversized_response = await asyncio.wait_for(
        collector_component.received.get(),
        timeout=1.0,
    )
    assert oversized_response.correlation_id == oversized_request.correlation_id
    assert oversized_response.payload["ok"] is False
    assert oversized_response.payload["error"] == (
        "correlation_selection_exceeds_transmission_byte_budget"
    )
    assert correlation.select_correlations(limit=10, pending_only=True)[0][
        "correlation_ref"
    ] == retained_ref

    await scheduler.shutdown()
    await scheduler_task
    event_bus.close()
