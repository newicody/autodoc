from __future__ import annotations

import asyncio
from typing import Any

from contracts.event import Event
from kernel.registry import Registry


class ContextRequestHandler:
    """Diffuse une demande de contexte aux proxies actifs ou à une cible précise.

    Le Registry est ici l'index mémoire des ComponentProxy actifs du noyau.
    Il n'est ni un bus, ni une autorité de découverte externe, ni un service
    de cycle de vie.
    """

    def __init__(self, registry: Registry, timeout: float = 5.0) -> None:
        self.registry = registry
        self.timeout = timeout

    async def handle(self, event: Event) -> dict[str, Any]:
        payload = event.payload if isinstance(event.payload, dict) else {}
        target = payload.get("target_component")
        active = self.registry.all()

        if target is not None:
            if not isinstance(target, str) or not target:
                return {"ok": False, "error": "invalid_context_target"}
            if target not in active:
                return {
                    "ok": False,
                    "error": "component_not_registered",
                    "component": target,
                    "correlation_id": event.correlation_id,
                }
            selected = {target: active[target]}
        else:
            selected = dict(active)

        timeout = (
            event.request.timeout
            if event.request is not None
            else self.timeout
        )

        async def read_component(name: str, proxy: Any) -> tuple[str, dict[str, Any]]:
            if timeout <= 0:
                return name, {"ok": False, "error": "context_request_timeout"}

            context_task = asyncio.create_task(
                proxy.context(),
                name=f"context-request:{name}",
            )
            try:
                context = await asyncio.wait_for(context_task, timeout=timeout)
            except TimeoutError:
                if not context_task.done():
                    context_task.cancel()
                await asyncio.gather(context_task, return_exceptions=True)
                return name, {"ok": False, "error": "context_request_timeout"}
            except asyncio.CancelledError:
                if not context_task.done():
                    context_task.cancel()
                await asyncio.gather(context_task, return_exceptions=True)
                raise
            except Exception as exc:  # noqa: BLE001 - isolate each component context failure
                return name, {
                    "ok": False,
                    "error": "component_context_failed",
                    "error_type": type(exc).__name__,
                }

            if not isinstance(context, dict):
                return name, {"ok": False, "error": "component_context_invalid"}
            return name, {"ok": True, "context": context}

        replies = await asyncio.gather(
            *(read_component(name, proxy) for name, proxy in selected.items())
        )
        return {
            "ok": True,
            "correlation_id": event.correlation_id,
            "components": dict(replies),
        }
