from __future__ import annotations

import asyncio
import json
import math
import time
from collections import deque
from collections.abc import AsyncGenerator, Iterable
from typing import Any, Final

from contracts.cell import CellState
from contracts.component import Component
from contracts.event import Event, EventType


class ComponentCorrelationCapacityError(RuntimeError):
    """Raised instead of silently evicting retained correlation data."""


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
        if not math.isfinite(correlation_window_seconds) or correlation_window_seconds <= 0:
            raise ValueError("correlation_window_seconds must be finite and positive")
        if isinstance(max_history, bool) or not isinstance(max_history, int) or max_history <= 0:
            raise ValueError("max_history must be a positive integer")
        self.correlation_window_ns = int(correlation_window_seconds * 1_000_000_000)
        self.max_history = max_history
        self._python_observations: deque[dict[str, Any]] = deque()
        self._kernel_events: deque[dict[str, Any]] = deque()
        self._correlations: deque[dict[str, Any]] = deque()
        self._acknowledged_correlations: set[str] = set()
        self._seen_observations: set[str] = set()
        self._seen_kernel_events: set[str] = set()

    async def tick(self) -> AsyncGenerator[Event, Any]:
        # Keep the component inbox alive without producing autonomous events.
        if False:
            yield Event(EventType.TICK, source=self.name)
        await asyncio.Event().wait()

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
        if kind == "component.correlation.selection.request":
            limit = payload.get("limit", 100)
            pending_only = payload.get("pending_only", True)
            after_ref = payload.get("after_ref")
            order = payload.get("order", "newest")
            max_bytes = payload.get("max_bytes", 1_048_576)
            since_monotonic_ns = payload.get("since_monotonic_ns")
            period_seconds = payload.get("period_seconds")
            if isinstance(limit, bool) or not isinstance(limit, int) or not 0 <= limit <= self.max_history:
                return {"ok": False, "error": "invalid_limit"}
            if not isinstance(pending_only, bool):
                return {"ok": False, "error": "invalid_pending_only"}
            if after_ref is not None and not isinstance(after_ref, str):
                return {"ok": False, "error": "invalid_after_ref"}
            if order not in {"oldest", "newest"}:
                return {"ok": False, "error": "invalid_order"}
            if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
                return {"ok": False, "error": "invalid_max_bytes"}
            if since_monotonic_ns is not None and (
                isinstance(since_monotonic_ns, bool)
                or not isinstance(since_monotonic_ns, int)
                or since_monotonic_ns < 0
            ):
                return {"ok": False, "error": "invalid_since_monotonic_ns"}
            if period_seconds is not None and (
                isinstance(period_seconds, bool)
                or not isinstance(period_seconds, (int, float))
                or not math.isfinite(float(period_seconds))
                or period_seconds <= 0
            ):
                return {"ok": False, "error": "invalid_period_seconds"}
            records = self.select_correlations(
                limit=limit,
                pending_only=pending_only,
                after_ref=after_ref,
                order=order,
                since_monotonic_ns=since_monotonic_ns,
                period_seconds=period_seconds,
                max_bytes=max_bytes,
            )
            if isinstance(records, dict):
                return {"ok": False, **records}
            return {
                "ok": True,
                "correlations": records,
                "selected_count": len(records),
                "pending_count": len(self._correlations) - len(self._acknowledged_correlations),
            }
        if kind == "component.correlation.acknowledge":
            refs = payload.get("correlation_refs", ())
            if not isinstance(refs, (list, tuple)) or any(not isinstance(ref, str) for ref in refs):
                return {"ok": False, "error": "invalid_correlation_refs"}
            return {"ok": True, "acknowledged_count": self.acknowledge_correlations(refs), "pending_count": len(self._correlations) - len(self._acknowledged_correlations)}
        if kind == "component.correlation.release":
            correlation_refs = payload.get("correlation_refs", ())
            python_refs = payload.get("python_observation_refs", ())
            kernel_refs = payload.get("kernel_event_refs", ())
            if any(
                not isinstance(refs, (list, tuple))
                or any(not isinstance(ref, str) or not ref for ref in refs)
                or len(set(refs)) != len(refs)
                for refs in (correlation_refs, python_refs, kernel_refs)
            ):
                return {"ok": False, "error": "invalid_release_refs"}
            if not (correlation_refs or python_refs or kernel_refs):
                return {"ok": False, "error": "empty_release_request"}

            retained_correlations = {
                str(item["correlation_ref"]): item for item in self._correlations
            }
            retained_python = {
                str(item["observation_ref"]) for item in self._python_observations
            }
            retained_kernel = {
                str(item["event_ref"]) for item in self._kernel_events
            }
            requested_correlations = set(correlation_refs)
            requested_python = set(python_refs)
            requested_kernel = set(kernel_refs)

            if not requested_correlations.issubset(retained_correlations):
                return {"ok": False, "error": "unknown_correlation_ref"}
            if not requested_correlations.issubset(self._acknowledged_correlations):
                return {"ok": False, "error": "correlation_not_acknowledged"}
            if not requested_python.issubset(retained_python):
                return {"ok": False, "error": "unknown_python_observation_ref"}
            if not requested_kernel.issubset(retained_kernel):
                return {"ok": False, "error": "unknown_kernel_event_ref"}

            dependent_correlations = {
                str(item["correlation_ref"])
                for item in self._correlations
                if (
                    item["observation_ref"] in requested_python
                    or item["kernel_event_ref"] in requested_kernel
                )
            }
            if not dependent_correlations.issubset(self._acknowledged_correlations):
                return {"ok": False, "error": "source_has_unacknowledged_correlations"}

            if requested_correlations:
                self._correlations = deque(
                    item for item in self._correlations
                    if str(item["correlation_ref"]) not in requested_correlations
                )
                self._acknowledged_correlations.difference_update(
                    requested_correlations
                )
            if requested_python:
                self._python_observations = deque(
                    item for item in self._python_observations
                    if str(item["observation_ref"]) not in requested_python
                )
                self._seen_observations.difference_update(requested_python)
            if requested_kernel:
                self._kernel_events = deque(
                    item for item in self._kernel_events
                    if str(item["event_ref"]) not in requested_kernel
                )
                self._seen_kernel_events.difference_update(requested_kernel)
            return {
                "ok": True,
                "released_correlations": len(requested_correlations),
                "released_python_observations": len(requested_python),
                "released_kernel_events": len(requested_kernel),
                "pending_count": len(self._correlations) - len(self._acknowledged_correlations),
            }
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
        now_ns = time.monotonic_ns()
        prepared: list[dict[str, Any]] = []
        batch_refs: set[str] = set()
        for item in observations:
            if not isinstance(item, dict):
                continue
            observation_ref = item.get("observation_ref")
            if (
                not isinstance(observation_ref, str)
                or observation_ref in self._seen_observations
                or observation_ref in batch_refs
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
                if isinstance(observed_at_ns, int) and not isinstance(observed_at_ns, bool)
                else now_ns
            )
            prepared.append(record)
            batch_refs.add(observation_ref)

        if len(self._python_observations) + len(prepared) > self.max_history:
            raise ComponentCorrelationCapacityError("Python observation store is full")
        new_correlation_refs = self._new_correlation_refs(
            prepared,
            self._kernel_events,
        )
        if len(self._correlations) + len(new_correlation_refs) > self.max_history:
            raise ComponentCorrelationCapacityError("correlation result store is full")

        for record in prepared:
            self._python_observations.append(record)
            self._seen_observations.add(str(record["observation_ref"]))
        for record in prepared:
            self._correlate_python(record)
        retained_refs = {
            str(item.get("observation_ref"))
            for item in self._python_observations
        }
        self._trim_seen(self._seen_observations, retained_refs)
        return len(prepared)

    def _accept_kernel_events(self, events: Any) -> int:
        if not isinstance(events, (list, tuple)):
            return 0
        now_ns = time.monotonic_ns()
        prepared: list[dict[str, Any]] = []
        batch_refs: set[str] = set()
        for item in events:
            if not isinstance(item, dict):
                continue
            activity = item.get("activity")
            record = dict(activity) if isinstance(activity, dict) else dict(item)
            if isinstance(activity, dict):
                record["cell_id"] = item.get("cell_id")
                record["observed_at"] = item.get("observed_at")
            event_ref = record.get("event_ref")
            if (
                not isinstance(event_ref, str)
                or event_ref in self._seen_kernel_events
                or event_ref in batch_refs
            ):
                continue
            captured_monotonic_ns = record.get("captured_monotonic_ns")
            record["captured_monotonic_ns"] = (
                captured_monotonic_ns
                if isinstance(captured_monotonic_ns, int)
                and not isinstance(captured_monotonic_ns, bool)
                and captured_monotonic_ns >= 0
                else now_ns
            )
            prepared.append(record)
            batch_refs.add(event_ref)

        if len(self._kernel_events) + len(prepared) > self.max_history:
            raise ComponentCorrelationCapacityError("kernel event store is full")
        new_correlation_refs = self._new_correlation_refs(
            self._python_observations,
            prepared,
        )
        if len(self._correlations) + len(new_correlation_refs) > self.max_history:
            raise ComponentCorrelationCapacityError("correlation result store is full")

        for record in prepared:
            self._kernel_events.append(record)
            self._seen_kernel_events.add(str(record["event_ref"]))
        for record in prepared:
            self._correlate_kernel(record)
        retained_refs = {
            str(item.get("event_ref"))
            for item in self._kernel_events
        }
        self._trim_seen(self._seen_kernel_events, retained_refs)
        return len(prepared)

    def select_correlations(
        self,
        *,
        limit: int = 100,
        pending_only: bool = True,
        after_ref: str | None = None,
        order: str = "newest",
        since_monotonic_ns: int | None = None,
        period_seconds: float | None = None,
        max_bytes: int = 1_048_576,
    ) -> tuple[dict[str, Any], ...] | dict[str, Any]:
        """Select retained correlation records without consuming them."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 0 <= limit <= self.max_history:
            raise ValueError("limit must be between 0 and max_history")
        if order not in {"oldest", "newest"}:
            raise ValueError("order must be 'oldest' or 'newest'")
        if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")
        if limit == 0:
            return ()
        items = tuple(self._correlations)
        if order == "newest":
            items = tuple(reversed(items))
        if after_ref is not None and not any(
            str(item["correlation_ref"]) == after_ref for item in items
        ):
            return ()
        now_ns = time.monotonic_ns()
        cutoff_ns = (
            now_ns - int(period_seconds * 1_000_000_000)
            if period_seconds is not None else None
        )
        selected: list[dict[str, Any]] = []
        after_reached = after_ref is None
        for item in items:
            ref = str(item["correlation_ref"])
            if not after_reached:
                if ref == after_ref:
                    after_reached = True
                continue
            captured_ns = int(item["created_monotonic_ns"])
            if since_monotonic_ns is not None and captured_ns < since_monotonic_ns:
                continue
            if cutoff_ns is not None and captured_ns < cutoff_ns:
                continue
            if pending_only and ref in self._acknowledged_correlations:
                continue
            candidate = [*selected, dict(item)]
            size = len(json.dumps(candidate, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
            if size > max_bytes:
                if not selected:
                    return {
                        "error": "correlation_exceeds_selection_byte_budget",
                        "max_bytes": max_bytes,
                    }
                break
            selected.append(dict(item))
            if len(selected) >= limit:
                break
        return tuple(selected)

    def acknowledge_correlations(self, correlation_refs: tuple[str, ...] | list[str]) -> int:
        """Acknowledge transmitted results without deleting retained data."""
        retained = {str(item["correlation_ref"]) for item in self._correlations}
        accepted = {ref for ref in correlation_refs if ref in retained}
        before = len(self._acknowledged_correlations)
        self._acknowledged_correlations.update(accepted)
        return len(self._acknowledged_correlations) - before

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

    def _new_correlation_refs(
        self,
        python_records: Iterable[dict[str, Any]],
        kernel_records: Iterable[dict[str, Any]],
    ) -> set[str]:
        existing_refs = {
            str(item["correlation_ref"]) for item in self._correlations
        }
        new_refs: set[str] = set()
        for observation in python_records:
            captured = int(observation["captured_monotonic_ns"])
            for kernel_event in kernel_records:
                delta = abs(
                    captured - int(kernel_event["captured_monotonic_ns"])
                )
                if delta <= self.correlation_window_ns:
                    ref = self._correlation_ref(observation, kernel_event)
                    if ref not in existing_refs:
                        new_refs.add(ref)
        return new_refs

    @staticmethod
    def _correlation_ref(
        observation: dict[str, Any],
        kernel_event: dict[str, Any],
    ) -> str:
        return (
            f"correlation:{observation['observation_ref']}:"
            f"{kernel_event['event_ref']}"
        )

    def _record_correlation(
        self,
        observation: dict[str, Any],
        kernel_event: dict[str, Any],
        delta_ns: int,
    ) -> None:
        correlation_ref = self._correlation_ref(observation, kernel_event)
        if any(
            item["correlation_ref"] == correlation_ref
            for item in self._correlations
        ):
            return
        if len(self._correlations) >= self.max_history:
            raise ComponentCorrelationCapacityError("correlation result store is full")
        self._correlations.append({
            "correlation_ref": correlation_ref,
            "observation_ref": observation["observation_ref"],
            "component_ref": observation["component_ref"],
            "execution_ref": observation["execution_ref"],
            "kernel_event_ref": kernel_event["event_ref"],
            "process_ref": kernel_event.get("process_ref"),
            "pid": kernel_event.get("pid"),
            "temporal_delta_ns": delta_ns,
            "created_monotonic_ns": time.monotonic_ns(),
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
