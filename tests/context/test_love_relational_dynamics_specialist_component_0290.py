from __future__ import annotations

import asyncio
import json

import pytest

from context.autonomous_scheduler_openrc_service_0289 import (
    AutonomousSchedulerOpenRcService,
    build_autonomous_scheduler,
)
from context.laboratory_framework_contract_0273 import (
    LABORATORY_RESOURCE_BUDGET_SCHEMA,
    LABORATORY_VISIT_REQUEST_SCHEMA,
    LaboratoryResourceBudget,
    LaboratoryVisitRequest,
)
from context.love_concept_affect_specialist_component_0289 import (
    LOVE_CONCEPT_AFFECT_COMMAND_SCHEMA,
    LOVE_CONCEPT_AFFECT_COMPONENT_REF,
    LOVE_SPECIALIST_RESULT_SCHEMA,
    LOVE_STUDY_TEXT_SCHEMA,
)
from context.love_relational_dynamics_specialist_component_0290 import (
    LOVE_RELATIONAL_DYNAMICS_COMMAND_SCHEMA,
    LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF,
    LOVE_RELATIONAL_DYNAMICS_INPUT_DATA_SCHEMA,
    LOVE_RELATIONAL_DYNAMICS_INPUT_SCHEMA,
    LOVE_RELATIONAL_DYNAMICS_OUTPUT_SCHEMA,
    LoveRelationalDynamicsSpecialistComponent,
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
from context.native_love_laboratory_second_specialist_0287 import (
    prepare_second_specialist_collaboration,
)
from context.specialist_laboratory_request_codec_0289 import (
    laboratory_visit_result_from_mapping,
)
from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_REQUEST_SCHEMA,
    SpecialistTaskRequest,
)
from contracts.event import Event, EventType


def _first_visit() -> tuple[
    LaboratoryVisitRequest,
    LoveStudyRequest,
    SpecialistTaskRequest,
]:
    study = LoveStudyRequest(
        schema=LOVE_STUDY_REQUEST_SCHEMA,
        study_ref="love-study:two-specialist-component-test",
        source_issue_ref="github-issue:two-specialist-component-test",
        objective="Analyser les concepts exprimés et les dynamiques relationnelles.",
        subject_text=(
            "Je me sens proche de cette personne, mais j'ai aussi peur de "
            "perdre mon autonomie. J'aimerais en parler ouvertement."
        ),
        constraints=("Ne pas inférer les intentions d'une personne absente.",),
        success_criteria=("Relier les constats au texte fourni.",),
        requested_specialist_refs=(
            LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
            LOVE_RELATIONAL_DYNAMICS_SPECIALIST_REF,
        ),
    )
    task = SpecialistTaskRequest(
        schema=SPECIALIST_TASK_REQUEST_SCHEMA,
        task_ref="specialist-task:two-specialist-first",
        plan_ref="specialist-task-plan:two-specialist-first",
        mission_ref="mission:two-specialist-first",
        specialist_ref=LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
        task_type_ref="specialist-task-type:love-concept-analysis",
        capability="love.concept_analysis",
        objective="Produire la première analyse conceptuelle.",
        input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
        expected_output_contract_ref=LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
        conversation_ref="laboratory-conversation:two-specialist-test",
        return_route_ref="route:two-specialist-test",
        constraints=("Conserver les preuves.",),
        success_criteria=("Produire une analyse structurée.",),
        idempotency_key="two-specialist-first-component-test-key",
        metadata={"context_revision_ref": "context-revision:two-specialist-test-r1"},
    )
    visit = LaboratoryVisitRequest(
        schema=LABORATORY_VISIT_REQUEST_SCHEMA,
        visit_ref="laboratory-visit:two-specialist-first",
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


def _admission_metadata(
    visit: LaboratoryVisitRequest,
    task: SpecialistTaskRequest,
    suffix: str,
) -> dict[str, object]:
    return {
        "scheduler_admission_status": "admitted",
        "scheduler_admission_ref": f"scheduler-reservation:{suffix}",
        "scheduler_task_ref": f"scheduler-task:{suffix}",
        "specialist_task_ref": task.task_ref,
        "laboratory_visit_ref": visit.visit_ref,
    }


@pytest.mark.asyncio
async def test_scheduler_executes_both_love_specialists_as_cellular_components():
    first_visit, study, first_task = _first_visit()
    scheduler = build_autonomous_scheduler()
    first_component = scheduler.registry.get(LOVE_CONCEPT_AFFECT_COMPONENT_REF)
    second_component = scheduler.registry.get(LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF)
    assert first_component is not None
    assert second_component is not None

    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    service_task = asyncio.create_task(service.run(stop_event))
    try:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 10.0
        while loop.time() < deadline:
            states = [proxy.state.name for proxy in scheduler.registry.all().values()]
            if states and all(state == "RUNNING" for state in states):
                break
            await asyncio.sleep(0.01)
        assert first_component.state.name == "RUNNING"
        assert second_component.state.name == "RUNNING"

        study_mapping = study.to_mapping()
        study_mapping.pop("subject_text")
        first_response = await scheduler.request_cell(
            LOVE_CONCEPT_AFFECT_COMPONENT_REF,
            {
                "kind": "specialist.visit.execute",
                "schema": LOVE_CONCEPT_AFFECT_COMMAND_SCHEMA,
                "visit": first_visit.to_mapping(),
                "study": study_mapping,
                "task": first_task.to_mapping(),
                "subject_text_handle_id": "block:two-specialist-study-text",
            },
            timeout=5.0,
            metadata=_admission_metadata(first_visit, first_task, "first"),
            data_payload=study.subject_text.encode("utf-8"),
            data_handle_id="block:two-specialist-study-text",
            data_content_schema=LOVE_STUDY_TEXT_SCHEMA,
            data_zone="specialist-input",
        )
        assert first_response["ok"] is True
        assert first_response["result"]["schema"] == LOVE_SPECIALIST_RESULT_SCHEMA
        first_result = laboratory_visit_result_from_mapping(
            first_response["result"]["result"]
        )

        continuation = prepare_second_specialist_collaboration(
            first_visit=first_visit,
            first_result=first_result,
            second_task_ref="specialist-task:two-specialist-second",
            second_visit_ref="laboratory-visit:two-specialist-second",
        )
        relational_input = json.dumps(
            {
                "schema": LOVE_RELATIONAL_DYNAMICS_INPUT_SCHEMA,
                "subject_text": study.subject_text,
                "first_visit_result": first_result.to_mapping(),
            },
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")

        second_response = await scheduler.request_cell(
            LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF,
            {
                "kind": "specialist.visit.execute",
                "schema": LOVE_RELATIONAL_DYNAMICS_COMMAND_SCHEMA,
                "visit": continuation.second_visit.to_mapping(),
                "study": study_mapping,
                "task": continuation.second_task.to_mapping(),
                "input_data_handle_id": "block:two-specialist-relational-input",
            },
            timeout=5.0,
            metadata=_admission_metadata(
                continuation.second_visit,
                continuation.second_task,
                "second",
            ),
            data_payload=relational_input,
            data_handle_id="block:two-specialist-relational-input",
            data_content_schema=LOVE_RELATIONAL_DYNAMICS_INPUT_DATA_SCHEMA,
            data_zone="specialist-input",
        )

        assert second_response["ok"] is True
        assert second_response["visit_ref"] == continuation.second_visit.visit_ref
        assert (
            second_response["result"]["schema"]
            == LOVE_RELATIONAL_DYNAMICS_OUTPUT_SCHEMA
        )
        assert second_response["result"]["source_analysis_ref"] == (
            continuation.first_analysis.analysis_ref
        )
        assert second_response["result"]["source_artifact_ref"] == (
            continuation.first_artifact.artifact_ref
        )
        assert second_response["result"]["result"]["schema"].endswith(
            "love.relational_dynamics_analysis.v1"
        )
        assert (
            second_response["result"]["result"]["parent_visit_ref"]
            == first_visit.visit_ref
        )
        assert second_response["result"]["durable_write_performed"] is False
        assert second_response["result"]["admission_granted"] is False
        assert second_response["result"]["global_synthesis_created"] is False
        assert (await first_component.context())["completed_visits"] == 1
        assert (await second_component.context())["completed_visits"] == 1
    finally:
        stop_event.set()
        await asyncio.wait_for(service_task, timeout=5)


@pytest.mark.asyncio
async def test_second_specialist_rejects_non_scheduler_sender():
    component = LoveRelationalDynamicsSpecialistComponent()
    component.bind_data_blocks_access(object())
    with pytest.raises(PermissionError, match="canonical Scheduler"):
        await component.on_cell_message(
            Event(
                type=EventType.CELL_MESSAGE,
                source="component:untrusted-caller",
                dest=LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF,
                payload={},
            )
        )
