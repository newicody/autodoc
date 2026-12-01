from pathlib import Path

from observability.linux_hardware_collector import LinuxHardwareCollector


def test_linux_collector_reports_memory_and_cpu_baseline_as_partial(tmp_path: Path):
    (tmp_path / "stat").write_text("cpu 100 0 50 850 0 0 0 0 0 0\n", encoding="ascii")
    (tmp_path / "meminfo").write_text(
        "MemTotal: 1000 kB\nMemAvailable: 250 kB\n", encoding="ascii"
    )
    collector = LinuxHardwareCollector(proc_root=tmp_path)

    first = collector.collect()
    assert first["sample"]["schema"] == "missipy.hardware_sample.v1"
    assert first["sample"]["status"] == "partial"
    assert {item["metric"] for item in first["sample"]["metrics"]} == {
        "memory.total", "memory.available", "memory.used", "memory.utilization"
    }
    assert first["sample"]["errors"][0]["error_type"] == "cpu_baseline_pending"
    assert len(first["cells"]) == 2
    assert all(cell["scheduler"]["availability"] == "unknown" for cell in first["cells"])

    (tmp_path / "stat").write_text("cpu 150 0 75 1275 0 0 0 0 0 0\n", encoding="ascii")
    second = collector.collect()
    assert second["sample"]["status"] == "complete"
    cpu = next(item for item in second["sample"]["metrics"] if item["metric"] == "cpu.utilization")
    assert cpu["value"] == 15.0


def test_linux_collector_does_not_invent_missing_procfs_values(tmp_path: Path):
    collector = LinuxHardwareCollector(proc_root=tmp_path)
    sample = collector.collect()

    assert sample["sample"]["status"] == "error"
    assert sample["sample"]["metrics"] == []
    assert sample["sample"]["errors"]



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
