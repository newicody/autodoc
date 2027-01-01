from __future__ import annotations

from pathlib import Path

from configobj import ConfigObj
import pytest

from context.application_configuration_0293 import load_application_configuration
from context.component_definition_compiler import (
    ComponentDefinitionCompilationError,
    compile_component_definitions,
)
from context.configured_laboratory_component_0289 import (
    GARE_LABORATORY_MODEL,
    LABORATORY_COMPONENT_MODEL,
    LABORATORY_TYPE_GRAPH,
)


_COMPONENTS_PATH = Path(__file__).resolve().parents[2] / "config" / "components.ini"


def _components_configuration() -> ConfigObj:
    return ConfigObj(
        str(_COMPONENTS_PATH),
        encoding="utf-8",
        interpolation=False,
        list_values=True,
    )


def test_components_ini_compiles_existing_laboratory_models_and_types() -> None:
    compiled = compile_component_definitions(_components_configuration())

    graph = compiled.type_graphs["type-graph:missipy.laboratory.v1"]
    laboratory = compiled.models["model:missipy.laboratory.configured"]
    gare = compiled.models["model:missipy.laboratory.gare"]

    assert graph == LABORATORY_TYPE_GRAPH
    assert laboratory == LABORATORY_COMPONENT_MODEL
    assert gare == GARE_LABORATORY_MODEL
    assert graph.get("type:missipy.laboratory.identifier.v1").max_length == 128
    graph.validate_model(laboratory)
    graph.validate_model(gare)


def test_application_configuration_exposes_compiled_component_definitions() -> None:
    configuration = load_application_configuration()

    assert tuple(configuration.component_type_graphs) == (
        "type-graph:missipy.laboratory.v1",
    )
    assert set(configuration.component_models) == {
        "model:missipy.laboratory.configured",
        "model:missipy.laboratory.gare",
    }
    assert (
        configuration.component_models["model:missipy.laboratory.gare"].parent_model_ref
        == "model:missipy.laboratory.configured"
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
