"""Bind existing Component implementations to compiled INI models.

This factory creates metadata-specialized Python classes with ComponentMeta.
It does not create component instances, proxies, registries or runtime services.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import TypeVar, cast

from contracts.component import Component
from contracts.component_meta import ComponentMeta
from contracts.component_model import ComponentModelSpec
from contracts.component_types import ComponentTypeGraphSpec

_ComponentT = TypeVar("_ComponentT", bound=Component)


def bind_component_model_to_type(
    component_type: type[_ComponentT],
    *,
    model_ref: str,
    component_models: Mapping[str, ComponentModelSpec],
    component_type_graphs: Mapping[str, ComponentTypeGraphSpec],
) -> type[_ComponentT]:
    """Return a ComponentMeta subclass bound to one exact compiled model.

    The base implementation remains the single source of lifecycle and business
    behavior. Only its immutable model/type-graph metadata is specialized here.
    """
    if not isinstance(component_type, type) or not issubclass(
        component_type, Component
    ):
        raise TypeError("component_type must be a Component subclass")
    if not isinstance(model_ref, str) or not model_ref.startswith("model:"):
        raise ValueError("model_ref must identify a versioned model")
    if getattr(component_type, "__component_model_spec__", None) is not None:
        raise TypeError(
            "the base Component class must not declare a static component model"
        )
    model = component_models.get(model_ref)
    if not isinstance(model, ComponentModelSpec) or model.model_ref != model_ref:
        raise ValueError(f"compiled component model is unavailable: {model_ref}")
    graph_ref = model.type_graph_ref
    if graph_ref is None:
        raise ValueError(f"{model_ref} must reference a compiled type graph")
    type_graph = component_type_graphs.get(graph_ref)
    if not isinstance(type_graph, ComponentTypeGraphSpec):
        raise ValueError(f"compiled component type graph is unavailable: {graph_ref}")
    type_graph.validate_model(model)

    configured_name = f"{component_type.__name__}FromConfiguration"
    return cast(
        type[_ComponentT],
        ComponentMeta(
            configured_name,
            (component_type,),
            {
                "__module__": component_type.__module__,
                "__qualname__": f"{component_type.__qualname__}FromConfiguration",
                "__component_model_spec__": model,
                "__component_type_graph__": type_graph,
            },
        ),
    )


__all__ = ("bind_component_model_to_type",)
