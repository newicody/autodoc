from __future__ import annotations

import pytest

from contracts.laboratory_research_consultation import (
    LaboratoryResearchConsultationContractError,
    LaboratoryResearchConsultationRequest,
    LaboratoryResearchConsultationResult,
    LaboratoryResearchConsultationTask,
)


def _request() -> LaboratoryResearchConsultationRequest:
    return LaboratoryResearchConsultationRequest(
        request_ref="laboratory-consultation-request:test",
        run_ref="sdf-run:test",
        candidate_ref="sdf-candidate:test",
        source_proposal_ref="copilot-proposal:test",
        work_package_ref="research-work-package:test",
        laboratory_ref="laboratory:physics",
        tasks=(
            LaboratoryResearchConsultationTask(
                task_ref="specialist-task:physics",
                capability="physics.classical",
                objective="Étudier le mouvement.",
                constraints=(),
                success_criteria=("Établir les équations.",),
            ),
        ),
    )


def test_laboratory_consultation_request_round_trips_strictly() -> None:
    request = _request()
    assert LaboratoryResearchConsultationRequest.from_mapping(
        request.to_mapping()
    ) == request
    forged = {**request.to_mapping(), "scheduler_command_ref": "command:forged"}
    with pytest.raises(
        LaboratoryResearchConsultationContractError,
        match="unknown or missing fields",
    ):
        LaboratoryResearchConsultationRequest.from_mapping(forged)


def test_laboratory_consultation_result_distinguishes_partial_empty_and_unavailable() -> None:
    request = _request()
    partial = LaboratoryResearchConsultationResult(
        request_ref=request.request_ref,
        run_ref=request.run_ref,
        candidate_ref=request.candidate_ref,
        laboratory_ref=request.laboratory_ref,
        status="partial",
        method_ref="method:catalogue-only",
        recommendation="Catalogue disponible, provider scientifique non configuré.",
        constraints=("reason=research_provider_not_configured",),
        evidence_refs=(),
        scientific_analysis_performed=False,
    )
    assert LaboratoryResearchConsultationResult.from_mapping(
        partial.to_mapping()
    ) == partial

    with pytest.raises(
        LaboratoryResearchConsultationContractError,
        match="empty consultation requires",
    ):
        LaboratoryResearchConsultationResult(
            request_ref=request.request_ref,
            run_ref=request.run_ref,
            candidate_ref=request.candidate_ref,
            laboratory_ref=request.laboratory_ref,
            status="empty",
            method_ref="method:research-provider",
            recommendation="Aucun résultat trouvé.",
            constraints=(),
            evidence_refs=(),
            scientific_analysis_performed=False,
        )

    with pytest.raises(
        LaboratoryResearchConsultationContractError,
        match="unavailable consultation cannot claim",
    ):
        LaboratoryResearchConsultationResult(
            request_ref=request.request_ref,
            run_ref=request.run_ref,
            candidate_ref=request.candidate_ref,
            laboratory_ref=request.laboratory_ref,
            status="unavailable",
            method_ref="method:unavailable",
            recommendation="Indisponible.",
            constraints=(),
            evidence_refs=("artifact:forged-result",),
            scientific_analysis_performed=False,
        )
