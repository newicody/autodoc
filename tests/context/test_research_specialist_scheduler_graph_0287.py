from __future__ import annotations

from dataclasses import replace

import pytest

from context.research_specialist_scheduler_graph_0287 import (
    ResearchProjectTaskDependency,
    ResearchSpecialistPlanBinding,
    ResearchSpecialistSchedulerGraphError,
    project_specialist_plans_to_scheduler_graph,
    register_research_specialist_scheduler_graph,
    require_unique_sdf_pareto_candidate,
    validate_specialist_handler_bindings,
)
from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_PLAN_SCHEMA,
    SPECIALIST_TASK_REQUEST_SCHEMA,
    SpecialistTaskPlan,
    SpecialistTaskRequest,
    build_stable_task_idempotency_key,
)
from contracts.sdf_specialist import (
    SDF_CANDIDATE_SCHEMA,
    SDF_SEARCH_REPORT_SCHEMA,
    SDFPlanCandidate,
    SDFSearchReport,
)
from kernel.scheduler_canonical_continuation import SchedulerDurableGraphSnapshot
from kernel.scheduler_handler_catalog import SchedulerHandlerCatalog
from kernel.scheduler_handler_contract import (
    HandlerExecutionPolicy,
    HandlerIdempotencyKind,
    HandlerInformation,
    SchedulerHandler,
)
from kernel.scheduler_task_graph import SchedulerTaskGraph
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


def _sdf_candidate(
    suffix: str,
    *,
    work_package_ref: str = "research-work-package:sdf",
) -> SDFPlanCandidate:
    plan = _plan(
        plan_suffix=f"sdf-{suffix}",
        mission_suffix=f"sdf-{suffix}",
        specialist_suffix="sdf",
        task_suffix=f"sdf-{suffix}",
        task_type_suffix="research.frame",
        capability="research.frame",
    )
    return SDFPlanCandidate(
        schema=SDF_CANDIDATE_SCHEMA,
        candidate_ref=f"sdf-candidate:{suffix}",
        source_proposal_ref="copilot-proposal:sdf-source",
        work_package_ref=work_package_ref,
        created_at=UTC,
        depth=0,
        plans=(plan,),
        rationale=f"Candidate {suffix}",
    )


def _sdf_report(
    candidate_refs: tuple[str, ...],
    pareto_candidate_refs: tuple[str, ...],
) -> SDFSearchReport:
    return SDFSearchReport(
        schema=SDF_SEARCH_REPORT_SCHEMA,
        report_ref="sdf-search-report:unique-frontier",
        source_proposal_ref="copilot-proposal:sdf-source",
        scientist_ref="research-scientist:sdf",
        started_at=UTC,
        finished_at=UTC,
        candidate_refs=candidate_refs,
        assessment_refs=("sdf-assessment:one",),
        consultation_refs=(),
        pareto_candidate_refs=pareto_candidate_refs,
        model_calls_used=1,
        consultations_used=0,
        tool_calls_used=0,
        stop_reason="frontier_exhausted",
    )


def test_unique_pareto_candidate_is_selected_for_graph_projection() -> None:
    candidate = _sdf_candidate("only")
    report = _sdf_report(
        (candidate.candidate_ref,),
        (candidate.candidate_ref,),
    )

    selected = require_unique_sdf_pareto_candidate(
        report=report,
        candidates=(candidate,),
        expected_work_package_ref="research-work-package:sdf",
    )

    assert selected is candidate


def test_multiple_pareto_candidates_block_graph_projection() -> None:
    first = _sdf_candidate("first")
    second = _sdf_candidate("second")
    report = _sdf_report(
        (first.candidate_ref, second.candidate_ref),
        (first.candidate_ref, second.candidate_ref),
    )

    with pytest.raises(
        ResearchSpecialistSchedulerGraphError,
        match="Pareto frontier is ambiguous",
    ):
        require_unique_sdf_pareto_candidate(
            report=report,
            candidates=(first, second),
            expected_work_package_ref="research-work-package:sdf",
        )


def test_pareto_candidate_must_match_the_verified_work_package() -> None:
    candidate = _sdf_candidate(
        "foreign",
        work_package_ref="research-work-package:other",
    )
    report = _sdf_report(
        (candidate.candidate_ref,),
        (candidate.candidate_ref,),
    )

    with pytest.raises(
        ResearchSpecialistSchedulerGraphError,
        match="work package differs",
    ):
        require_unique_sdf_pareto_candidate(
            report=report,
            candidates=(candidate,),
            expected_work_package_ref="research-work-package:sdf",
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
        contract_version_by_task_type={
            "specialist-task-type:first": 1,
            "specialist-task-type:second": 1,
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
            contract_version_by_task_type={
                "specialist-task-type:missing": 1,
            },
            created_at=UTC,
        )


def test_projection_requires_explicit_handler_contract_version() -> None:
    plan = _plan(
        plan_suffix="missing-version",
        mission_suffix="research",
        specialist_suffix="math",
        task_suffix="missing-version",
        task_type_suffix="missing-version",
        capability="math.solve",
    )
    with pytest.raises(
        ResearchSpecialistSchedulerGraphError,
        match="missing Scheduler contract version",
    ):
        project_specialist_plans_to_scheduler_graph(
            work_package_ref="research-work-package:missing-version",
            command_ref="scheduler-command:missing-version",
            plan_bindings=(
                ResearchSpecialistPlanBinding("laboratory:math", plan),
            ),
            capability_ref_by_task_type={
                "specialist-task-type:missing-version": "capability:math.solve",
            },
            contract_version_by_task_type={},
            created_at=UTC,
        )


class _ContinuationStore:
    def __init__(self, *, mismatched: bool = False) -> None:
        self.calls: list[dict[str, object]] = []
        self.mismatched = mismatched

    def put_initial_graph(
        self,
        *,
        graph: object,
        scheduler_ref: str,
        source_transaction_ref: str,
    ) -> SchedulerDurableGraphSnapshot:
        assert isinstance(graph, SchedulerTaskGraph)
        self.calls.append(
            {
                "graph": graph,
                "scheduler_ref": scheduler_ref,
                "source_transaction_ref": source_transaction_ref,
            }
        )
        stored_graph = graph
        if self.mismatched:
            other = _plan(
                plan_suffix="other",
                mission_suffix="other",
                specialist_suffix="other",
                task_suffix="other",
                task_type_suffix="other",
                capability="research.other",
            )
            stored_graph = project_specialist_plans_to_scheduler_graph(
                work_package_ref="research-work-package:other",
                command_ref="scheduler-command:other",
                plan_bindings=(
                    ResearchSpecialistPlanBinding("laboratory:other", other),
                ),
                capability_ref_by_task_type={
                    "specialist-task-type:other": "capability:research.other",
                },
                contract_version_by_task_type={
                    "specialist-task-type:other": 1,
                },
                created_at=UTC,
            ).graph
        return SchedulerDurableGraphSnapshot.create(
            command_ref=stored_graph.command_ref,
            scheduler_ref=scheduler_ref,
            durable_revision=1,
            loaded_at=UTC,
            graph=stored_graph,
            source_transaction_ref=source_transaction_ref,
        )


def _single_plan_projection():
    plan = _plan(
        plan_suffix="durable",
        mission_suffix="durable",
        specialist_suffix="durable",
        task_suffix="durable",
        task_type_suffix="math.solve",
        capability="math.solve",
    )
    plan_bindings = (ResearchSpecialistPlanBinding("laboratory:math", plan),)
    projection = project_specialist_plans_to_scheduler_graph(
        work_package_ref="research-work-package:durable",
        command_ref="scheduler-command:durable",
        plan_bindings=plan_bindings,
        capability_ref_by_task_type={
            "specialist-task-type:math.solve": "capability:math.solve",
        },
        contract_version_by_task_type={
            "specialist-task-type:math.solve": 2,
        },
        created_at=UTC,
    )
    return projection, plan_bindings


def _register_projection(
    *,
    projection,
    plan_bindings,
    continuation_store,
    catalog=None,
):
    return register_research_specialist_scheduler_graph(
        projection=projection,
        plan_bindings=plan_bindings,
        command_type_by_task_type={
            "specialist-task-type:math.solve": _CatalogCommand,
        },
        capability_ref_by_task_type={
            "specialist-task-type:math.solve": "capability:math.solve",
        },
        contract_version_by_task_type={
            "specialist-task-type:math.solve": 2,
        },
        catalog=(
            catalog
            if catalog is not None
            else SchedulerHandlerCatalog((_CatalogResearchHandler,))
        ),
        continuation_store=continuation_store,
        scheduler_ref="scheduler:canonical",
        source_transaction_ref="scheduler-graph-bootstrap:durable",
    )


@pytest.mark.asyncio
async def test_projected_graph_registers_through_existing_continuation_store() -> None:
    projection, plan_bindings = _single_plan_projection()
    store = _ContinuationStore()

    snapshot = await _register_projection(
        projection=projection,
        plan_bindings=plan_bindings,
        continuation_store=store,
    )

    assert snapshot.graph.graph_digest == projection.graph.graph_digest
    assert snapshot.durable_revision == 1
    assert store.calls == [
        {
            "graph": projection.graph,
            "scheduler_ref": "scheduler:canonical",
            "source_transaction_ref": "scheduler-graph-bootstrap:durable",
        }
    ]


@pytest.mark.asyncio
async def test_projected_graph_registration_awaits_cellular_writer() -> None:
    projection, plan_bindings = _single_plan_projection()

    class _AsyncContinuationWriter(_ContinuationStore):
        async def put_initial_graph(
            self,
            *,
            graph: object,
            scheduler_ref: str,
            source_transaction_ref: str,
        ) -> SchedulerDurableGraphSnapshot:
            return super().put_initial_graph(
                graph=graph,
                scheduler_ref=scheduler_ref,
                source_transaction_ref=source_transaction_ref,
            )

    snapshot = await _register_projection(
        projection=projection,
        plan_bindings=plan_bindings,
        continuation_store=_AsyncContinuationWriter(),
    )

    assert snapshot.graph.graph_digest == projection.graph.graph_digest
    assert snapshot.durable_revision == 1


@pytest.mark.asyncio
async def test_projected_graph_registration_rejects_mismatched_durable_readback(
) -> None:
    projection, plan_bindings = _single_plan_projection()

    with pytest.raises(
        ResearchSpecialistSchedulerGraphError,
        match="durable readback does not match",
    ):
        await _register_projection(
            projection=projection,
            plan_bindings=plan_bindings,
            continuation_store=_ContinuationStore(mismatched=True),
        )


@pytest.mark.asyncio
async def test_projected_graph_registration_rejects_unbound_handler_before_write(
) -> None:
    projection, plan_bindings = _single_plan_projection()
    store = _ContinuationStore()

    with pytest.raises(
        ResearchSpecialistSchedulerGraphError,
        match="missing active handler",
    ):
        await _register_projection(
            projection=projection,
            plan_bindings=plan_bindings,
            continuation_store=store,
            catalog=SchedulerHandlerCatalog((_OtherCatalogResearchHandler,)),
        )

    assert store.calls == []


@pytest.mark.asyncio
async def test_projected_graph_registration_rejects_changed_parallelism_hints() -> None:
    projection, plan_bindings = _single_plan_projection()
    changed_projection = replace(
        projection,
        requested_parallelism_hints=(
            (projection.source_plan_refs[0], 2),
        ),
    )
    store = _ContinuationStore()

    with pytest.raises(
        ResearchSpecialistSchedulerGraphError,
        match="parallelism hints differ",
    ):
        await _register_projection(
            projection=changed_projection,
            plan_bindings=plan_bindings,
            continuation_store=store,
        )

    assert store.calls == []


@pytest.mark.asyncio
async def test_projected_graph_registration_rejects_different_source_plans(
) -> None:
    projection, _projection_bindings = _single_plan_projection()
    other_plan = _plan(
        plan_suffix="durable-other",
        mission_suffix="durable-other",
        specialist_suffix="durable-other",
        task_suffix="durable-other",
        task_type_suffix="math.solve",
        capability="math.solve",
    )
    other_bindings = (
        ResearchSpecialistPlanBinding("laboratory:math", other_plan),
    )
    store = _ContinuationStore()

    with pytest.raises(
        ResearchSpecialistSchedulerGraphError,
        match="source plan references differ",
    ):
        await _register_projection(
            projection=projection,
            plan_bindings=other_bindings,
            continuation_store=store,
        )

    assert store.calls == []

class _CatalogCommand:
    pass


class _CatalogResult:
    pass


class _CatalogResearchHandler(SchedulerHandler[_CatalogCommand, _CatalogResult]):
    HANDLER_REF = "handler:research-math-v2"
    CAPABILITY_REF = "capability:math.solve"
    COMMAND_TYPE = _CatalogCommand
    RESULT_TYPE = _CatalogResult
    CONTRACT_VERSION = 2
    EXECUTION_POLICY = HandlerExecutionPolicy(
        idempotency=HandlerIdempotencyKind.IDEMPOTENT,
        timeout_policy_ref="timeout-policy:research-math-v2",
        retry_policy_ref="retry-policy:research-math-v2",
        resource_profile_ref="resource-profile:research-math-v2",
    )
    INFORMATION = HandlerInformation(
        title="Research math",
        summary="Validates one research math task.",
    )
    INPUT_CONTRACT_REF = "contract:research.input.v1"
    OUTPUT_CONTRACT_REF = "contract:research.output.v1"

    async def execute(
        self,
        command: _CatalogCommand,
        context: object,
    ) -> _CatalogResult:
        del command, context
        return _CatalogResult()


class _OtherCatalogCommand:
    pass


class _OtherCatalogResearchHandler(
    SchedulerHandler[_OtherCatalogCommand, _CatalogResult]
):
    HANDLER_REF = "handler:research-math-v2-other-command"
    CAPABILITY_REF = "capability:math.solve"
    COMMAND_TYPE = _OtherCatalogCommand
    RESULT_TYPE = _CatalogResult
    CONTRACT_VERSION = 2
    EXECUTION_POLICY = _CatalogResearchHandler.EXECUTION_POLICY
    INFORMATION = HandlerInformation(
        title="Research math alternate command",
        summary="Exercises the exact Scheduler command-type key.",
    )
    INPUT_CONTRACT_REF = "contract:research.input.v1"
    OUTPUT_CONTRACT_REF = "contract:research.output.v1"

    async def execute(
        self,
        command: _OtherCatalogCommand,
        context: object,
    ) -> _CatalogResult:
        del command, context
        return _CatalogResult()


def test_specialist_plan_binding_requires_live_handler_and_exact_contracts() -> None:
    plan = _plan(
        plan_suffix="catalog",
        mission_suffix="catalog",
        specialist_suffix="math",
        task_suffix="catalog-math",
        task_type_suffix="math.solve",
        capability="math.solve",
    )
    bindings = (ResearchSpecialistPlanBinding("laboratory:math", plan),)
    catalog = SchedulerHandlerCatalog(
        (_CatalogResearchHandler, _OtherCatalogResearchHandler)
    )

    resolved = validate_specialist_handler_bindings(
        plan_bindings=bindings,
        command_type_by_task_type={
            "specialist-task-type:math.solve": _CatalogCommand,
        },
        capability_ref_by_task_type={
            "specialist-task-type:math.solve": "capability:math.solve",
        },
        contract_version_by_task_type={
            "specialist-task-type:math.solve": 2,
        },
        catalog=catalog,
    )

    assert resolved == {
        "specialist-task-type:math.solve": "capability:math.solve",
    }


def test_specialist_plan_binding_requires_explicit_command_type_and_version() -> None:
    plan = _plan(
        plan_suffix="catalog-explicit-key",
        mission_suffix="catalog-explicit-key",
        specialist_suffix="math",
        task_suffix="catalog-explicit-key-math",
        task_type_suffix="math.solve",
        capability="math.solve",
    )
    plan_bindings = (ResearchSpecialistPlanBinding("laboratory:math", plan),)
    catalog = SchedulerHandlerCatalog(
        (_CatalogResearchHandler, _OtherCatalogResearchHandler)
    )
    with pytest.raises(
        ResearchSpecialistSchedulerGraphError,
        match="missing Scheduler command type",
    ):
        validate_specialist_handler_bindings(
            plan_bindings=plan_bindings,
            command_type_by_task_type={},
            capability_ref_by_task_type={
                "specialist-task-type:math.solve": "capability:math.solve",
            },
            contract_version_by_task_type={
                "specialist-task-type:math.solve": 2,
            },
            catalog=catalog,
        )
    with pytest.raises(
        ResearchSpecialistSchedulerGraphError,
        match="missing Scheduler contract version",
    ):
        validate_specialist_handler_bindings(
            plan_bindings=plan_bindings,
            command_type_by_task_type={
                "specialist-task-type:math.solve": _CatalogCommand,
            },
            capability_ref_by_task_type={
                "specialist-task-type:math.solve": "capability:math.solve",
            },
            contract_version_by_task_type={},
            catalog=catalog,
        )
    with pytest.raises(
        ResearchSpecialistSchedulerGraphError,
        match="missing active handler",
    ):
        validate_specialist_handler_bindings(
            plan_bindings=plan_bindings,
            command_type_by_task_type={
                "specialist-task-type:math.solve": _OtherCatalogCommand,
            },
            capability_ref_by_task_type={
                "specialist-task-type:math.solve": "capability:math.solve",
            },
            contract_version_by_task_type={
                "specialist-task-type:math.solve": 2,
            },
            catalog=SchedulerHandlerCatalog((_CatalogResearchHandler,)),
        )


def test_specialist_plan_binding_rejects_missing_or_mismatched_contracts() -> None:
    plan = _plan(
        plan_suffix="catalog-invalid",
        mission_suffix="catalog-invalid",
        specialist_suffix="math",
        task_suffix="catalog-invalid-math",
        task_type_suffix="math.solve",
        capability="math.solve",
    )
    task = plan.tasks[0]
    invalid_task = replace(
        task,
        input_contract_ref="contract:research.other-input.v1",
    )
    invalid_plan = replace(plan, tasks=(invalid_task,))
    with pytest.raises(
        ResearchSpecialistSchedulerGraphError,
        match="input contract does not match",
    ):
        validate_specialist_handler_bindings(
            plan_bindings=(
                ResearchSpecialistPlanBinding("laboratory:math", invalid_plan),
            ),
            command_type_by_task_type={
                "specialist-task-type:math.solve": _CatalogCommand,
            },
            capability_ref_by_task_type={
                "specialist-task-type:math.solve": "capability:math.solve",
            },
            contract_version_by_task_type={
                "specialist-task-type:math.solve": 2,
            },
            catalog=SchedulerHandlerCatalog((_CatalogResearchHandler,)),
        )


class _LegacyCatalogResearchHandler(SchedulerHandler[_CatalogCommand, _CatalogResult]):
    HANDLER_REF = "handler:research-math-legacy"
    CAPABILITY_REF = "capability:math.solve"
    COMMAND_TYPE = _CatalogCommand
    RESULT_TYPE = _CatalogResult
    CONTRACT_VERSION = 2
    EXECUTION_POLICY = _CatalogResearchHandler.EXECUTION_POLICY
    INFORMATION = _CatalogResearchHandler.INFORMATION
    INPUT_CONTRACT_REF = None
    OUTPUT_CONTRACT_REF = None

    async def execute(
        self,
        command: _CatalogCommand,
        context: object,
    ) -> _CatalogResult:
        del command, context
        return _CatalogResult()


def test_specialist_plan_binding_fails_closed_without_handler_contracts() -> None:
    plan = _plan(
        plan_suffix="catalog-legacy",
        mission_suffix="catalog-legacy",
        specialist_suffix="math",
        task_suffix="catalog-legacy-math",
        task_type_suffix="math.solve",
        capability="math.solve",
    )
    with pytest.raises(
        ResearchSpecialistSchedulerGraphError,
        match="does not declare input/output contracts",
    ):
        validate_specialist_handler_bindings(
            plan_bindings=(
                ResearchSpecialistPlanBinding("laboratory:math", plan),
            ),
            command_type_by_task_type={
                "specialist-task-type:math.solve": _CatalogCommand,
            },
            capability_ref_by_task_type={
                "specialist-task-type:math.solve": "capability:math.solve",
            },
            contract_version_by_task_type={
                "specialist-task-type:math.solve": 2,
            },
            catalog=SchedulerHandlerCatalog((_LegacyCatalogResearchHandler,)),
        )
