from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncGenerator
from typing import Any

import pytest

from context import local_process_component_0289
from context.local_process_component_0289 import LocalProcessComponent
from contracts.component import Component
from contracts.event import Event, EventType
from contracts.local_process import (
    LOCAL_PROCESS_GITHUB_API_READ_OPERATION,
    LOCAL_PROCESS_GITHUB_COPILOT_ORIENTATION_PUBLISH_OPERATION,
    LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
    LOCAL_PROCESS_GITHUB_ISSUE_BODY_UPDATE_OPERATION,
    LOCAL_PROCESS_GITHUB_SERVER_CONTEXT_PUBLISH_OPERATION,
    LOCAL_PROCESS_REQUEST_SCHEMA,
    LocalProcessContractError,
    LocalProcessRequest,
)
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.lifecycle import LifecycleManager
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from runtime.component import ComponentProxy


@pytest.mark.asyncio
async def test_local_process_initialization_does_not_start_a_process() -> None:
    component = LocalProcessComponent()

    await component.initialize()
    context = await component.context()

    assert context["status"] == "ready"
    assert context["parent_component_ref"] == "component:poubelle"
    assert context["active_process_count"] == 0
    assert context["process_started_during_initialize"] is False
    assert context["cgroup_placement_configured"] is False
    assert context["cgroup_placement_verified"] is False
    assert context["cgroup_placement_verification_count"] == 0

    await component.finalize()
    assert (await component.context())["status"] == "stopped"


@pytest.mark.asyncio
async def test_local_process_rejects_undeclared_caller() -> None:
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

    with pytest.raises(PermissionError, match="not allowed"):
        await component.on_cell_message(event)


@pytest.mark.asyncio
async def test_local_process_rejects_missing_trusted_execution_metadata() -> None:
    component = LocalProcessComponent(
        allowed_caller_component_refs=("component:git-exchange",)
    )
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

    with pytest.raises(PermissionError, match="caller metadata"):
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



@pytest.mark.asyncio
async def test_local_process_accepts_an_explicit_non_owner_caller() -> None:
    component = LocalProcessComponent(
        parent_component_ref="component:process-owner",
        allowed_caller_component_refs=("component:research-worker",),
    )
    event = Event(
        type=EventType.CELL_MESSAGE,
        source="component:research-worker",
        dest=component.name,
        correlation_id="request-research-worker",
        payload={
            "schema": LOCAL_PROCESS_REQUEST_SCHEMA,
            "operation": "not-allowlisted",
            "query": "",
            "variables": {},
            "endpoint": None,
            "issue_number": None,
            "body": None,
        },
        metadata={
            "caller_component_ref": "component:research-worker",
            "caller_execution_ref": "execution:research-worker",
        },
    )

    with pytest.raises(LocalProcessContractError, match="not allowlisted"):
        await component.on_cell_message(event)


class _IdleComponent(Component):
    def __init__(self, component_ref: str) -> None:
        self.name = component_ref

    async def tick(self) -> AsyncGenerator[Event, Any]:
        await asyncio.Event().wait()
        if False:
            yield Event(EventType.TICK, source=self.name)

    async def context(self) -> dict[str, Any]:
        return {"status": "idle"}


class _LocalProcessCaller(Component):
    name = "component:process-caller"

    def __init__(self) -> None:
        self._cell_access: Any | None = None
        self.response: Event | None = None
        self.completed = asyncio.Event()

    def bind_cell_access(self, cell_access: Any) -> None:
        self._cell_access = cell_access

    async def tick(self) -> AsyncGenerator[Event, Any]:
        try:
            self.response = await self._cell_access.request_cell(
                "component:local-process",
                {
                    "schema": LOCAL_PROCESS_REQUEST_SCHEMA,
                    "operation": "not-allowlisted",
                    "query": "",
                    "variables": {},
                    "endpoint": None,
                    "issue_number": None,
                    "body": None,
                },
                timeout=2.0,
            )
        finally:
            self.completed.set()
        if False:
            yield Event(EventType.TICK, source=self.name)

    async def context(self) -> dict[str, Any]:
        return {"status": "ready"}


@pytest.mark.asyncio
async def test_component_cell_access_can_call_local_process_outside_its_owner_branch() -> None:
    registry = Registry()
    event_bus = EventBus()
    dispatcher = Dispatcher(event_bus)
    lifecycle = LifecycleManager()
    lifecycle.register_handlers(dispatcher)
    scheduler = Scheduler(
        PriorityQueue(),
        dispatcher,
        event_bus,
        registry,
        context_interval=60.0,
    )

    owner = ComponentProxy(_IdleComponent("component:process-owner"), scheduler)
    local_process = ComponentProxy(
        LocalProcessComponent(
            parent_component_ref=owner.name,
            allowed_caller_component_refs=("component:process-caller",),
        ),
        scheduler,
    )
    caller_component = _LocalProcessCaller()
    caller = ComponentProxy(caller_component, scheduler)

    registry.register(owner.name, owner)
    registry.register(
        local_process.name,
        local_process,
        parent_component_ref=owner.name,
    )
    registry.register(caller.name, caller)

    scheduler_task = asyncio.create_task(scheduler.run())
    try:
        await owner.start()
        await local_process.start()
        await caller.start()
        await asyncio.wait_for(caller_component.completed.wait(), timeout=3.0)

        assert caller_component.response is not None
        assert caller_component.response.payload["ok"] is False
        assert caller_component.response.payload["error_type"] == (
            "LocalProcessContractError"
        )
    finally:
        await caller.stop()
        await local_process.stop()
        await owner.stop()
        await scheduler.shutdown()
        await scheduler_task
        event_bus.close()



class _ExitedProcessStub:
    pid = 42_424
    returncode = 0

    async def wait(self) -> int:
        return 0


@pytest.mark.asyncio
async def test_local_process_terminates_group_when_leader_already_exited(monkeypatch) -> None:
    alive = True
    signals: list[int] = []

    def fake_killpg(process_group_id: int, sig: int) -> None:
        nonlocal alive
        assert process_group_id == _ExitedProcessStub.pid
        signals.append(sig)
        if sig == 0:
            if not alive:
                raise ProcessLookupError
        elif sig == local_process_component_0289.signal.SIGTERM:
            alive = False

    monkeypatch.setattr(local_process_component_0289.os, "killpg", fake_killpg)

    descendants_remaining = await LocalProcessComponent._terminate_process(
        _ExitedProcessStub()  # type: ignore[arg-type]
    )

    assert descendants_remaining is True
    assert signals == [
        0,
        local_process_component_0289.signal.SIGTERM,
        0,
    ]
    assert alive is False


@pytest.mark.asyncio
async def test_local_process_kills_group_when_descendants_ignore_sigterm(monkeypatch) -> None:
    alive = True
    signals: list[int] = []

    def fake_killpg(process_group_id: int, sig: int) -> None:
        nonlocal alive
        assert process_group_id == _ExitedProcessStub.pid
        signals.append(sig)
        if sig == 0:
            if not alive:
                raise ProcessLookupError
        elif sig == local_process_component_0289.signal.SIGKILL:
            alive = False

    monkeypatch.setattr(local_process_component_0289.os, "killpg", fake_killpg)
    monkeypatch.setattr(
        local_process_component_0289,
        "_TERMINATE_GRACE_SECONDS",
        0.001,
    )

    descendants_remaining = await LocalProcessComponent._terminate_process(
        _ExitedProcessStub()  # type: ignore[arg-type]
    )

    assert descendants_remaining is True
    assert signals.count(local_process_component_0289.signal.SIGTERM) == 1
    assert signals.count(local_process_component_0289.signal.SIGKILL) == 1
    assert alive is False


@pytest.mark.asyncio
async def test_local_process_fails_closed_when_group_survives_sigkill(monkeypatch) -> None:
    signals: list[int] = []

    def fake_killpg(process_group_id: int, sig: int) -> None:
        assert process_group_id == _ExitedProcessStub.pid
        signals.append(sig)

    monkeypatch.setattr(local_process_component_0289.os, "killpg", fake_killpg)
    monkeypatch.setattr(
        local_process_component_0289,
        "_TERMINATE_GRACE_SECONDS",
        0.001,
    )

    with pytest.raises(RuntimeError, match="remained alive"):
        await LocalProcessComponent._terminate_process(
            _ExitedProcessStub()  # type: ignore[arg-type]
        )

    assert local_process_component_0289.signal.SIGKILL in signals


@pytest.mark.asyncio
async def test_local_process_bounds_output_reader_drain(monkeypatch) -> None:
    async def never_closes() -> tuple[bytes, bool]:
        await asyncio.Event().wait()
        return b"", False

    monkeypatch.setattr(
        local_process_component_0289,
        "_TERMINATE_GRACE_SECONDS",
        0.001,
    )
    stdout_task = asyncio.create_task(never_closes())
    stderr_task = asyncio.create_task(never_closes())

    result = await LocalProcessComponent._collect_output_readers(
        stdout_task,
        stderr_task,
    )

    assert result is None
    assert stdout_task.cancelled()
    assert stderr_task.cancelled()



def test_local_process_rejects_invalid_cgroup_paths() -> None:
    with pytest.raises(ValueError, match="normalized absolute"):
        LocalProcessComponent(cgroup_path="/missipy.autodoc/../local-process")
    with pytest.raises(ValueError, match="normalized absolute"):
        LocalProcessComponent(cgroup_path="missipy.autodoc/local-process")
    with pytest.raises(ValueError, match="LocalProcess leaf"):
        LocalProcessComponent(cgroup_path="/missipy.autodoc/scheduler")


def test_local_process_builds_trampoline_command_for_configured_cgroup(
    tmp_path,
) -> None:
    component = LocalProcessComponent(
        cgroup_path="/missipy.autodoc/local-process",
        cgroup_mount_point=tmp_path,
    )

    command = component._build_launch_command(
        ["gh", "api", "graphql"],
        ready_fd=17,
    )

    assert command == [
        local_process_component_0289.sys.executable,
        str(local_process_component_0289._CGROUP_LAUNCHER),
        str(tmp_path / "missipy.autodoc" / "local-process" / "cgroup.procs"),
        "/missipy.autodoc/local-process",
        "17",
        "gh",
        "api",
        "graphql",
    ]


@pytest.mark.asyncio
async def test_local_process_receives_verified_placement_receipt() -> None:
    read_fd, write_fd = os.pipe()
    try:
        loop = asyncio.get_running_loop()
        loop.call_soon(os.write, write_fd, b"\x01")

        assert await LocalProcessComponent._wait_for_cgroup_placement(
            read_fd,
            timeout=1.0,
        )
    finally:
        os.close(write_fd)
