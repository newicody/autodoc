from __future__ import annotations

import asyncio
from collections.abc import Mapping

import pytest

from context.specialist_station_component import (
    SPECIALIST_STATION_COMPONENT_REF,
    SpecialistStationComponent,
)
from contracts.component_hierarchy import ComponentHierarchy, ComponentPlacement
from contracts.event import Event, EventType
from contracts.specialist_station import SpecialistStationDispatchRequest


class _CellAccess:
    def __init__(self) -> None:
        self.component_hierarchy = ComponentHierarchy((
            ComponentPlacement(component_ref=SPECIALIST_STATION_COMPONENT_REF),
            ComponentPlacement(
                component_ref="component:sdf-research-specialist",
                parent_component_ref=SPECIALIST_STATION_COMPONENT_REF,
            ),
            ComponentPlacement(
                component_ref="component:specialist-love-concept-affect",
                parent_component_ref=SPECIALIST_STATION_COMPONENT_REF,
            ),
        ))
        self.calls: list[tuple[str, dict[str, object], dict[str, object]]] = []

    def specialist_ref_for(self, component_ref: str) -> str | None:
        return {
            "component:sdf-research-specialist": "research-scientist:sdf",
            "component:specialist-love-concept-affect": "specialist:love-concept-affect",
        }.get(component_ref)

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
    ) -> Event:
        del timeout
        self.calls.append((destination, dict(payload), dict(metadata or {})))
        if payload.get("kind") == "component.context.request":
            result: Mapping[str, object] = {
                "ok": True,
                "context": {
                    "proxy_state": "RUNNING",
                    "last_error": None,
                    "component": {"status": "ready"},
                },
            }
        else:
            result = {
                "kind": "sdf.intake.invocation.result",
                "schema": "missipy.research.sdf_intake_invocation_result.v1",
                "invocation_ref": payload["invocation_ref"],
                "status": "blocked",
                "readback_verified": True,
                "scheduler_admission_granted": False,
            }
        return Event(
            EventType.CELL_MESSAGE,
            source=destination,
            dest=SPECIALIST_STATION_COMPONENT_REF,
            payload=dict(result),
        )


def _station() -> tuple[SpecialistStationComponent, _CellAccess]:
    station = SpecialistStationComponent()
    access = _CellAccess()
    station.bind_cell_access(access)
    return station, access


def test_station_initializes_from_the_existing_component_hierarchy() -> None:
    station, _access = _station()
    asyncio.run(station.initialize())
    context = asyncio.run(station.context())
    assert context["status"] == "ready"
    assert context["specialist_count"] == 2
    assert all(item["proxy_ready"] is True for item in context["specialists"])


def test_station_relays_a_typed_command_only_to_a_registered_specialist() -> None:
    station, access = _station()
    asyncio.run(station.initialize())
    invocation_ref = "sdf-intake-invocation:abc"
    dispatch = SpecialistStationDispatchRequest(
        request_ref=invocation_ref,
        destination_component_ref="component:sdf-research-specialist",
        command={
            "kind": "sdf.intake.invoke",
            "schema": "missipy.research.sdf_intake_invocation_command.v1",
            "invocation_ref": invocation_ref,
        },
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:git-exchange",
        dest=SPECIALIST_STATION_COMPONENT_REF,
        payload=dispatch.to_mapping(),
        metadata={"invocation_ref": invocation_ref},
    )

    response = asyncio.run(station.on_cell_message(event))
    assert response.payload["request_ref"] == invocation_ref
    assert response.payload["scheduler_admission_granted"] is False
    assert access.calls[0][0] == "component:sdf-research-specialist"
    assert access.calls[0][2]["station_origin_component_ref"] == "component:git-exchange"


def test_station_rejects_a_component_outside_its_specialist_hierarchy() -> None:
    station, _access = _station()
    asyncio.run(station.initialize())
    dispatch = SpecialistStationDispatchRequest(
        request_ref="sdf-intake-invocation:abc",
        destination_component_ref="component:local-process",
        command={
            "kind": "sdf.intake.invoke",
            "schema": "missipy.research.sdf_intake_invocation_command.v1",
        },
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:git-exchange",
        dest=SPECIALIST_STATION_COMPONENT_REF,
        payload=dispatch.to_mapping(),
        metadata={"invocation_ref": dispatch.request_ref},
    )
    with pytest.raises(PermissionError, match="not a specialist hosted"):
        asyncio.run(station.on_cell_message(event))



def test_station_rejects_an_unauthorized_producer() -> None:
    station, _access = _station()
    asyncio.run(station.initialize())
    dispatch = SpecialistStationDispatchRequest(
        request_ref="sdf-intake-invocation:abc",
        destination_component_ref="component:sdf-research-specialist",
        command={
            "kind": "sdf.intake.invoke",
            "schema": "missipy.research.sdf_intake_invocation_command.v1",
            "invocation_ref": "sdf-intake-invocation:abc",
        },
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:untrusted-producer",
        dest=SPECIALIST_STATION_COMPONENT_REF,
        payload=dispatch.to_mapping(),
        metadata={"invocation_ref": dispatch.request_ref},
    )
    with pytest.raises(PermissionError, match="source is not authorized"):
        asyncio.run(station.on_cell_message(event))
