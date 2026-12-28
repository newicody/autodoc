"""Versioned contracts for the independent Poubelle GitHub-intake component."""

POUBELLE_COMPONENT_REF = "component:poubelle"
SDF_RESEARCH_SPECIALIST_COMPONENT_REF = "component:sdf-research-specialist"
GIT_EXCHANGE_COMPONENT_REF = "component:git-exchange"

SDF_POUBELLE_CANDIDATE_KIND = "sdf.poubelle.intake.candidate"
SDF_POUBELLE_CANDIDATE_SCHEMA = "missipy.sdf.poubelle_intake_candidate.v1"

POUBELLE_INTAKE_REQUEST_KIND = "poubelle.intake.prepare"
POUBELLE_INTAKE_REQUEST_SCHEMA = "missipy.poubelle.intake_request.v1"
POUBELLE_INTAKE_RESULT_KIND = "poubelle.intake.prepare.result"
POUBELLE_INTAKE_RESULT_SCHEMA = "missipy.poubelle.intake_result.v1"
POUBELLE_INTAKE_PARAMETERS_SCHEMA = "missipy.poubelle.intake_parameters.v1"

POUBELLE_INTAKE_REQUEST_TIMEOUT_SECONDS = 300.0

__all__ = (
    "GIT_EXCHANGE_COMPONENT_REF",
    "POUBELLE_COMPONENT_REF",
    "POUBELLE_INTAKE_PARAMETERS_SCHEMA",
    "POUBELLE_INTAKE_REQUEST_KIND",
    "POUBELLE_INTAKE_REQUEST_SCHEMA",
    "POUBELLE_INTAKE_REQUEST_TIMEOUT_SECONDS",
    "POUBELLE_INTAKE_RESULT_KIND",
    "POUBELLE_INTAKE_RESULT_SCHEMA",
    "SDF_POUBELLE_CANDIDATE_KIND",
    "SDF_POUBELLE_CANDIDATE_SCHEMA",
    "SDF_RESEARCH_SPECIALIST_COMPONENT_REF",
)
