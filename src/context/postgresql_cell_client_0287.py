"""Typed client for the autonomous PostgreSQL cellular component.

Callers use the component's existing cellular request/reply transport. Command
metadata stays small and JSON-compatible; optional bulk inputs and results are
transferred in separate DataHandle-referenced memfd blocks.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any, Protocol

from contracts.data_handle import DataHandle
from contracts.event import Event

POSTGRESQL_COMMAND_KIND = "postgresql.command"
POSTGRESQL_COMMAND_SCHEMA = "missipy.postgresql.command.v1"
POSTGRESQL_RESULT_KIND = "postgresql.result"
POSTGRESQL_RESULT_ENVELOPE_SCHEMA = "missipy.postgresql.result-envelope.v1"
POSTGRESQL_RESULT_CONTENT_SCHEMA = "missipy.postgresql.result.v1"
POSTGRESQL_AUTHORITY_COMPONENT_REF = "component:love-postgresql-authority"


class PostgreSqlCellDataAccess(Protocol):
    """Data-block operations exposed by the component cell access facade."""

    def read(self, handle_id: str) -> bytes: ...

    def release(self, handle_id: str) -> None: ...


class PostgreSqlCellAccess(Protocol):
    """Component-proxy cellular access with memfd-backed response blocks."""

    data_blocks: PostgreSqlCellDataAccess

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> Event: ...


class PostgreSqlSchedulerCellAccess(Protocol):
    """Scheduler's nested cell request surface for small typed operations."""

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
    ) -> dict[str, object]: ...


class PostgreSqlCellClientError(RuntimeError):
    """A PostgreSQL cellular request failed or violated its typed contract."""


class PostgreSqlCellClient:
    """Issue allowlisted PostgreSQL operations without exposing SQL internals."""

    def __init__(
        self,
        access: PostgreSqlCellAccess | PostgreSqlSchedulerCellAccess,
        *,
        destination: str = POSTGRESQL_AUTHORITY_COMPONENT_REF,
        timeout: float = 10.0,
    ) -> None:
        if not isinstance(destination, str) or not destination.strip():
            raise ValueError("PostgreSQL component destination must be non-empty")
        if timeout <= 0:
            raise ValueError("PostgreSQL cellular timeout must be positive")
        self._access = access
        self._destination = destination
        self._timeout = timeout

    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        *,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> dict[str, Any]:
        """Execute through a component proxy or Scheduler cell boundary.

        Component callers rehydrate a result DataHandle. Scheduler handlers
        receive the already verified JSON result mapping from request_cell().
        """
        if not isinstance(operation, str) or not operation.strip():
            raise ValueError("PostgreSQL operation must be non-empty")
        if not isinstance(arguments, Mapping):
            raise TypeError("PostgreSQL operation arguments must be a mapping")
        if data_handles and not hasattr(self._access, "data_blocks"):
            raise PostgreSqlCellClientError(
                "Scheduler.request_cell does not accept caller-owned data blocks"
            )
        command = {
            "kind": POSTGRESQL_COMMAND_KIND,
            "schema": POSTGRESQL_COMMAND_SCHEMA,
            "operation": operation,
            "arguments": dict(arguments),
        }
        try:
            response = await self._access.request_cell(
                self._destination,
                command,
                timeout=self._timeout,
                metadata={"service": "postgresql", "operation": operation},
                **(
                    {"data_handles": tuple(data_handles)}
                    if hasattr(self._access, "data_blocks")
                    else {}
                ),
            )
        except (TimeoutError, PermissionError, ValueError, RuntimeError) as exc:
            raise PostgreSqlCellClientError(
                f"PostgreSQL cellular operation failed: {type(exc).__name__}"
            ) from exc

        if isinstance(response, Mapping):
            return self._decode_scheduler_response(response, operation)

        try:
            envelope = response.payload
            if not isinstance(envelope, Mapping):
                raise PostgreSqlCellClientError(
                    "PostgreSQL response envelope must be an object"
                )
            if envelope.get("ok") is not True:
                error = envelope.get("error", "postgresql_operation_failed")
                raise PostgreSqlCellClientError(
                    f"PostgreSQL operation rejected: {error}"
                )
            if (
                envelope.get("kind") != POSTGRESQL_RESULT_KIND
                or envelope.get("schema") != POSTGRESQL_RESULT_ENVELOPE_SCHEMA
                or envelope.get("operation") != operation
            ):
                raise PostgreSqlCellClientError(
                    "PostgreSQL response envelope does not match the command"
                )

            handle_id = envelope.get("result_handle_id")
            if not isinstance(handle_id, str) or len(response.data_handles) != 1:
                raise PostgreSqlCellClientError(
                    "PostgreSQL response must reference exactly one result block"
                )
            handle = response.data_handles[0]
            if (
                handle.handle_id != handle_id
                or handle.content_schema != POSTGRESQL_RESULT_CONTENT_SCHEMA
                or handle.content_schema != envelope.get("result_content_schema")
                or handle.size_bytes != envelope.get("result_size_bytes")
                or handle.hash != envelope.get("result_hash")
            ):
                raise PostgreSqlCellClientError(
                    "PostgreSQL result metadata does not match its memfd block"
                )

            raw = self._access.data_blocks.read(handle_id)
            digest = "sha256:" + hashlib.sha256(raw).hexdigest()
            if len(raw) != handle.size_bytes or digest != handle.hash:
                raise PostgreSqlCellClientError(
                    "PostgreSQL result block failed size or digest verification"
                )
            try:
                result = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise PostgreSqlCellClientError(
                    "PostgreSQL result block is not valid UTF-8 JSON"
                ) from exc
            if not isinstance(result, dict):
                raise PostgreSqlCellClientError(
                    "PostgreSQL result block must decode to an object"
                )
            return result
        finally:
            for handle in response.data_handles:
                self._release_quietly(handle.handle_id)

    @staticmethod
    def _decode_scheduler_response(
        response: Mapping[str, object],
        operation: str,
    ) -> dict[str, Any]:
        """Validate Scheduler's decoded service envelope and result object."""
        if response.get("ok") is not True:
            error = response.get("error", "postgresql_operation_failed")
            raise PostgreSqlCellClientError(
                f"PostgreSQL operation rejected: {error}"
            )
        if (
            response.get("kind") != POSTGRESQL_RESULT_KIND
            or response.get("schema") != POSTGRESQL_RESULT_ENVELOPE_SCHEMA
            or response.get("operation") != operation
        ):
            raise PostgreSqlCellClientError(
                "PostgreSQL response envelope does not match the command"
            )
        result = response.get("result")
        if not isinstance(result, Mapping):
            raise PostgreSqlCellClientError(
                "Scheduler PostgreSQL response must contain a result object"
            )
        return dict(result)

    def _release_quietly(self, handle_id: str) -> None:
        try:
            self._access.data_blocks.release(handle_id)
        except KeyError:
            pass


__all__ = (
    "POSTGRESQL_AUTHORITY_COMPONENT_REF",
    "POSTGRESQL_COMMAND_KIND",
    "POSTGRESQL_COMMAND_SCHEMA",
    "POSTGRESQL_RESULT_CONTENT_SCHEMA",
    "POSTGRESQL_RESULT_ENVELOPE_SCHEMA",
    "POSTGRESQL_RESULT_KIND",
    "PostgreSqlCellClient",
    "PostgreSqlCellClientError",
)
