import asyncio
from pathlib import Path
from typing import cast

import pytest

from contracts.cell import CellState
from contracts.event import EventType
from kernel.event_bus import EventBus
from observability.linux_hardware_collector import LinuxHardwareCollector


def test_linux_collector_reports_memory_and_cpu_baseline_as_partial(tmp_path: Path):
    (tmp_path / "stat").write_text("cpu 100 0 50 850 0 0 0 0 0 0\n", encoding="ascii")
    (tmp_path / "meminfo").write_text(
        "MemTotal: 1000 kB\nMemAvailable: 250 kB\n", encoding="ascii"
    )
    collector = LinuxHardwareCollector(proc_root=tmp_path)

    first = collector.collect()
    first_sample = cast(dict[str, object], first["sample"])
    first_metrics = cast(list[dict[str, object]], first_sample["metrics"])
    first_errors = cast(list[dict[str, object]], first_sample["errors"])
    first_cells = cast(list[dict[str, object]], first["cells"])
    assert first_sample["schema"] == "missipy.hardware_sample.v1"
    assert first_sample["status"] == "partial"
    assert {item["metric"] for item in first_metrics} == {
        "memory.total", "memory.available", "memory.used", "memory.utilization"
    }
    assert first_errors[0]["error_type"] == "cpu_baseline_pending"
    assert len(first_cells) == 2
    assert all(
        cast(dict[str, object], cell["scheduler"])["availability"] == "unknown"
        for cell in first_cells
    )

    (tmp_path / "stat").write_text("cpu 150 0 75 1275 0 0 0 0 0 0\n", encoding="ascii")
    second = collector.collect()
    second_sample = cast(dict[str, object], second["sample"])
    second_metrics = cast(list[dict[str, object]], second_sample["metrics"])
    assert second_sample["status"] == "complete"
    cpu = next(item for item in second_metrics if item["metric"] == "cpu.utilization")
    assert cpu["value"] == 15.0


def test_linux_collector_does_not_invent_missing_procfs_values(tmp_path: Path):
    collector = LinuxHardwareCollector(proc_root=tmp_path)
    sample = collector.collect()
    sample_payload = cast(dict[str, object], sample["sample"])

    assert sample_payload["status"] == "error"
    assert sample_payload["metrics"] == []
    assert sample_payload["errors"]



def test_hardware_cell_ids_and_component_refs_are_stable_across_samples(tmp_path: Path):
    (tmp_path / "stat").write_text("cpu 100 0 50 850 0 0 0 0 0 0\n", encoding="ascii")
    (tmp_path / "meminfo").write_text(
        "MemTotal: 1000 kB\nMemAvailable: 250 kB\n", encoding="ascii"
    )
    collector = LinuxHardwareCollector(proc_root=tmp_path)
    collector.host_ref = "host:bareaux"

    collector.collect()
    first = collector.to_cell_states()
    collector.collect()
    second = collector.to_cell_states()

    assert {state.cell_id for state in first} == {state.cell_id for state in second}
    assert {state.component_id for state in first} == {
        "component:linux-hardware-collector:bareaux"
    }
    assert {state.provenance["resource_ref"] for state in first} == {
        "resource:bareaux:cpu", "resource:bareaux:memory"
    }
    assert all(state.provenance["host_ref"] == "host:bareaux" for state in second)
    assert all(
        state.provenance["scheduler_capacity_inferred"] is False
        for state in second
    )


def test_to_cell_states_uses_typed_snapshot_without_serialized_roundtrip(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "stat").write_text("cpu 100 0 50 850 0 0 0 0 0 0\n", encoding="ascii")
    (tmp_path / "meminfo").write_text(
        "MemTotal: 1000 kB\nMemAvailable: 250 kB\n", encoding="ascii"
    )
    collector = LinuxHardwareCollector(proc_root=tmp_path)
    collector.collect()

    monkeypatch.setattr(collector, "snapshot", dict)
    states = collector.to_cell_states()

    assert len(states) == 2
    assert all(isinstance(state, CellState) for state in states)


@pytest.mark.asyncio
async def test_linux_collector_publishes_cell_states_on_canonical_event_bus(
    tmp_path: Path,
) -> None:
    (tmp_path / "stat").write_text("cpu 100 0 50 850 0 0 0 0 0 0\n", encoding="ascii")
    (tmp_path / "meminfo").write_text(
        "MemTotal: 1000 kB\nMemAvailable: 250 kB\n", encoding="ascii"
    )
    collector = LinuxHardwareCollector(proc_root=tmp_path)
    collector.collect()
    (tmp_path / "stat").write_text("cpu 150 0 75 1275 0 0 0 0 0 0\n", encoding="ascii")
    collector.collect()

    event_bus = EventBus()
    inbox = event_bus.subscribe(EventType.CELL_MESSAGE)
    await collector.publish_cell_states(event_bus)
    events = [
        await asyncio.wait_for(inbox.get(), timeout=0.2)
        for _ in range(2)
    ]

    states = [
        event.payload for event in events if isinstance(event.payload, CellState)
    ]
    assert len(states) == 2
    assert {state.activity_type for state in states} == {
        "hardware.cpu", "hardware.memory"
    }
    assert all(event.dest == "*" for event in events)
