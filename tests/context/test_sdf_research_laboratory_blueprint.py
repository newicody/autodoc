from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

from context.autonomous_scheduler_openrc_service_0289 import (
    build_specialist_gare_descriptors,
)
from context.laboratory_framework_contract_0273 import (
    LABORATORY_VISIT_RESULT_SCHEMA,
)
from context.love_concept_affect_specialist_component_0289 import (
    LOVE_CONCEPT_AFFECT_COMPONENT_REF,
)
from context.love_relational_dynamics_specialist_component_0290 import (
    LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF,
)
from context.love_study_contracts_0287 import (
    LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
    LOVE_RELATIONAL_DYNAMICS_ANALYSIS_CONTRACT_REF,
    LOVE_STUDY_REQUEST_CONTRACT_REF,
)
from context.sdf_laboratory_catalog_0303 import (
    SDF_LABORATORY_COMPONENT_REFS,
    build_sdf_laboratory_catalog_snapshot,
)
from context.sdf_research_laboratory_blueprint import (
    build_sdf_owned_executor_catalog_snapshot,
    build_sdf_research_laboratory_blueprint_snapshot,
)
from context.sdf_research_specialist_component_0301 import (
    SDFResearchSpecialistComponent,
)
from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_DEPENDENCY_SCHEMA,
    SPECIALIST_TASK_PLAN_SCHEMA,
    SPECIALIST_TASK_REQUEST_SCHEMA,
    SpecialistTaskDependency,
    SpecialistTaskPlan,
    SpecialistTaskRequest,
    build_stable_task_idempotency_key,
)
from contracts.event import Event, EventType
from contracts.sdf_intake_invocation_0301 import (
    SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
)
from contracts.sdf_specialist import SDF_CANDIDATE_SCHEMA, SDFPlanCandidate

SDF_COMPONENT_REF = SDF_RESEARCH_SPECIALIST_COMPONENT_REF
SDF_SPECIALIST_REF = "specialist:sdf"
INVOCATION_REF = "sdf-intake-invocation:blueprint-test"
WORK_PACKAGE_REF = "research-work-package:blueprint-test"
PROPOSAL_REF = "copilot-proposal:blueprint-test"
STAMP = "2026-12-21T12:00:00Z"
LOVE_LABORATORY_REF = "laboratory:love-studies-local"
CONCEPT_CAPABILITIES = (
    "love.evidence_extraction",
    "love.concept_analysis",
    "love.affect_mapping",
    "analysis.local_synthesis",
)
RELATIONAL_CAPABILITIES = (
    "love.relational_dynamics",
    "love.source_analysis_validation",
)
OWNED_COMPONENT_REFS = (
    LOVE_CONCEPT_AFFECT_COMPONENT_REF,
    LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF,
)


def _laboratory_context(
    component_ref: str,
    *,
    capabilities: tuple[str, ...],
) -> dict[str, object]:
    laboratory_id = component_ref.removeprefix("component:laboratory-")
    return {
        "schema": "missipy.configured_laboratory_context.v1",
        "component_ref": component_ref,
        "laboratory_ref": f"laboratory:{laboratory_id}",
        "display_name": laboratory_id.replace("-", " ").title(),
        "domain": laboratory_id,
        "role": "configured laboratory catalogue",
        "enabled": True,
        "availability": "declared",
        "capabilities": list(capabilities),
        "software": [],
        "software_probe_count": 0,
        "software_available_count": 0,
        "load": {
            "status": "not_connected",
            "active_visits": None,
            "queued_visits": None,
            "reason": "provider is not connected",
        },
        "config_digest": "a" * 64,
        "observed_at": STAMP,
        "config_error": None,
        "execution_backend": "not_configured",
        "execution_authority": "scheduler",
    }


def _laboratory_catalog(
    *,
    matching_capability: str | None = None,
    matching_lab_id: str = "mathematics",
    failed_component_ref: str | None = None,
):
    responses: dict[str, Event] = {}
    for component_ref in SDF_LABORATORY_COMPONENT_REFS:
        laboratory_id = component_ref.removeprefix("component:laboratory-")
        capabilities = (
            (matching_capability,)
            if laboratory_id == matching_lab_id and matching_capability is not None
            else (f"declared.{laboratory_id}",)
        )
        responses[component_ref] = Event(
            EventType.CELL_MESSAGE,
            source=component_ref,
            dest=SDF_COMPONENT_REF,
            payload={
                "ok": True,
                "context": _laboratory_context(
                    component_ref,
                    capabilities=capabilities,
                ),
            },
        )
    if failed_component_ref is not None:
        responses.pop(failed_component_ref)
    return build_sdf_laboratory_catalog_snapshot(
        INVOCATION_REF,
        responses,
        captured_at=STAMP,
        sdf_component_ref=SDF_COMPONENT_REF,
    )


def _owned_response(
    component_ref: str,
    *,
    capabilities: tuple[str, ...],
    owner_ref: str = SDF_SPECIALIST_REF,
    laboratory_ref: str = LOVE_LABORATORY_REF,
    provider_ref: str | None = None,
) -> Event:
    component = {
        "component_ref": component_ref,
        "capability_owner_ref": owner_ref,
        "execution_laboratory_ref": laboratory_ref,
        "capabilities": list(capabilities),
        "backend": "stdlib_lexical_v1",
        "admission_authority": "scheduler",
    }
    if provider_ref is not None:
        component["provider_ref"] = provider_ref
    return Event(
        EventType.CELL_MESSAGE,
        source=component_ref,
        dest=SDF_COMPONENT_REF,
        payload={
            "ok": True,
            "context": {
                "proxy_state": "RUNNING",
                "component": component,
            },
        },
    )


def _owned_catalog(
    *,
    bad_owner_ref: str | None = None,
    missing_component_ref: str | None = None,
    omitted_concept_capability: str | None = None,
):
    responses: dict[str, object] = {
        LOVE_CONCEPT_AFFECT_COMPONENT_REF: _owned_response(
            LOVE_CONCEPT_AFFECT_COMPONENT_REF,
            capabilities=tuple(
                item
                for item in CONCEPT_CAPABILITIES
                if item != omitted_concept_capability
            ),
            owner_ref=(
                "specialist:other"
                if bad_owner_ref == LOVE_CONCEPT_AFFECT_COMPONENT_REF
                else SDF_SPECIALIST_REF
            ),
        ),
        LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF: _owned_response(
            LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF,
            capabilities=RELATIONAL_CAPABILITIES,
            provider_ref="provider:love-native-collaborative-v1",
        ),
    }
    if missing_component_ref is not None:
        responses[missing_component_ref] = TimeoutError("component context timed out")
    return build_sdf_owned_executor_catalog_snapshot(
        INVOCATION_REF,
        responses,
        expected_component_refs=OWNED_COMPONENT_REFS,
        captured_at=STAMP,
        sdf_component_ref=SDF_COMPONENT_REF,
        specialist_ref=SDF_SPECIALIST_REF,
    )


def _task(
    *,
    suffix: str,
    capability: str,
    input_contract_ref: str,
    output_contract_ref: str,
    task_type_ref: str = "specialist-task-type:blueprint-task",
) -> SpecialistTaskRequest:
    plan_ref = "specialist-task-plan:blueprint"
    task_ref = f"specialist-task:{suffix}"
    return SpecialistTaskRequest(
        schema=SPECIALIST_TASK_REQUEST_SCHEMA,
        task_ref=task_ref,
        plan_ref=plan_ref,
        mission_ref="mission:blueprint",
        specialist_ref=SDF_SPECIALIST_REF,
        task_type_ref=task_type_ref,
        capability=capability,
        objective=f"Investigate {capability}",
        input_contract_ref=input_contract_ref,
        expected_output_contract_ref=output_contract_ref,
        conversation_ref=f"laboratory-conversation:{suffix}",
        return_route_ref="route:research-return",
        constraints=("Preserve source provenance",),
        success_criteria=("Return a typed result",),
        context_refs=("ctx:research:source",),
        evidence_refs=("artifact:research:source",),
        idempotency_key=build_stable_task_idempotency_key(plan_ref, task_ref),
    )


def _candidate(
    *tasks: SpecialistTaskRequest,
    dependencies: tuple[SpecialistTaskDependency, ...] = (),
) -> SDFPlanCandidate:
    if not tasks:
        raise AssertionError("candidate test requires at least one task")
    plan = SpecialistTaskPlan(
        schema=SPECIALIST_TASK_PLAN_SCHEMA,
        plan_ref=tasks[0].plan_ref,
        mission_ref=tasks[0].mission_ref,
        specialist_ref=tasks[0].specialist_ref,
        tasks=tuple(tasks),
        dependencies=dependencies,
        requested_parallelism=1,
    )
    return SDFPlanCandidate(
        schema=SDF_CANDIDATE_SCHEMA,
        candidate_ref="sdf-candidate:blueprint-test",
        source_proposal_ref=PROPOSAL_REF,
        work_package_ref=WORK_PACKAGE_REF,
        created_at=STAMP,
        depth=0,
        plans=(plan,),
        rationale="A test candidate with an immutable intake task.",
        context_refs=("ctx:research:root",),
        evidence_refs=("artifact:research:root",),
    )


def _blueprint(
    *,
    task: SpecialistTaskRequest,
    laboratory_catalog=None,
    owned_executor_catalog=None,
):
    return build_sdf_research_laboratory_blueprint_snapshot(
        invocation_ref=INVOCATION_REF,
        candidate=_candidate(task),
        laboratory_catalog=laboratory_catalog or _laboratory_catalog(),
        owned_executor_catalog=owned_executor_catalog or _owned_catalog(),
        specialist_descriptor=build_specialist_gare_descriptors()[
            SDF_COMPONENT_REF
        ],
        captured_at=STAMP,
        sdf_component_ref=SDF_COMPONENT_REF,
        specialist_ref=SDF_SPECIALIST_REF,
    )


class _DataBlocks:
    def __init__(self) -> None:
        self.released: list[str] = []

    @staticmethod
    def create(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("E5 embedding is not part of executor discovery")

    @staticmethod
    def read(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("E5 embedding is not part of executor discovery")

    @staticmethod
    def iter_chunks(handle_id: str):
        raise KeyError(handle_id)

    def release(self, handle_id: str) -> None:
        self.released.append(handle_id)


class _OwnedExecutorCellAccess:
    def __init__(self) -> None:
        self.data_blocks = _DataBlocks()
        self.requests: list[tuple[str, dict[str, object], dict[str, object]]] = []

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
        data_handles: tuple[Any, ...] = (),
    ) -> Event:
        del timeout, data_handles
        self.requests.append(
            (destination, dict(payload), dict(metadata or {}))
        )
        context = (
            _owned_response(
                destination,
                capabilities=CONCEPT_CAPABILITIES,
            ).payload["context"]
            if destination == LOVE_CONCEPT_AFFECT_COMPONENT_REF
            else _owned_response(
                destination,
                capabilities=RELATIONAL_CAPABILITIES,
                provider_ref="provider:love-native-collaborative-v1",
            ).payload["context"]
        )
        return Event(
            EventType.CELL_MESSAGE,
            source=destination,
            dest=SDF_COMPONENT_REF,
            payload={"ok": True, "context": context},
        )


def test_sdf_reads_independent_executor_contexts_through_component_cell_access() -> None:
    component = SDFResearchSpecialistComponent()
    access = _OwnedExecutorCellAccess()
    component.bind_cell_access(access)

    snapshot = asyncio.run(
        component.discover_executor_catalog(
            invocation_ref=INVOCATION_REF,
            captured_at=STAMP,
        )
    )

    assert snapshot.complete is True
    assert tuple(item.component_ref for item in snapshot.entries) == OWNED_COMPONENT_REFS
    assert tuple(item[0] for item in access.requests) == OWNED_COMPONENT_REFS
    assert all(
        payload == {"kind": "component.context.request"}
        for _, payload, _ in access.requests
    )
    assert all(
        metadata["request_purpose"] == "sdf_executor_context_discovery"
        and metadata["sdf_invocation_ref"] == INVOCATION_REF
        for _, _, metadata in access.requests
    )


def test_owned_executor_catalog_rejects_another_specialist_owner() -> None:
    snapshot = _owned_catalog(
        bad_owner_ref=LOVE_CONCEPT_AFFECT_COMPONENT_REF,
    )

    assert snapshot.complete is False
    assert snapshot.failed_component_refs == (
        LOVE_CONCEPT_AFFECT_COMPONENT_REF,
    )
    assert tuple(item.component_ref for item in snapshot.entries) == (
        LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF,
    )


def test_love_blueprint_uses_exact_live_gare_capability_and_group_contracts() -> None:
    task = _task(
        suffix="love-concept",
        capability="love.concept_analysis",
        input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
        output_contract_ref=LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
    )

    snapshot = _blueprint(task=task)
    plan = snapshot.plans[0]
    task_blueprint = plan.task_blueprints[0]

    assert plan.laboratory_ref == LOVE_LABORATORY_REF
    assert task_blueprint.laboratory_ref == LOVE_LABORATORY_REF
    assert (
        task_blueprint.executor_component_ref
        == LOVE_CONCEPT_AFFECT_COMPONENT_REF
    )
    assert task_blueprint.provider_ref is None
    assert task_blueprint.backend == "stdlib_lexical_v1"
    assert task_blueprint.contract_status == "declared_by_executor_group"
    assert task_blueprint.task.constraints == ("Preserve source provenance",)
    assert task_blueprint.task.success_criteria == ("Return a typed result",)
    assert task_blueprint.task.context_refs == ("ctx:research:source",)
    assert task_blueprint.task.evidence_refs == ("artifact:research:source",)
    assert task_blueprint.task.idempotency_key == task.idempotency_key
    assert task_blueprint.handler_catalog_binding_status == "unresolved"
    assert task_blueprint.resource_profile_status == "unresolved"
    assert task_blueprint.execution_eligibility == "not_proven"
    assert "scheduler_handler_catalog_mapping_unresolved" in task_blueprint.blockers
    assert "provider_execution_not_proven" in task_blueprint.blockers
    assert plan.status == "blocked"
    assert plan.to_mapping()["scheduler_binding_created"] is False
    assert snapshot.to_mapping()["scheduler_graph_created"] is False


def test_generic_laboratory_capability_is_only_a_candidate_without_provider_or_io() -> None:
    task = _task(
        suffix="math-numeric",
        capability="mathematics.numeric",
        input_contract_ref="contract:research.input.v1",
        output_contract_ref="contract:research.output.v1",
    )
    catalog = _laboratory_catalog(
        matching_capability="mathematics.numeric",
        matching_lab_id="mathematics",
    )

    snapshot = _blueprint(task=task, laboratory_catalog=catalog)
    task_blueprint = snapshot.plans[0].task_blueprints[0]

    assert catalog.complete is True
    assert task_blueprint.candidate_laboratory_refs == (
        "laboratory:mathematics",
    )
    assert task_blueprint.laboratory_ref is None
    assert task_blueprint.executor_component_ref is None
    assert task_blueprint.provider_ref is None
    assert task_blueprint.contract_status == "not_resolved"
    assert task_blueprint.execution_eligibility == "not_proven"
    assert "configured_laboratory_provider_not_connected" in task_blueprint.blockers
    assert "configured_laboratory_io_contracts_not_declared" in task_blueprint.blockers


def test_unmapped_task_capability_does_not_infer_a_laboratory_from_its_name() -> None:
    task = _task(
        suffix="research-frame",
        capability="research.frame",
        input_contract_ref="contract:research.input.v1",
        output_contract_ref="contract:research.output.v1",
    )

    snapshot = _blueprint(task=task)
    task_blueprint = snapshot.plans[0].task_blueprints[0]

    assert task_blueprint.candidate_laboratory_refs == ()
    assert task_blueprint.laboratory_ref is None
    assert task_blueprint.executor_component_ref is None
    assert "no_exact_laboratory_capability_match" in task_blueprint.blockers


def test_incomplete_live_executor_inventory_cannot_resolve_a_blueprint() -> None:
    task = _task(
        suffix="love-concept-partial",
        capability="love.concept_analysis",
        input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
        output_contract_ref=f"contract:{LABORATORY_VISIT_RESULT_SCHEMA}",
    )
    owned = _owned_catalog(
        missing_component_ref=LOVE_CONCEPT_AFFECT_COMPONENT_REF,
    )

    snapshot = _blueprint(task=task, owned_executor_catalog=owned)
    plan = snapshot.plans[0]
    task_blueprint = plan.task_blueprints[0]

    assert owned.complete is False
    assert task_blueprint.laboratory_ref is None
    assert "gare_owned_executor_context_unavailable" in task_blueprint.blockers
    assert "cellular_inventory_incomplete" in task_blueprint.blockers
    assert "owned_executor_catalog_incomplete" in plan.blockers


def test_blueprint_digest_is_stable_and_plan_remains_blocked() -> None:
    task = _task(
        suffix="love-concept-stable",
        capability="love.concept_analysis",
        input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
        output_contract_ref=f"contract:{LABORATORY_VISIT_RESULT_SCHEMA}",
    )

    first = _blueprint(task=task)
    second = _blueprint(task=task)

    assert first.digest == second.digest
    assert first.plans == second.plans
    assert first.candidate.context_refs == ("ctx:research:root",)
    assert first.candidate.evidence_refs == ("artifact:research:root",)
    candidate_mapping = first.to_mapping()["candidate"]
    assert isinstance(candidate_mapping, Mapping)
    assert candidate_mapping["rationale"] == (
        "A test candidate with an immutable intake task."
    )
    assert "plans" not in candidate_mapping
    blueprint_mapping = first.to_mapping()
    assert blueprint_mapping["plans"][0]["plan"]["tasks"][0]["task_ref"] == (
        task.task_ref
    )
    assert first.blocked_plan_refs == (first.plans[0].plan_ref,)


def test_plan_blueprint_preserves_task_dependency_edges_without_admitting() -> None:
    first = _task(
        suffix="love-concept-dependency",
        capability="love.concept_analysis",
        input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
        output_contract_ref=f"contract:{LABORATORY_VISIT_RESULT_SCHEMA}",
    )
    second = _task(
        suffix="love-relational-dependency",
        capability="love.relational_dynamics",
        input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
        output_contract_ref=LOVE_RELATIONAL_DYNAMICS_ANALYSIS_CONTRACT_REF,
    )
    dependency = SpecialistTaskDependency(
        schema=SPECIALIST_TASK_DEPENDENCY_SCHEMA,
        task_ref=second.task_ref,
        depends_on_task_ref=first.task_ref,
        kind="requires",
    )
    candidate = _candidate(first, second, dependencies=(dependency,))

    snapshot = build_sdf_research_laboratory_blueprint_snapshot(
        invocation_ref=INVOCATION_REF,
        candidate=candidate,
        laboratory_catalog=_laboratory_catalog(),
        owned_executor_catalog=_owned_catalog(),
        specialist_descriptor=build_specialist_gare_descriptors()[
            SDF_COMPONENT_REF
        ],
        captured_at=STAMP,
        sdf_component_ref=SDF_COMPONENT_REF,
        specialist_ref=SDF_SPECIALIST_REF,
    )
    plan = snapshot.plans[0]

    assert plan.laboratory_ref == LOVE_LABORATORY_REF
    assert plan.plan.dependencies == (dependency,)
    assert tuple(item.task_ref for item in plan.task_blueprints) == (
        first.task_ref,
        second.task_ref,
    )
    assert plan.status == "blocked"
    assert "scheduler_handler_catalog_mapping_unresolved" in plan.blockers
    assert plan.to_mapping()["scheduler_admission_performed"] is False


def test_blueprint_accepts_the_exact_group_capability_declared_by_gare() -> None:
    task = _task(
        suffix="love-concept-group",
        capability="love.concept_affect",
        input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
        output_contract_ref=f"contract:{LABORATORY_VISIT_RESULT_SCHEMA}",
    )

    snapshot = _blueprint(task=task)
    task_blueprint = snapshot.plans[0].task_blueprints[0]

    assert task_blueprint.laboratory_ref == LOVE_LABORATORY_REF
    assert (
        task_blueprint.executor_component_ref
        == LOVE_CONCEPT_AFFECT_COMPONENT_REF
    )
    assert task_blueprint.contract_status == "declared_by_executor_group"
    assert task_blueprint.execution_eligibility == "not_proven"
    assert snapshot.plans[0].status == "blocked"


def test_grouped_gare_capability_requires_every_live_child_capability() -> None:
    task = _task(
        suffix="love-concept-incomplete-group",
        capability="love.concept_analysis",
        input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
        output_contract_ref=f"contract:{LABORATORY_VISIT_RESULT_SCHEMA}",
    )
    owned = _owned_catalog(
        omitted_concept_capability="love.affect_mapping",
    )

    snapshot = _blueprint(task=task, owned_executor_catalog=owned)
    task_blueprint = snapshot.plans[0].task_blueprints[0]

    assert owned.complete is True
    assert task_blueprint.laboratory_ref is None
    assert task_blueprint.executor_component_ref is None
    assert "gare_owned_executor_does_not_confirm_capability" in task_blueprint.blockers
    assert "gare_executor_capability_or_contract_not_confirmed" in task_blueprint.blockers


def test_plan_with_multiple_laboratory_candidates_requires_explicit_split() -> None:
    love_task = _task(
        suffix="love-concept-mixed-plan",
        capability="love.concept_analysis",
        input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
        output_contract_ref=f"contract:{LABORATORY_VISIT_RESULT_SCHEMA}",
    )
    mathematics_task = _task(
        suffix="math-mixed-plan",
        capability="mathematics.numeric",
        input_contract_ref="contract:research.input.v1",
        output_contract_ref="contract:research.output.v1",
    )
    candidate = _candidate(love_task, mathematics_task)
    snapshot = build_sdf_research_laboratory_blueprint_snapshot(
        invocation_ref=INVOCATION_REF,
        candidate=candidate,
        laboratory_catalog=_laboratory_catalog(
            matching_capability="mathematics.numeric",
            matching_lab_id="mathematics",
        ),
        owned_executor_catalog=_owned_catalog(),
        specialist_descriptor=build_specialist_gare_descriptors()[
            SDF_COMPONENT_REF
        ],
        captured_at=STAMP,
        sdf_component_ref=SDF_COMPONENT_REF,
        specialist_ref=SDF_SPECIALIST_REF,
    )
    plan = snapshot.plans[0]

    assert plan.laboratory_ref is None
    assert set(plan.candidate_laboratory_refs) == {
        LOVE_LABORATORY_REF,
        "laboratory:mathematics",
    }
    assert (
        "plan_spans_multiple_laboratories_and_requires_explicit_split"
        in plan.blockers
    )
    assert plan.status == "blocked"

