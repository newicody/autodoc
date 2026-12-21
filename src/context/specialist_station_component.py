"""Canonical station for specialist presence and cellular dispatch."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Mapping
from typing import Any

from contracts.component import Component
from contracts.event import CellMessageResponse, Event, EventType
from contracts.specialist_station import (
    SPECIALIST_STATION_COMPONENT_REF,
    SPECIALIST_STATION_DISPATCH_RESULT_SCHEMA,
    SpecialistStationDispatchRequest,
)

GIT_EXCHANGE_COMPONENT_REF = "component:git-exchange"
_SPECIALIST_CONTEXT_TIMEOUT_SECONDS = 1.0
_SPECIALIST_DISPATCH_TIMEOUT_SECONDS = 30.0


class SpecialistStationComponentError(RuntimeError):
    """Raised when the station cannot validate or route a specialist request."""


class SpecialistStationComponent(Component):
    """Presence and dispatch boundary for specialists hosted in Scheduler B.

    Scheduler B and each specialist's ComponentProxy retain ownership of
    component initialization and shutdown. The station groups specialist
    placements and relays typed commands over the existing cellular path.
    """

    name = SPECIALIST_STATION_COMPONENT_REF

    def __init__(self) -> None:
        self._cell_access: Any | None = None
        self._status = "created"
        self._dispatch_count = 0
        self._dispatch_errors = 0
        self._last_dispatch_ref: str | None = None

    def bind_cell_access(self, cell_access: Any) -> None:
        if not callable(getattr(cell_access, "request_cell", None)):
            raise TypeError("cell_access must expose request_cell()")
        if self._cell_access is not None:
            raise RuntimeError("specialist station cell access is already bound")
        self._cell_access = cell_access

    async def initialize(self) -> None:
        if self._cell_access is None:
            raise RuntimeError("specialist station cell access is not bound")
        placements = self._cell_access.component_hierarchy.children_of(self.name)
        if not placements:
            raise RuntimeError("specialist station has no registered specialists")
        missing = tuple(
            item.component_ref
            for item in placements
            if self._cell_access.specialist_ref_for(item.component_ref) is None
        )
        if missing:
            raise RuntimeError(
                "station children must declare specialist identities: "
                + ", ".join(missing)
            )
        self._status = "ready"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)
        await asyncio.Event().wait()

    async def context(self) -> dict[str, Any]:
        if self._cell_access is None:
            raise RuntimeError("specialist station cell access is not bound")
        specialists: list[dict[str, object]] = []
        placements = self._cell_access.component_hierarchy.children_of(self.name)
        for placement in placements:
            component_ref = placement.component_ref
            specialist_ref = self._cell_access.specialist_ref_for(component_ref)
            member: dict[str, object] = {
                "component_ref": component_ref,
                "specialist_ref": specialist_ref,
                "lifecycle_state": "unknown",
                "proxy_ready": False,
                "component_context": {},
            }
            try:
                response = await self._cell_access.request_cell(
                    component_ref,
                    {"kind": "component.context.request"},
                    timeout=_SPECIALIST_CONTEXT_TIMEOUT_SECONDS,
                )
                payload = response.payload
                nested = payload.get("context") if isinstance(payload, Mapping) else None
                if isinstance(nested, Mapping):
                    component_context = nested.get("component")
                    member["lifecycle_state"] = nested.get("proxy_state", "unknown")
                    member["proxy_ready"] = (
                        nested.get("proxy_state") == "RUNNING"
                        and nested.get("last_error") is None
                    )
                    member["component_context"] = (
                        dict(component_context)
                        if isinstance(component_context, Mapping)
                        else {}
                    )
                else:
                    member["context_error"] = "invalid_component_context_response"
            except (TimeoutError, PermissionError, RuntimeError, ValueError) as exc:
                member["context_error"] = type(exc).__name__
            specialists.append(member)
        return {
            "schema": "missipy.specialist.station_context.v1",
            "component_ref": self.name,
            "status": self._status,
            "specialist_count": len(specialists),
            "specialists": tuple(specialists),
            "dispatch_count": self._dispatch_count,
            "dispatch_errors": self._dispatch_errors,
            "last_dispatch_ref": self._last_dispatch_ref,
            "lifecycle_authority": "scheduler_component_proxy",
            "admission_authority": "scheduler",
        }

    async def on_cell_message(self, event: Event) -> CellMessageResponse:
        if self._cell_access is None:
            raise RuntimeError("specialist station cell access is not bound")
        if event.dest != self.name:
            raise ValueError("station dispatch targets another component")
        if event.source != GIT_EXCHANGE_COMPONENT_REF:
            raise PermissionError("station dispatch source is not authorized")
        if event.data_handles:
            raise ValueError(
                "station dispatch currently accepts control envelopes only; "
                "large content must remain referenced by the specialist command"
            )
        dispatch = SpecialistStationDispatchRequest.from_mapping(event.payload)
        if event.metadata.get("invocation_ref") != dispatch.request_ref:
            raise SpecialistStationComponentError(
                "station request reference does not match invocation metadata"
            )
        children = {
            item.component_ref
            for item in self._cell_access.component_hierarchy.children_of(self.name)
        }
        if dispatch.destination_component_ref not in children:
            raise PermissionError(
                "dispatch destination is not a specialist hosted by this station"
            )
        if self._cell_access.specialist_ref_for(
            dispatch.destination_component_ref
        ) is None:
            raise PermissionError("dispatch destination has no specialist identity")

        metadata = dict(event.metadata)
        metadata.update({
            "station_origin_component_ref": event.source,
            "station_request_ref": dispatch.request_ref,
        })
        try:
            response = await self._cell_access.request_cell(
                dispatch.destination_component_ref,
                dict(dispatch.command),
                timeout=_SPECIALIST_DISPATCH_TIMEOUT_SECONDS,
                metadata=metadata,
            )
        except (TimeoutError, PermissionError, RuntimeError, ValueError):
            self._dispatch_errors += 1
            raise
        response_payload = response.payload
        if not isinstance(response_payload, Mapping):
            self._dispatch_errors += 1
            raise SpecialistStationComponentError(
                "specialist response payload must be a mapping"
            )
        self._dispatch_count += 1
        self._last_dispatch_ref = dispatch.request_ref
        return CellMessageResponse(
            payload={
                "kind": "specialist.station.dispatch.result",
                "schema": SPECIALIST_STATION_DISPATCH_RESULT_SCHEMA,
                "request_ref": dispatch.request_ref,
                "destination_component_ref": dispatch.destination_component_ref,
                "response": dict(response_payload),
                "scheduler_admission_granted": False,
            }
        )


__all__ = (
    "SPECIALIST_STATION_COMPONENT_REF",
    "SpecialistStationComponent",
    "SpecialistStationComponentError",
)
