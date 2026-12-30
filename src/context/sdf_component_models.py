"""Generative models for the SDF specialist and standard specialist-owned E5.

The standard E5 model is independent of every specialist model. Each specialist
that uses E5 receives a dedicated Component instance through stable configuration.
"""

from __future__ import annotations

from contracts.component_meta import COMPONENT_META_ROOT_SPEC
from contracts.component_model import ComponentModelSpec

SDF_COMPONENT_MODEL = ComponentModelSpec(
    model_ref="model:missipy.specialist.sdf",
    version=1,
    metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
    purpose=(
        "Research specialist coordinating intake, scientific preparation, "
        "cellular executors and specialist-owned memory."
    ),
    capability_refs=(
        "capability:specialist.research",
        "capability:specialist.multitask_execution",
        "capability:specialist.cellular_executor_access",
        "capability:specialist.research.initial_analysis",
    ),
    communication_profile_refs=("communication:cell.message",),
    lifecycle_profile_ref="lifecycle:cooperative.message-driven",
    provenance_refs=(
        "source:context.sdf_research_specialist_component_0301",
        "source:doc.architecture.component_laboratory_specialist_model",
    ),
)

SPECIALIST_E5_COMPONENT_MODEL = ComponentModelSpec(
    model_ref="model:missipy.executor.specialist-e5",
    version=1,
    metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
    purpose=(
        "Dedicated multilingual E5 embedding executor assigned to one specialist "
        "through stable instance configuration."
    ),
    capability_refs=(
        "capability:inference.embedding",
        "capability:inference.multilingual_e5_small",
        "capability:specialist.semantic_memory.embedding",
        "capability:specialist.runtime_identity",
    ),
    communication_profile_refs=("communication:cell.message",),
    lifecycle_profile_ref="lifecycle:cooperative.message-driven",
    provenance_refs=(
        "source:context.specialist_e5_component",
        "source:doc.architecture.component_laboratory_specialist_model",
    ),
)

__all__ = ("SDF_COMPONENT_MODEL", "SPECIALIST_E5_COMPONENT_MODEL")
