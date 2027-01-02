from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

import pytest

from context.application_configuration_0293 import (
    ApplicationConfiguration,
    load_application_configuration,
)
from context.component_model_binding_0309 import bind_component_model_to_type
from context.poubelle_component_0308 import (
    PoubelleComponent,
    PoubelleComponentError,
)
from context.poubelle_intake_processor_0308 import PoubelleIntakeProcessor
from contracts.component_model import (
    ComponentPropertyDescriptor,
    ComponentPropertyMutability,
    ComponentPropertyOperation,
    ComponentPropertyScope,
)
from contracts.event import Event, EventType
from contracts.poubelle_intake import (
    GIT_EXCHANGE_COMPONENT_REF,
    POUBELLE_COMPONENT_REF,
    POUBELLE_INTAKE_PARAMETERS_SCHEMA,
    POUBELLE_INTAKE_REQUEST_KIND,
    POUBELLE_INTAKE_REQUEST_SCHEMA,
    POUBELLE_INTAKE_RESULT_KIND,
    POUBELLE_INTAKE_RESULT_SCHEMA,
    SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
    build_poubelle_intake_request_ref,
)


class _DataBlocks:
    def create(self, *_args, **_kwargs):
        raise AssertionError("this metadata-only test creates no data blocks")

    def release(self, _handle_id: str) -> None:
        raise AssertionError("this metadata-only test owns no data blocks")


class _CellAccess:
    component_ref = POUBELLE_COMPONENT_REF

    def __init__(self) -> None:
        self.data_blocks = _DataBlocks()
        self.requests: list[tuple[str, dict[str, object], dict[str, object]]] = []
        self.emitted: list[Event] = []

    async def emit_event(self, event: Event, **_kwargs) -> tuple[()]:
        self.emitted.append(event)
        return ()

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float,
        metadata: Mapping[str, object] | None = None,
        data_handles: tuple[object, ...] = (),
    ) -> Event:
        self.requests.append((destination, payload, dict(metadata or {})))
        return Event(
            type=EventType.CELL_MESSAGE,
            source=destination,
            dest=POUBELLE_COMPONENT_REF,
            payload={
                "ok": True,
                "result": {"data": {"repository": {"nameWithOwner": "newicody/projects"}}},
            },
        )


def _component(
    configuration: ApplicationConfiguration | None = None,
) -> tuple[PoubelleComponent, _CellAccess]:
    configuration = configuration or load_application_configuration()
    component_type = bind_component_model_to_type(
        PoubelleComponent,
        model_ref="model:missipy.integration.poubelle",
        component_models=configuration.component_models,
        component_type_graphs=configuration.component_type_graphs,
    )
    component = component_type(
        repository="newicody/projects",
        base_revision_ref="context-revision:sdf-base-test",
    )
    access = _CellAccess()
    component.bind_cell_access(access)
    return component, access


def _receipt() -> dict[str, object]:
    return {
        "status": "proposed",
        "approval_state": "proposed",
        "project_ref": "research-project:test",
        "snapshot_ref": "research-project-snapshot:test",
        "revision_ref": "context-revision:test",
        "root_issue_ref": "github-frame:newicody/projects/issues/41",
        "source_issue_ref": "github-frame:newicody/projects/issues/42",
        "result_issue_ref": "github-frame:newicody/projects/issues/108",
        "cycle_ordinal": 1,
        "source_revision": "git-commit:" + "b" * 40,
        "poubelle_intake_ref": "github-research-intake:test",
        "poubelle_intake_revision_ref": "context-revision:github-research-intake-test",
        "intake_ref": "github-research-intake:test",
        "intake_revision_ref": "context-revision:github-research-intake-test",
        "sdf_invocation_command": {
            "kind": "sdf.intake.invoke",
            "schema": "missipy.research.sdf_intake_invocation_command.v2",
            "invocation_ref": "sdf-intake-invocation:" + "b" * 64,
            "request": {
                "invocation_ref": "sdf-intake-invocation:" + "b" * 64,
                "intake_ref": "github-research-intake:test",
                "intake_revision_ref": "context-revision:github-research-intake-test",
                "work_package_ref": "research-work-package:test",
                "authoritative_request_digest": "d" * 64,
            },
            "authoritative_issue": {
                "schema": "missipy.github.issue.source_snapshot.v1",
            },
        },
        "sdf_invocation_ref": "sdf-intake-invocation:" + "b" * 64,
        "sdf_invocation_readback_verified": True,
        "project_snapshot_readback_verified": True,
        "readback_verified": True,
        "analysis_dispatched": False,
        "scheduler_authorization_granted": False,
    }


def _request() -> tuple[Event, dict[str, object]]:
    source_revision = "git-commit:" + "b" * 40
    artifact = {
        "artifact_ref": "git-artifact:newicody/projects:abc123:copilot-orientation.json",
        "payload_digest": "a" * 64,
    }
    request_ref = build_poubelle_intake_request_ref(
        "copilot_orientation", artifact, source_revision,
    )
    payload: dict[str, object] = {
        "kind": POUBELLE_INTAKE_REQUEST_KIND,
        "schema": POUBELLE_INTAKE_REQUEST_SCHEMA,
        "request_ref": request_ref,
        "candidate_kind": "copilot_orientation",
        "artifact": artifact,
        "server_context": {
            "artifact_ref": "git-artifact:newicody/projects:abc123:server-context.json",
        },
        "source_revision": source_revision,
        "parameters": {
            "schema": POUBELLE_INTAKE_PARAMETERS_SCHEMA,
            "approval_state": "proposed",
            "require_human_approval": False,
            "analysis_enabled": True,
            "scheduler_admission_enabled": False,
        },
    }
    metadata = {
        "operation": POUBELLE_INTAKE_REQUEST_KIND,
        "request_ref": request_ref,
        "candidate_kind": "copilot_orientation",
        "source_revision": source_revision,
        "scheduler_authorization_granted": False,
    }
    event = Event(
        type=EventType.CELL_MESSAGE,
        source=GIT_EXCHANGE_COMPONENT_REF,
        dest=POUBELLE_COMPONENT_REF,
        payload=payload,
        metadata=metadata,
    )
    return event, payload


def test_poubelle_request_ref_is_stable_and_bound_to_candidate_identity() -> None:
    artifact = {
        "artifact_ref": "git-artifact:newicody/projects:abc123:orientation.json",
        "payload_digest": "a" * 64,
    }
    revision = "git-commit:" + "b" * 40
    first = build_poubelle_intake_request_ref(
        "copilot_orientation", artifact, revision,
    )
    replay = build_poubelle_intake_request_ref(
        "copilot_orientation", dict(artifact), revision,
    )

    assert first == replay
    assert build_poubelle_intake_request_ref(
        "legacy_server_plan", artifact, revision,
    ) != first
    other_revision = "git-commit:" + "c" * 40
    # The observed branch HEAD may advance while the same immutable artifact is replayed.
    assert build_poubelle_intake_request_ref(
        "copilot_orientation", artifact, other_revision,
    ) == first


def test_poubelle_is_an_independent_standard_component() -> None:
    configuration = load_application_configuration()
    component, _access = _component(configuration)
    configured_type = type(component)
    model = configured_type.__component_model_spec__
    assert component.name == POUBELLE_COMPONENT_REF
    assert model is configuration.component_models[
        "model:missipy.integration.poubelle"
    ]
    assert model.model_ref == "model:missipy.integration.poubelle"
    assert model.version == 2
    assert configured_type.__component_type_graph__ is (
        configuration.component_type_graphs[
            "type-graph:missipy.poubelle.v2"
        ]
    )
    assert "capability:github.issue.intake" in model.capability_refs
    assert component.name != SDF_RESEARCH_SPECIALIST_COMPONENT_REF
    assert isinstance(component.intake_processor, PoubelleIntakeProcessor)
    assert not hasattr(component, "scheduler")
    context = asyncio.run(component.context())
    assert context["component_ref"] == POUBELLE_COMPONENT_REF
    assert context["project_v2_association"]["controls_research_admission"] is False


def test_poubelle_model_generates_typed_immutable_instance_properties() -> None:
    configuration = load_application_configuration()
    component, _access = _component(configuration)
    configured_type = type(component)
    property_names = {
        "repository",
        "base_revision_ref",
        "project_v2_id",
        "project_v2_status_field_id",
        "interval_seconds",
    }
    specifications = {
        item.name: item for item in configured_type.__resolved_component_properties__
    }

    assert configured_type.__component_type_graph__ is (
        configuration.component_type_graphs[
            "type-graph:missipy.poubelle.v2"
        ]
    )
    assert set(specifications) == property_names
    for name in property_names:
        specification = specifications[name]
        assert specification.scope is ComponentPropertyScope.INSTANCE
        assert specification.mutability is ComponentPropertyMutability.IMMUTABLE
        assert specification.operations == frozenset({ComponentPropertyOperation.READ})
        assert isinstance(configured_type.__dict__[name], ComponentPropertyDescriptor)

    assert component.repository == "newicody/projects"
    assert component.base_revision_ref == "context-revision:sdf-base-test"
    assert component.project_v2_id is None
    assert component.project_v2_status_field_id is None
    assert component.interval_seconds == 30.0

    with pytest.raises(AttributeError, match="not writable"):
        component.interval_seconds = 60.0


def test_poubelle_type_graph_accepts_explicit_absent_project_binding() -> None:
    component, _access = _component()
    type_graph = type(component).__component_type_graph__
    type_graph.validate_value(
        "type:missipy.github.optional_project_v2_id.v2",
        None,
    )
    type_graph.validate_value(
        "type:missipy.github.optional_project_v2_status_field_id.v2",
        None,
    )


def test_poubelle_type_graph_rejects_invalid_polling_intervals() -> None:
    component, _access = _component()
    with pytest.raises(ValueError, match="below minimum"):
        type(component).__component_type_graph__.validate_value(
            "type:missipy.duration.seconds.v1",
            -1.0,
        )


def test_poubelle_accepts_sdf_cell_request_and_dispatches_invocation() -> None:
    component, access = _component()

    async def accept_orientation(_context: Any) -> Mapping[str, object]:
        return _receipt()

    component.intake_processor.accept_orientation = accept_orientation
    event, _payload = _request()
    response = asyncio.run(component.on_cell_message(event))
    assert response.payload["kind"] == POUBELLE_INTAKE_RESULT_KIND
    assert response.payload["schema"] == POUBELLE_INTAKE_RESULT_SCHEMA
    type(component).__component_type_graph__.validate_value(
        "type:missipy.poubelle.intake_result.v1",
        dict(response.payload),
    )
    assert response.payload["request_ref"] == _payload["request_ref"]
    assert response.payload["status"] == "proposed"
    assert response.payload["approval_state"] == "proposed"
    assert response.payload["readback_verified"] is True
    assert response.payload["analysis_dispatched"] is False
    assert response.payload["invocation_dispatched"] is True
    assert response.payload["sdf_invocation_ref"] == "sdf-intake-invocation:" + "b" * 64
    assert response.payload["scheduler_authorization_granted"] is False
    assert "sdf_invocation_command" not in response.payload
    assert len(access.emitted) == 1
    emitted = access.emitted[0]
    assert emitted.type is EventType.CELL_MESSAGE
    assert emitted.source == POUBELLE_COMPONENT_REF
    assert emitted.dest == SDF_RESEARCH_SPECIALIST_COMPONENT_REF
    assert emitted.request is None
    assert emitted.correlation_id == "sdf-intake-invocation:" + "b" * 64
    assert emitted.payload["kind"] == "sdf.intake.invoke"
    assert emitted.metadata["operation"] == "sdf.intake.invoke"
    assert emitted.metadata["scheduler_authorization_granted"] is False


@pytest.mark.asyncio
async def test_recreated_poubelle_component_replays_same_durable_sdf_invocation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def accept_orientation(
        _processor: PoubelleIntakeProcessor,
        _context: Any,
    ) -> Mapping[str, object]:
        # Model the processor's already-read-back durable receipt. This test
        # isolates component recreation and the at-least-once CELL_MESSAGE
        # handoff; PostgreSQL persistence is covered by intake tests.
        return _receipt()

    monkeypatch.setattr(
        PoubelleIntakeProcessor,
        "accept_orientation",
        accept_orientation,
    )
    event, _payload = _request()
    first_component, first_access = _component()
    first_response = await first_component.on_cell_message(event)
    await first_component.finalize()

    restarted_component, restarted_access = _component()
    second_response = await restarted_component.on_cell_message(event)
    await restarted_component.finalize()

    invocation_ref = "sdf-intake-invocation:" + "b" * 64
    assert first_response.payload["sdf_invocation_ref"] == invocation_ref
    assert second_response.payload["sdf_invocation_ref"] == invocation_ref
    assert first_response.payload["intake_ref"] == second_response.payload["intake_ref"]
    assert (
        first_response.payload["intake_revision_ref"]
        == second_response.payload["intake_revision_ref"]
    )
    assert len(first_access.emitted) == len(restarted_access.emitted) == 1
    first_event = first_access.emitted[0]
    replay_event = restarted_access.emitted[0]
    assert first_event.correlation_id == replay_event.correlation_id == invocation_ref
    assert first_event.payload == replay_event.payload
    assert first_event.metadata == replay_event.metadata
    first_context = await first_component.context()
    restarted_context = await restarted_component.context()
    assert first_context["intake_count"] == restarted_context["intake_count"] == 1


@pytest.mark.parametrize(
    "source",
    [SDF_RESEARCH_SPECIALIST_COMPONENT_REF, "component:unknown"],
)
def test_poubelle_rejects_non_git_exchange_intake_sources(source: str) -> None:
    component, _access = _component()
    original, payload = _request()
    event = Event(
        type=EventType.CELL_MESSAGE,
        source=source,
        dest=POUBELLE_COMPONENT_REF,
        payload=payload,
        metadata=original.metadata,
    )
    with pytest.raises(PermissionError, match="must originate from GitExchange"):
        asyncio.run(component.on_cell_message(event))


def test_poubelle_rejects_scheduler_admission_parameters() -> None:
    component, _access = _component()
    original, payload = _request()
    parameters = dict(payload["parameters"])
    parameters["scheduler_admission_enabled"] = True
    payload["parameters"] = parameters
    event = Event(
        type=EventType.CELL_MESSAGE,
        source=original.source,
        dest=original.dest,
        payload=payload,
        metadata=original.metadata,
    )
    with pytest.raises(PermissionError, match="Scheduler admission disabled"):
        asyncio.run(component.on_cell_message(event))


@pytest.mark.parametrize(
    ("parameter", "value"),
    (
        ("approval_state", "approved"),
        ("require_human_approval", True),
        ("analysis_enabled", False),
    ),
)
def test_poubelle_requires_proposed_intake_without_human_approval_and_with_analysis(
    parameter: str,
    value: object,
) -> None:
    component, _access = _component()
    original, payload = _request()
    parameters = dict(payload["parameters"])
    parameters[parameter] = value
    payload["parameters"] = parameters
    event = Event(
        type=EventType.CELL_MESSAGE,
        source=original.source,
        dest=original.dest,
        payload=payload,
        metadata=original.metadata,
    )
    with pytest.raises(PermissionError, match="without human approval"):
        asyncio.run(component.on_cell_message(event))


def test_poubelle_rejects_mismatched_correlation_reference() -> None:
    component, _access = _component()
    original, payload = _request()
    payload["request_ref"] = "poubelle-intake-request:other"
    event = Event(
        type=EventType.CELL_MESSAGE,
        source=original.source,
        dest=original.dest,
        payload=payload,
        metadata=original.metadata,
    )
    with pytest.raises(ValueError, match="correlated"):
        asyncio.run(component.on_cell_message(event))


def test_poubelle_rejects_malformed_sdf_invocation_command() -> None:
    component, access = _component()

    async def accept_orientation(_context: Any) -> Mapping[str, object]:
        return {
            **_receipt(),
            "sdf_invocation_command": {"kind": "invalid"},
        }

    component.intake_processor.accept_orientation = accept_orientation
    event, _payload = _request()

    with pytest.raises(PoubelleComponentError, match="durable identity checks"):
        asyncio.run(component.on_cell_message(event))

    assert access.emitted == []


def test_poubelle_records_correlated_sdf_invocation_acknowledgement() -> None:
    component, _access = _component()
    invocation_ref = "sdf-intake-invocation:" + "e" * 64
    event = Event(
        type=EventType.CELL_MESSAGE,
        source=SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
        dest=POUBELLE_COMPONENT_REF,
        payload={
            "kind": "sdf.intake.invocation.ack",
            "schema": "missipy.research.sdf_intake_invocation_ack.v1",
            "invocation_ref": invocation_ref,
            "intake_ref": "github-research-intake:test",
            "status": "blocked",
            "reason": "sdf_analysis_not_connected",
            "status_revision_ref": "context-revision:sdf-status-test",
            "status_sequence": 2,
            "readback_verified": True,
            "run_ref": "sdf-run:test",
            "candidate_ref": "sdf-candidate:test",
            "analysis_started": False,
            "research_status": "not_started",
            "research_report_ref": None,
            "research_checkpoint_ref": None,
            "research_checkpoint_sequence": None,
            "research_stop_reason": None,
            "research_error_type": None,
            "scheduler_admission_granted": False,
        },
        correlation_id=invocation_ref,
        metadata={
            "operation": "sdf.intake.invocation.ack",
            "invocation_ref": invocation_ref,
            "scheduler_authorization_granted": False,
        },
    )

    type(component).__component_type_graph__.validate_value(
        "type:missipy.research.sdf_intake_invocation_ack.v1",
        event.payload,
    )
    response = asyncio.run(component.on_cell_message(event))
    context = asyncio.run(component.context())

    assert response.payload["recorded"] is True
    assert context["last_sdf_invocation_ack"]["invocation_ref"] == invocation_ref
    assert context["last_sdf_invocation_ack"]["status"] == "blocked"


def test_poubelle_records_started_sdf_analysis_acknowledgement() -> None:
    component, _access = _component()
    invocation_ref = "sdf-intake-invocation:" + "f" * 64
    event = Event(
        type=EventType.CELL_MESSAGE,
        source=SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
        dest=POUBELLE_COMPONENT_REF,
        payload={
            "kind": "sdf.intake.invocation.ack",
            "schema": "missipy.research.sdf_intake_invocation_ack.v1",
            "invocation_ref": invocation_ref,
            "intake_ref": "github-research-intake:test-started",
            "status": "started",
            "reason": None,
            "status_revision_ref": "context-revision:sdf-status-started-test",
            "status_sequence": 3,
            "readback_verified": True,
            "run_ref": "sdf-run:started-test",
            "candidate_ref": "sdf-candidate:started-test",
            "analysis_started": True,
            "research_status": "not_started",
            "research_report_ref": None,
            "research_checkpoint_ref": None,
            "research_checkpoint_sequence": None,
            "research_stop_reason": None,
            "research_error_type": None,
            "scheduler_admission_granted": False,
        },
        correlation_id=invocation_ref,
        metadata={
            "operation": "sdf.intake.invocation.ack",
            "invocation_ref": invocation_ref,
            "scheduler_authorization_granted": False,
        },
    )

    type(component).__component_type_graph__.validate_value(
        "type:missipy.research.sdf_intake_invocation_ack.v1",
        event.payload,
    )
    response = asyncio.run(component.on_cell_message(event))
    context = asyncio.run(component.context())

    assert response.payload["recorded"] is True
    assert context["last_sdf_invocation_ack"]["status"] == "started"
    assert context["last_sdf_invocation_ack"]["analysis_started"] is True
    assert context["last_sdf_invocation_ack"]["scheduler_admission_granted"] is False


def test_poubelle_rejects_uncorrelated_sdf_invocation_acknowledgement() -> None:
    component, _access = _component()
    invocation_ref = "sdf-intake-invocation:" + "e" * 64
    event = Event(
        type=EventType.CELL_MESSAGE,
        source=SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
        dest=POUBELLE_COMPONENT_REF,
        payload={
            "kind": "sdf.intake.invocation.ack",
            "schema": "missipy.research.sdf_intake_invocation_ack.v1",
            "invocation_ref": invocation_ref,
            "status": "blocked",
            "readback_verified": True,
            "scheduler_admission_granted": False,
        },
        correlation_id="sdf-intake-invocation:other",
        metadata={
            "operation": "sdf.intake.invocation.ack",
            "invocation_ref": invocation_ref,
        },
    )
    with pytest.raises(ValueError, match="invalid or uncorrelated"):
        asyncio.run(component.on_cell_message(event))


@pytest.mark.asyncio
async def test_poubelle_reuses_first_source_revision_for_replayed_orientation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    processor = PoubelleIntakeProcessor(
        repository="newicody/projects",
        lineage_resolver=SimpleNamespace(resolve_issue_root=lambda _number: (41, (42, 41))),
    )

    class _RevisionClient:
        async def execute(self, operation: str, _payload: Mapping[str, object]):
            assert operation == "context.revision.list"
            return {
                "revisions": [{
                    "memberships": [{
                        "object_ref": "research-project-snapshot:existing",
                    }],
                }],
            }

    async def load_snapshot(_object_ref: str, *, postgresql_client: object):
        assert isinstance(postgresql_client, _RevisionClient)
        return SimpleNamespace(
            repository="newicody/projects",
            root_issue_ref="github-frame:newicody/projects/issues/41",
            cycle_ordinal=1,
            copilot_artifact_ref=(
                "git-artifact:newicody/projects:abc123:copilot-orientation.json"
            ),
            source_revision="git-commit:" + "b" * 40,
        )

    monkeypatch.setattr(
        "context.poubelle_intake_processor_0308.load_research_project_snapshot_cellular",
        load_snapshot,
    )
    source_revision = await processor._find_existing_snapshot_source_revision(
        _RevisionClient(),  # type: ignore[arg-type]
        project_ref="research-project:existing",
        root_issue_ref="github-frame:newicody/projects/issues/41",
        cycle_ordinal=1,
        copilot_artifact_ref=(
            "git-artifact:newicody/projects:abc123:copilot-orientation.json"
        ),
    )
    assert source_revision == "git-commit:" + "b" * 40
