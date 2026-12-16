from __future__ import annotations

import pytest

from context.local_process_component_0289 import LocalProcessComponent
from contracts.event import Event, EventType
from contracts.local_process import (
    LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
    LocalProcessRequest,
)


@pytest.mark.asyncio
async def test_local_process_initialization_does_not_start_a_process() -> None:
    component = LocalProcessComponent()

    await component.initialize()
    context = await component.context()

    assert context["status"] == "ready"
    assert context["active_process_count"] == 0
    assert context["process_started_during_initialize"] is False
    assert context["cgroup_placement_verified"] is False

    await component.finalize()
    assert (await component.context())["status"] == "stopped"


@pytest.mark.asyncio
async def test_local_process_rejects_non_parent_requester() -> None:
    component = LocalProcessComponent()
    event = Event(
        type=EventType.CELL_MESSAGE,
        source="component:unrelated",
        dest=component.name,
        correlation_id="request-1",
        payload=LocalProcessRequest(
            operation=LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
            query="query { viewer { login } }",
            variables={},
        ).to_mapping(),
        metadata={
            "caller_component_ref": "component:unrelated",
            "caller_execution_ref": "execution:unrelated",
        },
    )

    with pytest.raises(PermissionError, match="parent component"):
        await component.on_cell_message(event)


@pytest.mark.asyncio
async def test_local_process_rejects_missing_trusted_execution_metadata() -> None:
    component = LocalProcessComponent()
    event = Event(
        type=EventType.CELL_MESSAGE,
        source="component:git-exchange",
        dest=component.name,
        correlation_id="request-2",
        payload=LocalProcessRequest(
            operation=LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
            query="query { viewer { login } }",
            variables={},
        ).to_mapping(),
    )

    with pytest.raises(PermissionError, match="trusted caller execution metadata"):
        await component.on_cell_message(event)
