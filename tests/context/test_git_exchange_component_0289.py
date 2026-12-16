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
