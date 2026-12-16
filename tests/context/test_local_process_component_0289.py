from __future__ import annotations

import pytest

from context.local_process_component_0289 import LocalProcessComponent
from contracts.event import Event, EventType
from contracts.local_process import (
    LOCAL_PROCESS_GITHUB_API_READ_OPERATION,
    LOCAL_PROCESS_GITHUB_COPILOT_ORIENTATION_PUBLISH_OPERATION,
    LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
    LOCAL_PROCESS_GITHUB_ISSUE_BODY_UPDATE_OPERATION,
    LOCAL_PROCESS_GITHUB_SERVER_CONTEXT_PUBLISH_OPERATION,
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



def test_local_process_builds_only_repository_scoped_rest_read_command() -> None:
    component = LocalProcessComponent(repository="newicody/projects")
    request = LocalProcessRequest(
        operation=LOCAL_PROCESS_GITHUB_API_READ_OPERATION,
        endpoint="repos/newicody/projects/git/trees/master?recursive=1",
    )

    assert component._build_command(request) == [
        "gh", "api", "repos/newicody/projects/git/trees/master?recursive=1",
    ]


def test_local_process_rejects_rest_read_outside_configured_repository() -> None:
    component = LocalProcessComponent(repository="newicody/projects")
    request = LocalProcessRequest(
        operation=LOCAL_PROCESS_GITHUB_API_READ_OPERATION,
        endpoint="repos/another/repository/issues",
    )

    with pytest.raises(PermissionError, match="outside the configured repository"):
        component._build_command(request)



def test_local_process_builds_only_configured_issue_body_update() -> None:
    component = LocalProcessComponent(repository="newicody/projects")
    request = LocalProcessRequest(operation=LOCAL_PROCESS_GITHUB_ISSUE_BODY_UPDATE_OPERATION, issue_number=42, body="Updated activity")
    assert component._build_command(request) == [
        "gh", "api", "--method", "PATCH",
        "repos/newicody/projects/issues/42", "-f", "body=Updated activity",
    ]


def test_local_process_builds_fixed_server_context_publisher_command(tmp_path) -> None:
    component = LocalProcessComponent(repository="newicody/projects")
    request = LocalProcessRequest(
        operation=LOCAL_PROCESS_GITHUB_SERVER_CONTEXT_PUBLISH_OPERATION,
        issue_number=12, issue_cycle_ordinal=3, branch="main",
        initial_envelope={"repository": "newicody/projects", "issue_number": 12},
        component_snapshots=({"component_ref": "component:scheduler"},),
    )
    command = component._build_command(request, str(tmp_path))
    assert command[1].endswith("tools/publish_git_exchange_server_issue.py")
    assert command[command.index("--repository") + 1] == "newicody/projects"
    assert command[command.index("--branch") + 1] == "main"
    assert command[command.index("--issue-number") + 1] == "12"
    assert command[command.index("--cycle-ordinal") + 1] == "3"
    assert "--initial-envelope" in command
    assert "--component-snapshots" in command
    assert "shell" not in command

def test_local_process_builds_fixed_copilot_orientation_publisher_command(tmp_path) -> None:
    component = LocalProcessComponent(repository="newicody/projects")
    request = LocalProcessRequest(
        operation=LOCAL_PROCESS_GITHUB_COPILOT_ORIENTATION_PUBLISH_OPERATION,
        branch="main",
        candidate_envelope={"issue_number": 12, "orientation": {"summary": "research"}},
    )
    command = component._build_command(request, str(tmp_path))
    assert command[1].endswith("tools/publish_git_exchange_copilot_orientation.py")
    assert command[command.index("--repository") + 1] == "newicody/projects"
    assert command[command.index("--branch") + 1] == "main"
    assert command[command.index("--candidate-envelope") + 1].endswith(
        "copilot-orientation-candidate.json"
    )
    assert "shell" not in command
