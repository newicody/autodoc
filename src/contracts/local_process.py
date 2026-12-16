from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any
from urllib.parse import unquote, urlsplit

LOCAL_PROCESS_REQUEST_SCHEMA = "missipy.local_process.request.v1"
LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION = "github.graphql"
LOCAL_PROCESS_GITHUB_API_READ_OPERATION = "github.api.read"
LOCAL_PROCESS_GITHUB_ISSUE_BODY_UPDATE_OPERATION = "github.issue.body.update"
LOCAL_PROCESS_GITHUB_SERVER_CONTEXT_PUBLISH_OPERATION = "github.server_context.publish"
LOCAL_PROCESS_GITHUB_COPILOT_ORIENTATION_PUBLISH_OPERATION = "github.copilot_orientation.publish"
_GRAPHQL_VARIABLE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_MAX_QUERY_BYTES = 262_144
_MAX_VARIABLES = 128
_MAX_SCALAR_BYTES = 65_536
_MAX_ISSUE_BODY_BYTES = 65_536
_MAX_PUBLICATION_INPUT_BYTES = 1_048_576


class LocalProcessContractError(ValueError):
    """A local-process request violates its bounded operation contract."""


@dataclass(frozen=True, slots=True)
class LocalProcessRequest:
    """A typed request for one explicitly allowlisted local operation.

    The request describes an operation and its data, never an executable,
    shell fragment, working directory, environment, or arbitrary argv.
    """

    operation: str
    query: str = ""
    variables: Mapping[str, str | int | float | bool | None] = field(default_factory=dict)
    endpoint: str | None = None
    issue_number: int | None = None
    body: str | None = None
    issue_cycle_ordinal: int | None = None
    branch: str | None = None
    initial_envelope: Mapping[str, Any] | None = None
    component_snapshots: tuple[Mapping[str, Any], ...] = ()
    candidate_envelope: Mapping[str, Any] | None = None
    schema: str = LOCAL_PROCESS_REQUEST_SCHEMA

    def __post_init__(self) -> None:
        if not isinstance(self.query, str):
            raise LocalProcessContractError("local-process query field must be text")
        if self.schema != LOCAL_PROCESS_REQUEST_SCHEMA:
            raise LocalProcessContractError("unsupported local-process request schema")
        if self.operation == LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION:
            if self.endpoint is not None or self.issue_number is not None or self.body is not None or self.issue_cycle_ordinal is not None or self.branch is not None or self.initial_envelope is not None or self.component_snapshots or self.candidate_envelope is not None:
                raise LocalProcessContractError("GraphQL requests cannot carry a REST endpoint")
            if not isinstance(self.query, str) or not self.query.strip():
                raise LocalProcessContractError("GraphQL query must be non-empty text")
            if len(self.query.encode("utf-8")) > _MAX_QUERY_BYTES:
                raise LocalProcessContractError("GraphQL query exceeds the byte limit")
        elif self.operation == LOCAL_PROCESS_GITHUB_API_READ_OPERATION:
            if self.query or self.variables or self.issue_number is not None or self.body is not None or self.issue_cycle_ordinal is not None or self.branch is not None or self.initial_envelope is not None or self.component_snapshots or self.candidate_envelope is not None:
                raise LocalProcessContractError("GitHub REST reads cannot carry GraphQL fields")
            if not isinstance(self.endpoint, str) or not self.endpoint:
                raise LocalProcessContractError("GitHub REST endpoint must be non-empty text")
            parsed = urlsplit(self.endpoint)
            decoded_path = unquote(parsed.path)
            if (
                parsed.scheme or parsed.netloc or parsed.fragment
                or parsed.path.startswith("/")
                or "\\" in decoded_path
                or any(part in {".", ".."} for part in decoded_path.split("/"))
                or not re.fullmatch(
                    r"repos/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*",
                    decoded_path,
                )
                or len(self.endpoint.encode("utf-8")) > _MAX_SCALAR_BYTES
            ):
                raise LocalProcessContractError("GitHub REST endpoint is not a safe relative API path")
            if parsed.query and not re.fullmatch(r"[A-Za-z0-9_.~%=&:/+-]+", parsed.query):
                raise LocalProcessContractError("GitHub REST endpoint query is invalid")
        elif self.operation == LOCAL_PROCESS_GITHUB_ISSUE_BODY_UPDATE_OPERATION:
            if self.query or self.variables or self.endpoint is not None or self.issue_cycle_ordinal is not None or self.branch is not None or self.initial_envelope is not None or self.component_snapshots or self.candidate_envelope is not None:
                raise LocalProcessContractError("Issue body updates cannot carry GraphQL or REST endpoint fields")
            if isinstance(self.issue_number, bool) or not isinstance(self.issue_number, int) or self.issue_number <= 0:
                raise LocalProcessContractError("Issue body update requires a positive Issue number")
            if not isinstance(self.body, str):
                raise LocalProcessContractError("Issue body update requires text")
            if len(self.body.encode("utf-8")) > _MAX_ISSUE_BODY_BYTES:
                raise LocalProcessContractError("Issue body exceeds the byte limit")
        elif self.operation == LOCAL_PROCESS_GITHUB_SERVER_CONTEXT_PUBLISH_OPERATION:
            if (
                self.query or self.variables or self.endpoint is not None or self.body is not None
                or isinstance(self.issue_number, bool) or not isinstance(self.issue_number, int) or self.issue_number <= 0
                or isinstance(self.issue_cycle_ordinal, bool) or not isinstance(self.issue_cycle_ordinal, int) or self.issue_cycle_ordinal <= 0
                or not isinstance(self.branch, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*(?:/[A-Za-z0-9][A-Za-z0-9._-]*)*", self.branch) or len(self.branch) > 255 or ".." in self.branch.split("/") or any(part.endswith((".", ".lock")) for part in self.branch.split("/"))
                or not isinstance(self.initial_envelope, Mapping)
                or not isinstance(self.component_snapshots, (list, tuple))
                or self.candidate_envelope is not None
                or any(not isinstance(item, Mapping) for item in self.component_snapshots)
            ):
                raise LocalProcessContractError("server_context publication fields are invalid")
            try:
                encoded = json.dumps({"initial_envelope": dict(self.initial_envelope), "component_snapshots": [dict(item) for item in self.component_snapshots]}, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8")
            except (TypeError, ValueError) as exc:
                raise LocalProcessContractError("server_context publication input must be JSON data") from exc
            if len(encoded) > _MAX_PUBLICATION_INPUT_BYTES:
                raise LocalProcessContractError("server_context publication input exceeds the byte limit")
            object.__setattr__(self, "initial_envelope", MappingProxyType(dict(self.initial_envelope)))
            object.__setattr__(self, "component_snapshots", tuple(MappingProxyType(dict(item)) for item in self.component_snapshots))
        elif self.operation == LOCAL_PROCESS_GITHUB_COPILOT_ORIENTATION_PUBLISH_OPERATION:
            if (
                self.query or self.variables or self.endpoint is not None or self.issue_number is not None
                or self.body is not None or self.issue_cycle_ordinal is not None
                or self.initial_envelope is not None or self.component_snapshots
                or not isinstance(self.branch, str)
                or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*(?:/[A-Za-z0-9][A-Za-z0-9._-]*)*", self.branch)
                or len(self.branch) > 255 or ".." in self.branch.split("/")
                or any(part.endswith((".", ".lock")) for part in self.branch.split("/"))
                or not isinstance(self.candidate_envelope, Mapping)
            ):
                raise LocalProcessContractError("Copilot orientation publication fields are invalid")
            try:
                encoded = json.dumps(dict(self.candidate_envelope), ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8")
            except (TypeError, ValueError) as exc:
                raise LocalProcessContractError("Copilot orientation candidate must be JSON data") from exc
            if len(encoded) > _MAX_PUBLICATION_INPUT_BYTES:
                raise LocalProcessContractError("Copilot orientation candidate exceeds the byte limit")
            object.__setattr__(self, "candidate_envelope", MappingProxyType(dict(self.candidate_envelope)))
        else:
            raise LocalProcessContractError("local-process operation is not allowlisted")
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
            if isinstance(value, float) and not math.isfinite(value):
                raise LocalProcessContractError("GraphQL numeric variables must be finite")
            if isinstance(value, str) and len(value.encode("utf-8")) > _MAX_SCALAR_BYTES:
                raise LocalProcessContractError("GraphQL variable exceeds the byte limit")
            normalized[key] = value
        object.__setattr__(self, "variables", MappingProxyType(normalized))

    def to_mapping(self) -> dict[str, Any]:
        value: dict[str, Any] = {
            "schema": self.schema,
            "operation": self.operation,
            "query": self.query,
            "variables": dict(self.variables),
            "endpoint": self.endpoint,
            "issue_number": self.issue_number,
            "body": self.body,
        }
        if self.operation == LOCAL_PROCESS_GITHUB_COPILOT_ORIENTATION_PUBLISH_OPERATION:
            value.update({"branch": self.branch, "candidate_envelope": dict(self.candidate_envelope or {})})
        if self.operation == LOCAL_PROCESS_GITHUB_SERVER_CONTEXT_PUBLISH_OPERATION:
            value.update({
                "issue_cycle_ordinal": self.issue_cycle_ordinal,
                "branch": self.branch,
                "initial_envelope": dict(self.initial_envelope or {}),
                "component_snapshots": [dict(item) for item in self.component_snapshots],
            })
        return value

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> LocalProcessRequest:
        if not isinstance(value, Mapping):
            raise LocalProcessContractError("local-process request must be a mapping")
        legacy_fields = {"schema", "operation", "query", "variables", "endpoint"}
        current_fields = legacy_fields | {"issue_number", "body"}
        publication_fields = current_fields | {"issue_cycle_ordinal", "branch", "initial_envelope", "component_snapshots"}
        orientation_fields = current_fields | {"branch", "candidate_envelope"}
        if set(value) not in (legacy_fields, current_fields, publication_fields, orientation_fields):
            raise LocalProcessContractError("local-process request fields are incomplete or unknown")
        variables = value["variables"]
        if not isinstance(variables, Mapping):
            raise LocalProcessContractError("GraphQL variables must be a mapping")
        return cls(
            schema=value["schema"],
            operation=value["operation"],
            query=value["query"],
            variables=variables,
            endpoint=value["endpoint"],
            issue_number=value.get("issue_number"),
            body=value.get("body"),
            issue_cycle_ordinal=value.get("issue_cycle_ordinal"),
            branch=value.get("branch"),
            initial_envelope=value.get("initial_envelope"),
            component_snapshots=tuple(value.get("component_snapshots", ())),
            candidate_envelope=value.get("candidate_envelope"),
        )


__all__ = (
    "LOCAL_PROCESS_GITHUB_API_READ_OPERATION",
    "LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION",
    "LOCAL_PROCESS_GITHUB_ISSUE_BODY_UPDATE_OPERATION",
    "LOCAL_PROCESS_GITHUB_SERVER_CONTEXT_PUBLISH_OPERATION",
    "LOCAL_PROCESS_GITHUB_COPILOT_ORIENTATION_PUBLISH_OPERATION",
    "LOCAL_PROCESS_REQUEST_SCHEMA",
    "LocalProcessContractError",
    "LocalProcessRequest",
)
