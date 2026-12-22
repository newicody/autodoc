from __future__ import annotations

import hashlib

import pytest

from context.laboratory_framework_contract_0273 import (
    LABORATORY_VISIT_REQUEST_SCHEMA,
    LaboratoryResourceBudget,
    LaboratoryVisitRequest,
)
from context.love_study_contracts_0287 import (
    LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
    LOVE_RELATIONAL_DYNAMICS_SPECIALIST_REF,
    LOVE_STUDY_REQUEST_SCHEMA,
    LoveStudyRequest,
)
from context.specialist_laboratory_message_v2_0287 import (
    SPECIALIST_ARTIFACT_REFERENCE_SCHEMA,
    SpecialistArtifactReference,
)
from context.specialist_laboratory_request_codec_0289 import (
    SpecialistLaboratoryRequestCodecError,
    laboratory_visit_request_from_mapping,
    love_study_request_from_mapping,
    specialist_task_request_from_mapping,
)
from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_EXECUTION_BINDING_SCHEMA,
    SPECIALIST_TASK_REQUEST_SCHEMA,
    SpecialistTaskExecutionBinding,
    SpecialistTaskRequest,
    build_stable_task_idempotency_key,
)


def _visit() -> LaboratoryVisitRequest:
    return LaboratoryVisitRequest(
        schema=LABORATORY_VISIT_REQUEST_SCHEMA,
        visit_ref="laboratory-visit:codec-test",
        laboratory_ref="laboratory:love-studies-local",
        specialist_ref=LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
        objective_ref="specialist-task:codec-test",
        source_candidate_ref="source-candidate:codec-test",
        context_generation=3,
        input_contract_ref="contract:missipy.love.study_request.v1",
        expected_output_contract_ref=(
            "contract:missipy.love.concept_affect_analysis.v1"
        ),
        resource_budget=LaboratoryResourceBudget(),
        return_route_ref="route:github-issue:42",
        context_refs=("ctx:issue:42",),
        evidence_refs=("ctx:source:42",),
        conversation_ref="laboratory-conversation:codec-test",
    )


def _study() -> LoveStudyRequest:
    return LoveStudyRequest(
        schema=LOVE_STUDY_REQUEST_SCHEMA,
        study_ref="love-study:codec-test",
        source_issue_ref="github-issue:42",
        objective="Analyse les éléments fournis",
        subject_text="Le texte parle de confiance et de dialogue.",
        constraints=("Ne pas inférer les intentions absentes.",),
        success_criteria=("Relier les constats aux éléments.",),
        context_refs=("ctx:issue:42",),
        evidence_refs=("ctx:source:42",),
        requested_specialist_refs=(
            LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
            LOVE_RELATIONAL_DYNAMICS_SPECIALIST_REF,
        ),
    )


def _task() -> SpecialistTaskRequest:
    digest = hashlib.sha256(b"artifact").hexdigest()
    artifact = SpecialistArtifactReference(
        schema=SPECIALIST_ARTIFACT_REFERENCE_SCHEMA,
        artifact_ref="artifact:codec-input",
        artifact_schema="missipy.test.input.v1",
        producer_ref=LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
        producer_visit_ref="laboratory-visit:previous",
        storage_ref="sql:artifact:codec-input",
        content_sha256=digest,
        media_type="application/json",
        byte_count=8,
        evidence_refs=("ctx:source:42",),
        provenance_refs=("laboratory-visit:previous",),
    )
    binding = SpecialistTaskExecutionBinding(
        schema=SPECIALIST_TASK_EXECUTION_BINDING_SCHEMA,
        backend_ref="openvino:genai.local",
        operation="generate",
        runtime_contract_ref="contract:missipy.inference.openvino_runtime.v1",
        model_ref="model:love-analysis",
        tokenizer_ref="tokenizer:love-analysis",
        model_sha256=hashlib.sha256(b"model").hexdigest(),
        device_refs=("device:CPU",),
        parameters={"max_new_tokens": 128},
    )
    task_ref = "specialist-task:codec-test"
    return SpecialistTaskRequest(
        schema=SPECIALIST_TASK_REQUEST_SCHEMA,
        task_ref=task_ref,
        plan_ref="specialist-task-plan:codec-test",
        mission_ref="mission:love-study",
        specialist_ref=LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
        task_type_ref="specialist-task-type:love-concept-analysis",
        capability="love.concept_analysis",
        objective="Analyser les concepts",
        input_contract_ref="contract:missipy.love.study_request.v1",
        expected_output_contract_ref=(
            "contract:missipy.love.concept_affect_analysis.v1"
        ),
        conversation_ref="laboratory-conversation:codec-test",
        return_route_ref="route:github-issue:42",
        constraints=("Rester lié aux preuves.",),
        success_criteria=("Fournir une analyse traçable.",),
        context_refs=("ctx:issue:42",),
        evidence_refs=("ctx:source:42",),
        input_artifact_refs=(artifact,),
        priority=25,
        idempotency_key=build_stable_task_idempotency_key(task_ref),
        execution_binding=binding,
        metadata={"origin": "codec-test"},
    )


def test_laboratory_visit_request_round_trips_through_mapping() -> None:
    request = _visit()

    restored = laboratory_visit_request_from_mapping(request.to_mapping())

    assert restored == request


def test_love_study_request_round_trips_through_mapping() -> None:
    request = _study()

    payload = request.to_mapping()
    subject_text = payload.pop("subject_text")
    restored = love_study_request_from_mapping(
        payload,
        subject_text=subject_text,
    )

    assert restored == request


def test_specialist_task_request_round_trips_nested_contracts() -> None:
    request = _task()

    restored = specialist_task_request_from_mapping(request.to_mapping())

    assert restored == request
    assert restored.input_artifact_refs == request.input_artifact_refs
    assert restored.execution_binding == request.execution_binding


def test_visit_rejects_invalid_resource_budget_schema() -> None:
    payload = _visit().to_mapping()
    payload["resource_budget"]["schema"] = "missipy.invalid.v1"

    with pytest.raises(
        SpecialistLaboratoryRequestCodecError,
        match="unsupported laboratory resource budget schema",
    ):
        laboratory_visit_request_from_mapping(payload)


def test_study_rejects_inline_text_in_json_mapping() -> None:
    payload = _study().to_mapping()

    with pytest.raises(
        SpecialistLaboratoryRequestCodecError,
        match="subject_text must be transported separately",
    ):
        love_study_request_from_mapping(payload, subject_text="ignored")


def test_study_requires_separate_text_content() -> None:
    payload = _study().to_mapping()
    payload.pop("subject_text")

    with pytest.raises(
        SpecialistLaboratoryRequestCodecError,
        match="subject_text must be supplied as a separate string",
    ):
        love_study_request_from_mapping(payload, subject_text=None)


def test_task_rejects_unsupported_nested_execution_binding() -> None:
    payload = _task().to_mapping()
    payload["execution_binding"]["schema"] = "missipy.invalid.v1"

    with pytest.raises(
        SpecialistLaboratoryRequestCodecError,
        match="unsupported specialist execution binding schema",
    ):
        specialist_task_request_from_mapping(payload)
