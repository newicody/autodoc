from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from contracts.cell import CellState
from contracts.component import Component
from contracts.event import Event, EventType
from observability.linux_hardware_collector import LinuxHardwareCollector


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
    assert payload["schema"] == "missipy.hardware_sample.v1"
    assert payload["status"] == "complete"
    metrics = {item["metric"]: item["value"] for item in payload["metrics"]}
    assert metrics["cpu.logical_count"] == 12
    assert metrics["cpu.load_1m"] == 1.0
    assert metrics["memory.total"] == 1024 * 1024 * 4096
    assert metrics["memory.available"] == 512 * 1024 * 4096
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
async def test_hardware_collector_uses_component_generator_contract(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "sysconf", _sysconf)
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    monkeypatch.setattr(os, "getloadavg", lambda: (0.1, 0.2, 0.3))
    collector = LinuxHardwareCollector(sys_root=tmp_path, interval_seconds=0.01)

    assert isinstance(collector, Component)
    generator = collector.tick()
    event = await generator.__anext__()
    assert event.type is EventType.CELL_MESSAGE
    assert event.source == collector.COMPONENT_ID
    assert event.dest == "*"
    assert isinstance(event.payload, CellState)
    await generator.aclose()


@pytest.mark.asyncio
async def test_hardware_context_reports_unknown_when_not_sampled(tmp_path: Path) -> None:
    collector = LinuxHardwareCollector(sys_root=tmp_path)
    context: dict[str, Any] = await collector.context()
    assert context["sample_status"] == "not_collected"
