from __future__ import annotations

import asyncio
import subprocess
from context.git_exchange_component_0289 import GitExchangeComponent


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
        run_process=lambda *_args, **_kwargs: subprocess.CompletedProcess(
            args=[], returncode=0, stdout="{}", stderr="",
        ),
    )

    assert component.watcher.interval_seconds == 17.0
    assert component.watcher.on_initial_artifact == component.processor
    assert component.watcher.on_copilot_orientation_candidate.__self__ is component.processor
    assert component.watcher.on_copilot_orientation_artifact.__self__ is component
    assert not hasattr(component, "_handle_webhook_request")
    assert not hasattr(component, "_reconcile_project_v2_statuses")


def test_project_board_is_only_an_optional_association_not_a_trigger() -> None:
    component = GitExchangeComponent(
        scheduler=_Scheduler(),
        repository="newicody/projects",
        branch="master",
        project_v2_id="PVT_optional",
    )

    context = asyncio.run(component.context())

    assert context["project_v2_association"] == {
        "enabled": True,
        "project_id": "PVT_optional",
        "controls_research_admission": False,
    }
    assert "github.webhook.authenticate" not in context["capabilities"]
    assert "github.project_v2.status.observe" not in context["capabilities"]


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
