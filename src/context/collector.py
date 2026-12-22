from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass
from typing import Protocol

from contracts.event import Event, EventType, Request
from kernel.event_bus import EventBus
from kernel.registry import Registry


class EventEmitter(Protocol):
    """Surface minimale attendue par le collector."""

    async def emit(self, event: Event) -> None: ...


@dataclass(slots=True)
class ContextCollector:
    """Collecte les états par une demande Scheduler unique, broadcast ou ciblée."""

    registry: Registry
    emitter: EventEmitter
    event_bus: EventBus
    timeout: float = 5.0

    async def collect(
        self,
        target_component: str | None = None,
    ) -> dict[str, dict[str, object]]:
        loop = asyncio.get_running_loop()
        future: asyncio.Future[object] = loop.create_future()
        correlation_id = uuid.uuid4().hex
        payload = (
            {"target_component": target_component}
            if target_component is not None
            else {}
        )
        await self.emitter.emit(
            Event(
                EventType.CONTEXT_REQUEST,
                source="context.collector",
                dest="context.collector",
                payload=payload,
                correlation_id=correlation_id,
                request=Request(reply=future, timeout=self.timeout),
            )
        )

        try:
            result = await asyncio.wait_for(future, timeout=self.timeout + 1.0)
        except TimeoutError:
            return {
                target_component or "context.collector": {
                    "error": "context_collection_timeout",
                    "correlation_id": correlation_id,
                }
            }

        if not isinstance(result, dict) or result.get("ok") is not True:
            return {
                target_component or "context.collector": {
                    "error": "context_request_failed",
                    "result": result,
                    "correlation_id": correlation_id,
                }
            }

        raw_components = result.get("components")
        if not isinstance(raw_components, dict):
            return {
                target_component or "context.collector": {
                    "error": "invalid_context_response",
                    "correlation_id": correlation_id,
                }
            }

        contexts: dict[str, dict[str, object]] = {}
        for component_name, reply in raw_components.items():
            if not isinstance(component_name, str) or not isinstance(reply, dict):
                continue
            if reply.get("ok") is True and isinstance(reply.get("context"), dict):
                context = reply["context"]
            else:
                context = {
                    "error": str(reply.get("error", "invalid_component_context")),
                    "error_type": reply.get("error_type"),
                }
            contexts[component_name] = context
            await self.event_bus.publish(
                Event(
                    EventType.CONTEXT_REPLY,
                    source=component_name,
                    dest="context.collector",
                    payload=context,
                    correlation_id=correlation_id,
                )
            )

        return contexts
