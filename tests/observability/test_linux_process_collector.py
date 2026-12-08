from __future__ import annotations

from pathlib import Path

from observability.linux_process_collector import LinuxProcessCollector


def _write_process(root: Path, *, user_ticks: int, system_ticks: int = 20) -> None:
    process = root / "123"
    process.mkdir(exist_ok=True)
    # Fields begin at state (field 3); utime/stime/thread-count/starttime
    # occupy indexes 11, 12, 17 and 19 in this suffix.
    fields = [
        "S", "1", "0", "0", "0", "0", "0", "0", "0", "0", "0",
        str(user_ticks), str(system_ticks), "0", "0", "0", "0", "3", "0", "9000",
    ]
    (process / "stat").write_text(f"123 (worker process) {' '.join(fields)}\n", encoding="ascii")
    (process / "status").write_text(
        "Name:\tworker process\nVmRSS:\t4096 kB\nVmSize:\t8192 kB\n",
        encoding="ascii",
    )


def test_process_collector_uses_stable_pid_starttime_identity_and_read_only_metrics(tmp_path: Path) -> None:
    (tmp_path / "sys/kernel").mkdir(parents=True)
    (tmp_path / "sys/kernel/hostname").write_text("bareaux\n", encoding="utf-8")
    (tmp_path / "sys/kernel/random").mkdir()
    (tmp_path / "sys/kernel/random/boot_id").write_text("boot-123\n", encoding="ascii")
    _write_process(tmp_path, user_ticks=100)
    clock_values = iter((1_000_000_000, 2_000_000_000))
    collector = LinuxProcessCollector(
        proc_root=tmp_path,
        component_refs_by_pid={123: ("component:worker",)},
        clock=lambda: "2026-12-01T12:00:00Z",
        monotonic_ns=lambda: next(clock_values),
    )

    first = collector.collect()[0]
    _write_process(tmp_path, user_ticks=150)
    second = collector.collect()[0]

    assert first.cell_id == second.cell_id == "cell:process:bareaux:boot-123:123:9000"
    assert first.component_id == "component:linux-process-collector:bareaux"
    assert first.activity["name"] == "worker process"
    assert second.load["cpu.utilization"] is not None
    assert second.load["memory.rss_bytes"] == 4 * 1024 * 1024
    assert second.load["memory.vms_bytes"] == 8 * 1024 * 1024
    assert second.load["thread_count"] == 3
    assert second.provenance["host_ref"] == "host:bareaux"
    assert second.interactions[0]["target"] == "resource:bareaux:cpu"
    assert second.interactions[1]["target"] == "resource:bareaux:memory"


def test_procfs_record_keeps_numeric_counters_and_optional_memory_typed(tmp_path: Path) -> None:
    process = tmp_path / "123"
    process.mkdir()
    fields = [
        "S", "1", "0", "0", "0", "0", "0", "0", "0", "0", "0",
        "100", "20", "0", "0", "0", "0", "3", "0", "9000",
    ]
    (process / "stat").write_text(
        f"123 (worker process) {' '.join(fields)}\\n", encoding="ascii"
    )
    (process / "status").write_text("Name:\\tworker process\\n", encoding="ascii")

    parsed = LinuxProcessCollector(proc_root=tmp_path)._read_process(process)

    assert parsed["pid"] == 123
    assert parsed["parent_pid"] == 1
    assert parsed["cpu_ticks"] == 120
    assert parsed["start_ticks"] == 9000
    assert parsed["thread_count"] == 3
    assert parsed["rss_bytes"] is None
    assert parsed["vms_bytes"] is None


def test_process_component_binding_requires_exact_process_reference(tmp_path: Path) -> None:
    (tmp_path / "sys/kernel").mkdir(parents=True)
    (tmp_path / "sys/kernel/hostname").write_text("bareaux\n", encoding="utf-8")
    (tmp_path / "sys/kernel/random").mkdir()
    (tmp_path / "sys/kernel/random/boot_id").write_text("boot-123\n", encoding="ascii")
    _write_process(tmp_path, user_ticks=100)
    process_ref = "process:bareaux:boot-123:123:9000"
    collector = LinuxProcessCollector(
        proc_root=tmp_path,
        component_bindings={process_ref: "component:openvino"},
    )

    state = collector.collect()[0]

    assert state.provenance["binding_is_explicit"] is True
    assert state.provenance["component_binding"] == "component:openvino"
    assert state.interactions[-1] == {
        "kind": "virtual-process-component-binding",
        "target": "component:openvino",
    }



def test_process_collector_filters_to_explicit_scheduler_pid_allowlist(tmp_path: Path) -> None:
    (tmp_path / "sys/kernel").mkdir(parents=True)
    (tmp_path / "sys/kernel/hostname").write_text("bareaux\n", encoding="utf-8")
    (tmp_path / "sys/kernel/random").mkdir()
    (tmp_path / "sys/kernel/random/boot_id").write_text("boot-123\n", encoding="ascii")
    _write_process(tmp_path, user_ticks=100)
    ignored = tmp_path / "456"
    ignored.mkdir()
    fields = ["S", "1", "0", "0", "0", "0", "0", "0", "0", "0", "0", "1", "1", "0", "0", "0", "0", "1", "0", "9001"]
    (ignored / "stat").write_text(f"456 (unrelated) {' '.join(fields)}\n", encoding="ascii")
    (ignored / "status").write_text("Name:\tunrelated\nVmRSS:\t1024 kB\n", encoding="ascii")
    collector = LinuxProcessCollector(
        proc_root=tmp_path,
        component_refs_provider=lambda: {123: ("component:registered-a", "component:registered-b")},
    )

    states = collector.collect()

    assert len(states) == 1
    assert states[0].component_id == "component:linux-process-collector:bareaux"
    assert {item["target"] for item in states[0].interactions if item["kind"] == "virtual-process-component-binding"} == {
        "component:registered-a", "component:registered-b"
    }
    assert states[0].provenance["process_scope"] == "component_declared_only"



def test_process_collector_emits_nothing_without_component_declarations(tmp_path: Path) -> None:
    (tmp_path / "sys/kernel").mkdir(parents=True)
    (tmp_path / "sys/kernel/hostname").write_text("bareaux\n", encoding="utf-8")
    (tmp_path / "sys/kernel/random").mkdir()
    (tmp_path / "sys/kernel/random/boot_id").write_text("boot-123\n", encoding="ascii")
    _write_process(tmp_path, user_ticks=100)

    collector = LinuxProcessCollector(proc_root=tmp_path)

    assert collector.collect() == ()
