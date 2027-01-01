from __future__ import annotations

import asyncio
from collections.abc import Mapping

import pytest

from context.application_configuration_0293 import load_application_configuration
from context.component_model_binding_0309 import bind_component_model_to_type
from context.git_exchange_component_0289 import GitExchangeComponent
from context.poubelle_component_0308 import PoubelleComponent
from context.sdf_research_specialist_component_0301 import (
    SDFResearchSpecialistComponent,
)
from contracts.component_model import (
    ComponentPropertyDescriptor,
    ComponentPropertyMutability,
    ComponentPropertyOperation,
    ComponentPropertyScope,
)
from contracts.event import CellMessageResponse, Event, EventType
from contracts.poubelle_intake import (
    POUBELLE_COMPONENT_REF,
    POUBELLE_INTAKE_REQUEST_KIND,
    POUBELLE_INTAKE_REQUEST_SCHEMA,
    POUBELLE_INTAKE_RESULT_KIND,
    POUBELLE_INTAKE_RESULT_SCHEMA,
    SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
    build_poubelle_intake_request_ref,
)
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from runtime.component import ComponentProxy


def test_git_exchange_is_a_periodic_artifact_component_without_intake_ownership() -> None:
    component = GitExchangeComponent(
        repository="newicody/projects",
        branch="master",
        interval_seconds=17.0,
    )
    assert component.watcher.interval_seconds == 17.0
    assert not hasattr(component, "project_intake")
    assert not hasattr(component, "project_v2_reconciler")


def test_git_exchange_model_generates_typed_immutable_instance_properties() -> None:
    configuration = load_application_configuration()
    component_type = bind_component_model_to_type(
        GitExchangeComponent,
        model_ref="model:missipy.integration.git_exchange",
        component_models=configuration.component_models,
        component_type_graphs=configuration.component_type_graphs,
    )
    component = component_type(
        repository="newicody/projects",
        branch="master",
        interval_seconds=17.0,
    )
    property_names = {"repository", "branch", "interval_seconds"}
    specifications = {
        item.name: item
        for item in component_type.__resolved_component_properties__
    }

    assert component_type.__component_model_spec__ is (
        configuration.component_models["model:missipy.integration.git_exchange"]
    )
    assert component_type.__component_type_graph__ is (
        configuration.component_type_graphs["type-graph:missipy.git_exchange.v1"]
    )
    assert set(specifications) == property_names
    for name in property_names:
        specification = specifications[name]
        assert specification.scope is ComponentPropertyScope.INSTANCE
        assert specification.mutability is ComponentPropertyMutability.IMMUTABLE
        assert specification.operations == frozenset({ComponentPropertyOperation.READ})
        assert isinstance(
            component_type.__dict__[name],
            ComponentPropertyDescriptor,
        )

    assert component.repository == "newicody/projects"
    assert component.branch == "master"
    assert component.interval_seconds == 17.0
    assert component.watcher.interval_seconds == 17.0

    with pytest.raises(AttributeError, match="not writable"):
        component.branch = "other"


def test_git_exchange_type_graph_rejects_non_positive_polling_interval() -> None:
    type_graph = load_application_configuration().component_type_graphs[
        "type-graph:missipy.git_exchange.v1"
    ]
    with pytest.raises(ValueError, match="below minimum"):
        type_graph.validate_value(
            "type:missipy.git_exchange.interval_seconds.v1",
            0.0,
        )


def test_git_exchange_context_declares_candidate_handoff_only() -> None:
    component = GitExchangeComponent(
        repository="newicody/projects",
        branch="master",
    )
    context = asyncio.run(component.context())
    assert context["component_ref"] == "component:git-exchange"
    assert "poubelle.intake.request.publish" in context["capabilities"]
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
                "kind": POUBELLE_INTAKE_RESULT_KIND,
                "schema": POUBELLE_INTAKE_RESULT_SCHEMA,
                "request_ref": payload["request_ref"],
                "status": "proposed",
                "approval_state": "proposed",
                "snapshot_ref": "research-project-snapshot:test",
                "revision_ref": "context-revision:test",
                "candidate_kind": payload["candidate_kind"],
                "sdf_invocation_ref": "sdf-intake-invocation:" + "c" * 64,
                "invocation_dispatched": True,
                "project_snapshot_readback_verified": True,
                "sdf_invocation_readback_verified": True,
                "readback_verified": True,
                "analysis_dispatched": False,
                "scheduler_authorization_granted": False,
                "scheduler_admission_granted": False,
            },
        )


def test_git_exchange_forwards_verified_intake_to_poubelle_over_cell_bus() -> None:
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
            result = await component._request_poubelle_intake(
                candidate_kind="copilot_orientation",
                artifact=artifact,
                server_context=server_context,
                source_revision=revision,
            )
            assert result["status"] == "proposed"
            assert result["invocation_dispatched"] is True
            assert len(access.requests) == 1
            destination, payload, timeout, metadata = access.requests[0]
            assert destination == POUBELLE_COMPONENT_REF
            assert payload["kind"] == POUBELLE_INTAKE_REQUEST_KIND
            assert payload["schema"] == POUBELLE_INTAKE_REQUEST_SCHEMA
            assert payload["request_ref"] == build_poubelle_intake_request_ref(
                "copilot_orientation", artifact, revision,
            )
            assert payload["parameters"]["approval_state"] == "proposed"
            assert payload["parameters"]["require_human_approval"] is False
            assert payload["parameters"]["scheduler_admission_enabled"] is False
            assert payload["artifact"] == artifact
            assert payload["server_context"] == server_context
            assert payload["source_revision"] == revision
            assert timeout == 300.0
            assert metadata["operation"] == POUBELLE_INTAKE_REQUEST_KIND
            assert metadata["request_ref"] == payload["request_ref"]
            assert metadata["scheduler_authorization_granted"] is False
        finally:
            await component.finalize()

    asyncio.run(scenario())




@pytest.mark.asyncio
async def test_git_exchange_poubelle_and_sdf_use_the_canonical_scheduler_cell_bus(
    monkeypatch,
) -> None:
    async def idle_git_exchange_tick(component):
        if False:
            yield Event(EventType.TICK, source=component.name)
        await asyncio.Event().wait()

    monkeypatch.setattr(GitExchangeComponent, "tick", idle_git_exchange_tick)
    event_bus = EventBus()
    scheduler = Scheduler(
        queue=PriorityQueue(),
        dispatcher=Dispatcher(event_bus),
        event_bus=event_bus,
        registry=Registry(),
        context_interval=60.0,
    )
    git_exchange = GitExchangeComponent(
        repository="newicody/projects",
        branch="master",
    )
    sdf = SDFResearchSpecialistComponent()
    poubelle = PoubelleComponent(
        repository="newicody/projects",
        base_revision_ref="context-revision:poubelle-cell-bus-test",
        interval_seconds=3600.0,
    )
    accepted_contexts = []
    invocation_received = asyncio.Event()
    invocation_ref = "sdf-intake-invocation:" + "d" * 64
    invocation_command = {
        "kind": "sdf.intake.invoke",
        "schema": "missipy.research.sdf_intake_invocation_command.v2",
        "invocation_ref": invocation_ref,
        "request": {
            "invocation_ref": invocation_ref,
            "intake_ref": "github-research-intake:cell-bus-test",
            "intake_revision_ref": "context-revision:github-research-intake-cell-bus-test",
            "work_package_ref": "research-work-package:cell-bus-test",
            "authoritative_request_digest": "e" * 64,
        },
        "authoritative_issue": {
            "schema": "missipy.github.issue.source_snapshot.v1",
        },
    }

    async def persist_proposal(context):
        accepted_contexts.append(context)
        return {
            "status": "proposed",
            "approval_state": "proposed",
            "snapshot_ref": "research-project-snapshot:cell-bus-test",
            "revision_ref": "context-revision:cell-bus-test",
            "intake_ref": "github-research-intake:cell-bus-test",
            "intake_revision_ref": "context-revision:github-research-intake-cell-bus-test",
            "sdf_invocation_command": invocation_command,
            "sdf_invocation_ref": invocation_ref,
            "sdf_invocation_readback_verified": True,
            "project_snapshot_readback_verified": True,
            "readback_verified": True,
            "analysis_dispatched": False,
            "scheduler_authorization_granted": False,
        }

    original_sdf_handler = SDFResearchSpecialistComponent.on_cell_message

    async def capture_invocation(self, event):
        if event.source == POUBELLE_COMPONENT_REF:
            assert event.correlation_id == invocation_ref
            assert event.metadata["operation"] == "sdf.intake.invoke"
            assert event.metadata["scheduler_authorization_granted"] is False
            self._status = "invocation_received"
            self._last_receipt = {"invocation_ref": invocation_ref}
            invocation_received.set()
            return CellMessageResponse(payload={"invocation_received": True})
        return await original_sdf_handler(self, event)

    monkeypatch.setattr(
        SDFResearchSpecialistComponent,
        "on_cell_message",
        capture_invocation,
    )

    # Keep persistence and scientific inference isolated; the real Scheduler B
    # cell bus still routes the verified Poubelle invocation to the SDF proxy.
    poubelle.intake_processor.accept_orientation = persist_proposal
    proxies = tuple(
        ComponentProxy(component, scheduler)
        for component in (git_exchange, sdf, poubelle)
    )
    for proxy in proxies:
        scheduler.registry.register(proxy.name, proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    try:
        for proxy in proxies:
            await proxy.start()

        artifact = {
            "artifact_ref": (
                "git-artifact:newicody/projects:abc123:copilot-orientation.json"
            ),
            "payload_digest": "a" * 64,
        }
        server_context = {
            "artifact_ref": (
                "git-artifact:newicody/projects:abc123:server-context.json"
            ),
        }
        result = await git_exchange._request_poubelle_intake(
            candidate_kind="copilot_orientation",
            artifact=artifact,
            server_context=server_context,
            source_revision="git-commit:" + "b" * 40,
        )
        await asyncio.wait_for(invocation_received.wait(), timeout=2.0)

        assert result["status"] == "proposed"
        assert result["invocation_dispatched"] is True
        assert result["approval_state"] == "proposed"
        assert result["analysis_dispatched"] is False
        assert result["scheduler_authorization_granted"] is False
        assert len(accepted_contexts) == 1
        assert accepted_contexts[0].artifact == artifact
        assert accepted_contexts[0].server_context == server_context
        assert accepted_contexts[0].source_revision == "git-commit:" + "b" * 40
        assert sdf._received == 1
        assert sdf._status == "invocation_received"
        assert sdf._last_receipt["invocation_ref"] == invocation_ref
        assert poubelle._intake_count == 1
        assert poubelle._last_intake_receipt["approval_state"] == "proposed"
        assert poubelle._last_intake_receipt["invocation_dispatched"] is True
        assert event_bus._memfd_deliveries == {}
        assert all(not proxy.active_data_handles for proxy in proxies)
    finally:
        for proxy in reversed(proxies):
            await proxy.stop()
        await scheduler.shutdown()
        await scheduler_task
        event_bus.close()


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
                await component._request_poubelle_intake(
                    candidate_kind="copilot_orientation",
                    artifact={"artifact_ref": "artifact"},
                    server_context={},
                    source_revision="branch:master",
                )
            assert access.requests == []
        finally:
            await component.finalize()

    asyncio.run(scenario())
