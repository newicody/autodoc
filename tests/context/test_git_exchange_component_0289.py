from __future__ import annotations

import asyncio

import pytest

from context.git_exchange_component_0289 import GitExchangeComponent
from contracts.event import Event, EventType


class _Scheduler:
    def __init__(self) -> None:
        self.events: list[object] = []

    async def emit(self, event: object) -> None:
        self.events.append(event)


def test_git_exchange_is_a_periodic_artifact_component_without_webhook_ingress() -> None:
    scheduler = _Scheduler()
    component = GitExchangeComponent(
        scheduler=scheduler,
        repository="newicody/projects",
        branch="master",
        interval_seconds=17.0,
    )

    assert component.watcher.interval_seconds == 17.0
    assert component.watcher._run_process is None
    assert component.processor.run_process is None
    assert component.watcher.on_initial_artifact == component.processor
    assert component.watcher.on_copilot_orientation_candidate.__self__ is component.processor
    assert component.watcher.on_copilot_orientation_artifact.__self__ is component
    assert not hasattr(component, "_handle_webhook_request")
    assert component.project_v2_reconciler is None


def test_project_board_status_reconciliation_does_not_authorize_admission() -> None:
    component = GitExchangeComponent(
        scheduler=_Scheduler(),
        repository="newicody/projects",
        branch="master",
        project_v2_id="PVT_optional",
        project_v2_status_field_id="PVTSSF_status",
    )

    context = asyncio.run(component.context())

    assert context["project_v2_association"]["enabled"] is True
    assert context["project_v2_association"]["project_id"] == "PVT_optional"
    assert context["project_v2_association"]["status_field_id"] == "PVTSSF_status"
    assert context["project_v2_association"]["controls_research_admission"] is False
    assert "github.webhook.authenticate" not in context["capabilities"]
    assert context["project_v2_association"]["status_reconciliation_enabled"] is True
    assert component.project_v2_reconciler.run_process is None
    assert "github.project_v2.status.poll" in context["capabilities"]


def test_component_lifecycle_does_not_open_an_incoming_listener() -> None:
    component = GitExchangeComponent(
        scheduler=_Scheduler(),
        repository="newicody/projects",
        branch="master",
    )

    asyncio.run(component.initialize())
    assert asyncio.run(component.context())["status"] == "ready"
    asyncio.run(component.finalize())
    assert asyncio.run(component.context())["status"] == "stopped"



class _CellDataBlocks:
    def create(self, *_args, **_kwargs):
        raise AssertionError("this test double does not create data blocks")


class _CellAccess:
    def __init__(self) -> None:
        self.requests: list[tuple[str, dict[str, object], float]] = []
        self.data_blocks = _CellDataBlocks()

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float,
    ) -> Event:
        self.requests.append((destination, payload, timeout))
        return Event(
            type=EventType.CELL_MESSAGE,
            source=destination,
            dest="component:git-exchange",
            payload={
                "ok": True,
                "result": {"data": {"repository": {"nameWithOwner": "newicody/projects"}}},
            },
        )


def test_graphql_query_uses_child_local_process_cell_from_worker_thread() -> None:
    async def scenario() -> None:
        component = GitExchangeComponent(
            scheduler=_Scheduler(),
            repository="newicody/projects",
            branch="master",
        )
        access = _CellAccess()
        component.bind_cell_access(access)
        await component.initialize()
        try:
            result = await asyncio.to_thread(
                component._graphql_query,
                "query Test { repository { nameWithOwner } }",
                {"owner": "newicody", "name": "projects", "number": 42},
            )
            assert result["data"]["repository"]["nameWithOwner"] == "newicody/projects"
            assert len(access.requests) == 1
            destination, payload, timeout = access.requests[0]
            assert destination == "component:local-process"
            assert payload["operation"] == "github.graphql"
            assert payload["query"].startswith("query Test")
            assert payload["variables"] == {
                "owner": "newicody",
                "name": "projects",
                "number": 42,
            }
            assert timeout == 12.0
        finally:
            await component.finalize()

    asyncio.run(scenario())


def test_graphql_query_fails_closed_without_proxy_cell_access() -> None:
    component = GitExchangeComponent(
        scheduler=_Scheduler(),
        repository="newicody/projects",
        branch="master",
    )
    with pytest.raises(RuntimeError, match="cellular access is not bound"):
        component._graphql_query("query Test { viewer { login } }", {})



def test_github_rest_read_uses_child_local_process_cell_from_worker_thread() -> None:
    async def scenario() -> None:
        component = GitExchangeComponent(
            scheduler=_Scheduler(),
            repository="newicody/projects",
            branch="master",
        )
        access = _CellAccess()
        component.bind_cell_access(access)
        await component.initialize()
        try:
            result = await asyncio.to_thread(
                component._github_api_json,
                "repos/newicody/projects/git/trees/master?recursive=1",
            )
            assert result["data"]["repository"]["nameWithOwner"] == "newicody/projects"
            assert len(access.requests) == 1
            destination, payload, timeout = access.requests[0]
            assert destination == "component:local-process"
            assert payload["operation"] == "github.api.read"
            assert payload["endpoint"] == "repos/newicody/projects/git/trees/master?recursive=1"
            assert timeout == 12.0
        finally:
            await component.finalize()

    asyncio.run(scenario())



def test_issue_body_update_uses_child_local_process_cell_from_worker_thread() -> None:
    async def scenario() -> None:
        component = GitExchangeComponent(scheduler=_Scheduler(), repository="newicody/projects", branch="master")
        access = _CellAccess()
        component.bind_cell_access(access)
        await component.initialize()
        try:
            result = await asyncio.to_thread(component._github_issue_body_update, 42, "New activity")
            assert result["data"]["repository"]["nameWithOwner"] == "newicody/projects"
            destination, payload, timeout = access.requests[0]
            assert destination == "component:local-process"
            assert payload["operation"] == "github.issue.body.update"
            assert payload["issue_number"] == 42
            assert payload["body"] == "New activity"
            assert timeout == 12.0
        finally:
            await component.finalize()
    asyncio.run(scenario())


def test_server_context_publication_uses_local_process_cell_from_worker_thread() -> None:
    async def scenario() -> None:
        component = GitExchangeComponent(
            scheduler=_Scheduler(), repository="newicody/projects", branch="main",
        )
        access = _CellAccess()
        component.bind_cell_access(access)
        await component.initialize()
        try:
            result = await asyncio.to_thread(
                component._publish_server_context_cellular,
                {"repository": "newicody/projects", "issue_number": 12},
                ({"component_ref": "component:scheduler"},),
                12,
                2,
            )
            assert result["data"]["repository"]["nameWithOwner"] == "newicody/projects"
            destination, payload, timeout = access.requests[0]
            assert destination == "component:local-process"
            assert payload["operation"] == "github.server_context.publish"
            assert payload["issue_number"] == 12
            assert payload["issue_cycle_ordinal"] == 2
            assert payload["branch"] == "main"
            assert payload["initial_envelope"]["issue_number"] == 12
            assert payload["component_snapshots"][0]["component_ref"] == "component:scheduler"
            assert timeout == 12.0
        finally:
            await component.finalize()
    asyncio.run(scenario())

def test_copilot_orientation_publication_uses_local_process_cell_from_worker_thread() -> None:
    async def scenario() -> None:
        component = GitExchangeComponent(
            scheduler=_Scheduler(), repository="newicody/projects", branch="main",
        )
        access = _CellAccess()
        component.bind_cell_access(access)
        await component.initialize()
        candidate = {"issue_number": 12, "orientation": {"summary": "research"}}
        try:
            result = await asyncio.to_thread(
                component._publish_orientation_candidate_cellular, candidate,
            )
            assert result["data"]["repository"]["nameWithOwner"] == "newicody/projects"
            destination, payload, timeout = access.requests[0]
            assert destination == "component:local-process"
            assert payload["operation"] == "github.copilot_orientation.publish"
            assert payload["branch"] == "main"
            assert payload["candidate_envelope"] == candidate
            assert timeout == 12.0
        finally:
            await component.finalize()
    asyncio.run(scenario())
