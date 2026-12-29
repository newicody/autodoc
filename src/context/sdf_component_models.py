"""Generative model declarations for the SDF specialist and its E5 executor.

Model inheritance is declarative and independent from Python/runtime composition:
the E5 executor specializes the SDF model while remaining a separate Component.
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
    ),
    communication_profile_refs=("communication:cell.message",),
    lifecycle_profile_ref="lifecycle:cooperative.message-driven",
    provenance_refs=(
        "source:context.sdf_research_specialist_component_0301",
        "source:doc.architecture.component_laboratory_specialist_model",
    ),
)

SDF_E5_COMPONENT_MODEL = ComponentModelSpec(
    model_ref="model:missipy.specialist.sdf.e5",
    version=1,
    metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
    purpose=(
        "Dedicated multilingual E5 embedding executor specialized for the "
        "SDF specialist's semantic-memory operations."
    ),
    capability_refs=(
        "capability:inference.embedding",
        "capability:inference.multilingual_e5_small",
        "capability:specialist.sdf.semantic_memory.embedding",
        "capability:specialist.sdf.runtime_identity",
    ),
    communication_profile_refs=("communication:cell.message",),
    lifecycle_profile_ref="lifecycle:cooperative.message-driven",
    provenance_refs=(
        "source:context.specialist_e5_component",
        "source:doc.architecture.component_laboratory_specialist_model",
    ),
    parent_model_ref=SDF_COMPONENT_MODEL.model_ref,
    parent_model_version=SDF_COMPONENT_MODEL.version,
)

__all__ = ("SDF_COMPONENT_MODEL", "SDF_E5_COMPONENT_MODEL")
