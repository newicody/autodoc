from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from typing import Any

import pytest

from contracts.cell import CellState
from contracts.component import Component
from contracts.event import Event, EventType
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from observability.component_correlation import ComponentCorrelation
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
                    "kernel_timestamp_ns": 100,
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
                "observed_at_ns": 10_000,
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



class PassiveCorrelationProbe(Component):
    name = "component:correlation-probe"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        await asyncio.Event().wait()
        yield Event(EventType.TICK, source=self.name)

    async def context(self) -> dict[str, Any]:
        return {"ready": True}


@pytest.mark.asyncio
async def test_component_proxy_broadcasts_its_execution_observations() -> None:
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

    async def wait_for_worker_observation() -> None:
        while not any(
            item["component_ref"] == worker_proxy.name
            for item in correlation._python_observations
        ):
            await asyncio.sleep(0.01)

    await asyncio.wait_for(wait_for_worker_observation(), timeout=2.0)
    assert any(
        item["component_ref"] == worker_proxy.name
        for item in correlation._python_observations
    )

    await scheduler.shutdown()
    await scheduler_task



@pytest.mark.asyncio
async def test_component_correlation_publishes_a_cell_when_a_match_is_created() -> None:
    component = ComponentCorrelation()
    component._accept_python_observations([{
        "observation_ref": "python-execution:published",
        "kind": "coroutine.enter",
        "component_ref": "component:worker",
        "execution_ref": "execution:published",
        "observed_at_ns": 20_000,
    }])
    component._accept_kernel_events([{
        "event_ref": "kernel-event:published",
        "process_ref": "process:linux:17:20000",
        "pid": 17,
        "kernel_timestamp_ns": 20_001,
    }])

    generator = component.tick()
    event = await asyncio.wait_for(generator.__anext__(), timeout=1.5)
    await generator.aclose()

    assert event.type is EventType.CELL_MESSAGE
    assert event.source == ComponentCorrelation.COMPONENT_ID
    assert event.dest == "*"
    assert isinstance(event.payload, CellState)
    assert event.payload.activity["correlation_count"] == 1
