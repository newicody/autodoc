from __future__ import annotations

from pathlib import Path

import pytest
from configobj import ConfigObj

from context.application_configuration_0293 import load_application_configuration
from context.component_definition_compiler import (
    ComponentDefinitionCompilationError,
    compile_component_definitions,
)
from context.component_model_binding_0309 import bind_component_model_to_type
from context.configured_laboratory_component_0289 import (
    build_configured_laboratory_components,
)
from context.poubelle_component_0308 import PoubelleComponent
from context.sdf_research_specialist_component_0301 import (
    SDFResearchSpecialistComponent,
)

_COMPONENTS_PATH = Path(__file__).resolve().parents[2] / "config" / "components.ini"


def _components_configuration() -> ConfigObj:
    return ConfigObj(
        str(_COMPONENTS_PATH),
        encoding="utf-8",
        interpolation=False,
        list_values=True,
    )


def test_components_ini_compiles_existing_component_models_and_types() -> None:
    compiled = compile_component_definitions(_components_configuration())

    graph = compiled.type_graphs["type-graph:missipy.laboratory.v1"]
    laboratory = compiled.models["model:missipy.laboratory.configured"]
    gare = compiled.models["model:missipy.laboratory.gare"]

    assert graph.graph_ref == "type-graph:missipy.laboratory.v1"
    assert graph.get("type:missipy.laboratory.identifier.v1").max_length == 128
    intake_graph = compiled.type_graphs[
        "type-graph:missipy.poubelle.v2"
    ]
    poubelle = compiled.models["model:missipy.integration.poubelle"]
    sdf = compiled.models["model:missipy.specialist.sdf"]
    git_exchange_graph = compiled.type_graphs[
        "type-graph:missipy.git_exchange.v1"
    ]
    git_exchange = compiled.models["model:missipy.integration.git_exchange"]
    assert intake_graph.graph_ref == "type-graph:missipy.poubelle.v2"
    assert poubelle.version == 2
    assert sdf.version == 1
    assert git_exchange_graph.graph_ref == "type-graph:missipy.git_exchange.v1"
    assert git_exchange.purpose == (
        "Git artifact component collecting server state, publishing exchange "
        "artifacts and forwarding verified proposals."
    )
    assert tuple(item.name for item in git_exchange.properties) == (
        "repository",
        "branch",
        "interval_seconds",
    )
    assert git_exchange.capability_refs == (
        "capability:git.artifact.poll",
        "capability:git.server_context.collect",
        "capability:git.server_context.publish",
        "capability:git.copilot_orientation.verify",
        "capability:git.copilot_orientation.retrieve",
        "capability:git.copilot_orientation.persist",
        "capability:sdf.poubelle.intake.candidate.publish",
    )
    assert git_exchange_graph.get(
        "type:missipy.git_exchange.interval_seconds.v1"
    ).minimum == pytest.approx(0.000000001)
    git_exchange_graph.validate_model(git_exchange)
    assert poubelle.purpose == (
        "Independent GitHub Issue intake component verifying Issue lineage, "
        "persisting proposal revisions and reconciling ProjectV2 status."
    )
    assert sdf.purpose == (
        "Research specialist coordinating intake, scientific preparation, "
        "cellular executors and specialist-owned memory."
    )
    assert tuple(item.contract_ref for item in sdf.input_contracts) == (
        "contract:missipy.sdf.poubelle_intake_candidate.v1",
        "contract:missipy.poubelle.intake_result.v1",
        "contract:missipy.research.sdf_intake_invocation_command.v2",
    )
    assert tuple(item.contract_ref for item in sdf.output_contracts) == (
        "contract:missipy.poubelle.intake_request.v1",
        "contract:missipy.sdf.poubelle_intake_ack.v1",
        "contract:missipy.research.sdf_intake_invocation_ack.v1",
    )
    assert tuple(item.contract_ref for item in poubelle.input_contracts) == (
        "contract:missipy.poubelle.intake_request.v1",
        "contract:missipy.research.sdf_intake_invocation_ack.v1",
    )
    assert tuple(item.contract_ref for item in poubelle.output_contracts) == (
        "contract:missipy.poubelle.intake_result.v1",
        "contract:missipy.research.sdf_intake_invocation_command.v2",
    )
    intake_graph.validate_model(poubelle)
    intake_graph.validate_model(sdf)
    assert laboratory.model_ref == "model:missipy.laboratory.configured"
    assert tuple(item.name for item in laboratory.properties) == (
        "laboratory_id",
        "config_digest",
    )
    assert gare.model_ref == "model:missipy.laboratory.gare"
    assert gare.parent_model_ref == laboratory.model_ref
    assert gare.parent_model_version == laboratory.version
    assert gare.capability_refs == (
        "capability:gare.research.environment",
        "capability:gare.sdf.development",
        "capability:gare.sdf.integration",
    )
    graph.validate_model(laboratory)
    graph.validate_model(gare)


def test_application_configuration_exposes_compiled_component_definitions() -> None:
    configuration = load_application_configuration()

    assert tuple(configuration.component_type_graphs) == (
        "type-graph:missipy.git_exchange.v1",
        "type-graph:missipy.laboratory.v1",
        "type-graph:missipy.poubelle.v2",
    )
    assert set(configuration.component_models) == {
        "model:missipy.integration.poubelle",
        "model:missipy.integration.git_exchange",
        "model:missipy.laboratory.configured",
        "model:missipy.laboratory.gare",
        "model:missipy.specialist.sdf",
    }
    assert (
        configuration.component_models["model:missipy.laboratory.gare"].parent_model_ref
        == "model:missipy.laboratory.configured"
    )


def test_application_configuration_builds_laboratories_from_compiled_models() -> None:
    configuration = load_application_configuration()
    components = build_configured_laboratory_components(
        configuration.components,
        component_models=configuration.component_models,
        component_type_graphs=configuration.component_type_graphs,
        config_digest=configuration.components_digest,
        config_path=configuration.config_root / "components.ini",
    )

    configured = next(
        item for item in components if item.laboratory_id == "mathematics"
    )
    gare = next(item for item in components if item.laboratory_id == "gare")
    assert type(configured).__component_model_spec__ is (
        configuration.component_models["model:missipy.laboratory.configured"]
    )
    assert type(gare).__component_model_spec__ is (
        configuration.component_models["model:missipy.laboratory.gare"]
    )
    assert type(gare).__component_type_graph__ is (
        configuration.component_type_graphs["type-graph:missipy.laboratory.v1"]
    )


def test_sdf_and_poubelle_classes_bind_the_exact_compiled_models() -> None:
    configuration = load_application_configuration()

    sdf_type = bind_component_model_to_type(
        SDFResearchSpecialistComponent,
        model_ref="model:missipy.specialist.sdf",
        component_models=configuration.component_models,
        component_type_graphs=configuration.component_type_graphs,
    )
    poubelle_type = bind_component_model_to_type(
        PoubelleComponent,
        model_ref="model:missipy.integration.poubelle",
        component_models=configuration.component_models,
        component_type_graphs=configuration.component_type_graphs,
    )

    assert sdf_type.__component_model_spec__ is configuration.component_models[
        "model:missipy.specialist.sdf"
    ]
    assert sdf_type.__component_type_graph__ is configuration.component_type_graphs[
        "type-graph:missipy.poubelle.v2"
    ]
    assert poubelle_type.__component_model_spec__ is configuration.component_models[
        "model:missipy.integration.poubelle"
    ]
    assert poubelle_type.__component_type_graph__ is configuration.component_type_graphs[
        "type-graph:missipy.poubelle.v2"
    ]
    assert tuple(
        item.name for item in poubelle_type.__resolved_component_properties__
    ) == (
        "base_revision_ref",
        "interval_seconds",
        "project_v2_id",
        "project_v2_status_field_id",
        "repository",
    )


def test_component_model_compilation_rejects_unknown_property_type() -> None:
    configuration = _components_configuration()
    configuration["component_models"]["laboratory"]["properties"][
        "laboratory_id"
    ]["type_ref"] = "type:missing.identifier.v1"

    with pytest.raises(ComponentDefinitionCompilationError, match="unknown type"):
        compile_component_definitions(configuration)


def test_component_model_compilation_rejects_unknown_parent_version() -> None:
    configuration = _components_configuration()
    configuration["component_models"]["gare"]["parent_model_version"] = "2"

    with pytest.raises(
        ComponentDefinitionCompilationError,
        match="unavailable parent model",
    ):
        compile_component_definitions(configuration)


def test_component_model_compilation_rejects_inheritance_cycles() -> None:
    configuration = _components_configuration()
    configuration["component_models"]["laboratory"]["parent_model_ref"] = (
        "model:missipy.laboratory.gare"
    )
    configuration["component_models"]["laboratory"]["parent_model_version"] = "1"

    with pytest.raises(
        ComponentDefinitionCompilationError,
        match="inheritance cycle",
    ):
        compile_component_definitions(configuration)


def test_type_graph_compilation_rejects_unknown_member_type() -> None:
    configuration = _components_configuration()
    configuration["component_type_graphs"]["laboratory"]["types"][
        "missing_reference"
    ] = {
        "type_ref": "type:missipy.laboratory.missing-reference.v1",
        "kind": "array",
        "description": "A test declaration with an unresolved item type.",
        "item_type_ref": "type:missing.item.v1",
    }

    with pytest.raises(
        ComponentDefinitionCompilationError,
        match="unknown type",
    ):
        compile_component_definitions(configuration)
