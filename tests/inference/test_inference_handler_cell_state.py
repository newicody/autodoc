from __future__ import annotations

import asyncio
from types import MappingProxyType
from typing import Any, cast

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


def test_inference_handler_stores_e5_cell_states_without_auto_publication() -> None:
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
        result_event = queue.get_nowait()
        assert queue.empty()
        states = handler.select_cell_states(limit=10, pending_only=True, newest_first=False)
        return result, result_event, states, handler

    result, result_event, states, handler = asyncio.run(scenario())

    assert result.backend == "openvino"
    assert result_event.type is EventType.INFERENCE_RESULT
    assert len(states) == 2
    assert [state.activity["status"] for state in states] == ["running", "completed"]
    completed = states[-1]
    assert isinstance(completed, CellState)
    assert completed.activity_type == "embedding"
    assert completed.source_class == "openvino"
    assert completed.activity["model"] == "multilingual-e5-small"
    assert completed.activity["cell_lens"]["zone_id"] == "inference"
    assert completed.activity["vector_dimension"] == 384
    assert completed.load["completed_count"] == 1
    assert "private query text" not in repr(completed.to_json_dict())
    assert "vector" not in completed.activity
    assert handler.observation_errors == ()
    refs = tuple(state.provenance["observation_ref"] for state in states)
    assert handler.acknowledge_cell_states(refs) == 2
    assert handler.select_cell_states(limit=10, pending_only=True) == ()
    assert len(handler.select_cell_states(limit=10, pending_only=False)) == 2

