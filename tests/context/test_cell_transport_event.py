from __future__ import annotations

import asyncio
import json
from pathlib import Path

from context.cell_transport_event import (
    CellTransportEvent,
    read_cell_transport_jsonl,
    read_cell_transport_jsonl_recent,
)
from context.event_bus_cell_lens_live_bridge_0284 import EventBusCellLensLiveBridge
from contracts.data_handle import DATA_HANDLE_SCHEMA, DataHandle
from contracts.event import Event, EventType
from kernel.event_bus import EventBus
from tools.visualize_cell_population_vispy import (
    _memory_observation_lines,
    _transport_event_tooltip,
)


def test_transport_event_round_trip_keeps_only_handle_metadata() -> None:
    event = CellTransportEvent(
        event_id="event-1",
        source="component:a",
        destination="component:b",
        observed_at="2026-12-01T04:00:00Z",
        timestamp_ns=42,
        correlation_id="corr-1",
        event_type="OPERATIONAL_REPORT",
        observation_kind="git_exchange",
        stage="server_response_published",
        repository="newicody/projects",
        issue_number=60,
        cycle_ordinal=1,
        artifact_ref="git-artifact:newicody/projects:issue:60:cycle:1",
        issue_title="Improve Cell Lens GitHub issue context",
        component_refs=("component:scheduler", "component:openvino-runtime"),
        data_handle_ids=("block-1",),
        data_handle_count=1,
        data_bytes=128,
        data_handle_content_schemas=(
            "missipy.qdrant.specialist_memory_vector.float32le.v1",
        ),
        data_handle_zones=("specialist-memory-vector",),
        data_handle_storages=("memfd",),
        data_operation="qdrant.specialist_memory.recall",
        query_ref="qdrant-query:sdf-methods",
        memory_space_ref="specialist-memory-space:sdf-personal",
        memory_scope="personal",
        profile_ref="specialist-e5-profile:sdf-methods",
        specialist_ref="specialist:sdf",
        memory_type="methods",
        embedding_space_ref="embedding-space:e5-small-v1",
    )

    restored = CellTransportEvent.from_json_line(event.to_json_line())

    assert restored == event
    assert restored.event_type == "OPERATIONAL_REPORT"
    assert restored.observation_kind == "git_exchange"
    assert restored.stage == "server_response_published"
    assert restored.issue_number == 60
    assert restored.cycle_ordinal == 1
    assert restored.issue_title == "Improve Cell Lens GitHub issue context"
    assert restored.repository == "newicody/projects"
    assert restored.component_refs == ("component:scheduler", "component:openvino-runtime")
    assert restored.data_handle_content_schemas == (
        "missipy.qdrant.specialist_memory_vector.float32le.v1",
    )
    assert restored.data_handle_zones == ("specialist-memory-vector",)
    assert restored.data_handle_storages == ("memfd",)
    assert restored.memory_scope == "personal"
    assert restored.profile_ref == "specialist-e5-profile:sdf-methods"
    assert restored.query_ref == "qdrant-query:sdf-methods"
    assert "payload" not in restored.to_json_dict()
    assert "uri" not in restored.to_json_dict()
    assert "hash" not in restored.to_json_dict()


def test_transport_journal_tail_does_not_consume_partial_line(tmp_path: Path) -> None:
    path = tmp_path / "transport.jsonl"
    event = CellTransportEvent(
        event_id="event-1",
        source="a",
        destination="b",
        observed_at="2026-12-01T04:00:00Z",
        timestamp_ns=42,
    )
    path.write_text(event.to_json_line().rstrip("\n"), encoding="utf-8")

    first = read_cell_transport_jsonl(path)
    assert first.events == ()
    assert first.next_offset == 0

    with path.open("a", encoding="utf-8") as handle:
        handle.write("\n")
    second = read_cell_transport_jsonl(path, offset=first.next_offset)

    assert second.events == (event,)
    assert second.next_offset == path.stat().st_size


def test_live_bridge_records_cell_message_transport_separately(tmp_path: Path) -> None:
    async def scenario() -> EventBusCellLensLiveBridge:
        bus = EventBus()
        bridge = EventBusCellLensLiveBridge(
            bus,
            tmp_path / "cells.jsonl",
            transport_journal_path=tmp_path / "cell-transport.jsonl",
            clock=lambda: "2026-12-01T04:00:00Z",
        )
        await bridge.start()
        handle = DataHandle(
            schema=DATA_HANDLE_SCHEMA,
            handle_id="block-1",
            storage="memfd",
            uri="memfd://block-1",
            content_schema="missipy.embedding.v1",
            size_bytes=128,
            hash="sha256:abc123",
            producer="component:a",
            zone="local",
            created_at="2026-12-01T03:59:59Z",
        )
        await bus.publish(
            Event(
                EventType.CELL_MESSAGE,
                source="component:a",
                dest="component:b",
                correlation_id="corr-1",
                payload={
                    "kind": "embedding-request",
                    "query_text": "private text must not be journaled",
                },
                metadata={
                    "data_operation": "qdrant.specialist_memory.recall",
                    "query_ref": "qdrant-query:sdf-methods",
                    "memory_space_ref": "specialist-memory-space:sdf-personal",
                    "memory_scope": "personal",
                    "profile_ref": "specialist-e5-profile:sdf-methods",
                    "specialist_ref": "specialist:sdf",
                    "memory_type": "methods",
                    "embedding_space_ref": "embedding-space:e5-small-v1",
                    "memory_space_access": {"owner_specialist_ref": "specialist:sdf"},
                },
                data_handles=(handle,),
            )
        )
        await bridge.flush()
        await bridge.stop()
        return bridge

    bridge = asyncio.run(scenario())
    transport_path = tmp_path / "cell-transport.jsonl"
    row = json.loads(transport_path.read_text(encoding="utf-8").splitlines()[0])

    assert row["source"] == "component:a"
    assert row["event_type"] == "CELL_MESSAGE"
    assert row["destination"] == "component:b"
    assert row["correlation_id"] == "corr-1"
    assert row["data_handle_ids"] == ["block-1"]
    assert row["data_handle_count"] == 1
    assert row["data_bytes"] == 128
    assert row["data_handle_content_schemas"] == ["missipy.embedding.v1"]
    assert row["data_handle_zones"] == ["local"]
    assert row["data_handle_storages"] == ["memfd"]
    assert row["data_operation"] == "qdrant.specialist_memory.recall"
    assert row["query_ref"] == "qdrant-query:sdf-methods"
    assert row["memory_scope"] == "personal"
    assert row["profile_ref"] == "specialist-e5-profile:sdf-methods"
    assert row["memory_type"] == "methods"
    assert "payload" not in row
    assert "query_text" not in row
    assert "memory_space_access" not in row
    assert "uri" not in row
    assert "hash" not in row
    assert bridge.stats.transport_written_count == 1



def test_live_bridge_preserves_git_exchange_stage_and_issue_metadata(tmp_path: Path) -> None:
    async def scenario() -> None:
        bus = EventBus()
        bridge = EventBusCellLensLiveBridge(
            bus,
            tmp_path / "cells.jsonl",
            transport_journal_path=tmp_path / "cell-transport.jsonl",
            clock=lambda: "2026-12-01T04:00:00Z",
        )
        await bridge.start()
        await bus.publish(Event(
            EventType.OPERATIONAL_REPORT,
            source="git-exchange.server",
            dest="github:newicody/projects",
            correlation_id="artifact:60:1",
            metadata={
                "source_class": "git_exchange",
                "stage": "server_response_published",
                "repository": "newicody/projects",
                "issue_number": 60,
                "cycle_ordinal": 1,
                "artifact_ref": "artifact:60:1",
                "issue_title": "Cell Lens issue title",
                "component_refs": ["component:scheduler", "component:openvino-runtime"],
            },
            payload={"schema": "missipy.git_exchange_observation.v1"},
        ))
        await bridge.flush()
        await bridge.stop()

    asyncio.run(scenario())
    row = json.loads(
        (tmp_path / "cell-transport.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()[0]
    )
    assert row["event_type"] == "OPERATIONAL_REPORT"
    assert row["observation_kind"] == "git_exchange"
    assert row["stage"] == "server_response_published"
    assert row["issue_number"] == 60
    assert row["cycle_ordinal"] == 1
    assert row["issue_title"] == "Cell Lens issue title"
    assert row["component_refs"] == ["component:scheduler", "component:openvino-runtime"]



def test_legacy_transport_row_without_memory_fields_remains_readable() -> None:
    restored = CellTransportEvent.from_mapping({
        "schema": "missipy.cell_transport_event.v1",
        "event_id": "legacy-event",
        "source": "component:legacy-source",
        "destination": "component:legacy-target",
        "observed_at": "2026-12-01T04:00:00Z",
        "timestamp_ns": 42,
    })

    assert restored.event_id == "legacy-event"
    assert restored.data_handle_content_schemas == ()
    assert restored.data_handle_zones == ()
    assert restored.data_handle_storages == ()
    assert restored.memory_scope == ""
    assert restored.query_ref == ""


def test_cell_lens_labels_each_declared_memory_scope() -> None:
    for scope, label in (
        ("personal", "PERSONNEL"),
        ("project", "PROJET"),
        ("shared", "PARTAGÉ"),
    ):
        lines = _memory_observation_lines({
            "memory_space_ref": f"specialist-memory-space:{scope}",
            "memory_scope": scope,
        })
        assert any(label in line for line in lines)


def test_transport_reader_recent_retains_only_last_events(tmp_path: Path) -> None:
    path = tmp_path / "transport.jsonl"
    events = tuple(
        CellTransportEvent(
            event_id=f"event-{index}",
            source="component:a",
            destination="component:b",
            observed_at=f"2026-12-01T04:00:0{index}Z",
            timestamp_ns=index,
        )
        for index in range(1, 4)
    )
    path.write_text("".join(event.to_json_line() for event in events), encoding="utf-8")

    result = read_cell_transport_jsonl_recent(path, limit=2)

    assert [event.event_id for event in result.events] == ["event-2", "event-3"]
    assert result.next_offset == path.stat().st_size



def test_cell_lens_formats_personal_e5_memfd_flow_without_content() -> None:
    event = CellTransportEvent(
        event_id="event-memory-flow",
        source="component:specialist-child",
        destination="component:qdrant-specialist-memory",
        observed_at="2026-12-20T00:00:00Z",
        timestamp_ns=42,
        correlation_id="transport-correlation",
        data_handle_ids=("block:vector",),
        data_handle_count=1,
        data_bytes=384 * 4,
        data_handle_content_schemas=(
            "missipy.qdrant.specialist_memory_vector.float32le.v1",
        ),
        data_handle_zones=("specialist-memory-vector",),
        data_handle_storages=("memfd",),
        data_operation="qdrant.specialist_memory.recall",
        query_ref="qdrant-query:sdf-methods",
        memory_space_ref="specialist-memory-space:sdf-personal",
        memory_scope="personal",
        profile_ref="specialist-e5-profile:sdf-methods",
        specialist_ref="specialist:sdf",
        memory_type="methods",
        embedding_space_ref="embedding-space:e5-small-v1",
    )

    tooltip = _transport_event_tooltip(event)
    memory_lines = _memory_observation_lines({
        "memory_space_ref": event.memory_space_ref,
        "memory_scope": event.memory_scope,
        "profile_ref": event.profile_ref,
        "specialist_ref": event.specialist_ref,
        "memory_type": event.memory_type,
        "embedding_space_ref": event.embedding_space_ref,
        "query_ref": event.query_ref,
    })

    assert "PERSONNEL" in tooltip
    assert "specialist-memory-vector" in tooltip
    assert "float32le" in tooltip
    assert "qdrant.specialist_memory.recall" in tooltip
    assert "qdrant-query:sdf-methods" in tooltip
    assert any("PROFIL E5" in line for line in memory_lines)
    assert not any(
        "vector" in line.casefold() and "valeurs" in line.casefold()
        for line in memory_lines
    )
