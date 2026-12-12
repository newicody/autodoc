from __future__ import annotations

import math
import time
from collections import deque
from datetime import UTC, datetime

from contracts.cell import CellState
from contracts.event import Event, EventType
from contracts.inference import InferenceRequest, InferenceResult
from kernel.event_bus import EventBus

from .adapter import InferenceAdapter


class InferenceObservationCapacityError(RuntimeError):
    """Raised rather than evicting retained inference observations silently."""


class InferenceRequestHandler:
    """Handler d'inférence indépendant du Scheduler et des backends concrets.

    Le Scheduler route uniquement l'événement. Le handler valide le payload,
    délègue à l'adapter et publie un ``INFERENCE_RESULT`` observable.
    """

    def __init__(
        self,
        adapter: InferenceAdapter,
        event_bus: EventBus,
        *,
        max_observations: int = 4096,
    ) -> None:
        if isinstance(max_observations, bool) or not isinstance(max_observations, int) or max_observations <= 0:
            raise ValueError("max_observations must be a positive integer")
        self.adapter = adapter
        self.event_bus = event_bus
        self.max_observations = max_observations
        self._cell_history: deque[tuple[int, str, CellState]] = deque()
        self._acknowledged_cell_refs: set[str] = set()
        self._in_flight = 0
        self._completed_count = 0
        self._failed_count = 0
        self._last_duration_ns: int | None = None
        self._observation_errors: list[str] = []

    @property
    def observation_errors(self) -> tuple[str, ...]:
        return tuple(self._observation_errors)

    def select_cell_states(
        self,
        *,
        limit: int = 100,
        pending_only: bool = True,
        after_ref: str | None = None,
        since_monotonic_ns: int | None = None,
        period_seconds: float | None = None,
        newest_first: bool = True,
    ) -> tuple[CellState, ...]:
        """Select retained inference states without consuming or publishing them."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 0 <= limit <= self.max_observations:
            raise ValueError("limit must be between 0 and max_observations")
        if not isinstance(pending_only, bool) or not isinstance(newest_first, bool):
            raise TypeError("pending_only and newest_first must be booleans")
        if after_ref is not None and not isinstance(after_ref, str):
            raise TypeError("after_ref must be a string or None")
        if since_monotonic_ns is not None and (
            isinstance(since_monotonic_ns, bool)
            or not isinstance(since_monotonic_ns, int)
            or since_monotonic_ns < 0
        ):
            raise ValueError("since_monotonic_ns must be a non-negative integer or None")
        if period_seconds is not None and (
            isinstance(period_seconds, bool)
            or not isinstance(period_seconds, (int, float))
            or not math.isfinite(float(period_seconds))
            or period_seconds <= 0
        ):
            raise ValueError("period_seconds must be finite and positive or None")
        if limit == 0:
            return ()
        records = tuple(self._cell_history)
        if newest_first:
            records = tuple(reversed(records))
        if after_ref is not None and not any(ref == after_ref for _, ref, _ in records):
            return ()
        now_ns = time.monotonic_ns()
        cutoff_ns = (
            now_ns - int(period_seconds * 1_000_000_000)
            if period_seconds is not None else None
        )
        selected: list[CellState] = []
        after_reached = after_ref is None
        for captured_ns, ref, state in records:
            if not after_reached:
                if ref == after_ref:
                    after_reached = True
                continue
            if pending_only and ref in self._acknowledged_cell_refs:
                continue
            if since_monotonic_ns is not None and captured_ns < since_monotonic_ns:
                continue
            if cutoff_ns is not None and captured_ns < cutoff_ns:
                continue
            selected.append(state)
            if len(selected) >= limit:
                break
        return tuple(selected)

    def acknowledge_cell_states(self, refs: tuple[str, ...] | list[str]) -> int:
        """Acknowledge inference states explicitly accepted by a consumer."""
        retained = {ref for _, ref, _ in self._cell_history}
        accepted = {ref for ref in refs if ref in retained}
        before = len(self._acknowledged_cell_refs)
        self._acknowledged_cell_refs.update(accepted)
        return len(self._acknowledged_cell_refs) - before

    async def handle(self, event: Event) -> InferenceResult:
        if not isinstance(event.payload, InferenceRequest):
            raise TypeError(
                "INFERENCE_REQUEST payload must be an InferenceRequest, "
                f"got {type(event.payload).__name__}"
            )

        started_ns = time.monotonic_ns()
        self._in_flight += 1
        await self._store_cell_state(
            event,
            status="running",
            backend="",
            model=event.payload.model,
        )
        try:
            result = await self.adapter.infer(event.payload)
        except Exception as exc:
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

    async def _store_cell_state(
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
                "observation_ref": f"inference-observation:{request_event.id}:{status}",
                "task_id": request_event.id,
                "model": model_name,
                "backend": backend_name,
                "observation_only": True,
            },
            task_id=request_event.id,
            source_class=source_class,
        )
        try:
            if len(self._cell_history) >= self.max_observations:
                raise InferenceObservationCapacityError(
                    f"retained inference state store is full ({self.max_observations})"
                )
            observation_ref = f"inference-observation:{request_event.id}:{status}"
            self._cell_history.append((time.monotonic_ns(), observation_ref, state))
        except InferenceObservationCapacityError as exc:
            self._observation_errors.append(f"{type(exc).__name__}: {exc}")


def _safe_text(metadata, key: str) -> str:
    value = metadata.get(key)
    return value if isinstance(value, str) else ""


def _safe_int(metadata, key: str) -> int | None:
    value = metadata.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if value >= 0 else None
