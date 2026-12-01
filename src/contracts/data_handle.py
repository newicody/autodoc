from __future__ import annotations

from dataclasses import dataclass
import re
from collections.abc import Mapping
from typing import Any


DATA_HANDLE_SCHEMA = "missipy.shm.data_handle.v1"
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_.:-]{0,127}$")
_HASH_RE = re.compile(r"^[a-z0-9][a-z0-9_:+./=-]{0,255}$")
_STORAGE_VALUES = frozenset({"memfd", "shm", "tmpfs", "zfs", "nvme", "remote", "hardware"})


class DataHandleValidationError(ValueError):
    """Invalid compact reference to data stored outside a message."""


@dataclass(frozen=True, slots=True)
class DataHandle:
    """Immutable, transport-neutral reference to an external data block.

    The handle describes data; it does not own an open file descriptor and
    does not create, transfer, attach, or release the underlying storage.
    """

    schema: str
    handle_id: str
    storage: str
    uri: str
    content_schema: str
    size_bytes: int
    hash: str
    producer: str
    zone: str
    created_at: str
    ttl_seconds: int | None = None

    def __post_init__(self) -> None:
        if self.schema != DATA_HANDLE_SCHEMA:
            raise DataHandleValidationError(f"schema must be {DATA_HANDLE_SCHEMA!r}")
        for field_name in ("handle_id", "producer", "zone"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not _ID_RE.fullmatch(value):
                raise DataHandleValidationError(f"{field_name} contains invalid characters")
        if self.storage not in _STORAGE_VALUES:
            raise DataHandleValidationError("storage must be one of: " + ", ".join(sorted(_STORAGE_VALUES)))
        if not isinstance(self.uri, str) or not self.uri or "\\x00" in self.uri:
            raise DataHandleValidationError("uri must be a non-empty string without NUL bytes")
        if not isinstance(self.content_schema, str) or not self.content_schema.startswith("missipy."):
            raise DataHandleValidationError("content_schema must start with missipy.")
        if isinstance(self.size_bytes, bool) or not isinstance(self.size_bytes, int) or self.size_bytes < 0:
            raise DataHandleValidationError("size_bytes must be a non-negative integer")
        if not isinstance(self.hash, str) or not _HASH_RE.fullmatch(self.hash):
            raise DataHandleValidationError("hash contains invalid characters")
        if not isinstance(self.created_at, str) or "T" not in self.created_at or not self.created_at.endswith("Z"):
            raise DataHandleValidationError("created_at must be a UTC timestamp ending with Z")
        if self.ttl_seconds is not None and (
            isinstance(self.ttl_seconds, bool)
            or not isinstance(self.ttl_seconds, int)
            or self.ttl_seconds < 1
        ):
            raise DataHandleValidationError("ttl_seconds must be a positive integer")

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "DataHandle":
        if not isinstance(raw, Mapping):
            raise DataHandleValidationError("data handle must be a mapping")
        required = {
            "schema", "handle_id", "storage", "uri", "content_schema",
            "size_bytes", "hash", "producer", "zone", "created_at",
        }
        missing = sorted(required.difference(raw))
        if missing:
            raise DataHandleValidationError(
                "data handle missing required fields: " + ", ".join(missing)
            )
        try:
            return cls(
                schema=raw["schema"],
                handle_id=raw["handle_id"],
                storage=raw["storage"],
                uri=raw["uri"],
                content_schema=raw["content_schema"],
                size_bytes=raw["size_bytes"],
                hash=raw["hash"],
                producer=raw["producer"],
                zone=raw["zone"],
                created_at=raw["created_at"],
                ttl_seconds=raw.get("ttl_seconds"),
            )
        except (TypeError, KeyError) as exc:
            raise DataHandleValidationError(f"invalid data handle: {exc}") from exc

    def to_mapping(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "schema": self.schema,
            "handle_id": self.handle_id,
            "storage": self.storage,
            "uri": self.uri,
            "content_schema": self.content_schema,
            "size_bytes": self.size_bytes,
            "hash": self.hash,
            "producer": self.producer,
            "zone": self.zone,
            "created_at": self.created_at,
        }
        if self.ttl_seconds is not None:
            result["ttl_seconds"] = self.ttl_seconds
        return result
