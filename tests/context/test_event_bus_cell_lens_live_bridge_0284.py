from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import MappingProxyType

from context.event_bus_cell_lens_live_bridge_0284 import (
    EventBusCellLensLiveBridge,
    event_lifecycle_state,
    event_to_cell_observation_event,
)
from contracts.cell import CellState
from contracts.event import Event, EventType
from kernel.event_bus import EventBus
from runtime.component_proxy_base import (
    JSON_MESSAGE_ENVELOPE,
    JSON_MESSAGE_SCHEMA,
)
from runtime.memfd_data_block import MemfdDataBlock


def test_event_projection_reuses_existing_cell_contract() -> None:
    event = Event(
        EventType.START,
        source="scheduler",
        correlation_id="task-0284",
        priority=7,
        metadata=MappingProxyType(
            {
                "specialist_ref": "specialist:fake-1",
                "source_class": "specialist",
                "age": 2,
                "cost": 3,
            }
        ),
    )

    observation = event_to_cell_observation_event(
        event,
        observed_at="2026-07-14T18:00:00Z",
    )
    snapshot = observation.to_cell_snapshot()

    assert event_lifecycle_state(event) == "running"
    assert snapshot.cell_id == "specialist:fake-1"
    assert snapshot.source_task_id == "task-0284"
    assert snapshot.source_component_id == "scheduler"
    assert snapshot.source_class == "specialist"
    assert snapshot.lifecycle_state == "running"
    assert snapshot.score == 7.0
    assert snapshot.age == 2.0
    assert snapshot.cost == 3.0


def test_live_bridge_records_scheduler_events_without_projecting_them_as_cells(tmp_path: Path) -> None:
    journal_path = tmp_path / "cell-lens" / "cells.jsonl"

    async def scenario() -> EventBusCellLensLiveBridge:
        event_bus = EventBus()
        bridge = EventBusCellLensLiveBridge(
            event_bus,
            journal_path,
            transport_journal_path=journal_path.with_name("cell-transport.jsonl"),
            clock=lambda: "2026-07-14T18:00:01Z",
        )
        await bridge.start()
        await event_bus.publish(
            Event(
                EventType.INFERENCE_RESULT,
                source="inference-adapter",
                correlation_id="task-result-1",
                metadata=MappingProxyType({"cell_kind": "openvino"}),
            )
        )
        await bridge.flush()
        await bridge.stop()
        return bridge

    bridge = asyncio.run(scenario())

    assert not journal_path.exists()
    transport_path = journal_path.with_name("cell-transport.jsonl")
    transport = transport_path.read_text(encoding="utf-8").splitlines()
    assert bridge.stats.observed_count == 1
    assert bridge.stats.written_count == 0
    assert bridge.stats.transport_written_count == 1
    assert bridge.stats.dropped_count == 0
    assert bridge.stats.ok is True
    import json
    event_record = json.loads(transport[0])
    assert event_record["event_type"] == "INFERENCE_RESULT"
    assert event_record["source"] == "inference-adapter"



def test_live_bridge_observes_correlated_request_and_reply_round_trip(tmp_path: Path) -> None:
    journal_path = tmp_path / "cells.jsonl"

    async def scenario() -> tuple[EventBusCellLensLiveBridge, Event]:
        event_bus = EventBus()
        bridge = EventBusCellLensLiveBridge(
            event_bus,
            journal_path,
            transport_journal_path=journal_path.with_name("cell-transport.jsonl"),
        )
        await bridge.start()
        inbox = event_bus.subscribe_component("component:echo")

        async def echo_once() -> None:
            request = await asyncio.wait_for(inbox.get(), timeout=1.0)
            try:
                with event_bus.acquire_data_blocks(
                    request,
                    consumer_id="component:echo",
                ) as consumer:
                    json_blocks = tuple(
                        block
                        for block in consumer.blocks
                        if block.handle.content_schema == JSON_MESSAGE_SCHEMA
                    )
                    assert len(json_blocks) == 1
                    decoded_payload = json.loads(
                        json_blocks[0].read_bytes().decode("utf-8")
                    )
                assert decoded_payload == {
                    "kind": "ping",
                    "probe": "cell-lens",
                }
                reply_payload = {
                    "kind": "pong",
                    "received": "ping",
                }
                reply_block = MemfdDataBlock.create(
                    json.dumps(
                        reply_payload,
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ).encode("utf-8"),
                    handle_id="block:echo-response",
                    content_schema=JSON_MESSAGE_SCHEMA,
                    producer="component:echo",
                    zone="component",
                )
                try:
                    await event_bus.reply(
                        request,
                        source="component:echo",
                        payload={"kind": JSON_MESSAGE_ENVELOPE},
                        data_handles=(reply_block.handle,),
                        data_blocks=(reply_block,),
                    )
                finally:
                    reply_block.close()
            finally:
                inbox.task_done()

        receiver = asyncio.create_task(echo_once())
        response = await event_bus.request(
            source="component:probe",
            dest="component:echo",
            payload={"kind": "ping", "probe": "cell-lens"},
            timeout=1.0,
        )
        await receiver
        await bridge.flush()
        await bridge.stop()
        event_bus.unsubscribe_component("component:echo")
        return bridge, response

    bridge, response = asyncio.run(scenario())

    import json
    transport_path = journal_path.with_name("cell-transport.jsonl")
    records = [
        json.loads(line)
        for line in transport_path.read_text(encoding="utf-8").splitlines()
    ]
    assert response.payload == {"kind": "pong", "received": "ping"}
    assert response.source == "component:echo"
    assert response.dest == "component:probe"
    assert len(records) == 2
    request_record, reply_record = records
    assert request_record["event_type"] == "CELL_MESSAGE"
    assert request_record["source"] == "component:probe"
    assert request_record["destination"] == "component:echo"
    assert request_record["data_handle_count"] == 1
    assert request_record["data_handle_content_schemas"] == [JSON_MESSAGE_SCHEMA]
    assert request_record["data_handle_storages"] == ["memfd"]
    assert request_record["data_handle_zones"] == ["eventbus-request"]
    assert request_record["data_bytes"] > 0
    assert "payload" not in request_record
    assert "probe" not in request_record
    assert reply_record["event_type"] == "CELL_MESSAGE"
    assert reply_record["source"] == "component:echo"
    assert reply_record["destination"] == "component:probe"
    assert reply_record["data_handle_count"] == 1
    assert reply_record["data_handle_content_schemas"] == [JSON_MESSAGE_SCHEMA]
    assert reply_record["data_handle_storages"] == ["memfd"]
    assert reply_record["data_handle_zones"] == ["component"]
    assert reply_record["data_bytes"] > 0
    assert "payload" not in reply_record
    assert request_record["correlation_id"]
    assert reply_record["correlation_id"] == request_record["correlation_id"]
    assert bridge.stats.observed_count == 2
    assert bridge.stats.transport_written_count == 2
    assert bridge.stats.dropped_count == 0
    assert bridge.stats.ok

def test_live_bridge_write_failure_never_propagates_to_event_producer(tmp_path: Path) -> None:
    journal_path = tmp_path / "journal-is-a-directory"
    journal_path.mkdir()

    async def scenario() -> EventBusCellLensLiveBridge:
        event_bus = EventBus()
        bridge = EventBusCellLensLiveBridge(
            event_bus,
            journal_path,
            transport_journal_path=journal_path.with_name("cell-transport.jsonl"),
        )
        await bridge.start()
        state = CellState(
            cell_id="cell:component-a",
            component_id="component-a",
            activity_type="diagnostic",
            observed_at="2026-07-14T18:00:00Z",
            activity={},
            load={},
        )
        await event_bus.publish(
            Event(
                EventType.CELL_MESSAGE,
                source="component-a",
                dest="broadcast",
                payload=state.to_json_dict(),
            )
        )
        await bridge.flush()
        await bridge.stop()
        return bridge

    bridge = asyncio.run(scenario())

    assert bridge.stats.observed_count == 1
    assert bridge.stats.written_count == 0
    assert bridge.stats.dropped_count == 1
    assert bridge.stats.ok is False
    assert bridge.stats.errors


def test_explicit_valid_lifecycle_wins_and_negative_visual_costs_are_clamped() -> None:
    event = Event(
        EventType.TICK,
        source="component-b",
        metadata=MappingProxyType(
            {
                "lifecycle_state": "waiting",
                "age": -1,
                "cost": -2,
            }
        ),
    )

    snapshot = event_to_cell_observation_event(
        event,
        observed_at="2026-07-14T18:00:02Z",
    ).to_cell_snapshot()

    assert snapshot.lifecycle_state == "waiting"
    assert snapshot.age == 0.0
    assert snapshot.cost == 0.0

def test_live_bridge_preserves_rich_component_cell_state(tmp_path: Path) -> None:
    journal_path = tmp_path / "cell-lens" / "cells.jsonl"

    async def scenario() -> EventBusCellLensLiveBridge:
        event_bus = EventBus()
        bridge = EventBusCellLensLiveBridge(
            event_bus,
            journal_path,
            transport_journal_path=journal_path.with_name("cell-transport.jsonl"),
        )
        await bridge.start()
        state = CellState(
            cell_id="cell:openvino:1",
            component_id="component:openvino",
            activity_type="embedding",
            observed_at="2026-11-30T12:00:00Z",
            activity={"model": "multilingual-e5-small", "phase": "encoding"},
            load={"active_jobs": 2, "queue_depth": 1},
            capabilities=("embedding",),
            needs=("memory:shared",),
            interactions=({"kind": "request", "target": "component:postgres"},),
            freshness={"status": "fresh", "age_seconds": 0.2},
            provenance={"source": "openvino", "sequence": 8},
        )
        await event_bus.publish(
            Event(
                EventType.CELL_MESSAGE,
                source="component:openvino",
                dest="broadcast",
                payload=state.to_json_dict(),
            )
        )
        await bridge.flush()
        await bridge.stop()
        return bridge

    bridge = asyncio.run(scenario())
    import json
    payload = json.loads(journal_path.read_text(encoding="utf-8").splitlines()[0])

    assert payload["schema"] == "missipy.cell_state.v1"
    assert payload["activity_type"] == "embedding"
    assert payload["activity"]["model"] == "multilingual-e5-small"
    assert payload["load"] == {"active_jobs": 2, "queue_depth": 1}
    assert payload["capabilities"] == ["embedding"]
    assert payload["needs"] == ["memory:shared"]
    assert payload["interactions"][0]["target"] == "component:postgres"
    assert payload["freshness"]["status"] == "fresh"
    assert payload["provenance"]["sequence"] == 8
    assert bridge.stats.written_count == 1
    assert bridge.stats.transport_written_count == 0
    assert bridge.stats.dropped_count == 0


def test_live_bridge_records_real_cell_message_source_and_destination(tmp_path: Path) -> None:
    journal_path = tmp_path / "cells.jsonl"

    async def scenario() -> EventBusCellLensLiveBridge:
        event_bus = EventBus()
        bridge = EventBusCellLensLiveBridge(
            event_bus,
            journal_path,
            transport_journal_path=journal_path.with_name("cell-transport.jsonl"),
        )
        await bridge.start()
        await event_bus.publish(
            Event(
                EventType.CELL_MESSAGE,
                source="component:a",
                dest="component:b",
                payload={"kind": "status-request"},
            )
        )
        await bridge.flush()
        await bridge.stop()
        return bridge

    bridge = asyncio.run(scenario())

    assert not journal_path.exists()
    assert bridge.stats.observed_count == 1
    assert bridge.stats.written_count == 0
    assert bridge.stats.transport_written_count == 1
    import json
    record = json.loads(journal_path.with_name("cell-transport.jsonl").read_text(encoding="utf-8"))
    assert record["event_type"] == "CELL_MESSAGE"
    assert record["source"] == "component:a"
    assert record["destination"] == "component:b"


def test_live_bridge_journals_only_cells_selected_by_kernel_telemetry(
    tmp_path: Path,
) -> None:
    import json

    journal_path = tmp_path / "cells.jsonl"
    telemetry_ref = "component:kernel-telemetry"
    process_cell = CellState(
        cell_id="cell:kernel-event:exec",
        component_id=telemetry_ref,
        activity_type="process.event",
        observed_at="2026-12-11T12:00:00+00:00",
        activity={"event": "exec"},
        load={},
        provenance={"publisher_ref": telemetry_ref},
        source_class="process",
    )


    async def scenario() -> EventBusCellLensLiveBridge:
        event_bus = EventBus()
        bridge = EventBusCellLensLiveBridge(
            event_bus,
            journal_path,
            transport_journal_path=journal_path.with_name("cell-transport.jsonl"),
        )
        await bridge.start()
        await event_bus.publish(
            Event(
                EventType.CELL_MESSAGE,
                source=telemetry_ref,
                dest="component:requester",
                payload={
                    "ok": True,
                    "kind": "kernel.process.events",
                    "events": [process_cell.to_json_dict()],
                },
            )
        )
        await bridge.flush()
        await bridge.stop()
        return bridge

    bridge = asyncio.run(scenario())
    cells = [
        json.loads(line) for line in journal_path.read_text(encoding="utf-8").splitlines()
    ]

    assert {cell["cell_id"] for cell in cells} == {
        "cell:kernel-event:exec",
    }
    assert bridge.stats.written_count == 1
    assert bridge.stats.transport_written_count == 1
    assert bridge.stats.dropped_count == 0


def test_selected_python_observations_remain_memfd_for_passive_bridge(
    tmp_path: Path,
) -> None:
    from kernel.dispatcher import Dispatcher
    from kernel.lifecycle import LifecycleManager
    from kernel.queue import PriorityQueue
    from kernel.registry import Registry
    from kernel.scheduler import Scheduler
    from observability.kernel_telemetry import KernelTelemetry
    from runtime.component import ComponentProxy

    journal_path = tmp_path / "cells.jsonl"

    async def scenario() -> tuple[EventBusCellLensLiveBridge, Event]:
        registry = Registry()
        event_bus = EventBus()
        dispatcher = Dispatcher(event_bus)
        lifecycle = LifecycleManager()
        lifecycle.register_handlers(dispatcher)
        scheduler = Scheduler(
            PriorityQueue(), dispatcher, event_bus, registry,
            context_interval=60.0,
        )
        telemetry = KernelTelemetry(executable="missipy-bpftrace-not-installed")
        proxy = ComponentProxy(telemetry, scheduler)
        registry.register(telemetry.COMPONENT_ID, proxy)
        bridge = EventBusCellLensLiveBridge(
            event_bus,
            journal_path,
            transport_journal_path=journal_path.with_name("cell-transport.jsonl"),
        )
        await bridge.start()
        scheduler_task = asyncio.create_task(scheduler.run())
        await proxy.start()

        # The producer retains its Python observations until this explicit
        # selection request. The passive bridge records only the reply's memfd
        # metadata; the requester receives and decodes the selected body.
        await proxy.context()
        selection = await event_bus.request(
            source="component:cell-lens",
            dest=telemetry.COMPONENT_ID,
            payload={
                "kind": "python.execution.observations.request",
                "limit": 10,
                "pending_only": True,
                "order": "newest",
                "max_bytes": 65_536,
            },
        )
        await bridge.flush()
        await proxy.stop()
        await scheduler.shutdown()
        await scheduler_task
        await bridge.stop()
        return bridge, selection

    bridge, selection = asyncio.run(scenario())

    cells = [
        json.loads(line)
        for line in journal_path.read_text(encoding="utf-8").splitlines()
    ]
    transport_path = journal_path.with_name("cell-transport.jsonl")
    transport = [
        json.loads(line)
        for line in transport_path.read_text(encoding="utf-8").splitlines()
    ]
    selection_replies = [
        row for row in transport
        if row["source"] == "component:kernel-telemetry"
        and row["destination"] == "component:cell-lens"
        and row["event_type"] == "CELL_MESSAGE"
        and row["correlation_id"] == selection.correlation_id
    ]

    assert selection.payload["ok"] is True
    assert selection.payload["kind"] == "python.execution.observations.selection"
    assert selection.payload["selected_count"] > 0
    assert len(selection_replies) == 1
    reply = selection_replies[0]
    assert reply["data_handle_count"] == 1
    assert reply["data_handle_content_schemas"] == [JSON_MESSAGE_SCHEMA]
    assert reply["data_handle_storages"] == ["memfd"]
    assert reply["data_handle_zones"] == ["component"]
    assert reply["data_bytes"] > 0
    assert "payload" not in reply
    assert not any(
        cell["cell_id"].startswith("cell:python-execution:")
        for cell in cells
    )
    assert bridge.stats.dropped_count == 0