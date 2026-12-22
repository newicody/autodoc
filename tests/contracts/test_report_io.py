from __future__ import annotations

import os
import stat

from contracts.report_io import JsonReportWritePolicy, write_json_report_atomic


def test_durable_json_write_syncs_file_and_parent_directory(tmp_path, monkeypatch) -> None:
    report = tmp_path / "state.json"
    real_fsync = os.fsync
    synced_file_types: list[int] = []

    def recording_fsync(file_descriptor: int) -> None:
        synced_file_types.append(stat.S_IFMT(os.fstat(file_descriptor).st_mode))
        real_fsync(file_descriptor)

    monkeypatch.setattr("contracts.report_io.os.fsync", recording_fsync)

    result = write_json_report_atomic(
        JsonReportWritePolicy(path=report, durable=True),
        {"generation": 1, "state": "candidate"},
    )

    assert result.written is True
    assert report.is_file()
    assert synced_file_types == [stat.S_IFREG, stat.S_IFDIR]


def test_atomic_json_write_remains_non_durable_by_default(tmp_path, monkeypatch) -> None:
    report = tmp_path / "report.json"
    real_fsync = os.fsync
    calls: list[int] = []

    def recording_fsync(file_descriptor: int) -> None:
        calls.append(file_descriptor)
        real_fsync(file_descriptor)

    monkeypatch.setattr("contracts.report_io.os.fsync", recording_fsync)

    write_json_report_atomic(JsonReportWritePolicy(path=report), {"ok": True})

    assert report.is_file()
    assert calls == []
