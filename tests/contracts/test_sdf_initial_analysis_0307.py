from __future__ import annotations

import pytest

from contracts.sdf_initial_analysis_0307 import (
    SDF_INITIAL_ANALYSIS_SCHEMA,
    SDFInitialAnalysisContractError,
    sdf_initial_analysis_from_json,
    sdf_initial_analysis_from_mapping,
)


def _mapping() -> dict[str, object]:
    return {
        "schema": SDF_INITIAL_ANALYSIS_SCHEMA,
        "understanding": "Étudier la stabilité du matériau.",
        "orientation_assessment": "L'orientation Copilot est une piste consultative.",
        "research_axes": [
            {
                "title": "Modélisation thermique",
                "objective": "Établir un modèle des transferts thermiques.",
                "rationale": "L'objectif humain porte sur la stabilité thermique.",
            }
        ],
        "assumptions": ["Les propriétés du matériau restent à confirmer."],
        "unknowns": ["La plage de température d'utilisation."],
        "questions": ["Quelles mesures sont déjà disponibles ?"],
        "next_steps": ["Identifier les données expérimentales nécessaires."],
        "resource_needs": ["Un outil de simulation thermique à vérifier."],
    }


def test_initial_analysis_contract_accepts_a_strict_json_proposal() -> None:
    analysis = sdf_initial_analysis_from_mapping(_mapping())

    assert analysis.understanding == "Étudier la stabilité du matériau."
    assert analysis.research_axes[0].title == "Modélisation thermique"
    assert analysis.to_mapping() == _mapping()


def test_initial_analysis_contract_rejects_unknown_fields() -> None:
    forged = {**_mapping(), "scheduler_admission_granted": True}

    with pytest.raises(SDFInitialAnalysisContractError, match="unknown fields"):
        sdf_initial_analysis_from_mapping(forged)


def test_initial_analysis_contract_requires_a_research_axis_and_next_step() -> None:
    payload = _mapping()
    payload["research_axes"] = []
    with pytest.raises(SDFInitialAnalysisContractError, match="research_axes"):
        sdf_initial_analysis_from_mapping(payload)

    payload = _mapping()
    payload["next_steps"] = []
    with pytest.raises(SDFInitialAnalysisContractError, match="next_steps"):
        sdf_initial_analysis_from_mapping(payload)


def test_initial_analysis_json_parser_rejects_markdown_and_invalid_json() -> None:
    with pytest.raises(SDFInitialAnalysisContractError, match="JSON object"):
        sdf_initial_analysis_from_json("```json\n{}\n```")

    with pytest.raises(SDFInitialAnalysisContractError, match="JSON object"):
        sdf_initial_analysis_from_json("not-json")
