from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime
from collections import deque
from collections.abc import AsyncGenerator
from typing import Any, Final

from contracts.cell import CellState
from contracts.component import Component
from contracts.event import Event, EventType


class ComponentCorrelation(Component):
    """Correlate component execution observations with nearby kernel events.

    This component owns correlation policy and retained correlation candidates.
    It does not inspect the Registry, call peer components, or control processes.
    Temporal proximity is deliberately represented as a candidate, not proof
    that a Python execution belongs to a particular Linux process.
    """

    COMPONENT_ID: Final[str] = "component:correlation"
    CELL_ID: Final[str] = "cell:component-correlation"
    name = COMPONENT_ID

    def __init__(
        self,
        *,
        correlation_window_seconds: float = 2.0,
        max_history: int = 4096,
    ) -> None:
        if correlation_window_seconds <= 0:
            raise ValueError("correlation_window_seconds must be positive")
        if max_history <= 0:
            raise ValueError("max_history must be positive")
        self.correlation_window_ns = int(correlation_window_seconds * 1_000_000_000)
        self.max_history = max_history
        self._python_observations: deque[dict[str, Any]] = deque(maxlen=max_history)
        self._kernel_events: deque[dict[str, Any]] = deque(maxlen=max_history)
        self._correlations: deque[dict[str, Any]] = deque(maxlen=max_history)
        self._seen_observations: set[str] = set()
        self._seen_kernel_events: set[str] = set()

    async def tick(self) -> AsyncGenerator[Event, Any]:
        last_published_ref: str | None = None
        while True:
            await asyncio.sleep(1.0)
            latest_ref = (
                str(self._correlations[-1]["correlation_ref"])
                if self._correlations
                else None
            )
            if latest_ref is None or latest_ref == last_published_ref:
                continue
            yield Event(
                EventType.CELL_MESSAGE,
                source=self.name,
                dest="*",
                payload=self._correlation_cell(),
            )
            last_published_ref = latest_ref

    async def on_cell_message(self, event: Event) -> dict[str, Any]:
        payload = event.payload
        if not isinstance(payload, dict):
            return {"ok": False, "error": "unsupported_message"}
        kind = payload.get("kind")
        if kind == "python.execution.observations":
            accepted = self._accept_python_observations(payload.get("observations", ()))
            return {"ok": True, "accepted": accepted}
        if kind == "kernel.process.events":
            accepted = self._accept_kernel_events(payload.get("events", ()))
            return {"ok": True, "accepted": accepted}
        return {"ok": True, "handled": False}

    async def context(self) -> dict[str, Any]:
        return {
            "python_observations": len(self._python_observations),
            "kernel_events": len(self._kernel_events),
            "correlations": len(self._correlations),
            "correlation_window_ns": self.correlation_window_ns,
            "correlation_semantics": "temporal_candidate_not_process_identity",
        }

    def _accept_python_observations(self, observations: Any) -> int:
        if not isinstance(observations, (list, tuple)):
            return 0
        accepted = 0
        now_ns = time.monotonic_ns()
        for item in observations:
            if not isinstance(item, dict):
                continue
            observation_ref = item.get("observation_ref")
            if (
                not isinstance(observation_ref, str)
                or observation_ref in self._seen_observations
            ):
                continue
            if (
                not isinstance(item.get("component_ref"), str)
                or not isinstance(item.get("execution_ref"), str)
            ):
                continue
            record = dict(item)
            observed_at_ns = record.get("observed_at_ns")
            record["captured_monotonic_ns"] = (
                observed_at_ns
                if (
                    isinstance(observed_at_ns, int)
                    and not isinstance(observed_at_ns, bool)
                )
                else now_ns
            )
            self._python_observations.append(record)
            self._seen_observations.add(observation_ref)
            accepted += 1
            self._correlate_python(record)
        retained_refs = {
            str(item.get("observation_ref"))
            for item in self._python_observations
        }
        self._trim_seen(self._seen_observations, retained_refs)
        return accepted

    def _accept_kernel_events(self, events: Any) -> int:
        if not isinstance(events, (list, tuple)):
            return 0
        accepted = 0
        now_ns = time.monotonic_ns()
        for item in events:
            if not isinstance(item, dict):
                continue
            activity = item.get("activity")
            record = dict(activity) if isinstance(activity, dict) else dict(item)
            if isinstance(activity, dict):
                record["cell_id"] = item.get("cell_id")
                record["observed_at"] = item.get("observed_at")
            event_ref = record.get("event_ref")
            if not isinstance(event_ref, str) or event_ref in self._seen_kernel_events:
                continue
            kernel_timestamp_ns = record.get("kernel_timestamp_ns")
            record["captured_monotonic_ns"] = (
                kernel_timestamp_ns
                if (
                    isinstance(kernel_timestamp_ns, int)
                    and not isinstance(kernel_timestamp_ns, bool)
                )
                else now_ns
            )
            self._kernel_events.append(record)
            self._seen_kernel_events.add(event_ref)
            accepted += 1
            self._correlate_kernel(record)
        retained_refs = {
            str(item.get("event_ref"))
            for item in self._kernel_events
        }
        self._trim_seen(self._seen_kernel_events, retained_refs)
        return accepted

    def _correlate_python(self, observation: dict[str, Any]) -> None:
        captured = int(observation["captured_monotonic_ns"])
        for kernel_event in self._kernel_events:
            delta = abs(captured - int(kernel_event["captured_monotonic_ns"]))
            if delta <= self.correlation_window_ns:
                self._record_correlation(observation, kernel_event, delta)

    def _correlate_kernel(self, kernel_event: dict[str, Any]) -> None:
        captured = int(kernel_event["captured_monotonic_ns"])
        for observation in self._python_observations:
            delta = abs(captured - int(observation["captured_monotonic_ns"]))
            if delta <= self.correlation_window_ns:
                self._record_correlation(observation, kernel_event, delta)

    def _record_correlation(
        self,
        observation: dict[str, Any],
        kernel_event: dict[str, Any],
        delta_ns: int,
    ) -> None:
        correlation_ref = (
            f"correlation:{observation['observation_ref']}:"
            f"{kernel_event['event_ref']}"
        )
        if any(
            item["correlation_ref"] == correlation_ref
            for item in self._correlations
        ):
            return
        self._correlations.append({
            "correlation_ref": correlation_ref,
            "observation_ref": observation["observation_ref"],
            "component_ref": observation["component_ref"],
            "execution_ref": observation["execution_ref"],
            "kernel_event_ref": kernel_event["event_ref"],
            "process_ref": kernel_event.get("process_ref"),
            "pid": kernel_event.get("pid"),
            "temporal_delta_ns": delta_ns,
            "relation": "temporal_candidate",
        })

    @staticmethod
    def _trim_seen(seen: set[str], retained: set[str]) -> None:
        seen.intersection_update(retained)

    def _correlation_cell(self) -> CellState:
        observed_at = _utc_now()
        return CellState(
            cell_id=self.CELL_ID,
            component_id=self.COMPONENT_ID,
            activity_type="component.correlation",
            observed_at=observed_at,
            activity={
                "correlation_count": len(self._correlations),
                "correlations": tuple(self._correlations),
                "correlation_window_ns": self.correlation_window_ns,
                "relation_semantics": "temporal_candidate_not_process_identity",
            },
            load={},
            capabilities=("component.execution.correlate",),
            freshness={"status": "fresh", "observed_at": observed_at},
            provenance={"source_ref": "event-bus:component-and-kernel-observations"},
            source_class="correlation",
        )


def _utc_now() -> str:
    from datetime import UTC, datetime

    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


component = ComponentCorrelation()
