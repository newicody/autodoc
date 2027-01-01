from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from enum import Enum, auto
from types import MappingProxyType
from typing import Any

from contracts.data_handle import DataHandle

SCHEDULER_CLOCK_TICK_SCHEMA = "missipy.scheduler.clock_tick.v1"
SCHEDULER_CLOCK_TICK_SOURCE = "scheduler:clock"


class EventType(Enum):
    """Types d'événements connus du micro-kernel."""

    # Cycle de vie
    LOAD = auto()
    START = auto()
    TICK = auto()
    STOP = auto()
    ERROR = auto()

    # Communication cellulaire
    CELL_MESSAGE = auto()

    # Contexte global
    CONTEXT_REQUEST = auto()
    CONTEXT_REPLY = auto()
    OPERATIONAL_REPORT = auto()
    CONTEXT_IMPACT_EXECUTION = auto()
    CONTEXT_IMPACT_EXECUTION_RESULT = auto()
    LABORATORY_CONTEXT_UPDATE = auto()

    # Inférence
    INFERENCE_REQUEST = auto()
    INFERENCE_RESULT = auto()

    # SourceCandidate local — Phase 6.1-r1 live path
    SOURCE_CANDIDATE_INTAKE = auto()
    SOURCE_CANDIDATE_INTAKE_RESULT = auto()
    SOURCE_CANDIDATE_REVIEW = auto()
    SOURCE_CANDIDATE_REVIEW_RESULT = auto()
    SOURCE_CANDIDATE_DECISION = auto()
    SOURCE_CANDIDATE_DECISION_RESULT = auto()

    # Laboratoire spécialiste — Phase 0274-r1 live Scheduler binding
    LABORATORY_VISIT_REQUEST = auto()
    LABORATORY_VISIT_RESULT = auto()

    # Route autorisée vers le Scheduler — Phase 0287 r16-r9
    SCHEDULER_ROUTE_REQUEST = auto()

    # Politique kernel
    POLICY_DENIED = auto()

    # Système
    SHUTDOWN = auto()

    # Sélection de révision spécialiste — Phase 0285-r6
    SPECIALIST_REVISION_SELECTION = auto()
    SPECIALIST_REVISION_SELECTION_RESULT = auto()

    # Proposition de recherche durable et non autoritative — intake GitExchange
    SCHEDULER_RESEARCH_PROPOSAL = auto()

    # Résultat scientifique SDF durable, strictement pré-admission
    SDF_RESEARCH_REPORT = auto()


@dataclass(frozen=True, slots=True)
class CellMessageResponse:
    """Typed response metadata plus memfd blocks for a cellular request."""

    payload: Mapping[str, Any]
    data_handles: tuple[DataHandle, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.payload, Mapping):
            raise TypeError("cell response payload must be a mapping")
        handles = tuple(self.data_handles)
        if any(not isinstance(handle, DataHandle) for handle in handles):
            raise TypeError("cell response data_handles must contain DataHandle values")
        if len({handle.handle_id for handle in handles}) != len(handles):
            raise ValueError("cell response data handle ids must be unique")
        object.__setattr__(self, "payload", MappingProxyType(dict(self.payload)))
        object.__setattr__(self, "data_handles", handles)


@dataclass(frozen=True, slots=True)
class Request:
    """Canal de réponse optionnel pour un Event."""

    reply: asyncio.Future[Any] | None = field(
        default=None,
        repr=False,
        compare=False,
    )
    timeout: float = 5.0


@dataclass(frozen=True, slots=True)
class Event:
    """Message immuable circulant dans le kernel ou entre cellules."""

    type: EventType
    source: str
    dest: str = "scheduler"
    payload: Any = None
    priority: int = 0
    correlation_id: str | None = None
    request: Request | None = field(default=None, compare=False)
    metadata: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    timestamp_ns: int = field(default_factory=time.monotonic_ns)
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    data_handles: tuple[DataHandle, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.data_handles, (tuple, list)):
            raise TypeError("data_handles must be a sequence of DataHandle references")
        handles = tuple(self.data_handles)
        if any(not isinstance(handle, DataHandle) for handle in handles):
            raise TypeError("data_handles must contain DataHandle references")
        object.__setattr__(self, "data_handles", handles)

    def with_request(self, request: Request) -> Event:
        """Retourne une copie de l'événement avec un canal de réponse."""

        return replace(self, request=request)

    def with_source(self, source: str) -> Event:
        """Retourne une copie de l'événement avec une nouvelle source."""

        return replace(self, source=source)
