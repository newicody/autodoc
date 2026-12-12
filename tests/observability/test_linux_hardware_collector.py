from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any

import pytest

from contracts.cell import CellState
from contracts.component import Component
from contracts.event import Event, EventType
from contracts.hardware import (
    HardwareAcknowledgement,
    HardwareHistoryRequest,
    HardwareReleaseRequest,
)
from observability.linux_hardware_collector import (
    HardwareStoreCapacityError,
    LinuxHardwareCollector,
)


def _sysconf(name: str) -> int:
    values = {
        "SC_PAGE_SIZE": 4096,
        "SC_PHYS_PAGES": 1024 * 1024,
        "SC_AVPHYS_PAGES": 512 * 1024,
    }
    return values[name]


def test_hardware_collector_uses_sysconf_and_sysfs_without_procfs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "sysconf", _sysconf)
    monkeypatch.setattr(os, "cpu_count", lambda: 12)
    monkeypatch.setattr(os, "getloadavg", lambda: (1.0, 0.8, 0.5))
    sys_root = tmp_path / "sys"
    thermal = sys_root / "class/thermal/thermal_zone0"
    thermal.mkdir(parents=True)
    (thermal / "temp").write_text("42500", encoding="ascii")

    collector = LinuxHardwareCollector(sys_root=sys_root)
    sample = collector.collect()
    payload = sample["sample"]
    assert isinstance(payload, dict)
    assert payload["schema"] == "missipy.hardware_sample.v1"
    assert payload["status"] == "complete"
    raw_metrics = payload["metrics"]
    assert isinstance(raw_metrics, list)
    assert all(isinstance(item, dict) for item in raw_metrics)
    metrics = {item["metric"]: item["value"] for item in raw_metrics}
    assert metrics["cpu.logical_count"] == 12
    assert metrics["cpu.load_1m"] == 1.0
    assert metrics["memory.total"] == 1024 * 1024 * 4096
    assert metrics["memory.free"] == 512 * 1024 * 4096
    assert metrics["temperature.zone_0"] == 42.5
    assert not (tmp_path / "proc").exists()


def test_hardware_cells_keep_scheduler_capacity_unknown(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "sysconf", _sysconf)
    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    monkeypatch.setattr(os, "getloadavg", lambda: (0.5, 0.4, 0.3))
    collector = LinuxHardwareCollector(sys_root=tmp_path)
    collector.host_ref = "host:test-host"
    collector.collect()
    states = collector.to_cell_states()

    assert all(isinstance(state, CellState) for state in states)
    assert {state.activity_type for state in states} >= {"hardware.cpu", "hardware.memory"}
    assert {state.component_id for state in states} == {
        LinuxHardwareCollector.COMPONENT_ID
    }
    assert all(state.provenance["scheduler_capacity_inferred"] is False for state in states)
    assert all(
        state.provenance["scheduler_snapshot"]["availability"] == "unknown"
        for state in states
    )


@pytest.mark.asyncio
async def test_hardware_collector_stores_samples_without_automatic_publication(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "sysconf", _sysconf)
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    monkeypatch.setattr(os, "getloadavg", lambda: (0.1, 0.2, 0.3))
    collector = LinuxHardwareCollector(sys_root=tmp_path, interval_seconds=0.01)

    assert isinstance(collector, Component)
    generator = collector.tick()
    pending_next = asyncio.create_task(generator.__anext__())
    await asyncio.sleep(0.02)
    assert not pending_next.done()
    assert collector._last_sample is not None

    too_small = await collector.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="component:requester",
        dest=collector.COMPONENT_ID,
        payload=HardwareHistoryRequest(limit=2, max_bytes=1),
    ))
    assert too_small["ok"] is False
    assert too_small["error"] == "hardware_sample_exceeds_selection_byte_budget"

    history = await collector.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="component:requester",
        dest=collector.COMPONENT_ID,
        payload=HardwareHistoryRequest(limit=2),
    ))
    assert history["ok"] is True
    assert 1 <= history["selected_count"] <= 2
    samples = history["samples"]
    assert isinstance(samples, (list, tuple))
    first_sample = samples[0]
    assert isinstance(first_sample, dict)
    sample_id = first_sample["sample_id"]

    acknowledgement = await collector.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="component:requester",
        dest=collector.COMPONENT_ID,
        payload=HardwareAcknowledgement((sample_id,)),
    ))
    assert acknowledgement["acknowledged_count"] == 1

    pending_next.cancel()
    with pytest.raises(asyncio.CancelledError):
        await pending_next
    await generator.aclose()


@pytest.mark.asyncio
async def test_hardware_release_requires_acknowledgement_and_frees_capacity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "sysconf", _sysconf)
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    monkeypatch.setattr(os, "getloadavg", lambda: (0.1, 0.2, 0.3))
    collector = LinuxHardwareCollector(sys_root=tmp_path, max_history=1)
    collector.collect()
    sample_id = collector._history[0][1].sample_id

    refused = await collector.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="component:requester",
        dest=collector.COMPONENT_ID,
        payload=HardwareReleaseRequest((sample_id,)),
    ))
    assert refused["ok"] is False
    assert refused["released_count"] == 0
    assert len(collector._history) == 1

    acknowledged = await collector.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="component:requester",
        dest=collector.COMPONENT_ID,
        payload=HardwareAcknowledgement((sample_id,)),
    ))
    assert acknowledged["acknowledged_count"] == 1

    released = await collector.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="component:requester",
        dest=collector.COMPONENT_ID,
        payload=HardwareReleaseRequest((sample_id,)),
    ))
    assert released["ok"] is True
    assert released["released_count"] == 1
    assert released["retained_count"] == 0
    assert collector._last_sample is not None
    collector.collect()
    assert len(collector._history) == 1


def test_hardware_history_saturation_does_not_evict_samples(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "sysconf", _sysconf)
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    monkeypatch.setattr(os, "getloadavg", lambda: (0.1, 0.2, 0.3))
    collector = LinuxHardwareCollector(sys_root=tmp_path, max_history=1)
    collector.collect()
    with pytest.raises(HardwareStoreCapacityError):
        collector.collect()
    assert len(collector._history) == 1


@pytest.mark.asyncio
async def test_hardware_context_exposes_latest_component_owned_sample(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "sysconf", _sysconf)
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    monkeypatch.setattr(os, "getloadavg", lambda: (0.1, 0.2, 0.3))
    collector = LinuxHardwareCollector(sys_root=tmp_path)

    empty_context: dict[str, Any] = await collector.context()
    assert empty_context["sample_status"] == "not_collected"
    assert empty_context["latest_sample"] is None

    collector.collect()
    context: dict[str, Any] = await collector.context()
    assert context["sample_status"] == "complete"
    assert context["latest_sample"]["schema"] == "missipy.hardware_sample.v1"
    assert context["latest_sample"]["sample_id"] == collector._last_sample.sample_id
