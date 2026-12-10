"""Compatibility exports for the shared JSON report writer."""

from ..contracts.report_io import (
    JsonReportPayload,
    JsonReportWritePolicy,
    JsonReportWriteResult,
    write_json_report_atomic,
    write_json_report_file,
)

__all__ = [
    "JsonReportPayload",
    "JsonReportWritePolicy",
    "JsonReportWriteResult",
    "write_json_report_atomic",
    "write_json_report_file",
]
