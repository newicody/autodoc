from pathlib import Path

from observability.linux_hardware_collector import LinuxHardwareCollector


def test_linux_collector_reports_memory_and_cpu_baseline_as_partial(tmp_path: Path):
    (tmp_path / "stat").write_text("cpu 100 0 50 850 0 0 0 0 0 0\n", encoding="ascii")
    (tmp_path / "meminfo").write_text(
        "MemTotal: 1000 kB\nMemAvailable: 250 kB\n", encoding="ascii"
    )
    collector = LinuxHardwareCollector(proc_root=tmp_path)

    first = collector.collect()
    assert first["schema"] == "missipy.hardware_sample.v1"
    assert first["status"] == "partial"
    assert {item["metric"] for item in first["metrics"]} == {
        "memory.total", "memory.available", "memory.used", "memory.utilization"
    }
    assert first["errors"][0]["error_type"] == "cpu_baseline_pending"

    (tmp_path / "stat").write_text("cpu 150 0 75 1275 0 0 0 0 0 0\n", encoding="ascii")
    second = collector.collect()
    assert second["status"] == "complete"
    cpu = next(item for item in second["metrics"] if item["metric"] == "cpu.utilization")
    assert cpu["value"] == 15.0


def test_linux_collector_does_not_invent_missing_procfs_values(tmp_path: Path):
    collector = LinuxHardwareCollector(proc_root=tmp_path)
    sample = collector.collect()

    assert sample["status"] == "error"
    assert sample["metrics"] == []
    assert sample["errors"]
