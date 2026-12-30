"""Generative model and value types for the Git Exchange component."""

from __future__ import annotations

from contracts.component_meta import COMPONENT_META_ROOT_SPEC
from contracts.component_model import (
    ComponentModelSpec,
    ComponentPropertyInheritance,
    ComponentPropertyMutability,
    ComponentPropertyScope,
    ComponentPropertySpec,
    ComponentPropertyTransmission,
    ComponentPropertyVisibility,
)
from contracts.component_types import (
    ComponentScalarType,
    ComponentTypeGraphSpec,
    ComponentTypeKind,
    ComponentTypeSpec,
)

GIT_EXCHANGE_TYPE_GRAPH = ComponentTypeGraphSpec(
    graph_ref="type-graph:missipy.git_exchange.v1",
    types=(
        ComponentTypeSpec(
            type_ref="type:missipy.git_exchange.repository.v1",
            kind=ComponentTypeKind.SCALAR,
            scalar_type=ComponentScalarType.STRING,
            description="GitHub owner/repository identifier watched by Git Exchange.",
            min_length=3,
            max_length=256,
        ),
        ComponentTypeSpec(
            type_ref="type:missipy.git_exchange.branch.v1",
            kind=ComponentTypeKind.SCALAR,
            scalar_type=ComponentScalarType.STRING,
            description="Git branch containing the append-only exchange artifacts.",
            min_length=1,
            max_length=256,
        ),
        ComponentTypeSpec(
            type_ref="type:missipy.git_exchange.interval_seconds.v1",
            kind=ComponentTypeKind.SCALAR,
            scalar_type=ComponentScalarType.NUMBER,
            description="Positive Git artifact polling interval in seconds.",
            minimum=0.000000001,
        ),
    ),
)

GIT_EXCHANGE_COMPONENT_MODEL = ComponentModelSpec(
    model_ref="model:missipy.integration.git_exchange",
    version=1,
    metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
    purpose=(
        "Git artifact transport component polling immutable exchange artifacts, "
        "delegating initial state intake and forwarding verified proposals."
    ),
    type_graph_ref=GIT_EXCHANGE_TYPE_GRAPH.graph_ref,
    properties=(
        ComponentPropertySpec(
            name="repository",
            type_ref="type:missipy.git_exchange.repository.v1",
            description="Configured GitHub repository watched by this component.",
            scope=ComponentPropertyScope.INSTANCE,
            mutability=ComponentPropertyMutability.IMMUTABLE,
            visibility=ComponentPropertyVisibility.INTERNAL,
            inheritance=ComponentPropertyInheritance.NEVER,
            transmission=ComponentPropertyTransmission.LOCAL_ONLY,
            provenance_refs=("source:context.git_exchange_component_0289",),
        ),
        ComponentPropertySpec(
            name="branch",
            type_ref="type:missipy.git_exchange.branch.v1",
            description="Configured branch containing exchange artifacts.",
            scope=ComponentPropertyScope.INSTANCE,
            mutability=ComponentPropertyMutability.IMMUTABLE,
            visibility=ComponentPropertyVisibility.INTERNAL,
            inheritance=ComponentPropertyInheritance.NEVER,
            transmission=ComponentPropertyTransmission.LOCAL_ONLY,
            provenance_refs=("source:context.git_exchange_component_0289",),
        ),
        ComponentPropertySpec(
            name="interval_seconds",
            type_ref="type:missipy.git_exchange.interval_seconds.v1",
            description="Configured cadence for Git artifact polling.",
            scope=ComponentPropertyScope.INSTANCE,
            mutability=ComponentPropertyMutability.IMMUTABLE,
            visibility=ComponentPropertyVisibility.INTERNAL,
            inheritance=ComponentPropertyInheritance.NEVER,
            transmission=ComponentPropertyTransmission.LOCAL_ONLY,
            provenance_refs=("source:context.git_exchange_component_0289",),
        ),
    ),
    capability_refs=(
        "capability:git.artifact.poll",
        "capability:git.server_context.collect.delegate",
        "capability:git.server_context.publish.delegate",
        "capability:git.copilot_orientation.verify",
        "capability:git.copilot_orientation.retrieve",
        "capability:git.copilot_orientation.persist",
        "capability:sdf.poubelle.intake.candidate.publish",
    ),
    communication_profile_refs=("communication:cell.message",),
    lifecycle_profile_ref="lifecycle:cooperative.message-driven",
    provenance_refs=(
        "source:context.git_exchange_component_0289",
        "source:context.git_exchange_server_processor",
        "source:doc.history.code-rules.code_rule",
    ),
)

__all__ = ("GIT_EXCHANGE_COMPONENT_MODEL", "GIT_EXCHANGE_TYPE_GRAPH")
