"""Generative model for the independent Poubelle intake component.

The model declares the component's stable capabilities and cellular lifecycle.
Instance configuration, GitHub clients, cell bindings and intake state remain
owned by the runtime instance and are deliberately absent from this model.
"""

from __future__ import annotations

from contracts.component_meta import COMPONENT_META_ROOT_SPEC
from contracts.component_model import ComponentModelSpec

POUBELLE_COMPONENT_MODEL = ComponentModelSpec(
    model_ref="model:missipy.integration.poubelle",
    version=1,
    metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
    purpose=(
        "Independent GitHub Issue intake component verifying Issue lineage, "
        "persisting proposal revisions and reconciling ProjectV2 status."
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

__all__ = ("POUBELLE_COMPONENT_MODEL",)
