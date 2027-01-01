from __future__ import annotations

import hashlib
import importlib.util
import json
from collections.abc import Mapping
from pathlib import Path

import pytest
from configobj import ConfigObj

from context.component_definition_compiler import compile_component_definitions
from context.configured_laboratory_component_0289 import (
    DEFAULT_COMPONENTS_CONFIG,
    EXPECTED_LABORATORY_IDS,
    ConfiguredLaboratoryComponent,
    GareLaboratoryComponent,
    build_configured_laboratory_components,
)
from contracts.event import Event, EventType
from contracts.laboratory_research_consultation import (
    LABORATORY_RESEARCH_CONSULTATION_KIND,
    LaboratoryResearchConsultationRequest,
    LaboratoryResearchConsultationResult,
    LaboratoryResearchConsultationTask,
)
from contracts.sdf_intake_invocation_0301 import SDF_RESEARCH_SPECIALIST_COMPONENT_REF


def _laboratory_configuration(
    laboratory_id: str,
) -> tuple[Mapping[str, object], str]:
    raw = DEFAULT_COMPONENTS_CONFIG.read_bytes()
    config = ConfigObj(
        str(DEFAULT_COMPONENTS_CONFIG),
        encoding="utf-8",
        interpolation=False,
        list_values=True,
    )
    return config["laboratories"][laboratory_id], hashlib.sha256(raw).hexdigest()


def _build_laboratory_components(
    configuration: Mapping[str, object],
    *,
    config_digest: str,
    config_path: Path | None = None,
) -> tuple[ConfiguredLaboratoryComponent, ...]:
    definitions = compile_component_definitions(configuration)
    if config_path is None:
        return build_configured_laboratory_components(
            configuration,
            component_models=definitions.models,
            component_type_graphs=definitions.type_graphs,
            config_digest=config_digest,
        )
    return build_configured_laboratory_components(
        configuration,
        component_models=definitions.models,
        component_type_graphs=definitions.type_graphs,
        config_digest=config_digest,
        config_path=config_path,
    )


@pytest.mark.asyncio
async def test_ten_laboratory_configs_load_and_report_software_probes() -> None:
    config = ConfigObj(
        str(DEFAULT_COMPONENTS_CONFIG),
        encoding="utf-8",
        interpolation=False,
        list_values=True,
    )
    definitions = compile_component_definitions(config)
    components = build_configured_laboratory_components(
        config,
        component_models=definitions.models,
        component_type_graphs=definitions.type_graphs,
        config_digest=hashlib.sha256(
            DEFAULT_COMPONENTS_CONFIG.read_bytes()
        ).hexdigest(),
    )
    assert (
        tuple(item.laboratory_id for item in components)
        == EXPECTED_LABORATORY_IDS
    )
    gare = next(item for item in components if item.laboratory_id == "gare")
    assert isinstance(gare, GareLaboratoryComponent)
    assert type(gare).__component_model_spec__ is definitions.models[
        "model:missipy.laboratory.gare"
    ]
    mathematics = next(
        item for item in components if item.laboratory_id == "mathematics"
    )
    assert type(mathematics).__component_model_spec__ is definitions.models[
        "model:missipy.laboratory.configured"
    ]
    assert getattr(type(gare), "__component_type_graph__") is (
        definitions.type_graphs["type-graph:missipy.laboratory.v1"]
    )

    for component in components:
        await component.initialize()
        context = await component.context()
        assert context["laboratory_ref"] == f"laboratory:{component.laboratory_id}"
        assert context["availability"] == "declared"
        assert context["config_error"] is None
        assert context["role"]
        assert context["capabilities"]
        assert context["software_probe_count"] > 0
        assert context["load"]["status"] == "not_connected"
        assert context["load"]["active_visits"] is None
        assert len(context["config_digest"]) == 64
        assert context["execution_backend"] == "not_configured"




@pytest.mark.asyncio
async def test_disabled_laboratory_is_retained_and_reports_disabled() -> None:
    config = ConfigObj(
        str(DEFAULT_COMPONENTS_CONFIG),
        encoding="utf-8",
        interpolation=False,
        list_values=True,
    )
    laboratory_id = EXPECTED_LABORATORY_IDS[0]
    config["laboratories"][laboratory_id]["enabled"] = "false"

    components = _build_laboratory_components(
        config,
        config_digest="b" * 64,
    )

    assert tuple(item.laboratory_id for item in components) == EXPECTED_LABORATORY_IDS
    disabled_component = next(
        item for item in components if item.laboratory_id == laboratory_id
    )
    await disabled_component.initialize()
    context = await disabled_component.context()

    assert context["enabled"] is False
    assert context["availability"] == "disabled"


@pytest.mark.asyncio
async def test_laboratory_context_reports_injected_components_config_path(
    tmp_path,
) -> None:
    config = ConfigObj(
        str(DEFAULT_COMPONENTS_CONFIG),
        encoding="utf-8",
        interpolation=False,
        list_values=True,
    )
    config_path = tmp_path / "components.ini"
    component = _build_laboratory_components(
        config,
        config_digest="a" * 64,
        config_path=config_path,
    )[0]

    context = await component.context()

    assert context["config_path"] == str(config_path)


@pytest.mark.asyncio
async def test_laboratory_answers_context_and_software_requests() -> None:
    configuration, digest = _laboratory_configuration("mathematics")
    component = ConfiguredLaboratoryComponent(
        "mathematics", configuration=configuration, config_digest=digest
    )
    await component.initialize()
    context_reply = await component.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="test:lab-context",
        dest=component.name,
        payload={"kind": "laboratory.context.request"},
    ))
    assert context_reply["ok"] is True
    assert context_reply["context"]["laboratory_ref"] == "laboratory:mathematics"

    software_reply = await component.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="test:lab-software",
        dest=component.name,
        payload={"kind": "laboratory.software.request"},
    ))
    assert software_reply["ok"] is True
    assert software_reply["software"]




@pytest.mark.asyncio
async def test_laboratory_accepts_scheduler_context_revision_update() -> None:
    component = ConfiguredLaboratoryComponent("mathematics")
    await component.initialize()
    reply = await component.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="scheduler.context-impact",
        dest=component.name,
        correlation_id="context-impact-command:test",
        payload={
            "kind": "laboratory.context.update",
            "schema": "missipy.context.impact_laboratory_notification.v1",
            "notification": {
                "schema": "missipy.context.impact_laboratory_notification.v1",
                "notification_ref": "context-impact-notification:test",
                "laboratory_ref": "laboratory:mathematics",
                "task_ref": "specialist-task:one",
                "target_revision_ref": "context-revision:next",
            },
        },
    ))
    assert reply["ok"] is True
    assert reply["accepted"] is True
    assert reply["task_ref"] == "specialist-task:one"
    context = await component.context()
    assert context["pending_context_updates"] == 1


@pytest.mark.asyncio
async def test_laboratory_rejects_context_update_for_another_lab() -> None:
    component = ConfiguredLaboratoryComponent("mathematics")
    await component.initialize()
    reply = await component.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="scheduler.context-impact",
        dest=component.name,
        payload={
            "kind": "laboratory.context.update",
            "schema": "missipy.context.impact_laboratory_notification.v1",
            "notification": {
                "schema": "missipy.context.impact_laboratory_notification.v1",
                "laboratory_ref": "laboratory:physics",
                "task_ref": "specialist-task:one",
                "target_revision_ref": "context-revision:next",
                "notification_ref": "context-impact-notification:test",
            },
        },
    ))
    assert reply == {
        "ok": False,
        "error": "context_notification_target_mismatch",
    }

@pytest.mark.asyncio
async def test_missing_laboratory_config_is_reported_without_raising() -> None:
    component = ConfiguredLaboratoryComponent("missing")
    await component.initialize()
    context = await component.context()
    assert context["availability"] == "unavailable"
    assert context["config_error"] is not None
    assert context["software"] == []


def test_components_ini_contains_exactly_ten_laboratory_profiles() -> None:
    config = ConfigObj(
        str(DEFAULT_COMPONENTS_CONFIG), encoding="utf-8", interpolation=False
    )
    assert set(config["laboratories"]) == set(EXPECTED_LABORATORY_IDS)

def test_gare_is_a_versioned_specialization_of_the_laboratory_model() -> None:
    config = ConfigObj(
        str(DEFAULT_COMPONENTS_CONFIG),
        encoding="utf-8",
        interpolation=False,
        list_values=True,
    )
    definitions = compile_component_definitions(config)
    components = build_configured_laboratory_components(
        config,
        component_models=definitions.models,
        component_type_graphs=definitions.type_graphs,
        config_digest="c" * 64,
    )
    configured = next(
        item for item in components if item.laboratory_id == "mathematics"
    )
    gare = next(item for item in components if item.laboratory_id == "gare")
    configured_model = definitions.models["model:missipy.laboratory.configured"]
    gare_model = definitions.models["model:missipy.laboratory.gare"]
    graph = definitions.type_graphs["type-graph:missipy.laboratory.v1"]

    assert type(configured).__component_model_spec__ is configured_model
    assert type(gare).__component_model_spec__ is gare_model
    assert getattr(type(configured), "__component_type_graph__") is graph
    assert getattr(type(gare), "__component_type_graph__") is graph
    assert tuple(
        item.name for item in getattr(
            type(gare), "__resolved_component_properties__"
        )
    ) == ("config_digest", "laboratory_id")
    assert configured.laboratory_id == "mathematics"
    assert configured.config_digest == "c" * 64
    assert gare.laboratory_id == "gare"
    assert issubclass(type(gare), GareLaboratoryComponent)
    assert issubclass(type(gare), ConfiguredLaboratoryComponent)
    with pytest.raises(AttributeError, match="not writable"):
        configured.laboratory_id = "physics"


def _research_consultation_request(
    laboratory_id: str,
    *,
    objective: str = "Évaluer une formulation symbolique.",
):
    return LaboratoryResearchConsultationRequest(
        request_ref="laboratory-consultation-request:test",
        run_ref="sdf-run:test",
        candidate_ref="sdf-candidate:test",
        source_proposal_ref="copilot-proposal:test",
        work_package_ref="research-work-package:test",
        laboratory_ref=f"laboratory:{laboratory_id}",
        tasks=(
            LaboratoryResearchConsultationTask(
                task_ref="specialist-task:test",
                capability="mathematics.symbolic",
                objective=objective,
                constraints=("Ne pas lancer de calcul non autorisé.",),
                success_criteria=("Identifier les hypothèses symboliques.",),
            ),
        ),
    )


def _research_consultation_event(component, request):
    return Event(
        EventType.CELL_MESSAGE,
        source=SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
        dest=component.name,
        correlation_id="cell-correlation:test",
        payload=request.to_mapping(),
        metadata={
            "operation": LABORATORY_RESEARCH_CONSULTATION_KIND,
            "request_ref": request.request_ref,
            "run_ref": request.run_ref,
            "candidate_ref": request.candidate_ref,
            "laboratory_ref": request.laboratory_ref,
        },
    )


@pytest.mark.asyncio
async def test_laboratory_returns_explicit_partial_consultation_without_fake_science() -> None:
    configuration, digest = _laboratory_configuration("mathematics")
    configuration.pop("consultation_provider", None)
    component = ConfiguredLaboratoryComponent(
        "mathematics", configuration=configuration, config_digest=digest
    )
    await component.initialize()
    request = _research_consultation_request("mathematics")

    reply = await component.on_cell_message(
        _research_consultation_event(component, request)
    )

    assert reply["ok"] is True
    result = LaboratoryResearchConsultationResult.from_mapping(reply["result"])
    assert result.status == "partial"
    assert result.request_ref == request.request_ref
    assert result.laboratory_ref == request.laboratory_ref
    assert result.scientific_analysis_performed is False
    assert result.evidence_refs == ()
    assert result.provider_ref is None
    assert result.execution_eligibility == "not_proven"
    assert "reason=research_provider_not_configured" in result.constraints


@pytest.mark.asyncio
async def test_mathematics_lab_performs_a_real_sympy_symbolic_consultation() -> None:
    if importlib.util.find_spec("sympy") is None:
        pytest.skip("SymPy is not installed in this test environment")
    configuration, digest = _laboratory_configuration("mathematics")
    component = ConfiguredLaboratoryComponent(
        "mathematics", configuration=configuration, config_digest=digest
    )
    await component.initialize()
    request = _research_consultation_request(
        "mathematics",
        objective="sympy.simplify:(x**2 - 1)/(x - 1)",
    )

    reply = await component.on_cell_message(
        _research_consultation_event(component, request)
    )

    result = LaboratoryResearchConsultationResult.from_mapping(reply["result"])
    assert result.status == "partial"
    assert result.scientific_analysis_performed is True
    assert result.provider_ref == "provider:mathematics-sympy-symbolic.v1"
    assert result.method_ref == "method:sympy-symbolic-simplification.v1"
    assert len(result.evidence_refs) == 1
    evidence_json = next(
        item.removeprefix("evidence_payload_json=")
        for item in result.constraints
        if item.startswith("evidence_payload_json=")
    )
    evidence = json.loads(evidence_json)
    expected_digest = hashlib.sha256(
        json.dumps(
            evidence,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()
    assert result.evidence_refs == (f"laboratory-evidence:{expected_digest}",)
    assert evidence["input_expression"] == "(x**2 - 1)/(x - 1)"
    assert evidence["simplified_expression"] == "x + 1"
    assert evidence["execution_authorized"] is False
    assert evidence["execution_eligibility"] == "not_proven"


@pytest.mark.asyncio
async def test_sympy_provider_rejects_executable_expression_syntax() -> None:
    if importlib.util.find_spec("sympy") is None:
        pytest.skip("SymPy is not installed in this test environment")
    configuration, digest = _laboratory_configuration("mathematics")
    component = ConfiguredLaboratoryComponent(
        "mathematics", configuration=configuration, config_digest=digest
    )
    await component.initialize()
    request = _research_consultation_request(
        "mathematics",
        objective="sympy.simplify:__import__('os').system('true')",
    )

    reply = await component.on_cell_message(
        _research_consultation_event(component, request)
    )

    result = LaboratoryResearchConsultationResult.from_mapping(reply["result"])
    assert result.status == "partial"
    assert result.scientific_analysis_performed is False
    assert result.evidence_refs == ()
    assert "reason=research_provider_input_not_supported" in result.constraints


@pytest.mark.asyncio
async def test_disabled_laboratory_returns_unavailable_consultation() -> None:
    configuration, digest = _laboratory_configuration("mathematics")
    configuration["enabled"] = "false"
    component = ConfiguredLaboratoryComponent(
        "mathematics", configuration=configuration, config_digest=digest
    )
    await component.initialize()
    request = _research_consultation_request("mathematics")

    reply = await component.on_cell_message(
        _research_consultation_event(component, request)
    )

    result = LaboratoryResearchConsultationResult.from_mapping(reply["result"])
    assert result.status == "unavailable"
    assert result.scientific_analysis_performed is False
    assert result.evidence_refs == ()


@pytest.mark.asyncio
async def test_laboratory_rejects_uncorrelated_sdf_consultation() -> None:
    configuration, digest = _laboratory_configuration("mathematics")
    component = ConfiguredLaboratoryComponent(
        "mathematics", configuration=configuration, config_digest=digest
    )
    await component.initialize()
    request = _research_consultation_request("mathematics")
    event = _research_consultation_event(component, request)
    event = Event(
        EventType.CELL_MESSAGE,
        source=event.source,
        dest=event.dest,
        correlation_id=None,
        payload=event.payload,
        metadata=event.metadata,
    )

    with pytest.raises(PermissionError, match="identity is not correlated"):
        await component.on_cell_message(event)
