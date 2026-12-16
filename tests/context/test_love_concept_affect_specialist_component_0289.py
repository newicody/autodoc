from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import replace

import pytest

from context.laboratory_framework_contract_0273 import (
    LABORATORY_RESOURCE_BUDGET_SCHEMA,
    LABORATORY_VISIT_REQUEST_SCHEMA,
    LaboratoryResourceBudget,
    LaboratoryVisitRequest,
)
from context.love_concept_affect_specialist_component_0289 import (
    LOVE_CONCEPT_AFFECT_COMMAND_SCHEMA,
    LOVE_CONCEPT_AFFECT_COMPONENT_REF,
    LOVE_CONCEPT_AFFECT_RESULT_SCHEMA,
    LOVE_SPECIALIST_RESULT_SCHEMA,
    LOVE_STUDY_TEXT_SCHEMA,
    LoveConceptAffectSpecialistComponent,
)
from context.love_study_contracts_0287 import (
    LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
    LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
    LOVE_RELATIONAL_DYNAMICS_SPECIALIST_REF,
    LOVE_STUDIES_LABORATORY_REF,
    LOVE_STUDY_REQUEST_CONTRACT_REF,
    LOVE_STUDY_REQUEST_SCHEMA,
    LoveStudyRequest,
)
from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_REQUEST_SCHEMA,
    SpecialistTaskRequest,
)
from contracts.data_handle import DATA_HANDLE_SCHEMA, DataHandle
from contracts.event import Event, EventType


class _DataBlocks:
    def __init__(self, handle: DataHandle, content: bytes) -> None:
        self._handles = {handle.handle_id: handle}
        self._content = {handle.handle_id: content}
        self.released: list[str] = []

    def read(self, handle_id: str) -> bytes:
        return self._content[handle_id]

    def release(self, handle_id: str) -> None:
        self.released.append(handle_id)
        self._handles.pop(handle_id, None)
        self._content.pop(handle_id, None)

    def create(self, content: bytes, *, content_schema: str, zone: str) -> DataHandle:
        handle = _handle("block:specialist-result", content, content_schema, zone)
        self._handles[handle.handle_id] = handle
        self._content[handle.handle_id] = content
        return handle


def _handle(
    handle_id: str,
    content: bytes,
    content_schema: str,
    zone: str,
) -> DataHandle:
    return DataHandle(
        schema=DATA_HANDLE_SCHEMA,
        handle_id=handle_id,
        storage="memfd",
        uri=f"memfd://{handle_id}",
        content_schema=content_schema,
        size_bytes=len(content),
        hash="sha256:" + hashlib.sha256(content).hexdigest(),
        producer="component-test-specialist",
        zone=zone,
        created_at="2026-12-16T00:00:00Z",
    )


def _inputs() -> tuple[LaboratoryVisitRequest, LoveStudyRequest, SpecialistTaskRequest]:
    study = LoveStudyRequest(
        schema=LOVE_STUDY_REQUEST_SCHEMA,
        study_ref="love-study:component-test",
        source_issue_ref="github-issue:component-test",
        objective="Analyser les concepts exprimés.",
        subject_text="Je ressens de la tendresse et de la confiance.",
        constraints=("Ne pas inférer les intentions absentes.",),
        success_criteria=("Relier les constats au texte.",),
        requested_specialist_refs=(
            LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
            LOVE_RELATIONAL_DYNAMICS_SPECIALIST_REF,
        ),
    )
    task = SpecialistTaskRequest(
        schema=SPECIALIST_TASK_REQUEST_SCHEMA,
        task_ref="specialist-task:component-test",
        plan_ref="specialist-task-plan:component-test",
        mission_ref="mission:component-test",
        specialist_ref=LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
        task_type_ref="specialist-task-type:love-concept-analysis",
        capability="love.concept_analysis",
        objective="Analyser les concepts.",
        input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
        expected_output_contract_ref=LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
        conversation_ref="laboratory-conversation:component-test",
        return_route_ref="route:component-test",
        constraints=("Rester lié aux preuves.",),
        success_criteria=("Retourner une analyse structurée.",),
        idempotency_key="component-test-idempotency-key",
        metadata={"context_revision_ref": "context-revision:love-component-test-r1"},
    )
    visit = LaboratoryVisitRequest(
        schema=LABORATORY_VISIT_REQUEST_SCHEMA,
        visit_ref="laboratory-visit:component-test",
        laboratory_ref=LOVE_STUDIES_LABORATORY_REF,
        specialist_ref=LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
        objective_ref=task.task_ref,
        source_candidate_ref=study.study_ref,
        context_generation=1,
        input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
        expected_output_contract_ref=LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
        resource_budget=LaboratoryResourceBudget(
            schema=LABORATORY_RESOURCE_BUDGET_SCHEMA,
            max_duration_ms=5_000,
            max_output_chars=32_768,
            max_context_refs=8,
            max_evidence_refs=64,
            max_followup_requests=0,
            max_specialist_messages=0,
            max_external_calls=0,
            allow_network=False,
        ),
        return_route_ref=task.return_route_ref,
        conversation_ref=task.conversation_ref,
    )
    return visit, study, task


def test_component_executes_rehydrated_visit_and_returns_result_handle() -> None:
    visit, study, task = _inputs()
    text_bytes = study.subject_text.encode("utf-8")
    input_handle = _handle(
        "block:study-text",
        text_bytes,
        LOVE_STUDY_TEXT_SCHEMA,
        "study-input",
    )
    blocks = _DataBlocks(input_handle, text_bytes)
    component = LoveConceptAffectSpecialistComponent()
    component.bind_data_blocks_access(blocks)
    study_mapping = study.to_mapping()
    subject_text = study_mapping.pop("subject_text")

    response = asyncio.run(
        component.on_cell_message(
            Event(
                type=EventType.CELL_MESSAGE,
                source="component:authorized-dispatcher",
                dest=LOVE_CONCEPT_AFFECT_COMPONENT_REF,
                payload={
                    "kind": "specialist.visit.execute",
                    "schema": LOVE_CONCEPT_AFFECT_COMMAND_SCHEMA,
                    "visit": visit.to_mapping(),
                    "study": study_mapping,
                    "task": task.to_mapping(),
                    "subject_text_handle_id": input_handle.handle_id,
                },
                data_handles=(input_handle,),
            )
        )
    )

    assert response.payload["ok"] is True
    assert response.data_handles[0].content_schema == LOVE_CONCEPT_AFFECT_RESULT_SCHEMA
    result = blocks.read(response.data_handles[0].handle_id)
    decoded = json.loads(result)
    assert decoded["schema"] == LOVE_SPECIALIST_RESULT_SCHEMA
    assert decoded["visit_ref"] == visit.visit_ref
    assert decoded["result"]["machine_result"]["schema"].endswith(
        "love.concept_affect_analysis.v1"
    )
    assert blocks.released == [input_handle.handle_id]
    assert asyncio.run(component.context())["completed_visits"] == 1
    assert subject_text == study.subject_text


def test_component_rejects_inline_study_text_and_releases_input() -> None:
    visit, study, task = _inputs()
    text_bytes = study.subject_text.encode("utf-8")
    input_handle = _handle(
        "block:study-text-invalid",
        text_bytes,
        LOVE_STUDY_TEXT_SCHEMA,
        "study-input",
    )
    blocks = _DataBlocks(input_handle, text_bytes)
    component = LoveConceptAffectSpecialistComponent()
    component.bind_data_blocks_access(blocks)
    study_mapping = study.to_mapping()

    with pytest.raises(ValueError, match="subject_text must be transported separately"):
        asyncio.run(
            component.on_cell_message(
                Event(
                    type=EventType.CELL_MESSAGE,
                    source="component:authorized-dispatcher",
                    dest=LOVE_CONCEPT_AFFECT_COMPONENT_REF,
                    payload={
                        "kind": "specialist.visit.execute",
                        "schema": LOVE_CONCEPT_AFFECT_COMMAND_SCHEMA,
                        "visit": visit.to_mapping(),
                        "study": study_mapping,
                        "task": task.to_mapping(),
                        "subject_text_handle_id": input_handle.handle_id,
                    },
                    data_handles=(input_handle,),
                )
            )
        )
    assert blocks.released == [input_handle.handle_id]



def test_component_rejects_study_text_digest_mismatch_and_releases_input() -> None:
    visit, study, task = _inputs()
    text_bytes = study.subject_text.encode("utf-8")
    valid_handle = _handle(
        "block:study-text-tampered",
        text_bytes,
        LOVE_STUDY_TEXT_SCHEMA,
        "study-input",
    )
    tampered_handle = replace(valid_handle, hash="sha256:" + "0" * 64)
    blocks = _DataBlocks(tampered_handle, text_bytes)
    component = LoveConceptAffectSpecialistComponent()
    component.bind_data_blocks_access(blocks)
    study_mapping = study.to_mapping()
    study_mapping.pop("subject_text")

    with pytest.raises(ValueError, match="digest does not match DataHandle"):
        asyncio.run(
            component.on_cell_message(
                Event(
                    type=EventType.CELL_MESSAGE,
                    source="component:authorized-dispatcher",
                    dest=LOVE_CONCEPT_AFFECT_COMPONENT_REF,
                    payload={
                        "kind": "specialist.visit.execute",
                        "schema": LOVE_CONCEPT_AFFECT_COMMAND_SCHEMA,
                        "visit": visit.to_mapping(),
                        "study": study_mapping,
                        "task": task.to_mapping(),
                        "subject_text_handle_id": tampered_handle.handle_id,
                    },
                    data_handles=(tampered_handle,),
                )
            )
        )
    assert blocks.released == [tampered_handle.handle_id]
