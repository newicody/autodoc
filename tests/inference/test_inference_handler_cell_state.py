from __future__ import annotations

import asyncio
from typing import Any, cast
from types import MappingProxyType

from contracts.cell import CellState
from contracts.event import Event, EventType
from contracts.inference import InferenceRequest, InferenceResult
from inference.handlers import InferenceRequestHandler
from kernel.event_bus import EventBus


class _E5Adapter:
    name = "inference-adapter"

    async def infer(self, request: InferenceRequest) -> InferenceResult:
        return InferenceResult(
            text="embedding-ready",
            confidence=1.0,
            backend="openvino",
            metadata=MappingProxyType({
                "runtime": "RealOpenVINORuntime",
                "device": "CPU",
                "vector_dimension": 384,
                "output_count": 1,
            }),
        )


def test_inference_handler_publishes_e5_cell_state_without_vector_payload() -> None:
    async def scenario():
        bus = EventBus()
        queue = bus.subscribe()
        handler = InferenceRequestHandler(cast(Any, _E5Adapter()), bus)
        request_event = Event(
            EventType.INFERENCE_REQUEST,
            source="component:research",
            payload=InferenceRequest(
                prompt="private query text",
                model="multilingual-e5-small",
            ),
        )

        result = await handler.handle(request_event)
        running_state_event = queue.get_nowait()
        result_event = queue.get_nowait()
        state_event = queue.get_nowait()
        queue.task_done()
        queue.task_done()
        queue.task_done()
        return result, running_state_event, result_event, state_event, handler

    result, running_state_event, result_event, state_event, handler = asyncio.run(scenario())

    assert result.backend == "openvino"
    assert running_state_event.type is EventType.CELL_MESSAGE
    assert running_state_event.payload.activity["status"] == "running"
    assert result_event.type is EventType.INFERENCE_RESULT
    assert state_event.type is EventType.CELL_MESSAGE
    assert state_event.source == "inference-adapter"
    assert state_event.correlation_id == result_event.correlation_id
    assert isinstance(state_event.payload, CellState)
    state = state_event.payload
    assert state.activity_type == "embedding"
    assert state.source_class == "openvino"
    assert state.activity["model"] == "multilingual-e5-small"
    assert state.activity["cell_lens"]["zone_id"] == "inference"
    assert state.activity["vector_dimension"] == 384
    assert state.load["completed_count"] == 1
    assert state.task_id == request_event_id(result_event)
    assert "private query text" not in repr(state.to_json_dict())
    assert "vector" not in state.activity
    assert handler.observation_errors == ()


def request_event_id(result_event: Event) -> str:
    return str(result_event.correlation_id)
