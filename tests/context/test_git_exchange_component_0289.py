from __future__ import annotations

import asyncio
from collections.abc import Mapping

import pytest

from context.git_exchange_component_0289 import GitExchangeComponent
from contracts.event import Event, EventType
from contracts.poubelle_intake import (
    SDF_POUBELLE_CANDIDATE_KIND,
    SDF_POUBELLE_CANDIDATE_SCHEMA,
    SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
)


def test_git_exchange_is_a_periodic_artifact_component_without_intake_ownership() -> None:
    component = GitExchangeComponent(
        repository="newicody/projects",
        branch="master",
        interval_seconds=17.0,
    )
    assert component.watcher.interval_seconds == 17.0
    assert not hasattr(component, "project_intake")
    assert not hasattr(component, "project_v2_reconciler")


def test_git_exchange_context_declares_candidate_handoff_only() -> None:
    component = GitExchangeComponent(
        repository="newicody/projects",
        branch="master",
    )
    context = asyncio.run(component.context())
    assert context["component_ref"] == "component:git-exchange"
    assert "sdf.poubelle.intake.candidate.publish" in context["capabilities"]
    assert "github.project_v2.status.poll" not in context["capabilities"]
    assert "github.issue.lineage.verify" not in context["capabilities"]


class _DataBlocks:
    def create(self, *_args, **_kwargs):
        raise AssertionError("this test double does not create data blocks")


class _CellAccess:
    component_ref = "component:git-exchange"

    def __init__(self) -> None:
        self.requests: list[tuple[str, dict[str, object], float, dict[str, object]]] = []
        self.data_blocks = _DataBlocks()

    async def emit_event(self, _event: Event) -> tuple[()]:
        return ()

    async def publish_observation(self, _event: Event) -> None:
        pass

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float,
        metadata: Mapping[str, object] | None = None,
        data_handles: tuple[object, ...] = (),
    ) -> Event:
        request_metadata = dict(metadata or {})
        self.requests.append((destination, payload, timeout, request_metadata))
        return Event(
            type=EventType.CELL_MESSAGE,
            source=destination,
            dest=self.component_ref,
            payload={
                "kind": "sdf.poubelle.intake.ack",
                "schema": "missipy.sdf.poubelle_intake_ack.v1",
                "status": "awaiting_human_approval",
                "approval_state": "proposed",
                "candidate_kind": payload["candidate_kind"],
                "analysis_dispatched": False,
                "scheduler_admission_granted": False,
            },
        )


def test_git_exchange_forwards_candidate_to_sdf_over_cell_bus() -> None:
    async def scenario() -> None:
        component = GitExchangeComponent(
            repository="newicody/projects",
            branch="master",
        )
        access = _CellAccess()
        component.bind_cell_access(access)
        await component.initialize()
        artifact = {
            "artifact_ref": "git-artifact:newicody/projects:abc123:orientation.json",
            "payload_digest": "a" * 64,
            "artifact_path": "autodoc/exchanges/issues/42/cycles/1/copilot-orientation.json",
        }
        server_context = {
            "artifact_ref": "git-artifact:newicody/projects:abc123:server-context.json",
        }
        revision = "git-commit:" + "b" * 40
        try:
            result = await component._request_sdf_intake_candidate(
                candidate_kind="copilot_orientation",
                artifact=artifact,
                server_context=server_context,
                source_revision=revision,
            )
            assert result["status"] == "awaiting_human_approval"
            assert len(access.requests) == 1
            destination, payload, timeout, metadata = access.requests[0]
            assert destination == SDF_RESEARCH_SPECIALIST_COMPONENT_REF
            assert payload["kind"] == SDF_POUBELLE_CANDIDATE_KIND
            assert payload["schema"] == SDF_POUBELLE_CANDIDATE_SCHEMA
            assert payload["artifact"] == artifact
            assert payload["server_context"] == server_context
            assert payload["source_revision"] == revision
            assert timeout == 300.0
            assert metadata["operation"] == SDF_POUBELLE_CANDIDATE_KIND
            assert metadata["scheduler_authorization_granted"] is False
        finally:
            await component.finalize()

    asyncio.run(scenario())


def test_git_exchange_rejects_an_unqualified_candidate() -> None:
    async def scenario() -> None:
        component = GitExchangeComponent(
            repository="newicody/projects",
            branch="master",
        )
        access = _CellAccess()
        component.bind_cell_access(access)
        await component.initialize()
        try:
            with pytest.raises(ValueError, match="source_revision"):
                await component._request_sdf_intake_candidate(
                    candidate_kind="copilot_orientation",
                    artifact={"artifact_ref": "artifact"},
                    server_context={},
                    source_revision="branch:master",
                )
            assert access.requests == []
        finally:
            await component.finalize()

    asyncio.run(scenario())
