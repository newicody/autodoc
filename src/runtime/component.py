from __future__ import annotations

import asyncio
import inspect
import json
import logging
import time
from contextlib import suppress
from dataclasses import replace
from typing import TYPE_CHECKING, Any

from contracts.component import Component
from contracts.event import CellMessageResponse, Event, EventType, Request
from contracts.execution import execution_scope, observed_function
from contracts.lifecycle import ComponentState
from runtime.component_proxy_base import ComponentProxyBase

_LOG = logging.getLogger(__name__)


if TYPE_CHECKING:
    from kernel.scheduler import Scheduler


class ComponentProxy(ComponentProxyBase):
    """Isolation minimale autour d'un Component réel.

    Le proxy est la seule surface visible par le kernel : il démarre le
    composant, intercepte les Events, ajoute un canal de réponse, fournit le
    contexte et répond aux demandes cellulaires ciblées avec ce contexte.
    """

    def __init__(
        self,
        real: Component,
        scheduler: Scheduler,
        *,
        execution_observation_destination: str | None = None,
        publish_observations_on_completion: bool = False,
        completion_batch_limit: int = 100,
        completion_batch_max_bytes: int = 1_048_576,
    ) -> None:
        if not isinstance(publish_observations_on_completion, bool):
            raise TypeError("publish_observations_on_completion must be a boolean")
        if publish_observations_on_completion and (
            not isinstance(execution_observation_destination, str)
            or not execution_observation_destination
        ):
            raise ValueError("an execution_observation_destination is required for completion publication")
        if isinstance(completion_batch_limit, bool) or not isinstance(completion_batch_limit, int) or not 1 <= completion_batch_limit <= 1000:
            raise ValueError("completion_batch_limit must be between 1 and 1000")
        if isinstance(completion_batch_max_bytes, bool) or not isinstance(completion_batch_max_bytes, int) or completion_batch_max_bytes < 1:
            raise ValueError("completion_batch_max_bytes must be positive")
        super().__init__(real, scheduler)
        self._execution_observation_destination = execution_observation_destination
        self._publish_observations_on_completion = publish_observations_on_completion
        self._completion_batch_limit = completion_batch_limit
        self._completion_batch_max_bytes = completion_batch_max_bytes
        self._last_observation_transmission_error: str | None = None

    async def start(self) -> None:
        if self._started:
            return

        self._start_cell_inbox()
        self._started = True
        self.state = ComponentState.LOADED
        await self.emit_event(Event(EventType.LOAD, source=self.name))

        try:
            with execution_scope(
                self._execution_recorder,
                component_ref=self.name,
                function_ref=f"{type(self._real).__qualname__}.initialize",
            ):
                await observed_function(self._real.initialize)()
        except Exception as exc:  # noqa: BLE001 - isolate component lifecycle and inbox failures
            # Dependency checks belong to the component. A failed component
            # stays queryable through its cellular inbox, but cannot execute;
            # its failure must not abort the canonical Scheduler or siblings.
            self.last_error = exc
            self.state = ComponentState.ERROR
            await self.emit_event(
                Event(
                    EventType.ERROR,
                    source=self.name,
                    payload={
                        "phase": "initialize",
                        "error": repr(exc),
                        "class": type(exc).__name__,
                    },
                    priority=-100,
                )
            )
            return

        self._tick_task = asyncio.create_task(
            self._tick_loop(),
            name=f"component:{self.name}",
        )

        self.state = ComponentState.STARTED
        await self.emit_event(Event(EventType.START, source=self.name))

    async def stop(self) -> None:
        if self._stopped:
            return

        if self.state != ComponentState.ERROR:
            self.state = ComponentState.STOPPING

        if self._tick_task is not None and not self._tick_task.done():
            self._tick_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._tick_task

        await self._emit_stop_once()

    async def _tick_loop(self) -> None:
        try:
            self.state = ComponentState.RUNNING
            with execution_scope(
                self._execution_recorder,
                component_ref=self.name,
                function_ref=f"{type(self._real).__qualname__}.tick",
            ):
                generator = observed_function(self._real.tick)()
            event = await generator.__anext__()
    
            while True:
                result = await self._dispatch_event(event)
                event = await generator.asend(result)
        except StopAsyncIteration:
            if (
                self._publish_observations_on_completion
                and self._execution_observation_destination is not None
            ):
                try:
                    await self.transmit_execution_observations(
                        self._execution_observation_destination,
                        limit=self._completion_batch_limit,
                        max_bytes=self._completion_batch_max_bytes,
                    )
                    self._last_observation_transmission_error = None
                except Exception as exc:  # noqa: BLE001 - failed transmission retains pending observations
                    self._last_observation_transmission_error = (
                        f"{type(exc).__name__}: {exc}"
                    )
            await self._emit_stop_once()
        except asyncio.CancelledError:
            await self._emit_stop_once()
            raise
        except Exception as exc:  # noqa: BLE001 - component boundary records failures and performs controlled shutdown
            self.last_error = exc
            self.state = ComponentState.ERROR
            await self.emit_event(
                Event(
                    EventType.ERROR,
                    source=self.name,
                    payload={"error": repr(exc), "class": exc.__class__.__name__},
                    priority=-100,
                )
            )
            await self._emit_stop_once()

    async def _dispatch_event(self, event: Event) -> Any:
        outbound_source = event.source or self.name
        correlation_id = event.correlation_id or event.id
        if (
            event.type is EventType.CELL_MESSAGE
            and event.dest not in self.scheduler.registry.all()
        ):
            # Broadcasts and observer sinks are notifications, not RPC calls:
            # no single recipient can own a correlated reply.
            outbound = replace(
                event,
                source=outbound_source,
                correlation_id=correlation_id,
                request=None,
            )
            started_ns = time.monotonic_ns()
            self._dispatches_started += 1
            self._dispatches_in_flight += 1
            try:
                await self.emit_event(outbound)
                self._dispatches_succeeded += 1
                return None
            except asyncio.CancelledError:
                self._dispatches_cancelled += 1
                raise
            except BaseException:
                self._dispatches_failed += 1
                raise
            finally:
                duration_ns = max(0, time.monotonic_ns() - started_ns)
                self._dispatches_in_flight = max(0, self._dispatches_in_flight - 1)
                self._total_dispatch_duration_ns += duration_ns
                self._last_dispatch_duration_ns = duration_ns
                self._max_dispatch_duration_ns = max(
                    self._max_dispatch_duration_ns,
                    duration_ns,
                )

        loop = asyncio.get_running_loop()
        future: asyncio.Future[Any] = loop.create_future()
        timeout = event.request.timeout if event.request else 5.0
        request = Request(reply=future, timeout=timeout)
        outbound = replace(
            event,
            source=outbound_source,
            correlation_id=correlation_id,
            request=request,
        )
        started_ns = time.monotonic_ns()
        self._dispatches_started += 1
        self._dispatches_in_flight += 1
        dispatch_error: BaseException | None = None
        try:
            await self.emit_event(outbound)
            result = await asyncio.wait_for(future, timeout=timeout)
            if isinstance(result, Event) and result.type is EventType.CELL_MESSAGE:
                result = self.decode_cell_message(result)
            self._dispatches_succeeded += 1
            return result
        except asyncio.CancelledError as exc:
            dispatch_error = exc
            self._dispatches_cancelled += 1
            raise
        except BaseException as exc:
            dispatch_error = exc
            self._dispatches_failed += 1
            raise
        finally:
            if not future.done():
                future.cancel()
            try:
                self.scheduler.event_bus.cancel_data_delivery(
                    outbound,
                    consumer_id=outbound.dest,
                )
            except Exception as cleanup_error:
                if dispatch_error is None:
                    raise
                dispatch_error.add_note(
                    f"pending request memfd cleanup also failed: {cleanup_error!r}"
                )
            duration_ns = max(0, time.monotonic_ns() - started_ns)
            self._dispatches_in_flight = max(0, self._dispatches_in_flight - 1)
            self._total_dispatch_duration_ns += duration_ns
            self._last_dispatch_duration_ns = duration_ns
            self._max_dispatch_duration_ns = max(
                self._max_dispatch_duration_ns,
                duration_ns,
            )

    async def _cell_message_loop(self) -> None:
        queue = self._cell_message_queue
        if queue is None:
            return
        while True:
            event = await queue.get()
            try:
                if event.type is not EventType.CELL_MESSAGE:
                    continue
                try:
                    event = self.decode_cell_message(event)
                except (TypeError, ValueError, KeyError, RuntimeError) as exc:
                    if event.request is not None and event.request.reply is not None:
                        try:
                            await self.reply_to(
                                event,
                                payload={
                                    "ok": False,
                                    "error": "invalid_cell_message_data",
                                    "detail": str(exc),
                                },
                            )
                        except (RuntimeError, ValueError):
                            pass
                    continue

                # Context queries reuse the component's established context()
                # surface. Other addressed or broadcast messages are offered to
                # the component itself; no second bus or message schema is added.
                payload: Any
                if (
                    event.dest == self.name
                    and event.request is not None
                    and event.request.reply is not None
                    and isinstance(event.payload, dict)
                    and event.payload.get("kind") == "component.context.request"
                ):
                    try:
                        payload = {"ok": True, "context": await self.context()}
                    except Exception as exc:  # noqa: BLE001 - report component context failures to the requester
                        payload = {
                            "ok": False,
                            "error": "component_context_failed",
                            "error_type": type(exc).__name__,
                        }
                elif (
                    event.dest in {"*", "all", "broadcast"}
                    and isinstance(event.payload, dict)
                    and event.payload.get("kind") == "component.correlation.selection.request"
                ):
                    await self._answer_broadcast_component_correlation_request(event)
                    continue
                elif (
                    event.dest in {"*", "all", "broadcast"}
                    and isinstance(event.payload, dict)
                    and event.payload.get("kind") == "python.execution.observations.request"
                ):
                    try:
                        await self._answer_broadcast_execution_observation_request(event)
                    except (TypeError, ValueError) as exc:
                        response = Event(
                            type=EventType.CELL_MESSAGE,
                            source=self.name,
                            dest=event.source,
                            payload={
                                "kind": "python.execution.observations.selection",
                                "collection_id": event.correlation_id,
                                "component_ref": self.name,
                                "ok": False,
                                "error": "invalid_observation_selection",
                                "detail": str(exc),
                            },
                            correlation_id=event.correlation_id,
                            metadata={"in_reply_to": event.id},
                        )
                        await self.emit_event(response)
                    continue
                elif (
                    event.dest == self.name
                    and event.request is not None
                    and event.request.reply is not None
                    and isinstance(event.payload, dict)
                    and event.payload.get("kind") == "python.execution.observations.request"
                ):
                    try:
                        limit = event.payload.get("limit", 100)
                        pending_only = event.payload.get("pending_only", True)
                        after_ref = event.payload.get("after_ref")
                        order = event.payload.get("order", "oldest")
                        max_bytes = event.payload.get("max_bytes", 1_048_576)
                        since_monotonic_ns = event.payload.get("since_monotonic_ns")
                        period_seconds = event.payload.get("period_seconds")
                        if not isinstance(limit, int) or isinstance(limit, bool) or not 0 <= limit <= 4096:
                            raise ValueError("limit must be between 0 and 4096")
                        if not isinstance(pending_only, bool):
                            raise TypeError("pending_only must be a boolean")
                        if after_ref is not None and not isinstance(after_ref, str):
                            raise ValueError("after_ref must be a string or None")
                        if order not in {"oldest", "newest"}:
                            raise ValueError("order must be 'oldest' or 'newest'")
                        if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
                            raise ValueError("max_bytes must be a positive integer")
                        if since_monotonic_ns is not None and (
                            isinstance(since_monotonic_ns, bool)
                            or not isinstance(since_monotonic_ns, int)
                            or since_monotonic_ns < 0
                        ):
                            raise ValueError("since_monotonic_ns must be a non-negative integer or None")
                        if period_seconds is not None and (
                            isinstance(period_seconds, bool)
                            or not isinstance(period_seconds, (int, float))
                            or period_seconds <= 0
                        ):
                            raise ValueError("period_seconds must be positive or None")
                        observations = self._execution_recorder.select(
                            limit=limit,
                            pending_only=pending_only,
                            after_ref=after_ref,
                            order=order,
                            since_monotonic_ns=since_monotonic_ns,
                            period_seconds=period_seconds,
                        )
                        records: list[dict[str, Any]] = []
                        pending_count = self._execution_recorder.pending_count

                        def build_payload(
                            candidate_records: list[dict[str, Any]],
                            *,
                            pending_count_value: int,
                        ) -> dict[str, Any]:
                            payload: dict[str, Any] = {
                                "ok": True,
                                "kind": "python.execution.observations.selection",
                                "observations": tuple(candidate_records),
                                "selected_count": len(candidate_records),
                                "pending_count": pending_count_value,
                                "selected_bytes": 0,
                            }
                            while True:
                                payload_size = len(
                                    json.dumps(
                                        payload,
                                        ensure_ascii=False,
                                        separators=(",", ":"),
                                    ).encode("utf-8")
                                )
                                if payload["selected_bytes"] == payload_size:
                                    return payload
                                payload["selected_bytes"] = payload_size

                        payload = build_payload(
                            records,
                            pending_count_value=pending_count,
                        )
                        for item in observations:
                            record = {
                                "observation_ref": item.observation_ref,
                                "kind": item.kind,
                                "component_ref": item.component_ref,
                                "execution_ref": item.execution_ref,
                                "parent_execution_ref": item.parent_execution_ref,
                                "function_ref": item.function_ref,
                                "object_ref": item.object_ref,
                                "attribute": item.attribute,
                                "outcome": item.outcome,
                                "duration_ns": item.duration_ns,
                                "observed_at_ns": item.observed_at_ns,
                            }
                            candidate_records = [*records, record]
                            candidate_payload = build_payload(
                                candidate_records,
                                pending_count_value=pending_count,
                            )
                            if candidate_payload["selected_bytes"] > max_bytes:
                                if not records:
                                    raise ValueError("one observation exceeds max_bytes")
                                break
                            records.append(record)
                            payload = candidate_payload
                    except (TypeError, ValueError) as exc:
                        payload = {"ok": False, "error": "invalid_observation_selection", "detail": str(exc)}
                elif (
                    event.dest == self.name
                    and event.request is not None
                    and event.request.reply is not None
                    and isinstance(event.payload, dict)
                    and event.payload.get("kind") == "python.execution.observations.acknowledge"
                ):
                    refs = event.payload.get("observation_refs", ())
                    if not isinstance(refs, (list, tuple)) or any(not isinstance(ref, str) for ref in refs):
                        payload = {"ok": False, "error": "invalid_observation_refs"}
                    else:
                        acknowledged = self._execution_recorder.acknowledge(refs)
                        payload = {
                            "ok": True,
                            "acknowledged_count": acknowledged,
                            "pending_count": self._execution_recorder.pending_count,
                        }
                else:
                    handler = getattr(self._real, "on_cell_message", None)
                    if not callable(handler):
                        if event.request is None or event.request.reply is None:
                            continue
                        payload = {"ok": True, "handled": False}
                    else:
                        try:
                            with execution_scope(
                                self._execution_recorder,
                                component_ref=self.name,
                                function_ref=f"{type(self._real).__qualname__}.on_cell_message",
                            ):
                                payload = observed_function(handler)(event)
                                if inspect.isawaitable(payload):
                                    payload = await payload
                        except Exception as exc:  # noqa: BLE001 - isolate handler failures from the inbox loop
                            message = event.payload
                            message_kind = (
                                message.get("kind")
                                if isinstance(message, dict)
                                else None
                            )
                            operation = (
                                message.get("operation")
                                if isinstance(message, dict)
                                else None
                            )
                            _LOG.exception(
                                "Échec du traitement cellulaire "
                                "component=%s source=%s kind=%s operation=%s "
                                "correlation_id=%s",
                                self.name,
                                event.source,
                                message_kind,
                                operation,
                                event.correlation_id,
                            )
                            payload = {
                                "ok": False,
                                "error": "component_cell_message_failed",
                                "error_type": type(exc).__name__,
                            }

                if event.request is not None and event.request.reply is not None:
                    response_data_handles: tuple[Any, ...] = ()
                    if isinstance(payload, CellMessageResponse):
                        response_data_handles = payload.data_handles
                        payload = dict(payload.payload)
                    try:
                        reply_handles = await self.reply_to(
                            event,
                            payload=payload,
                            data_handles=response_data_handles,
                        )
                    except (RuntimeError, ValueError):
                        # The requester may have timed out or cancelled its Future.
                        for handle in response_data_handles:
                            try:
                                self.release_data_block(handle.handle_id)
                            except KeyError:
                                pass
                    else:
                        # The inbox owns this internally generated reply; no caller
                        # receives its handles, so release them after Scheduler.emit()
                        # has duplicated the descriptors for delivery.
                        for handle in reply_handles:
                            self.release_data_block(handle.handle_id)
            finally:
                queue.task_done()

    async def _answer_broadcast_component_correlation_request(
        self,
        event: Event,
    ) -> None:
        """Return a bounded correlation selection to a broadcast requester."""
        response_payload: dict[str, Any] = {
            "kind": "component.correlation.selection",
            "collection_id": event.correlation_id,
            "component_ref": self.name,
        }
        try:
            if not isinstance(event.correlation_id, str) or not event.correlation_id:
                raise ValueError("broadcast correlation requests require a correlation_id")
            handler = getattr(self._real, "on_cell_message", None)
            if not callable(handler):
                raise TypeError("component does not expose cellular message handling")
            with execution_scope(
                self._execution_recorder,
                component_ref=self.name,
                function_ref=f"{type(self._real).__qualname__}.on_cell_message",
            ):
                result = observed_function(handler)(event)
                if inspect.isawaitable(result):
                    result = await result
            if not isinstance(result, dict):
                raise TypeError("correlation selection handler must return a mapping")
            response_payload.update(result)
            response_payload["correlations"] = list(result.get("correlations", ()))
            max_bytes = event.payload.get("max_bytes", 1_048_576)
            if (
                isinstance(max_bytes, bool)
                or not isinstance(max_bytes, int)
                or max_bytes < 1
            ):
                raise ValueError("max_bytes must be a positive integer")
            selected_bytes = len(
                json.dumps(
                    response_payload,
                    ensure_ascii=False,
                    separators=(",", ":"),
                ).encode("utf-8")
            )
            if selected_bytes > max_bytes:
                response_payload.update({
                    "ok": False,
                    "error": "correlation_selection_exceeds_transmission_byte_budget",
                    "correlations": [],
                    "selected_count": 0,
                    "selected_bytes": 0,
                })
            else:
                response_payload["selected_bytes"] = selected_bytes
        except Exception as exc:  # noqa: BLE001 - return a correlated component-level failure
            response_payload.update({
                "ok": False,
                "error": "correlation_selection_failed",
                "error_type": type(exc).__name__,
                "detail": str(exc),
            })
        response = Event(
            type=EventType.CELL_MESSAGE,
            source=self.name,
            dest=event.source,
            payload=response_payload,
            correlation_id=event.correlation_id,
            metadata={"in_reply_to": event.id},
        )
        await self.emit_event(response)

    async def _answer_broadcast_execution_observation_request(
        self,
        event: Event,
    ) -> None:
        """Return this component's selected observations as an individual cell message."""
        if not isinstance(event.correlation_id, str) or not event.correlation_id:
            raise ValueError("broadcast observation requests require a correlation_id")
        if not isinstance(event.payload, dict):
            raise TypeError("broadcast observation request payload must be a mapping")

        request_payload = event.payload
        limit = request_payload.get("limit", 100)
        pending_only = request_payload.get("pending_only", True)
        after_ref = request_payload.get("after_ref")
        order = request_payload.get("order", "oldest")
        max_bytes = request_payload.get("max_bytes", 1_048_576)
        since_monotonic_ns = request_payload.get("since_monotonic_ns")
        period_seconds = request_payload.get("period_seconds")
        if not isinstance(limit, int) or isinstance(limit, bool) or not 0 <= limit <= 4096:
            raise ValueError("limit must be between 0 and 4096")
        if not isinstance(pending_only, bool):
            raise TypeError("pending_only must be a boolean")
        if after_ref is not None and not isinstance(after_ref, str):
            raise ValueError("after_ref must be a string or None")
        if order not in {"oldest", "newest"}:
            raise ValueError("order must be 'oldest' or 'newest'")
        if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")
        if since_monotonic_ns is not None and (
            isinstance(since_monotonic_ns, bool)
            or not isinstance(since_monotonic_ns, int)
            or since_monotonic_ns < 0
        ):
            raise ValueError("since_monotonic_ns must be a non-negative integer or None")
        if period_seconds is not None and (
            isinstance(period_seconds, bool)
            or not isinstance(period_seconds, (int, float))
            or period_seconds <= 0
        ):
            raise ValueError("period_seconds must be positive or None")

        selected = self._execution_recorder.select(
            limit=limit,
            pending_only=pending_only,
            after_ref=after_ref,
            order=order,
            since_monotonic_ns=since_monotonic_ns,
            period_seconds=period_seconds,
        )
        records: list[dict[str, Any]] = []
        selected_refs: list[str] = []
        candidate: dict[str, Any] = {
            "kind": "python.execution.observations.selection",
            "observation_refs": [],
            "observations": [],
        }
        for item in selected:
            record = {
                "observation_ref": item.observation_ref,
                "kind": item.kind,
                "component_ref": item.component_ref,
                "execution_ref": item.execution_ref,
                "parent_execution_ref": item.parent_execution_ref,
                "function_ref": item.function_ref,
                "object_ref": item.object_ref,
                "attribute": item.attribute,
                "outcome": item.outcome,
                "duration_ns": item.duration_ns,
                "observed_at_ns": item.observed_at_ns,
            }
            candidate = {
                "kind": "python.execution.observations.selection",
                "observation_refs": [*selected_refs, item.observation_ref],
                "observations": [*records, record],
            }
            candidate_size = len(
                json.dumps(candidate, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            )
            if candidate_size > max_bytes:
                if not records:
                    candidate = {
                        "kind": "python.execution.observations.selection",
                        "ok": False,
                        "error": "observation_exceeds_transmission_budget",
                        "max_bytes": max_bytes,
                    }
                    records.clear()
                    selected_refs.clear()
                    break
                break
            records.append(record)
            selected_refs.append(item.observation_ref)

        response_payload: dict[str, Any] = {
            "kind": "python.execution.observations.selection",
            "collection_id": event.correlation_id,
            "component_ref": self.name,
            "ok": True,
            "observation_refs": tuple(selected_refs),
            "observations": tuple(records),
            "selected_count": len(records),
            "pending_count": self._execution_recorder.pending_count,
        }
        if not records and selected:
            response_payload.update(candidate)
        response_payload["selected_bytes"] = len(
            json.dumps(
                {
                    "kind": "python.execution.observations.selection",
                    "observation_refs": response_payload["observation_refs"],
                    "observations": response_payload["observations"],
                },
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")
        )
        response = Event(
            type=EventType.CELL_MESSAGE,
            source=self.name,
            dest=event.source,
            payload=response_payload,
            correlation_id=event.correlation_id,
            metadata={"in_reply_to": event.id},
        )
        await self.emit_event(response)

    async def _emit_stop_once(self) -> None:
        if not self._stopped:
            self._stopped = True
            if self.state != ComponentState.ERROR:
                self.state = ComponentState.STOPPED
            await self._stop_cell_inbox()
            try:
                with execution_scope(
                    self._execution_recorder,
                    component_ref=self.name,
                    function_ref=f"{type(self._real).__qualname__}.finalize",
                ):
                    await observed_function(self._real.finalize)()
            except Exception as exc:  # noqa: BLE001 - isolate component cleanup
                self.last_error = exc
                self.state = ComponentState.ERROR
            try:
                self.release_all_data_blocks()
            except Exception as exc:  # noqa: BLE001 - report resource cleanup failures
                self.last_error = exc
                self.state = ComponentState.ERROR
            await self.emit_event(Event(EventType.STOP, source=self.name))

    async def transmit_execution_observations(
        self,
        destination: str,
        *,
        limit: int = 100,
        max_bytes: int = 1_048_576,
        timeout: float = 5.0,
    ) -> dict[str, Any]:
        """Explicitly transmit a bounded pending batch and acknowledge on reply."""
        if not isinstance(destination, str) or not destination:
            raise ValueError("destination must be a non-empty component reference")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")
        if timeout <= 0:
            raise ValueError("timeout must be positive")

        selected = self._execution_recorder.select(limit=limit, pending_only=True)
        if not selected:
            return {"ok": True, "transmitted_count": 0, "pending_count": 0}

        observations: list[dict[str, Any]] = []
        selected_refs: list[str] = []
        for item in selected:
            record = {
                "observation_ref": item.observation_ref,
                "kind": item.kind,
                "component_ref": item.component_ref,
                "execution_ref": item.execution_ref,
                "parent_execution_ref": item.parent_execution_ref,
                "function_ref": item.function_ref,
                "object_ref": item.object_ref,
                "attribute": item.attribute,
                "outcome": item.outcome,
                "duration_ns": item.duration_ns,
                "observed_at_ns": item.observed_at_ns,
            }
            candidate = {
                "kind": "python.execution.observations",
                "observations": [*observations, record],
            }
            candidate_size = len(
                json.dumps(candidate, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            )
            if candidate_size > max_bytes:
                if not observations:
                    return {
                        "ok": False,
                        "error": "observation_exceeds_transmission_budget",
                        "max_bytes": max_bytes,
                    }
                break
            observations.append(record)
            selected_refs.append(item.observation_ref)

        loop = asyncio.get_running_loop()
        reply: asyncio.Future[Any] = loop.create_future()
        request = Request(reply=reply, timeout=timeout)
        outbound = Event(
            EventType.CELL_MESSAGE,
            source=self.name,
            dest=destination,
            payload={
                "kind": "python.execution.observations",
                "observations": tuple(observations),
            },
            request=request,
        )
        await self.emit_event(outbound)
        response = await asyncio.wait_for(reply, timeout=timeout)
        if isinstance(response, Event) and response.type is EventType.CELL_MESSAGE:
            response = self.decode_cell_message(response)
        response_payload = (
            response.payload if isinstance(response, Event) else response
        )
        if (
            isinstance(response_payload, dict)
            and response_payload.get("ok") is True
            and response_payload.get("accepted") == len(selected_refs)
        ):
            acknowledged = self._execution_recorder.acknowledge(selected_refs)
            return {
                **response_payload,
                "transmitted_count": len(selected_refs),
                "acknowledged_count": acknowledged,
                "pending_count": self._execution_recorder.pending_count,
                "transmitted_bytes": len(
                    json.dumps(
                        {"kind": "python.execution.observations", "observations": observations},
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ).encode("utf-8")
                ),
            }
        return {
            "ok": False,
            "error": "recipient_rejected_observations",
            "response": response,
            "pending_count": self._execution_recorder.pending_count,
        }

    async def context(self) -> dict[str, Any]:
        with execution_scope(
            self._execution_recorder,
            component_ref=self.name,
            function_ref=f"{type(self._real).__qualname__}.context",
        ):
            context = await observed_function(self._real.context)()
        result = {
            "proxy_state": self.state.name,
            "component": context,
            "usage_statistics": {
                "execution_observations": len(self._execution_recorder),
                "pending_execution_observations": self._execution_recorder.pending_count,
                "acknowledged_execution_observations": self._execution_recorder.acknowledged_count,
                "publish_observations_on_completion": self._publish_observations_on_completion,
                "last_observation_transmission_error": self._last_observation_transmission_error,
                "dispatches_started": self._dispatches_started,
                "dispatches_succeeded": self._dispatches_succeeded,
                "dispatches_failed": self._dispatches_failed,
                "dispatches_cancelled": self._dispatches_cancelled,
                "dispatches_in_flight": self._dispatches_in_flight,
                "total_dispatch_duration_ns": self._total_dispatch_duration_ns,
                "last_dispatch_duration_ns": self._last_dispatch_duration_ns,
                "max_dispatch_duration_ns": self._max_dispatch_duration_ns,
            },
            "last_error": (
                {"type": type(self.last_error).__name__, "message": str(self.last_error)}
                if self.last_error is not None
                else None
            ),
        }
        descriptor = self.portable_specialist_descriptor
        if descriptor is not None:
            result["portable_specialist_descriptor"] = descriptor
        return result
