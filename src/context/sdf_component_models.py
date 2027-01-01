"""Generative model declaration for the standard specialist-owned E5 component.

SDF and Poubelle models are compiled from config/components.ini and bound to
their existing implementations by ComponentMeta at the Scheduler B boundary.
The E5 model remains its own independent standard Component model.
"""

from __future__ import annotations

from contracts.component_meta import COMPONENT_META_ROOT_SPEC
from contracts.component_model import ComponentModelSpec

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

__all__ = ("SPECIALIST_E5_COMPONENT_MODEL",)
