from __future__ import annotations

import pytest

from contracts.event import Event, EventType
from observability.component_correlation import ComponentCorrelation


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
