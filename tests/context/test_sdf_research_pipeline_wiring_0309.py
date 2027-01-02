from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import uuid
from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from configobj import ConfigObj

from context.component_definition_compiler import compile_component_definitions
from context.configured_laboratory_component_0289 import (
    DEFAULT_COMPONENTS_CONFIG,
    build_configured_laboratory_components,
)
from context.sdf_laboratory_catalog_0303 import (
    SDF_LABORATORY_COMPONENT_REFS,
    build_sdf_laboratory_catalog_snapshot,
)
from context.sdf_research_specialist_component_0301 import (
    SDFResearchSpecialistComponent,
    SDFResearchSpecialistComponentError,
    _load_completed_sdf_research_run,
    _sdf_search_budget_settings,
)
from contracts.data_handle import DataHandle
from contracts.event import Event, EventType
from contracts.laboratory_research_consultation import (
    LaboratoryResearchConsultationResult,
)
from runtime.memfd_data_block import MemfdDataBlock


def test_completed_sdf_invocation_rehydrates_checkpoint_without_replaying_search() -> None:
    checkpoint = SimpleNamespace(
        stage="finished",
        final_report_ref="sdf-report:completed",
        checkpoint_ref="sdf-checkpoint:finished",
        sequence=7,
        stop_reason="budget_exhausted",
    )

    class _CheckpointClient:
        def __init__(self) -> None:
            self.calls = 0

        async def get_latest_sdf_checkpoint(self, *, run_ref: str):
            self.calls += 1
            assert run_ref == "sdf-run:completed"
            return checkpoint

    client = _CheckpointClient()
    result = asyncio.run(
        _load_completed_sdf_research_run(client, "sdf-run:completed")
    )

    assert result == {
        "status": "completed",
        "report_ref": "sdf-report:completed",
        "checkpoint_ref": "sdf-checkpoint:finished",
        "checkpoint_sequence": 7,
        "checkpoint_revision_ref": "context-revision:sdf-run-completed:7",
        "stop_reason": "budget_exhausted",
        "result": None,
    }
    assert client.calls == 1


@pytest.mark.parametrize(
    "checkpoint",
    [
        None,
        SimpleNamespace(
            stage="research",
            final_report_ref="sdf-report:unfinished",
            checkpoint_ref="sdf-checkpoint:unfinished",
            sequence=6,
            stop_reason=None,
        ),
        SimpleNamespace(
            stage="finished",
            final_report_ref=None,
            checkpoint_ref="sdf-checkpoint:missing-report",
            sequence=7,
            stop_reason="budget_exhausted",
        ),
    ],
)
def test_completed_sdf_replay_rejects_missing_or_incomplete_final_checkpoint(
    checkpoint: object,
) -> None:
    class _CheckpointClient:
        def __init__(self) -> None:
            self.calls = 0

        async def get_latest_sdf_checkpoint(self, *, run_ref: str):
            self.calls += 1
            assert run_ref == "sdf-run:completed"
            return checkpoint

    client = _CheckpointClient()
    with pytest.raises(
        SDFResearchSpecialistComponentError,
        match="lacks its final search checkpoint",
    ):
        asyncio.run(
            _load_completed_sdf_research_run(client, "sdf-run:completed")
        )
    assert client.calls == 1


def test_search_budget_is_optional_but_never_defaulted() -> None:
    assert _sdf_search_budget_settings(None) is None
    with pytest.raises(ValueError, match="five SDFSearchBudget limits"):
        _sdf_search_budget_settings({"max_candidates": "4"})

    budget = _sdf_search_budget_settings(
        {
            "max_candidates": "4",
            "max_depth": "2",
            "max_model_calls": "8",
            "max_consultations": "10",
            "max_tool_calls": "3",
        }
    )
    assert budget is not None
    assert (
        budget.max_candidates,
        budget.max_depth,
        budget.max_model_calls,
        budget.max_consultations,
        budget.max_tool_calls,
    ) == (4, 2, 8, 10, 3)


def test_component_exposes_lab_targets_without_inventing_search_budget() -> None:
    component = SDFResearchSpecialistComponent(
        llm_access_bindings=(
            ("model:sdf-test", "component:llm-sdf-test", "qualified"),
        ),
        initial_analysis_settings={
            "enabled": True,
            "model_ref": "model:sdf-test",
            "allow_experimental": False,
            "timeout_seconds": 180,
            "max_calls_per_invocation": 1,
            "max_prompt_chars": 16000,
        },
    )
    context = asyncio.run(component.context())

    assert context["laboratory_component_refs"] == SDF_LABORATORY_COMPONENT_REFS
    assert context["consultation_targets"] == ()
    assert context["research_budget_configured"] is False
    assert context["research_status"] == "waiting_budget_configuration"



def test_research_budget_parser_rejects_non_positive_values() -> None:
    with pytest.raises(ValueError, match="max_consultations"):
        _sdf_search_budget_settings(
            {
                "max_candidates": "1",
                "max_depth": "1",
                "max_model_calls": "1",
                "max_consultations": "0",
                "max_tool_calls": "1",
            }
        )



def test_sdf_uses_the_versioned_laboratory_consultation_message() -> None:
    from contracts.laboratory_research_consultation import (
        LABORATORY_RESEARCH_CONSULTATION_KIND,
        LABORATORY_RESEARCH_CONSULTATION_REQUEST_SCHEMA,
    )

    assert LABORATORY_RESEARCH_CONSULTATION_KIND == "laboratory.research.consult"
    assert (
        LABORATORY_RESEARCH_CONSULTATION_REQUEST_SCHEMA
        == "missipy.laboratory.research_consultation_request.v1"
    )



def _laboratory_catalog_snapshot(
    capabilities_by_component: dict[str, tuple[str, ...]],
    *,
    disabled_component_refs: tuple[str, ...] = (),
    failed_component_refs: tuple[str, ...] = (),
):
    responses: dict[str, object] = {}
    for component_ref in SDF_LABORATORY_COMPONENT_REFS:
        if component_ref in failed_component_refs:
            continue
        laboratory_id = component_ref.removeprefix("component:laboratory-")
        disabled = component_ref in disabled_component_refs
        context = {
            "schema": "missipy.configured_laboratory_context.v1",
            "component_ref": component_ref,
            "laboratory_ref": f"laboratory:{laboratory_id}",
            "display_name": laboratory_id,
            "domain": laboratory_id,
            "role": "configured laboratory",
            "enabled": not disabled,
            "availability": "disabled" if disabled else "declared",
            "capabilities": list(capabilities_by_component.get(component_ref, ())),
            "software": [],
            "software_probe_count": 0,
            "software_available_count": 0,
            "load": {
                "status": "not_connected",
                "active_visits": None,
                "queued_visits": None,
                "reason": "catalogue fixture only",
            },
            "config_digest": "a" * 64,
            "observed_at": "2026-12-31T12:00:00Z",
            "config_error": None,
            "execution_backend": "not_configured",
            "execution_authority": "scheduler",
        }
        responses[component_ref] = Event(
            EventType.CELL_MESSAGE,
            source=component_ref,
            dest="component:sdf-research-specialist",
            payload={"ok": True, "context": context},
        )
    return build_sdf_laboratory_catalog_snapshot(
        "sdf-intake-invocation:catalog-test",
        responses,
        captured_at="2026-12-31T12:00:00Z",
        sdf_component_ref="component:sdf-research-specialist",
    )


def _candidate_with_capabilities(*capabilities: str):
    tasks = tuple(
        SimpleNamespace(
            task_ref=f"specialist-task:{index}",
            capability=capability,
            objective=f"Étudier {capability}.",
            constraints=(),
            success_criteria=(f"Critère {capability}.",),
        )
        for index, capability in enumerate(capabilities)
    )
    return SimpleNamespace(
        candidate_ref="sdf-candidate:capability-selection",
        source_proposal_ref="copilot-proposal:capability-selection",
        work_package_ref="research-work-package:capability-selection",
        plans=(SimpleNamespace(tasks=tasks),),
    )


def test_laboratory_consultations_match_exact_requested_capabilities_in_catalogue_order() -> None:
    mathematics = "component:laboratory-mathematics"
    physics = "component:laboratory-physics"
    mechanics = "component:laboratory-mechanical-analytical"
    snapshot = _laboratory_catalog_snapshot(
        {
            mathematics: ("mathematics.symbolic",),
            physics: ("physics.classical",),
            mechanics: ("mechanics.analytical",),
        }
    )
    component = SDFResearchSpecialistComponent()
    component._last_laboratory_catalog = snapshot

    targets = component._ordered_research_laboratory_targets(
        _candidate_with_capabilities(
            "mathematics.symbolic",
            "physics.classical",
            "mechanics.analytical",
            "mathematics.numeric",
        )
    )

    assert tuple(ref for ref, _tasks in targets) == (
        mechanics,
        physics,
        mathematics,
    )
    assert tuple(task.capability for task in targets[0][1]) == (
        "mechanics.analytical",
    )
    assert tuple(task.capability for task in targets[1][1]) == (
        "physics.classical",
    )
    assert tuple(task.capability for task in targets[2][1]) == (
        "mathematics.symbolic",
    )


def test_laboratory_selection_does_not_infer_prefix_or_unobserved_capabilities() -> None:
    mathematics = "component:laboratory-mathematics"
    missing = "component:laboratory-physics"
    snapshot = _laboratory_catalog_snapshot(
        {mathematics: ("mathematics.symbolic",)},
        failed_component_refs=(missing,),
    )
    component = SDFResearchSpecialistComponent()
    component._last_laboratory_catalog = snapshot

    targets = component._ordered_research_laboratory_targets(
        _candidate_with_capabilities(
            "mathematics.numeric",
            "physics.classical",
        )
    )

    assert targets == ()


def test_matching_disabled_laboratory_is_consulted_for_explicit_unavailable_outcome() -> None:
    mathematics = "component:laboratory-mathematics"
    snapshot = _laboratory_catalog_snapshot(
        {mathematics: ("mathematics.symbolic",)},
        disabled_component_refs=(mathematics,),
    )
    component = SDFResearchSpecialistComponent()
    component._last_laboratory_catalog = snapshot

    targets = component._ordered_research_laboratory_targets(
        _candidate_with_capabilities("mathematics.symbolic")
    )

    assert tuple(ref for ref, _tasks in targets) == (mathematics,)



def test_consultation_fanout_sends_only_matching_tasks_and_applies_budget() -> None:
    mathematics = "component:laboratory-mathematics"
    physics = "component:laboratory-physics"
    mechanics = "component:laboratory-mechanical-analytical"
    snapshot = _laboratory_catalog_snapshot(
        {
            mathematics: ("mathematics.symbolic",),
            physics: ("physics.classical",),
            mechanics: ("mechanics.analytical",),
        }
    )
    component = SDFResearchSpecialistComponent()
    component._last_laboratory_catalog = snapshot
    component._cell_access = SimpleNamespace(
        data_blocks=SimpleNamespace(release=lambda _handle_id: None)
    )
    candidate = _candidate_with_capabilities(
        "mathematics.symbolic",
        "physics.classical",
        "mechanics.analytical",
    )
    received: list[tuple[str, tuple[str, ...]]] = []

    async def request_laboratory(**kwargs):
        component_ref = kwargs["component_ref"]
        tasks = kwargs["tasks"]
        received.append((
            component_ref,
            tuple(task.capability for task in tasks),
        ))
        request_ref = (
            "laboratory-consultation-request:"
            + component_ref.removeprefix("component:laboratory-")
        )
        result = LaboratoryResearchConsultationResult(
            request_ref=request_ref,
            run_ref="sdf-run:capability-selection",
            candidate_ref=candidate.candidate_ref,
            laboratory_ref=(
                "laboratory:"
                + component_ref.removeprefix("component:laboratory-")
            ),
            status="partial",
            method_ref="method:catalogue-only",
            recommendation="Aucun provider scientifique configuré.",
            constraints=("reason=research_provider_not_configured",),
            evidence_refs=(),
            scientific_analysis_performed=False,
        )
        return request_ref, Event(
            EventType.CELL_MESSAGE,
            source=component_ref,
            dest=component.name,
            payload={"ok": True, "result": result.to_mapping()},
        )

    component._request_laboratory_consultation = request_laboratory

    consultations = asyncio.run(
        component._consult_research_laboratories(
            candidate=candidate,
            run_ref="sdf-run:capability-selection",
            max_consultations=2,
        )
    )

    assert received == [
        (mechanics, ("mechanics.analytical",)),
        (physics, ("physics.classical",)),
    ]
    assert len(consultations) == 2
    assert component._last_consultation_target_refs == (mechanics, physics)

class _CellDataBlocks:
    """Test adapter exposing the same memfd data-block operations as ComponentCellAccess."""

    def __init__(self) -> None:
        self._blocks: dict[str, MemfdDataBlock] = {}

    def create(
        self,
        data: bytes | bytearray | memoryview,
        *,
        content_schema: str,
        zone: str = "component",
        handle_id: str | None = None,
    ) -> DataHandle:
        handle_id = handle_id or f"block:{uuid.uuid4().hex}"
        block = MemfdDataBlock.create(
            data,
            handle_id=handle_id,
            content_schema=content_schema,
            producer="component:sdf-research-specialist",
            zone=zone,
        )
        self._blocks[handle_id] = block
        return block.handle

    def read(self, handle_id: str) -> bytes:
        return self._blocks[handle_id].read_bytes()

    def iter_chunks(
        self,
        handle_id: str,
        *,
        chunk_size: int = 1024 * 1024,
    ) -> Iterator[bytes]:
        return self._blocks[handle_id].iter_chunks(chunk_size)

    def release(self, handle_id: str) -> None:
        block = self._blocks.pop(handle_id, None)
        if block is not None:
            block.close()


class _LaboratoryCellAccess:
    component_ref = "component:sdf-research-specialist"

    def __init__(self, laboratories):
        self._laboratories = {
            component.name: component for component in laboratories
        }
        self.data_blocks = _CellDataBlocks()

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
        data_handles: tuple[object, ...] = (),
    ) -> Event:
        del timeout, data_handles
        laboratory = self._laboratories[destination]
        request_metadata = dict(metadata or {})
        correlation_id = f"cell-correlation:{uuid.uuid4().hex}"
        request = Event(
            EventType.CELL_MESSAGE,
            source=self.component_ref,
            dest=destination,
            correlation_id=correlation_id,
            payload=payload,
            metadata=request_metadata,
        )
        response = await laboratory.on_cell_message(request)
        return Event(
            EventType.CELL_MESSAGE,
            source=destination,
            dest=self.component_ref,
            correlation_id=correlation_id,
            payload=response,
        )


@pytest.mark.asyncio
async def test_sdf_cellular_consultation_receives_real_sympy_evidence() -> None:
    if importlib.util.find_spec("sympy") is None:
        pytest.skip("SymPy is not installed in this test environment")
    config = ConfigObj(
        str(DEFAULT_COMPONENTS_CONFIG),
        encoding="utf-8",
        interpolation=False,
        list_values=True,
    )
    definitions = compile_component_definitions(config)
    laboratories = build_configured_laboratory_components(
        config,
        component_models=definitions.models,
        component_type_graphs=definitions.type_graphs,
        config_digest=hashlib.sha256(
            DEFAULT_COMPONENTS_CONFIG.read_bytes()
        ).hexdigest(),
    )
    for laboratory in laboratories:
        await laboratory.initialize()

    component = SDFResearchSpecialistComponent()
    component.bind_cell_access(_LaboratoryCellAccess(laboratories))
    snapshot = await component.discover_laboratory_catalog(
        invocation_ref="sdf-intake-invocation:cellular-consultation-test",
        captured_at="2026-12-31T12:00:00Z",
    )
    assert snapshot.complete is True

    candidate = _candidate_with_capabilities("mathematics.symbolic")
    candidate.plans[0].tasks[0].objective = (
        "sympy.simplify:(x**2 - 1)/(x - 1)"
    )
    consultations = await component._consult_research_laboratories(
        candidate=candidate,
        run_ref="sdf-run:cellular-consultation-test",
        max_consultations=10,
    )

    assert len(consultations) == 1
    consultation = consultations[0]
    assert consultation.source_ref == "laboratory:mathematics"
    assert consultation.source_kind == "laboratory"
    assert consultation.method_ref == "method:sympy-symbolic-simplification.v1"
    assert consultation.evidence_refs
    assert "x + 1" in consultation.recommendation
    assert component._last_consultation_target_refs == (
        "component:laboratory-mathematics",
    )
    assert any(
        item.startswith("evidence_payload_json=")
        for item in consultation.constraints
    )

def test_research_pipeline_passes_latest_in_progress_checkpoint_to_engine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from context import sdf_research_specialist_component_0301 as sdf_component_module
    from experts.sdf_research_specialist import SDFResearchSpecialist

    resume_checkpoint = SimpleNamespace(
        stage="assess",
        budget=None,
        sequence=4,
        checkpoint_ref="sdf-checkpoint:in-progress",
    )
    finished_checkpoint = SimpleNamespace(
        stage="finished",
        final_report_ref="sdf-report:resumed",
        checkpoint_ref="sdf-checkpoint:finished",
        sequence=7,
        stop_reason="frontier_exhausted",
    )

    class _CheckpointClient:
        def __init__(self) -> None:
            self.checkpoints = [resume_checkpoint, finished_checkpoint]
            self.run_refs: list[str] = []

        async def get_latest_sdf_checkpoint(self, *, run_ref: str):
            self.run_refs.append(run_ref)
            return self.checkpoints.pop(0)

    client = _CheckpointClient()
    component = SDFResearchSpecialistComponent(
        llm_access_bindings=(("model:sdf-test", "component:sdf-test-llm", "qualified"),),
        initial_analysis_settings={
            "enabled": True,
            "model_ref": "model:sdf-test",
            "allow_experimental": False,
            "timeout_seconds": 30,
            "max_calls_per_invocation": 1,
            "max_prompt_chars": 4096,
        },
        research_settings={
            "max_candidates": 4,
            "max_depth": 2,
            "max_model_calls": 8,
            "max_consultations": 8,
            "max_tool_calls": 4,
        },
    )
    component._llm_access_clients["model:sdf-test"] = SimpleNamespace(
        component_ref="component:sdf-test-llm"
    )
    candidate = SimpleNamespace(candidate_ref="sdf-candidate:resume")
    request = SimpleNamespace(
        scientist_ref="research-scientist:sdf",
        created_at="2027-01-01T12:00:00Z",
    )
    run_identity = SimpleNamespace(run_ref="sdf-run:resume")
    initial_analysis = {"schema": "missipy.research.sdf_initial_analysis.v1"}
    result = SimpleNamespace(
        report=SimpleNamespace(
            report_ref="sdf-report:resumed",
            stop_reason="frontier_exhausted",
            model_calls_used=2,
            consultations_used=1,
            tool_calls_used=0,
        ),
        candidates=(),
        assessments=(),
        consultations=(),
    )
    observed: dict[str, object] = {}

    async def fake_analyze(self, initial_candidate, **kwargs):
        observed["candidate"] = initial_candidate
        observed["resume_checkpoint"] = kwargs["resume_checkpoint"]
        return result

    monkeypatch.setattr(SDFResearchSpecialist, "analyze", fake_analyze)
    monkeypatch.setattr(
        sdf_component_module,
        "sdf_research_result_to_mapping",
        lambda _result: {"report_ref": "sdf-report:resumed"},
    )

    research_run = asyncio.run(
        component._run_sdf_research_pipeline(
            client=client,
            request=request,
            run_identity=run_identity,
            candidate=candidate,
            initial_analysis=initial_analysis,
        )
    )

    assert observed == {
        "candidate": candidate,
        "resume_checkpoint": resume_checkpoint,
    }
    assert client.run_refs == ["sdf-run:resume", "sdf-run:resume"]
    assert research_run["status"] == "completed"
    assert research_run["report_ref"] == "sdf-report:resumed"
    assert research_run["checkpoint_ref"] == "sdf-checkpoint:finished"
    assert research_run["checkpoint_sequence"] == 7

