from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from contracts.data_handle import (
    DATA_HANDLE_SCHEMA,
    DataHandle,
    DataHandleValidationError,
)


def _handle() -> DataHandle:
    return DataHandle(
        schema=DATA_HANDLE_SCHEMA,
        handle_id="block:001",
        storage="memfd",
        uri="memfd://block:001",
        content_schema="missipy.test.tensor.v1",
        size_bytes=384 * 4,
        hash="sha256:abc123",
        producer="component:openvino",
        zone="workers",
        created_at="2026-12-01T12:00:00Z",
        ttl_seconds=300,
    )


def test_data_handle_round_trip_and_immutable_contract() -> None:
    handle = _handle()
    assert DataHandle.from_mapping(handle.to_mapping()) == handle
    with pytest.raises(FrozenInstanceError):
        handle.size_bytes = 1  # type: ignore[misc]


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("storage", "database", "storage"),
        ("size_bytes", -1, "size_bytes"),
        ("ttl_seconds", 0, "ttl_seconds"),
        ("content_schema", "other.schema", "content_schema"),
    ],
)
def test_data_handle_rejects_invalid_fields(field: str, value: object, message: str) -> None:
    raw = _handle().to_mapping()
    raw[field] = value
    with pytest.raises(DataHandleValidationError, match=message):
        DataHandle.from_mapping(raw)
