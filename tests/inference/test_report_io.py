from __future__ import annotations

import json
from pathlib import Path

import pytest

from contracts.report_io import JsonReportWritePolicy as ContractJsonReportWritePolicy
from contracts.report_io import (
    write_json_report_atomic as contract_write_json_report_atomic,
)
from inference.report_io import (
    JsonReportWritePolicy,
    write_json_report_atomic,
    write_json_report_file,
)


def test_write_json_report_file_skips_none_path() -> None:
    result = write_json_report_file(None, {"ok": True})

    assert result.written is False
    assert result.path is None


def test_write_json_report_atomic_writes_sorted_indented_payload(tmp_path) -> None:
    report = tmp_path / "report.json"
    result = write_json_report_atomic(JsonReportWritePolicy(path=report), {"b": 2, "a": 1})

    assert result.written is True
    assert result.path == report
    assert json.loads(report.read_text(encoding="utf-8")) == {"a": 1, "b": 2}
    assert report.read_text(encoding="utf-8").endswith("\n")
    assert not tuple(tmp_path.glob(".report.json.*.tmp"))


def test_json_report_policy_requires_filename() -> None:
    try:
        JsonReportWritePolicy(path=__import__("pathlib").Path("/"))
    except ValueError as exc:
        assert "filename" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected ValueError")

def test_write_json_report_atomic_cleans_temporary_file_when_replace_fails(tmp_path, monkeypatch) -> None:
    report = tmp_path / "report.json"

    def fail_replace(self: Path, target: str | Path) -> Path:
        raise OSError("simulated atomic replace failure")

    monkeypatch.setattr(Path, "replace", fail_replace)

    with pytest.raises(OSError, match="simulated atomic replace failure"):
        write_json_report_atomic(JsonReportWritePolicy(path=report), {"ok": True})

    assert not report.exists()
    assert not tuple(tmp_path.glob(".report.json.*.tmp"))

def test_inference_report_io_reexports_contract_layer() -> None:
    assert JsonReportWritePolicy is ContractJsonReportWritePolicy
    assert write_json_report_atomic is contract_write_json_report_atomic
