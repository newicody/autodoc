"""Immutable dispatch envelope for the canonical specialist station."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

SPECIALIST_STATION_DISPATCH_SCHEMA = "missipy.specialist.station.dispatch.v1"
SPECIALIST_STATION_DISPATCH_KIND = "specialist.station.dispatch"
SPECIALIST_STATION_DISPATCH_RESULT_SCHEMA = (
    "missipy.specialist.station.dispatch_result.v1"
)
SPECIALIST_STATION_COMPONENT_REF = "component:specialist-station"


class SpecialistStationContractError(ValueError):
    """Invalid specialist-station dispatch contract."""


@dataclass(frozen=True, slots=True)
class SpecialistStationDispatchRequest:
    """Route one existing specialist command without changing its own contract."""

    request_ref: str
    destination_component_ref: str
    command: Mapping[str, Any]
    schema: str = SPECIALIST_STATION_DISPATCH_SCHEMA
    kind: str = SPECIALIST_STATION_DISPATCH_KIND

    def __post_init__(self) -> None:
        if self.schema != SPECIALIST_STATION_DISPATCH_SCHEMA:
            raise SpecialistStationContractError("unsupported station dispatch schema")
        if self.kind != SPECIALIST_STATION_DISPATCH_KIND:
            raise SpecialistStationContractError("unsupported station dispatch kind")
        if not isinstance(self.request_ref, str) or not self.request_ref.strip():
            raise SpecialistStationContractError("request_ref must be non-empty")
        if (
            not isinstance(self.destination_component_ref, str)
            or not self.destination_component_ref.startswith("component:")
        ):
            raise SpecialistStationContractError(
                "destination_component_ref must be a component reference"
            )
        if not isinstance(self.command, Mapping):
            raise SpecialistStationContractError("command must be a mapping")
        if not isinstance(self.command.get("kind"), str) or not isinstance(
            self.command.get("schema"), str
        ):
            raise SpecialistStationContractError(
                "nested specialist command must declare kind and schema"
            )
        object.__setattr__(self, "command", MappingProxyType(dict(self.command)))

    def to_mapping(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "schema": self.schema,
            "request_ref": self.request_ref,
            "destination_component_ref": self.destination_component_ref,
            "command": dict(self.command),
        }

    @classmethod
    def from_mapping(
        cls,
        value: Mapping[str, Any],
    ) -> SpecialistStationDispatchRequest:
        if not isinstance(value, Mapping):
            raise SpecialistStationContractError("station dispatch must be a mapping")
        expected = {
            "kind",
            "schema",
            "request_ref",
            "destination_component_ref",
            "command",
        }
        unknown = set(value) - expected
        missing = expected - set(value)
        if unknown or missing:
            raise SpecialistStationContractError(
                f"station dispatch fields mismatch: unknown={sorted(unknown)}, "
                f"missing={sorted(missing)}"
            )
        return cls(
            kind=value["kind"],
            schema=value["schema"],
            request_ref=value["request_ref"],
            destination_component_ref=value["destination_component_ref"],
            command=value["command"],
        )


__all__ = (
    "SPECIALIST_STATION_COMPONENT_REF",
    "SPECIALIST_STATION_DISPATCH_KIND",
    "SPECIALIST_STATION_DISPATCH_RESULT_SCHEMA",
    "SPECIALIST_STATION_DISPATCH_SCHEMA",
    "SpecialistStationContractError",
    "SpecialistStationDispatchRequest",
)
