from __future__ import annotations

import pytest

from context.research_specialist_scheduler_graph_0287 import (
    ResearchProjectTaskDependency,
    ResearchSpecialistPlanBinding,
    ResearchSpecialistSchedulerGraphError,
    project_specialist_plans_to_scheduler_graph,
)
from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_PLAN_SCHEMA,
    SPECIALIST_TASK_REQUEST_SCHEMA,
    SpecialistTaskPlan,
    SpecialistTaskRequest,
    build_stable_task_idempotency_key,
)
from kernel.scheduler_task_model import SchedulerTaskDependencyKind

UTC = "2026-12-12T12:00:00Z"


def _task(
    *,
    suffix: str,
    plan_ref: str,
    mission_ref: str,
    specialist_ref: str,
    task_type_ref: str,
    capability: str,
) -> SpecialistTaskRequest:
    task_ref = f"specialist-task:{suffix}"
    return SpecialistTaskRequest(
        schema=SPECIALIST_TASK_REQUEST_SCHEMA,
        task_ref=task_ref,
        plan_ref=plan_ref,
        mission_ref=mission_ref,
        specialist_ref=specialist_ref,
        task_type_ref=task_type_ref,
        capability=capability,
        objective=f"Execute {suffix}",
        input_contract_ref="contract:research.input.v1",
        expected_output_contract_ref="contract:research.output.v1",
        conversation_ref=f"laboratory-conversation:{suffix}",
        return_route_ref="route:research-return",
        constraints=("Preserve provenance",),
        success_criteria=("Return a typed result",),
        context_refs=("ctx:research:source-1",),
        evidence_refs=("artifact:research:input-1",),
        priority=80,
        idempotency_key=build_stable_task_idempotency_key(plan_ref, task_ref),
    )


def _plan(
    *,
    plan_suffix: str,
    mission_suffix: str,
    specialist_suffix: str,
    task_suffix: str,
    task_type_suffix: str,
    capability: str,
) -> SpecialistTaskPlan:
    plan_ref = f"specialist-task-plan:{plan_suffix}"
    mission_ref = f"mission:{mission_suffix}"
    specialist_ref = f"specialist:{specialist_suffix}"
    task = _task(
        suffix=task_suffix,
        plan_ref=plan_ref,
        mission_ref=mission_ref,
        specialist_ref=specialist_ref,
        task_type_ref=f"specialist-task-type:{task_type_suffix}",
        capability=capability,
    )
    return SpecialistTaskPlan(
        schema=SPECIALIST_TASK_PLAN_SCHEMA,
        plan_ref=plan_ref,
        mission_ref=mission_ref,
        specialist_ref=specialist_ref,
        tasks=(task,),
        requested_parallelism=1,
    )


def test_laboratory_plans_project_to_one_scheduler_graph_with_cross_lab_edge() -> None:
    math_plan = _plan(
        plan_suffix="math",
        mission_suffix="research",
        specialist_suffix="math",
        task_suffix="math-solve",
        task_type_suffix="math.solve",
        capability="math.solve",
    )
    physics_plan = _plan(
        plan_suffix="physics",
        mission_suffix="research",
        specialist_suffix="physics",
        task_suffix="physics-validate",
        task_type_suffix="physics.validate",
        capability="physics.validate",
    )
    projection = project_specialist_plans_to_scheduler_graph(
        work_package_ref="research-work-package:project-1",
        command_ref="scheduler-command:project-1",
        plan_bindings=(
            ResearchSpecialistPlanBinding("laboratory:math", math_plan),
            ResearchSpecialistPlanBinding("laboratory:physics", physics_plan),
        ),
        capability_ref_by_task_type={
            "specialist-task-type:math.solve": "capability:math.solve",
            "specialist-task-type:physics.validate": "capability:physics.validate",
        },
        contract_version_by_task_type={
            "specialist-task-type:math.solve": 2,
            "specialist-task-type:physics.validate": 3,
        },
        created_at=UTC,
        cross_plan_dependencies=(
            ResearchProjectTaskDependency(
                task_ref="specialist-task:physics-validate",
                depends_on_task_ref="specialist-task:math-solve",
                kind=SchedulerTaskDependencyKind.SUCCEEDED,
            ),
        ),
    )

    math_scheduler_ref = projection.specialist_task_to_scheduler_task[
        "specialist-task:math-solve"
    ]
    physics_scheduler_ref = projection.specialist_task_to_scheduler_task[
        "specialist-task:physics-validate"
    ]
    assert len(projection.graph.task(physics_scheduler_ref).dependencies) == 1
    assert projection.graph.task(physics_scheduler_ref).dependencies[0].task_ref == (
        math_scheduler_ref
    )
    assert projection.graph.readiness_plan().ready_task_refs == (
        math_scheduler_ref,
    )
    assert projection.graph.task(math_scheduler_ref).contract_version == 2
    assert projection.graph.task(physics_scheduler_ref).contract_version == 3
    assert "research-work-package:project-1" in (
        projection.graph.task(math_scheduler_ref).context_refs
    )
    assert "laboratory:physics" in (
        projection.graph.task(physics_scheduler_ref).context_refs
    )
    assert projection.to_mapping()["scheduler_admission_performed"] is False


def test_independent_laboratory_tasks_remain_parallel_candidates() -> None:
    first = _plan(
        plan_suffix="first",
        mission_suffix="research",
        specialist_suffix="first",
        task_suffix="first",
        task_type_suffix="first",
        capability="research.first",
    )
    second = _plan(
        plan_suffix="second",
        mission_suffix="research",
        specialist_suffix="second",
        task_suffix="second",
        task_type_suffix="second",
        capability="research.second",
    )
    projection = project_specialist_plans_to_scheduler_graph(
        work_package_ref="research-work-package:project-2",
        command_ref="scheduler-command:project-2",
        plan_bindings=(
            ResearchSpecialistPlanBinding("laboratory:one", first),
            ResearchSpecialistPlanBinding("laboratory:two", second),
        ),
        capability_ref_by_task_type={
            "specialist-task-type:first": "capability:research.first",
            "specialist-task-type:second": "capability:research.second",
        },
        created_at=UTC,
    )

    assert len(projection.graph.readiness_plan().ready_task_refs) == 2
    assert projection.to_mapping()["parallelism_hint_is_authority"] is False


def test_projection_requires_explicit_scheduler_handler_capability_mapping() -> None:
    plan = _plan(
        plan_suffix="missing-capability",
        mission_suffix="research",
        specialist_suffix="math",
        task_suffix="missing",
        task_type_suffix="missing",
        capability="math.solve",
    )
    with pytest.raises(ResearchSpecialistSchedulerGraphError, match="typed reference"):
        project_specialist_plans_to_scheduler_graph(
            work_package_ref="research-work-package:project-3",
            command_ref="scheduler-command:project-3",
            plan_bindings=(ResearchSpecialistPlanBinding("laboratory:math", plan),),
            capability_ref_by_task_type={},
            created_at=UTC,
        )
