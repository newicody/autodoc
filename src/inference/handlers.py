from __future__ import annotations

import time
from datetime import UTC, datetime

from contracts.cell import CellState
from contracts.event import Event, EventType
from contracts.inference import InferenceRequest, InferenceResult
from kernel.event_bus import EventBus

from .adapter import InferenceAdapter


class InferenceRequestHandler:
    """Handler d'inférence indépendant du Scheduler et des backends concrets.

    Le Scheduler route uniquement l'événement. Le handler valide le payload,
    délègue à l'adapter et publie un ``INFERENCE_RESULT`` observable.
    """

    def __init__(self, adapter: InferenceAdapter, event_bus: EventBus) -> None:
        self.adapter = adapter
        self.event_bus = event_bus
        self._in_flight = 0
        self._completed_count = 0
        self._failed_count = 0
        self._last_duration_ns: int | None = None
        self._observation_errors: list[str] = []

    @property
    def observation_errors(self) -> tuple[str, ...]:
        return tuple(self._observation_errors)

    async def handle(self, event: Event) -> InferenceResult:
        if not isinstance(event.payload, InferenceRequest):
            raise TypeError(
                "INFERENCE_REQUEST payload must be an InferenceRequest, "
                f"got {type(event.payload).__name__}"
            )

        started_ns = time.monotonic_ns()
        self._in_flight += 1
        await self._publish_cell_state(
            event,
            status="running",
            backend="",
            model=event.payload.model,
        )
        try:
            result = await self.adapter.infer(event.payload)
        except Exception as exc:  # noqa: BLE001 - telemetry publication must not break inference
            self._failed_count += 1
            self._last_duration_ns = max(0, time.monotonic_ns() - started_ns)
            await self._publish_cell_state(
                event,
                status="failed",
                backend="",
                model=event.payload.model,
                error_type=type(exc).__name__,
            )
            raise
        else:
            self._completed_count += 1
            self._last_duration_ns = max(0, time.monotonic_ns() - started_ns)
            await self.event_bus.publish(
                Event(
                    EventType.INFERENCE_RESULT,
                    source=self.adapter.name,
                    dest=event.source,
                    payload=result,
                    correlation_id=event.id,
                    priority=event.priority,
                )
            )
            await self._publish_cell_state(
                event,
                status="completed",
                backend=result.backend,
                model=event.payload.model,
                result_metadata=result.metadata,
            )
            return result
        finally:
            self._in_flight = max(0, self._in_flight - 1)

    async def _publish_cell_state(
        self,
        request_event: Event,
        *,
        status: str,
        backend: str,
        model: str,
        result_metadata=None,
        error_type: str = "",
    ) -> None:
        metadata = result_metadata if hasattr(result_metadata, "get") else {}
        model_name = str(model or "")
        backend_name = str(backend or "")
        source_class = (
            "openvino"
            if "openvino" in backend_name.lower() or "e5" in model_name.lower()
            else "inference"
        )
        activity_type = "embedding" if "e5" in model_name.lower() else "inference"
        activity = {
            "status": status,
            "cell_lens": {
                "component_name": "Handler d’inférence",
                "zone_id": "inference",
                "zone_label": "Inférence et recherche",
            },
            "model": model_name,
            "backend": backend_name,
            "runtime": _safe_text(metadata, "runtime"),
            "device": _safe_text(metadata, "device"),
            "vector_dimension": _safe_int(metadata, "vector_dimension"),
            "output_count": _safe_int(metadata, "output_count"),
            "error_type": error_type,
        }
        state = CellState(
            cell_id=f"cell:component:{self.adapter.name}",
            component_id=self.adapter.name,
            activity_type=activity_type,
            observed_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            activity=activity,
            load={
                "active_jobs": self._in_flight,
                "completed_count": self._completed_count,
                "failed_count": self._failed_count,
                "last_duration_ns": self._last_duration_ns,
            },
            capabilities=("inference", "embedding") if activity_type == "embedding" else ("inference",),
            interactions=(
                {"kind": "inference-requester", "target": request_event.source},
            ),
            freshness={"status": "fresh"},
            provenance={
                "request_event_id": request_event.id,
                "task_id": request_event.id,
                "model": model_name,
                "backend": backend_name,
                "observation_only": True,
            },
            task_id=request_event.id,
            source_class=source_class,
        )
        try:
            await self.event_bus.publish(
                Event(
                    EventType.CELL_MESSAGE,
                    source=self.adapter.name,
                    dest="*",
                    payload=state,
                    correlation_id=request_event.id,
                    priority=request_event.priority,
                )
            )
        except Exception as exc:  # noqa: BLE001 - telemetry publication must not break inference
            self._observation_errors.append(f"{type(exc).__name__}: {exc}")


def _safe_text(metadata, key: str) -> str:
    value = metadata.get(key)
    return value if isinstance(value, str) else ""


def _safe_int(metadata, key: str) -> int | None:
    value = metadata.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if value >= 0 else None
