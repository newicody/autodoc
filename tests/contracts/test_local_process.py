from __future__ import annotations

import pytest

from contracts.local_process import (
    LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
    LOCAL_PROCESS_REQUEST_SCHEMA,
    LocalProcessContractError,
    LocalProcessRequest,
)


def test_github_graphql_request_round_trips_as_a_strict_mapping() -> None:
    request = LocalProcessRequest(
        operation=LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
        query="query Issue($number: Int!) { repository { issue(number: $number) { title } } }",
        variables={"number": 42, "includeClosed": False},
    )

    restored = LocalProcessRequest.from_mapping(request.to_mapping())

    assert restored == request
    assert restored.schema == LOCAL_PROCESS_REQUEST_SCHEMA
    assert restored.variables["number"] == 42


@pytest.mark.parametrize(
    ("operation", "query", "variables"),
    [
        ("shell", "echo unsafe", {}),
        (LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION, "", {}),
        (LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION, "query { viewer { login } }", {"bad-name": 1}),
        (LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION, "query { viewer { login } }", {"nested": {"x": 1}}),
        (LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION, "query { viewer { login } }", {"number": float("inf")}),
    ],
)
def test_request_rejects_unallowlisted_or_invalid_arguments(
    operation: str,
    query: str,
    variables: dict[str, object],
) -> None:
    with pytest.raises(LocalProcessContractError):
        LocalProcessRequest(operation=operation, query=query, variables=variables)


def test_request_rejects_unknown_or_missing_mapping_fields() -> None:
    with pytest.raises(LocalProcessContractError):
        LocalProcessRequest.from_mapping({
            "schema": LOCAL_PROCESS_REQUEST_SCHEMA,
            "operation": LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
            "query": "query { viewer { login } }",
            "variables": {},
            "command": "sh",
        })


def test_request_defensively_freezes_variables() -> None:
    variables = {"owner": "newicody"}
    request = LocalProcessRequest(
        operation=LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
        query="query { viewer { login } }",
        variables=variables,
    )
    variables["owner"] = "attacker"

    assert request.variables["owner"] == "newicody"
    with pytest.raises(TypeError):
        request.variables["owner"] = "mutate"  # type: ignore[index]
