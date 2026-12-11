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
    assert "payload" not in restored.to_json_dict()
    assert "uri" not in restored.to_json_dict()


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
                payload={"kind": "embedding-request"},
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
    assert "payload" not in row
    assert "uri" not in row
    assert bridge.stats.transport_written_count == 1



def test_live_bridge_preserves_git_exchange_stage_and_issue_metadata(tmp_path: Path) -> None:
    async def scenario() -> None:
        bus = EventBus()
        bridge = EventBusCellLensLiveBridge(
            bus, tmp_path / "cells.jsonl",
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
    row = json.loads((tmp_path / "cell-transport.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert row["event_type"] == "OPERATIONAL_REPORT"
    assert row["observation_kind"] == "git_exchange"
    assert row["stage"] == "server_response_published"
    assert row["issue_number"] == 60
    assert row["cycle_ordinal"] == 1
    assert row["issue_title"] == "Cell Lens issue title"
    assert row["component_refs"] == ["component:scheduler", "component:openvino-runtime"]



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
