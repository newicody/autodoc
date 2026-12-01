#!/usr/bin/env python3
"""Publish a short, real EventBus demonstration for the Cell Lens viewer.

Run this in a second terminal while visualize_cell_population_vispy.py is
watching the same journal files with --tail. The demo owns its own in-process
EventBus and uses the normal Cell Lens bridge; it does not modify the Scheduler.
"""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
from pathlib import Path

from context.event_bus_cell_lens_live_bridge_0284 import EventBusCellLensLiveBridge
from contracts.cell import CellState
from contracts.event import Event, EventType
from kernel.event_bus import EventBus


def utc_now_text() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def make_state(
    *,
    component_id: str,
    cell_id: str,
    phase: str,
    active_jobs: int,
    task_id: str = "",
    interactions: tuple[dict[str, str], ...] = (),
) -> CellState:
    return CellState(
        cell_id=cell_id,
        component_id=component_id,
        activity_type="cell-lens-demo",
        observed_at=utc_now_text(),
        activity={"phase": phase, "description": "Synthetic demonstration activity"},
        load={"active_jobs": active_jobs, "queue_depth": 0},
        capabilities=("cellular-messaging", "state-reporting"),
        needs=(),
        interactions=interactions,
        freshness={"status": "fresh"},
        provenance={"source": "tools/demo_cell_lens_events.py"},
        task_id=task_id,
        source_class="demo",
    )


def drain_inboxes(*queues: asyncio.Queue[Event]) -> int:
    received = 0
    for queue in queues:
        while not queue.empty():
            queue.get_nowait()
            queue.task_done()
            received += 1
    return received


async def publish_state(bus: EventBus, state: CellState) -> None:
    await bus.publish(
        Event(
            type=EventType.CELL_MESSAGE,
            source=state.component_id,
            dest="broadcast",
            payload=state,
            correlation_id=state.task_id or None,
            metadata={"source_class": "demo", "lifecycle_state": "running"},
        )
    )


async def run_demo(journal: Path, transport_journal: Path, pause: float) -> None:
    bus = EventBus()
    bridge = EventBusCellLensLiveBridge(
        bus,
        journal,
        transport_journal_path=transport_journal,
    )
    component_a = "demo:cell-a"
    component_b = "demo:cell-b"
    cell_a = "demo-cell-a"
    cell_b = "demo-cell-b"
    inbox_a = bus.subscribe_component(component_a)
    inbox_b = bus.subscribe_component(component_b)
    received_count = 0

    await bridge.start()
    try:
        print("Publication des deux cellules de démonstration…", flush=True)
        await publish_state(
            bus,
            make_state(
                component_id=component_a,
                cell_id=cell_a,
                phase="ready",
                active_jobs=0,
                interactions=({"kind": "demo-link", "target": component_b},),
            ),
        )
        await publish_state(
            bus,
            make_state(
                component_id=component_b,
                cell_id=cell_b,
                phase="ready",
                active_jobs=0,
            ),
        )
        received_count += drain_inboxes(inbox_a, inbox_b)
        await bridge.flush()
        await asyncio.sleep(pause)

        correlation_id = "demo-correlation-a-to-b"
        print("Envoi d'un CELL_MESSAGE : cellule A → cellule B…", flush=True)
        await bus.publish(
            Event(
                type=EventType.CELL_MESSAGE,
                source=component_a,
                dest=component_b,
                payload={"kind": "demo-ping", "message": "hello"},
                correlation_id=correlation_id,
                metadata={"source_class": "demo", "lifecycle_state": "running"},
            )
        )
        received_count += drain_inboxes(inbox_a, inbox_b)
        await bridge.flush()
        await asyncio.sleep(pause)

        print("Mise à jour de l'état de la cellule B…", flush=True)
        await publish_state(
            bus,
            make_state(
                component_id=component_b,
                cell_id=cell_b,
                phase="message-received",
                active_jobs=1,
                task_id=correlation_id,
            ),
        )
        received_count += drain_inboxes(inbox_a, inbox_b)
        await bridge.flush()
        await asyncio.sleep(pause)

        print("Réponse : cellule B → cellule A…", flush=True)
        await bus.publish(
            Event(
                type=EventType.CELL_MESSAGE,
                source=component_b,
                dest=component_a,
                payload={"kind": "demo-reply", "message": "ack"},
                correlation_id=correlation_id,
                metadata={"source_class": "demo", "lifecycle_state": "completed"},
            )
        )
        received_count += drain_inboxes(inbox_a, inbox_b)
        await bridge.flush()
        print(
            "Démonstration terminée — "
            f"{bridge.stats.written_count} états, "
            f"{bridge.stats.transport_written_count} messages observés, "
            f"{received_count} messages reçus par les cellules, "
            f"{len(bridge.stats.errors)} erreur(s).",
            flush=True,
        )
    finally:
        await bridge.stop()
        bus.unsubscribe_component(component_a)
        bus.unsubscribe_component(component_b)
        bus.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Publie quelques événements cellulaires réels pour tester Cell Lens."
    )
    parser.add_argument("--journal", type=Path, required=True)
    parser.add_argument("--transport-journal", type=Path, required=True)
    parser.add_argument("--pause", type=float, default=0.8)
    args = parser.parse_args()
    if args.pause < 0:
        parser.error("--pause doit être positif ou nul")
    asyncio.run(run_demo(args.journal, args.transport_journal, args.pause))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
