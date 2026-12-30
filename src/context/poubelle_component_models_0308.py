"""Generative model and value types for the independent Poubelle component.

Stable construction parameters are represented as immutable instance properties.
GitHub clients, cellular bindings, processors and mutable intake state remain
runtime-owned and are deliberately excluded from the model specification.
"""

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

POUBELLE_TYPE_GRAPH = ComponentTypeGraphSpec(
    graph_ref="type-graph:missipy.poubelle.v1",
    types=(
        ComponentTypeSpec(
            type_ref="type:missipy.github.repository.v1",
            kind=ComponentTypeKind.SCALAR,
            scalar_type=ComponentScalarType.STRING,
            description="Canonical GitHub owner/repository identifier.",
            min_length=3,
            max_length=256,
        ),
        ComponentTypeSpec(
            type_ref="type:missipy.context.revision_ref.v1",
            kind=ComponentTypeKind.SCALAR,
            scalar_type=ComponentScalarType.STRING,
            description="Versioned context revision reference.",
            min_length=1,
            max_length=512,
        ),
        ComponentTypeSpec(
            type_ref="type:missipy.github.project_v2_id.v1",
            kind=ComponentTypeKind.SCALAR,
            scalar_type=ComponentScalarType.STRING,
            description="GitHub ProjectV2 node identifier.",
            min_length=4,
            max_length=128,
        ),
        ComponentTypeSpec(
            type_ref="type:missipy.github.project_v2_status_field_id.v1",
            kind=ComponentTypeKind.SCALAR,
            scalar_type=ComponentScalarType.STRING,
            description="GitHub ProjectV2 Status field node identifier.",
            min_length=7,
            max_length=128,
        ),
        ComponentTypeSpec(
            type_ref="type:missipy.duration.seconds.v1",
            kind=ComponentTypeKind.SCALAR,
            scalar_type=ComponentScalarType.NUMBER,
            description="Positive polling interval expressed in seconds.",
            minimum=0.0,
        ),
        ComponentTypeSpec(
            type_ref="type:missipy.null.v1",
            kind=ComponentTypeKind.SCALAR,
            scalar_type=ComponentScalarType.NULL,
            description="Explicit absence of an optional ProjectV2 identifier.",
        ),
        ComponentTypeSpec(
            type_ref="type:missipy.github.optional_project_v2_id.v1",
            kind=ComponentTypeKind.UNION,
            description="ProjectV2 identifier or explicit absence.",
            member_type_refs=(
                "type:missipy.github.project_v2_id.v1",
                "type:missipy.null.v1",
            ),
        ),
        ComponentTypeSpec(
            type_ref="type:missipy.github.optional_project_v2_status_field_id.v1",
            kind=ComponentTypeKind.UNION,
            description="ProjectV2 Status field identifier or explicit absence.",
            member_type_refs=(
                "type:missipy.github.project_v2_status_field_id.v1",
                "type:missipy.null.v1",
            ),
        ),
    ),
)

POUBELLE_COMPONENT_MODEL = ComponentModelSpec(
    model_ref="model:missipy.integration.poubelle",
    version=1,
    metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
    purpose=(
        "Independent GitHub Issue intake component verifying Issue lineage, "
        "persisting proposal revisions and reconciling ProjectV2 status."
    ),
    type_graph_ref=POUBELLE_TYPE_GRAPH.graph_ref,
    properties=(
        ComponentPropertySpec(
            name="repository",
            type_ref="type:missipy.github.repository.v1",
            description="Configured GitHub owner/repository for this intake component.",
            scope=ComponentPropertyScope.INSTANCE,
            mutability=ComponentPropertyMutability.IMMUTABLE,
            visibility=ComponentPropertyVisibility.INTERNAL,
            inheritance=ComponentPropertyInheritance.NEVER,
            transmission=ComponentPropertyTransmission.LOCAL_ONLY,
            provenance_refs=("source:context.poubelle_component_0308",),
        ),
        ComponentPropertySpec(
            name="base_revision_ref",
            type_ref="type:missipy.context.revision_ref.v1",
            description="Base context revision used to anchor new intake snapshots.",
            scope=ComponentPropertyScope.INSTANCE,
            mutability=ComponentPropertyMutability.IMMUTABLE,
            visibility=ComponentPropertyVisibility.INTERNAL,
            inheritance=ComponentPropertyInheritance.NEVER,
            transmission=ComponentPropertyTransmission.LOCAL_ONLY,
            provenance_refs=("source:context.poubelle_component_0308",),
        ),
        ComponentPropertySpec(
            name="project_v2_id",
            type_ref="type:missipy.github.optional_project_v2_id.v1",
            description="Optional GitHub ProjectV2 used for status reconciliation.",
            scope=ComponentPropertyScope.INSTANCE,
            mutability=ComponentPropertyMutability.IMMUTABLE,
            visibility=ComponentPropertyVisibility.INTERNAL,
            inheritance=ComponentPropertyInheritance.NEVER,
            transmission=ComponentPropertyTransmission.LOCAL_ONLY,
            provenance_refs=("source:context.poubelle_component_0308",),
        ),
        ComponentPropertySpec(
            name="project_v2_status_field_id",
            type_ref="type:missipy.github.optional_project_v2_status_field_id.v1",
            description="Optional ProjectV2 Status field paired with project_v2_id.",
            scope=ComponentPropertyScope.INSTANCE,
            mutability=ComponentPropertyMutability.IMMUTABLE,
            visibility=ComponentPropertyVisibility.INTERNAL,
            inheritance=ComponentPropertyInheritance.NEVER,
            transmission=ComponentPropertyTransmission.LOCAL_ONLY,
            provenance_refs=("source:context.poubelle_component_0308",),
        ),
        ComponentPropertySpec(
            name="interval_seconds",
            type_ref="type:missipy.duration.seconds.v1",
            description="Configured interval for ProjectV2 reconciliation.",
            scope=ComponentPropertyScope.INSTANCE,
            mutability=ComponentPropertyMutability.IMMUTABLE,
            visibility=ComponentPropertyVisibility.INTERNAL,
            inheritance=ComponentPropertyInheritance.NEVER,
            transmission=ComponentPropertyTransmission.LOCAL_ONLY,
            provenance_refs=("source:context.poubelle_component_0308",),
        ),
    ),
    capability_refs=(
        "capability:github.issue.intake",
        "capability:github.issue.lineage.verify",
        "capability:github.issue.read",
        "capability:github.intake.persist",
        "capability:github.project_v2.status.reconcile",
    ),
    communication_profile_refs=("communication:cell.message",),
    lifecycle_profile_ref="lifecycle:cooperative.message-driven",
    provenance_refs=(
        "source:context.poubelle_component_0308",
        "source:context.poubelle_intake_processor_0308",
        "source:doc.history.code-rules.code_rule",
    ),
)

__all__ = ("POUBELLE_COMPONENT_MODEL", "POUBELLE_TYPE_GRAPH")
