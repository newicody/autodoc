from __future__ import annotations

import json
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CELL_TRANSPORT_EVENT_SCHEMA = "missipy.cell_transport_event.v1"


@dataclass(frozen=True, slots=True)
class CellTransportEvent:
    """Metadata-only observation of one EventBus event for temporal views."""

    event_id: str
    source: str
    destination: str
    observed_at: str
    timestamp_ns: int
    correlation_id: str = ""
    data_handle_ids: tuple[str, ...] = ()
    data_handle_count: int = 0
    data_bytes: int | None = None
    event_type: str = "CELL_MESSAGE"
    observation_kind: str = ""
    stage: str = ""
    repository: str = ""
    issue_number: int | None = None
    cycle_ordinal: int | None = None
    artifact_ref: str = ""
    issue_title: str = ""
    component_refs: tuple[str, ...] = ()
    schema: str = CELL_TRANSPORT_EVENT_SCHEMA
    data_handle_content_schemas: tuple[str, ...] = ()
    data_handle_zones: tuple[str, ...] = ()
    data_handle_storages: tuple[str, ...] = ()
    data_operation: str = ""
    query_ref: str = ""
    embedding_ref: str = ""
    memory_space_ref: str = ""
    memory_scope: str = ""
    profile_ref: str = ""
    specialist_ref: str = ""
    memory_type: str = ""
    embedding_space_ref: str = ""
    project_ref: str = ""
    scientist_ref: str = ""

    def __post_init__(self) -> None:
        if self.schema != CELL_TRANSPORT_EVENT_SCHEMA:
            raise ValueError(f"unsupported schema: {self.schema!r}")
        for name in ("event_id", "source", "destination", "observed_at", "event_type"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if (
            isinstance(self.timestamp_ns, bool)
            or not isinstance(self.timestamp_ns, int)
            or self.timestamp_ns < 0
        ):
            raise ValueError("timestamp_ns must be an integer >= 0")
        if (
            isinstance(self.data_handle_count, bool)
            or not isinstance(self.data_handle_count, int)
            or self.data_handle_count < 0
            or self.data_handle_count != len(self.data_handle_ids)
        ):
            raise ValueError("data_handle_count must be a non-negative integer matching data_handle_ids")
        if any(not isinstance(item, str) or not item.strip() for item in self.data_handle_ids):
            raise ValueError("data_handle_ids must contain non-empty strings")
        if len(set(self.data_handle_ids)) != len(self.data_handle_ids):
            raise ValueError("data_handle_ids must be unique")
        if self.issue_number is not None and (isinstance(self.issue_number, bool) or self.issue_number < 1):
            raise ValueError("issue_number must be >= 1 when present")
        if self.cycle_ordinal is not None and (isinstance(self.cycle_ordinal, bool) or self.cycle_ordinal < 1):
            raise ValueError("cycle_ordinal must be >= 1 when present")
        if self.data_bytes is not None and (
            isinstance(self.data_bytes, bool)
            or not isinstance(self.data_bytes, int)
            or self.data_bytes < 0
        ):
            raise ValueError("data_bytes must be an integer >= 0 when present")
        if not isinstance(self.issue_title, str):
            raise TypeError("issue_title must be a string")
        if any(not isinstance(ref, str) or not ref.startswith("component:") for ref in self.component_refs):
            raise ValueError("component_refs must contain typed component references")
        if len(set(self.component_refs)) != len(self.component_refs):
            raise ValueError("component_refs must be unique")
        for name in (
            "data_handle_content_schemas",
            "data_handle_zones",
            "data_handle_storages",
        ):
            values = getattr(self, name)
            if len(values) not in {0, self.data_handle_count}:
                raise ValueError(
                    f"{name} must be empty or match data_handle_count"
                )
            if any(not isinstance(item, str) or not item.strip() for item in values):
                raise ValueError(f"{name} must contain non-empty strings")
        for name in (
            "data_operation",
            "query_ref",
            "embedding_ref",
            "memory_space_ref",
            "memory_scope",
            "profile_ref",
            "specialist_ref",
            "memory_type",
            "embedding_space_ref",
            "project_ref",
            "scientist_ref",
        ):
            if not isinstance(getattr(self, name), str):
                raise TypeError(f"{name} must be a string")
        if self.memory_scope and self.memory_scope not in {"personal", "project", "shared"}:
            raise ValueError("memory_scope must be personal, project, or shared")
        if self.memory_type and self.memory_type not in {
            "concepts", "methods", "evidence", "experiences", "problems", "evaluation"
        }:
            raise ValueError("unsupported memory_type")

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "correlation_id": self.correlation_id,
            "data_bytes": self.data_bytes,
            "data_handle_count": self.data_handle_count,
            "data_handle_ids": list(self.data_handle_ids),
            "destination": self.destination,
            "event_id": self.event_id,
            "event_type": self.event_type,
            "observed_at": self.observed_at,
            "observation_kind": self.observation_kind,
            "stage": self.stage,
            "repository": self.repository,
            "issue_number": self.issue_number,
            "cycle_ordinal": self.cycle_ordinal,
            "artifact_ref": self.artifact_ref,
            "issue_title": self.issue_title,
            "component_refs": list(self.component_refs),
            "schema": self.schema,
            "source": self.source,
            "data_handle_content_schemas": list(self.data_handle_content_schemas),
            "data_handle_zones": list(self.data_handle_zones),
            "data_handle_storages": list(self.data_handle_storages),
            "data_operation": self.data_operation,
            "query_ref": self.query_ref,
            "embedding_ref": self.embedding_ref,
            "memory_space_ref": self.memory_space_ref,
            "memory_scope": self.memory_scope,
            "profile_ref": self.profile_ref,
            "specialist_ref": self.specialist_ref,
            "memory_type": self.memory_type,
            "embedding_space_ref": self.embedding_space_ref,
            "project_ref": self.project_ref,
            "scientist_ref": self.scientist_ref,
            "timestamp_ns": self.timestamp_ns,
        }

    def to_json_line(self) -> str:
        return json.dumps(self.to_json_dict(), ensure_ascii=False, sort_keys=True) + "\n"

    @classmethod
    def from_mapping(cls, value: dict[str, Any]) -> CellTransportEvent:
        return cls(
            event_id=str(value["event_id"]),
            source=str(value["source"]),
            destination=str(value["destination"]),
            observed_at=str(value["observed_at"]),
            timestamp_ns=int(value["timestamp_ns"]),
            correlation_id=str(value.get("correlation_id", "")),
            event_type=str(value.get("event_type", "CELL_MESSAGE")),
            observation_kind=str(value.get("observation_kind", "")),
            stage=str(value.get("stage", "")),
            repository=str(value.get("repository", "")),
            issue_number=(None if value.get("issue_number") is None else int(value["issue_number"])),
            cycle_ordinal=(None if value.get("cycle_ordinal") is None else int(value["cycle_ordinal"])),
            artifact_ref=str(value.get("artifact_ref", "")),
            issue_title=str(value.get("issue_title", "")),
            component_refs=tuple(str(item) for item in value.get("component_refs", ())),
            data_handle_ids=tuple(str(item) for item in value.get("data_handle_ids", ())),
            data_handle_count=int(value.get("data_handle_count", 0)),
            data_bytes=(
                None if value.get("data_bytes") is None else int(value["data_bytes"])
            ),
            schema=str(value.get("schema", CELL_TRANSPORT_EVENT_SCHEMA)),
            data_handle_content_schemas=tuple(
                str(item) for item in value.get("data_handle_content_schemas", ())
            ),
            data_handle_zones=tuple(
                str(item) for item in value.get("data_handle_zones", ())
            ),
            data_handle_storages=tuple(
                str(item) for item in value.get("data_handle_storages", ())
            ),
            data_operation=str(value.get("data_operation", "")),
            query_ref=str(value.get("query_ref", "")),
            embedding_ref=str(value.get("embedding_ref", "")),
            memory_space_ref=str(value.get("memory_space_ref", "")),
            memory_scope=str(value.get("memory_scope", "")),
            profile_ref=str(value.get("profile_ref", "")),
            specialist_ref=str(value.get("specialist_ref", "")),
            memory_type=str(value.get("memory_type", "")),
            embedding_space_ref=str(value.get("embedding_space_ref", "")),
            project_ref=str(value.get("project_ref", "")),
            scientist_ref=str(value.get("scientist_ref", "")),
        )

    @classmethod
    def from_json_line(cls, line: str) -> CellTransportEvent:
        value = json.loads(line)
        if not isinstance(value, dict):
            raise TypeError("transport journal line must contain an object")
        return cls.from_mapping(value)


@dataclass(frozen=True, slots=True)
class CellTransportJournalRead:
    events: tuple[CellTransportEvent, ...]
    next_offset: int


@dataclass(frozen=True, slots=True)
class CellTransportJournalWriter:
    path: Path

    def append(self, event: CellTransportEvent) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(event.to_json_line())



def read_cell_transport_jsonl_recent(
    path: Path, *, limit: int
) -> CellTransportJournalRead:
    """Read the most recent complete transport events without building older events."""
    if limit < 1:
        raise ValueError("limit must be >= 1")
    if not path.exists():
        return CellTransportJournalRead((), 0)

    recent: deque[str] = deque(maxlen=limit)
    next_offset = 0
    with path.open("r", encoding="utf-8") as handle:
        while True:
            line_start = handle.tell()
            line = handle.readline()
            if not line:
                next_offset = handle.tell()
                break
            if not line.endswith("\n"):
                next_offset = line_start
                break
            next_offset = handle.tell()
            if line.strip():
                recent.append(line)
    events = tuple(CellTransportEvent.from_json_line(line) for line in recent)
    return CellTransportJournalRead(events, next_offset)


def read_cell_transport_jsonl(
    path: Path, *, offset: int = 0, max_lines: int = 2048
) -> CellTransportJournalRead:
    if offset < 0 or max_lines < 1:
        raise ValueError("offset must be >= 0 and max_lines must be >= 1")
    if not path.exists():
        return CellTransportJournalRead((), offset)
    events: list[CellTransportEvent] = []
    with path.open("r", encoding="utf-8") as handle:
        handle.seek(offset)
        while len(events) < max_lines:
            line_start = handle.tell()
            line = handle.readline()
            if not line:
                break
            if not line.endswith("\n"):
                handle.seek(line_start)
                break
            events.append(CellTransportEvent.from_json_line(line))
        next_offset = handle.tell()
    return CellTransportJournalRead(tuple(events), next_offset)
