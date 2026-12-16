from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

LOCAL_PROCESS_REQUEST_SCHEMA = "missipy.local_process.request.v1"
LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION = "github.graphql"
_GRAPHQL_VARIABLE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_MAX_QUERY_BYTES = 262_144
_MAX_VARIABLES = 128
_MAX_SCALAR_BYTES = 65_536


class LocalProcessContractError(ValueError):
    """A local-process request violates its bounded operation contract."""


@dataclass(frozen=True, slots=True)
class LocalProcessRequest:
    """A typed request for one explicitly allowlisted local operation.

    The request describes an operation and its data, never an executable,
    shell fragment, working directory, environment, or arbitrary argv.
    """

    operation: str
    query: str
    variables: Mapping[str, str | int | float | bool | None]
    schema: str = LOCAL_PROCESS_REQUEST_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != LOCAL_PROCESS_REQUEST_SCHEMA:
            raise LocalProcessContractError("unsupported local-process request schema")
        if self.operation != LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION:
            raise LocalProcessContractError("local-process operation is not allowlisted")
        if not isinstance(self.query, str) or not self.query.strip():
            raise LocalProcessContractError("GraphQL query must be non-empty text")
        if len(self.query.encode("utf-8")) > _MAX_QUERY_BYTES:
            raise LocalProcessContractError("GraphQL query exceeds the byte limit")
        if not isinstance(self.variables, Mapping):
            raise LocalProcessContractError("GraphQL variables must be a mapping")
        if len(self.variables) > _MAX_VARIABLES:
            raise LocalProcessContractError("too many GraphQL variables")
        normalized: dict[str, str | int | float | bool | None] = {}
        for key, value in self.variables.items():
            if not isinstance(key, str) or not _GRAPHQL_VARIABLE_RE.fullmatch(key):
                raise LocalProcessContractError("invalid GraphQL variable name")
            if value is not None and not isinstance(value, (str, int, float, bool)):
                raise LocalProcessContractError("GraphQL variables must be scalar values")
            if isinstance(value, float) and not __import__("math").isfinite(value):
                raise LocalProcessContractError("GraphQL numeric variables must be finite")
            if isinstance(value, str) and len(value.encode("utf-8")) > _MAX_SCALAR_BYTES:
                raise LocalProcessContractError("GraphQL variable exceeds the byte limit")
            normalized[key] = value
        object.__setattr__(self, "variables", MappingProxyType(normalized))

    def to_mapping(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "operation": self.operation,
            "query": self.query,
            "variables": dict(self.variables),
        }

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> LocalProcessRequest:
        if not isinstance(value, Mapping):
            raise LocalProcessContractError("local-process request must be a mapping")
        expected = {"schema", "operation", "query", "variables"}
        if set(value) != expected:
            raise LocalProcessContractError("local-process request fields are incomplete or unknown")
        variables = value["variables"]
        if not isinstance(variables, Mapping):
            raise LocalProcessContractError("GraphQL variables must be a mapping")
        return cls(
            schema=value["schema"],
            operation=value["operation"],
            query=value["query"],
            variables=variables,
        )


__all__ = (
    "LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION",
    "LOCAL_PROCESS_REQUEST_SCHEMA",
    "LocalProcessContractError",
    "LocalProcessRequest",
)
