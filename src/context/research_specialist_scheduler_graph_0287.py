"""Project laboratory specialist plans into the existing Scheduler task graph.

This is a pure projection. Laboratory specialists may propose work and
cross-laboratory dependencies, but only Scheduler admission/launch executes it.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import re
from collections.abc import Awaitable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Protocol

from context.specialist_multitask_model_0287 import (
    SpecialistTaskDependency,
    SpecialistTaskPlan,
    SpecialistTaskRequest,
)
from contracts.sdf_specialist import SDFPlanCandidate, SDFSearchReport
from kernel.scheduler_canonical_continuation import SchedulerDurableGraphSnapshot
from kernel.scheduler_handler_catalog import SchedulerHandlerCatalog
from kernel.scheduler_task_graph import SchedulerTaskGraph, SchedulerTaskGraphError
from kernel.scheduler_task_model import (
    SchedulerTask,
    SchedulerTaskDependency,
    SchedulerTaskDependencyKind,
)

_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")
PROJECTION_SCHEMA = "missipy.research.specialist_scheduler_graph_projection.v1"

_DEPENDENCY_KIND_MAP = {
    "requires": SchedulerTaskDependencyKind.SUCCEEDED,
    "after": SchedulerTaskDependencyKind.TERMINAL,
    "consumes_artifact_from": SchedulerTaskDependencyKind.SUCCEEDED,
    "reviews": SchedulerTaskDependencyKind.SUCCEEDED,
}


class ResearchSpecialistSchedulerGraphError(ValueError):
    """Raised when laboratory plans cannot form one Scheduler task graph."""


class SchedulerInitialGraphWriter(Protocol):
    """Writer for one initial graph, implemented by the SQL cellular client."""

    def put_initial_graph(
        self,
        *,
        graph: SchedulerTaskGraph,
        scheduler_ref: str,
        source_transaction_ref: str,
    ) -> (
        SchedulerDurableGraphSnapshot
        | Awaitable[SchedulerDurableGraphSnapshot]
    ): ...


@dataclass(frozen=True, slots=True)
class ResearchSpecialistPlanBinding:
    """One specialist plan and the laboratory that owns its visit boundary."""

    laboratory_ref: str
    plan: SpecialistTaskPlan

    def __post_init__(self) -> None:
        _typed_ref("laboratory_ref", self.laboratory_ref, "laboratory:")
        if not isinstance(self.plan, SpecialistTaskPlan):
            raise TypeError("plan must be SpecialistTaskPlan")


@dataclass(frozen=True, slots=True)
class ResearchProjectTaskDependency:
    """Explicit cross-plan edge produced after laboratory communication."""

    task_ref: str
    depends_on_task_ref: str
    kind: SchedulerTaskDependencyKind

    def __post_init__(self) -> None:
        _typed_ref("task_ref", self.task_ref, "specialist-task:")
        _typed_ref("depends_on_task_ref", self.depends_on_task_ref, "specialist-task:")
        if self.task_ref == self.depends_on_task_ref:
            raise ResearchSpecialistSchedulerGraphError(
                "cross-plan dependency cannot reference itself"
            )
        if not isinstance(self.kind, SchedulerTaskDependencyKind):
            raise TypeError("kind must be SchedulerTaskDependencyKind")


@dataclass(frozen=True, slots=True)
class ResearchSpecialistSchedulerGraphProjection:
    """Read-only projection and identity map for one research work package."""

    schema: str
    work_package_ref: str
    command_ref: str
    graph: SchedulerTaskGraph
    specialist_task_to_scheduler_task: Mapping[str, str]
    source_plan_refs: tuple[str, ...]
    requested_parallelism_hints: tuple[tuple[str, int], ...]

    def __post_init__(self) -> None:
        if self.schema != PROJECTION_SCHEMA:
            raise ResearchSpecialistSchedulerGraphError(
                "unsupported research Scheduler graph projection schema"
            )
        _typed_ref("work_package_ref", self.work_package_ref, "research-work-package:")
        _typed_ref("command_ref", self.command_ref, "scheduler-command:")
        if not isinstance(self.graph, SchedulerTaskGraph):
            raise TypeError("graph must be SchedulerTaskGraph")
        mapping = dict(self.specialist_task_to_scheduler_task)
        if not mapping or len(set(mapping.values())) != len(mapping):
            raise ResearchSpecialistSchedulerGraphError(
                "task identity mapping must be non-empty and one-to-one"
            )
        for source_ref, scheduler_ref in mapping.items():
            _typed_ref("specialist task ref", source_ref, "specialist-task:")
            _typed_ref("scheduler task ref", scheduler_ref, "scheduler-task:")
        if set(mapping.values()) != {task.task_ref for task in self.graph.tasks}:
            raise ResearchSpecialistSchedulerGraphError(
                "identity mapping must cover the Scheduler graph exactly"
            )
        object.__setattr__(
            self,
            "specialist_task_to_scheduler_task",
            MappingProxyType(mapping),
        )
        plans = tuple(self.source_plan_refs)
        if len(set(plans)) != len(plans) or not plans:
            raise ResearchSpecialistSchedulerGraphError(
                "source_plan_refs must be unique and non-empty"
            )
        for plan_ref in plans:
            _typed_ref("source_plan_ref", plan_ref, "specialist-task-plan:")
        object.__setattr__(self, "source_plan_refs", plans)
        hints = tuple(self.requested_parallelism_hints)
        if {item[0] for item in hints} != set(plans):
            raise ResearchSpecialistSchedulerGraphError(
                "parallelism hints must cover every source plan"
            )
        object.__setattr__(self, "requested_parallelism_hints", hints)

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "work_package_ref": self.work_package_ref,
            "command_ref": self.command_ref,
            "graph_ref": self.graph.graph_ref,
            "graph_digest": self.graph.graph_digest,
            "specialist_task_to_scheduler_task": dict(
                self.specialist_task_to_scheduler_task
            ),
            "source_plan_refs": list(self.source_plan_refs),
            "requested_parallelism_hints": [
                {"plan_ref": ref, "requested_parallelism": value}
                for ref, value in self.requested_parallelism_hints
            ],
            "scheduler_graph_created": True,
            "scheduler_admission_performed": False,
            "scheduler_task_launch_performed": False,
            "solver_execution_started": False,
            "parallelism_hint_is_authority": False,
        }


def require_unique_sdf_pareto_candidate(
    *,
    report: SDFSearchReport,
    candidates: Sequence[SDFPlanCandidate],
    expected_work_package_ref: str,
) -> SDFPlanCandidate:
    """Return the sole Pareto candidate or reject an unresolved choice.

    A Pareto frontier may contain several non-dominated alternatives. This
    projection boundary must not silently choose the first candidate, sort by
    an uncalibrated score, or merge alternative plans into one Scheduler DAG.
    A later explicit Scheduler/operator selection contract may relax this
    single-candidate guard; until then an ambiguous frontier creates no graph.
    """
    if not isinstance(report, SDFSearchReport):
        raise TypeError("report must be SDFSearchReport")
    _typed_ref(
        "expected_work_package_ref",
        expected_work_package_ref,
        "research-work-package:",
    )
    values = tuple(candidates)
    if not values or not all(
        isinstance(candidate, SDFPlanCandidate) for candidate in values
    ):
        raise ResearchSpecialistSchedulerGraphError(
            "candidates must contain SDFPlanCandidate values"
        )
    candidate_by_ref = {candidate.candidate_ref: candidate for candidate in values}
    if len(candidate_by_ref) != len(values):
        raise ResearchSpecialistSchedulerGraphError(
            "SDF candidate references must be unique"
        )
    if set(candidate_by_ref) != set(report.candidate_refs):
        raise ResearchSpecialistSchedulerGraphError(
            "SDF candidate collection does not match the report candidate references"
        )
    for candidate in values:
        if candidate.source_proposal_ref != report.source_proposal_ref:
            raise ResearchSpecialistSchedulerGraphError(
                "SDF candidate source proposal differs from its report"
            )
        if candidate.work_package_ref != expected_work_package_ref:
            raise ResearchSpecialistSchedulerGraphError(
                "SDF candidate work package differs from the verified intake"
            )
    if len(report.pareto_candidate_refs) != 1:
        raise ResearchSpecialistSchedulerGraphError(
            "SDF Pareto frontier is ambiguous; explicit candidate selection is required"
        )
    selected_ref = report.pareto_candidate_refs[0]
    try:
        return candidate_by_ref[selected_ref]
    except KeyError as exc:
        raise ResearchSpecialistSchedulerGraphError(
            "SDF Pareto candidate is absent from the returned candidate collection"
        ) from exc


def validate_specialist_handler_bindings(
    *,
    plan_bindings: Sequence[ResearchSpecialistPlanBinding],
    command_type_by_task_type: Mapping[str, type[object]],
    capability_ref_by_task_type: Mapping[str, str],
    contract_version_by_task_type: Mapping[str, int],
    catalog: SchedulerHandlerCatalog,
) -> dict[str, str]:
    """Resolve each task with the catalog's complete composite key and exact I/O.

    The task taxonomy does not contain Python command classes or Handler
    contract versions. Both therefore arrive as explicit mappings; neither is
    inferred from a task name nor defaulted to version one. This function only
    reads the immutable catalog: it never instantiates handlers or grants
    admission.
    """

    if not isinstance(catalog, SchedulerHandlerCatalog):
        raise TypeError("catalog must be SchedulerHandlerCatalog")
    bindings = tuple(plan_bindings)
    if not bindings or not all(
        isinstance(item, ResearchSpecialistPlanBinding) for item in bindings
    ):
        raise ResearchSpecialistSchedulerGraphError(
            "plan_bindings must contain ResearchSpecialistPlanBinding values"
        )
    command_type_map = dict(command_type_by_task_type)
    capability_map = dict(capability_ref_by_task_type)
    version_map = dict(contract_version_by_task_type)
    resolved: dict[str, str] = {}

    for plan_binding in bindings:
        for task in plan_binding.plan.tasks:
            task_type_ref = task.task_type_ref
            command_type = command_type_map.get(task_type_ref)
            if not isinstance(command_type, type):
                raise ResearchSpecialistSchedulerGraphError(
                    f"missing Scheduler command type for {task_type_ref}"
                )
            capability_ref = capability_map.get(task_type_ref)
            if not isinstance(capability_ref, str) or not capability_ref:
                raise ResearchSpecialistSchedulerGraphError(
                    f"missing Scheduler capability for {task_type_ref}"
                )
            _typed_ref(
                f"Scheduler capability for {task_type_ref}",
                capability_ref,
                "capability:",
            )
            if task_type_ref not in version_map:
                raise ResearchSpecialistSchedulerGraphError(
                    f"missing Scheduler contract version for {task_type_ref}"
                )
            contract_version = version_map[task_type_ref]
            if (
                isinstance(contract_version, bool)
                or not isinstance(contract_version, int)
                or contract_version <= 0
            ):
                raise ResearchSpecialistSchedulerGraphError(
                    f"invalid contract version for {task_type_ref}"
                )
            try:
                binding = catalog.resolve(
                    command_type=command_type,
                    capability_ref=capability_ref,
                    contract_version=contract_version,
                )
            except LookupError as exc:
                raise ResearchSpecialistSchedulerGraphError(
                    f"missing active handler for {task_type_ref}: "
                    f"{command_type.__qualname__} / {capability_ref} "
                    f"v{contract_version}"
                ) from exc
            descriptor = binding.descriptor
            if (
                descriptor.input_contract_ref is None
                or descriptor.output_contract_ref is None
            ):
                raise ResearchSpecialistSchedulerGraphError(
                    f"handler does not declare input/output contracts for {task_type_ref}"
                )
            if descriptor.input_contract_ref != task.input_contract_ref:
                raise ResearchSpecialistSchedulerGraphError(
                    f"input contract does not match for {task_type_ref}"
                )
            if descriptor.output_contract_ref != task.expected_output_contract_ref:
                raise ResearchSpecialistSchedulerGraphError(
                    f"output contract does not match for {task_type_ref}"
                )
            previous = resolved.get(task_type_ref)
            if previous is not None and previous != capability_ref:
                raise ResearchSpecialistSchedulerGraphError(
                    f"task type maps to multiple capabilities: {task_type_ref}"
                )
            resolved[task_type_ref] = capability_ref

    return resolved


def project_specialist_plans_to_scheduler_graph(
    *,
    work_package_ref: str,
    command_ref: str,
    plan_bindings: Sequence[ResearchSpecialistPlanBinding],
    capability_ref_by_task_type: Mapping[str, str],
    created_at: str,
    default_max_attempts: int = 3,
    max_attempts_by_task_type: Mapping[str, int] | None = None,
    contract_version_by_task_type: Mapping[str, int],
    cross_plan_dependencies: Sequence[ResearchProjectTaskDependency] = (),
) -> ResearchSpecialistSchedulerGraphProjection:
    """Project one or more communicating specialist plans into Scheduler DAG.

    Every specialist task becomes a SchedulerTask. The mapping from specialist
    task type to Scheduler handler capability is explicit and must be resolved
    against the existing HandlerCatalog before admission. requested_parallelism
    is retained as a hint only; Scheduler admission controls actual concurrency.
    """

    _typed_ref("work_package_ref", work_package_ref, "research-work-package:")
    _typed_ref("command_ref", command_ref, "scheduler-command:")
    _utc("created_at", created_at)
    if (
        isinstance(default_max_attempts, bool)
        or not isinstance(default_max_attempts, int)
        or default_max_attempts <= 0
    ):
        raise ResearchSpecialistSchedulerGraphError(
            "default_max_attempts must be a positive integer"
        )
    bindings = tuple(plan_bindings)
    if not bindings or not all(
        isinstance(item, ResearchSpecialistPlanBinding) for item in bindings
    ):
        raise ResearchSpecialistSchedulerGraphError(
            "plan_bindings must contain ResearchSpecialistPlanBinding values"
        )
    plan_refs = tuple(item.plan.plan_ref for item in bindings)
    if len(set(plan_refs)) != len(plan_refs):
        raise ResearchSpecialistSchedulerGraphError("duplicate specialist plan_ref")

    tasks_by_source: dict[
        str,
        tuple[ResearchSpecialistPlanBinding, SpecialistTaskRequest],
    ] = {}
    for binding in bindings:
        for task in binding.plan.tasks:
            if task.task_ref in tasks_by_source:
                raise ResearchSpecialistSchedulerGraphError(
                    "specialist task refs must be unique across plans"
                )
            tasks_by_source[task.task_ref] = (binding, task)

    capability_map = dict(capability_ref_by_task_type)
    max_attempts_map = dict(max_attempts_by_task_type or {})
    contract_versions = dict(contract_version_by_task_type)
    for _binding, task in tasks_by_source.values():
        capability_ref = capability_map.get(task.task_type_ref, "")
        _typed_ref(
            "scheduler capability for " + task.task_type_ref,
            capability_ref,
            "capability:",
        )
        attempts = max_attempts_map.get(task.task_type_ref, default_max_attempts)
        if isinstance(attempts, bool) or not isinstance(attempts, int) or attempts <= 0:
            raise ResearchSpecialistSchedulerGraphError(
                "max attempts must be a positive integer"
            )
        if task.task_type_ref not in contract_versions:
            raise ResearchSpecialistSchedulerGraphError(
                f"missing Scheduler contract version for {task.task_type_ref}"
            )
        contract_version = contract_versions[task.task_type_ref]
        if (
            isinstance(contract_version, bool)
            or not isinstance(contract_version, int)
            or contract_version <= 0
        ):
            raise ResearchSpecialistSchedulerGraphError(
                f"invalid contract version for {task.task_type_ref}"
            )

    task_ref_map = {
        source_ref: _scheduler_task_ref(command_ref, source_ref)
        for source_ref in sorted(tasks_by_source)
    }
    incoming: dict[str, list[SchedulerTaskDependency]] = {
        source_ref: [] for source_ref in tasks_by_source
    }
    for binding in bindings:
        for dependency in binding.plan.dependencies:
            _append_dependency(
                dependency,
                task_ref_map=task_ref_map,
                incoming=incoming,
            )
    for dependency in cross_plan_dependencies:
        if (
            dependency.task_ref not in tasks_by_source
            or dependency.depends_on_task_ref not in tasks_by_source
        ):
            raise ResearchSpecialistSchedulerGraphError(
                "cross-plan dependency references a task outside the project"
            )
        source_plan = tasks_by_source[dependency.task_ref][0].plan.plan_ref
        prerequisite_plan = tasks_by_source[
            dependency.depends_on_task_ref
        ][0].plan.plan_ref
        if source_plan == prerequisite_plan:
            raise ResearchSpecialistSchedulerGraphError(
                "cross-plan dependency must connect different specialist plans"
            )
        incoming[dependency.task_ref].append(
            SchedulerTaskDependency(
                task_ref=task_ref_map[dependency.depends_on_task_ref],
                kind=dependency.kind,
            )
        )

    scheduler_tasks: list[SchedulerTask] = []
    for source_ref, (binding, specialist_task) in tasks_by_source.items():
        dependencies = tuple(incoming[source_ref])
        parent_task_ref = dependencies[0].task_ref if len(dependencies) == 1 else ""
        context_refs = _unique_refs(
            (
                work_package_ref,
                binding.laboratory_ref,
                binding.plan.plan_ref,
                binding.plan.mission_ref,
                specialist_task.specialist_ref,
                specialist_task.conversation_ref,
                specialist_task.return_route_ref,
                specialist_task.task_ref,
                *specialist_task.context_refs,
            )
        )
        evidence_refs = _unique_refs(
            (
                binding.plan.plan_ref,
                specialist_task.task_ref,
                *specialist_task.evidence_refs,
                *(item.artifact_ref for item in specialist_task.input_artifact_refs),
            )
        )
        priority = min(100, max(0, specialist_task.priority))
        scheduler_tasks.append(
            SchedulerTask.plan(
                task_ref=task_ref_map[source_ref],
                command_ref=command_ref,
                task_kind_ref=_task_kind_ref(specialist_task.task_type_ref),
                capability_ref=capability_map[specialist_task.task_type_ref],
                contract_version=contract_versions[specialist_task.task_type_ref],
                priority=priority,
                max_attempts=max_attempts_map.get(
                    specialist_task.task_type_ref,
                    default_max_attempts,
                ),
                created_at=created_at,
                parent_task_ref=parent_task_ref,
                dependencies=dependencies,
                context_refs=context_refs,
                evidence_refs=evidence_refs,
            )
        )

    graph = SchedulerTaskGraph.create(
        graph_ref=_graph_ref(command_ref, plan_refs),
        command_ref=command_ref,
        created_at=created_at,
        tasks=scheduler_tasks,
    )
    return ResearchSpecialistSchedulerGraphProjection(
        schema=PROJECTION_SCHEMA,
        work_package_ref=work_package_ref,
        command_ref=command_ref,
        graph=graph,
        specialist_task_to_scheduler_task=task_ref_map,
        source_plan_refs=tuple(sorted(plan_refs)),
        requested_parallelism_hints=tuple(
            sorted(
                (binding.plan.plan_ref, binding.plan.requested_parallelism)
                for binding in bindings
            )
        ),
    )



def _validate_projection_for_registration(
    *,
    projection: ResearchSpecialistSchedulerGraphProjection,
    plan_bindings: Sequence[ResearchSpecialistPlanBinding],
    command_type_by_task_type: Mapping[str, type[object]],
    capability_ref_by_task_type: Mapping[str, str],
    contract_version_by_task_type: Mapping[str, int],
    catalog: SchedulerHandlerCatalog,
) -> None:
    """Require an exact HandlerCatalog proof before a graph can be persisted."""
    bindings = tuple(plan_bindings)
    resolved_capabilities = validate_specialist_handler_bindings(
        plan_bindings=bindings,
        command_type_by_task_type=command_type_by_task_type,
        capability_ref_by_task_type=capability_ref_by_task_type,
        contract_version_by_task_type=contract_version_by_task_type,
        catalog=catalog,
    )
    plan_refs = tuple(item.plan.plan_ref for item in bindings)
    if (
        len(plan_refs) != len(set(plan_refs))
        or set(plan_refs) != set(projection.source_plan_refs)
    ):
        raise ResearchSpecialistSchedulerGraphError(
            "source plan references differ from the validated plan bindings"
        )

    task_sources: dict[
        str,
        tuple[ResearchSpecialistPlanBinding, SpecialistTaskRequest],
    ] = {}
    for plan_binding in bindings:
        for specialist_task in plan_binding.plan.tasks:
            if specialist_task.task_ref in task_sources:
                raise ResearchSpecialistSchedulerGraphError(
                    "validated plan bindings contain duplicate specialist task refs"
                )
            task_sources[specialist_task.task_ref] = (plan_binding, specialist_task)

    identity_map = projection.specialist_task_to_scheduler_task
    if set(task_sources) != set(identity_map):
        raise ResearchSpecialistSchedulerGraphError(
            "projection task identities differ from the validated plan bindings"
        )

    expected_resolved_capabilities = {
        specialist_task.task_type_ref: capability_ref_by_task_type[
            specialist_task.task_type_ref
        ]
        for _plan_binding, specialist_task in task_sources.values()
    }
    if resolved_capabilities != expected_resolved_capabilities:
        raise ResearchSpecialistSchedulerGraphError(
            "HandlerCatalog resolution differs from the projected capability mapping"
        )
    expected_parallelism_hints = {
        item.plan.plan_ref: item.plan.requested_parallelism
        for item in bindings
    }
    if dict(projection.requested_parallelism_hints) != expected_parallelism_hints:
        raise ResearchSpecialistSchedulerGraphError(
            "projection parallelism hints differ from the validated source plans"
        )

    contract_versions = dict(contract_version_by_task_type)
    capabilities = dict(capability_ref_by_task_type)
    for specialist_task_ref, (
        plan_binding,
        specialist_task,
    ) in task_sources.items():
        scheduler_task_ref = identity_map[specialist_task_ref]
        expected_scheduler_task_ref = _scheduler_task_ref(
            projection.command_ref,
            specialist_task_ref,
        )
        if scheduler_task_ref != expected_scheduler_task_ref:
            raise ResearchSpecialistSchedulerGraphError(
                "specialist-to-Scheduler identity mapping is not deterministic"
            )
        try:
            scheduler_task = projection.graph.task(scheduler_task_ref)
        except SchedulerTaskGraphError as exc:
            raise ResearchSpecialistSchedulerGraphError(
                "projected Scheduler task is absent from its graph"
            ) from exc

        expected_context_refs = _unique_refs(
            (
                projection.work_package_ref,
                plan_binding.laboratory_ref,
                plan_binding.plan.plan_ref,
                plan_binding.plan.mission_ref,
                specialist_task.specialist_ref,
                specialist_task.conversation_ref,
                specialist_task.return_route_ref,
                specialist_task.task_ref,
                *specialist_task.context_refs,
            )
        )
        expected_evidence_refs = _unique_refs(
            (
                plan_binding.plan.plan_ref,
                specialist_task.task_ref,
                *specialist_task.evidence_refs,
                *(
                    item.artifact_ref
                    for item in specialist_task.input_artifact_refs
                ),
            )
        )
        if (
            scheduler_task.command_ref != projection.command_ref
            or scheduler_task.task_kind_ref
            != _task_kind_ref(specialist_task.task_type_ref)
            or scheduler_task.capability_ref
            != capabilities[specialist_task.task_type_ref]
            or scheduler_task.contract_version
            != contract_versions[specialist_task.task_type_ref]
            or scheduler_task.initial_priority
            != min(100, max(0, specialist_task.priority))
            or scheduler_task.effective_priority
            != min(100, max(0, specialist_task.priority))
            or set(scheduler_task.context_refs) != set(expected_context_refs)
            or set(scheduler_task.evidence_refs) != set(expected_evidence_refs)
        ):
            raise ResearchSpecialistSchedulerGraphError(
                "projected Scheduler task differs from its validated specialist task"
            )


async def register_research_specialist_scheduler_graph(
    *,
    projection: ResearchSpecialistSchedulerGraphProjection,
    plan_bindings: Sequence[ResearchSpecialistPlanBinding],
    command_type_by_task_type: Mapping[str, type[object]],
    capability_ref_by_task_type: Mapping[str, str],
    contract_version_by_task_type: Mapping[str, int],
    catalog: SchedulerHandlerCatalog,
    continuation_store: SchedulerInitialGraphWriter,
    scheduler_ref: str,
    source_transaction_ref: str,
) -> SchedulerDurableGraphSnapshot:
    """Validate the live handler key before persisting one initial graph.

    The PostgreSQL cellular writer is called only after every specialist task
    resolves against the active HandlerCatalog and the projection is checked
    against those exact source plans. PostgreSQL owns its DB-API connection;
    this function receives only the cellular writer port and verifies readback.
    """

    if not isinstance(projection, ResearchSpecialistSchedulerGraphProjection):
        raise TypeError("projection must be ResearchSpecialistSchedulerGraphProjection")
    _typed_ref("scheduler_ref", scheduler_ref, "scheduler:")
    _typed_ref("source_transaction_ref", source_transaction_ref, "")
    if projection.graph.graph_version != 1:
        raise ResearchSpecialistSchedulerGraphError(
            "only a version-one graph can be registered as an initial graph"
        )

    _validate_projection_for_registration(
        projection=projection,
        plan_bindings=plan_bindings,
        command_type_by_task_type=command_type_by_task_type,
        capability_ref_by_task_type=capability_ref_by_task_type,
        contract_version_by_task_type=contract_version_by_task_type,
        catalog=catalog,
    )
    snapshot_result = continuation_store.put_initial_graph(
        graph=projection.graph,
        scheduler_ref=scheduler_ref,
        source_transaction_ref=source_transaction_ref,
    )
    snapshot = (
        await snapshot_result
        if inspect.isawaitable(snapshot_result)
        else snapshot_result
    )
    if not isinstance(snapshot, SchedulerDurableGraphSnapshot):
        raise ResearchSpecialistSchedulerGraphError(
            "continuation store did not return a durable graph snapshot"
        )
    if (
        snapshot.command_ref != projection.command_ref
        or snapshot.scheduler_ref != scheduler_ref
        or snapshot.graph.graph_digest != projection.graph.graph_digest
        or snapshot.durable_revision != 1
    ):
        raise ResearchSpecialistSchedulerGraphError(
            "durable readback does not match the projected initial graph"
        )
    return snapshot


def _append_dependency(
    dependency: SpecialistTaskDependency,
    *,
    task_ref_map: Mapping[str, str],
    incoming: dict[str, list[SchedulerTaskDependency]],
) -> None:
    try:
        kind = _DEPENDENCY_KIND_MAP[dependency.kind]
        incoming[dependency.task_ref].append(
            SchedulerTaskDependency(
                task_ref=task_ref_map[dependency.depends_on_task_ref],
                kind=kind,
            )
        )
    except KeyError as exc:
        raise ResearchSpecialistSchedulerGraphError(
            "specialist dependency is missing or unsupported"
        ) from exc


def _scheduler_task_ref(command_ref: str, specialist_task_ref: str) -> str:
    payload = json.dumps(
        (command_ref, specialist_task_ref),
        ensure_ascii=True,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"scheduler-task:research-{digest[:24]}"


def _task_kind_ref(task_type_ref: str) -> str:
    digest = hashlib.sha256(task_type_ref.encode("utf-8")).hexdigest()
    return f"task-kind:specialist-{digest[:24]}"


def _graph_ref(command_ref: str, plan_refs: tuple[str, ...]) -> str:
    payload = json.dumps(
        (command_ref, *sorted(plan_refs)),
        ensure_ascii=True,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"scheduler-task-graph:research-{digest[:24]}"



def _unique_refs(values: Sequence[str]) -> tuple[str, ...]:
    refs = tuple(dict.fromkeys(values))
    for value in refs:
        _typed_ref("context/evidence reference", value, "")
    return refs


def _typed_ref(name: str, value: str, prefix: str) -> None:
    if (
        not isinstance(value, str)
        or not _TYPED_REF_RE.fullmatch(value)
        or (prefix and not value.startswith(prefix))
    ):
        expected = f" with prefix {prefix}" if prefix else ""
        raise ResearchSpecialistSchedulerGraphError(
            f"{name} must be a typed reference{expected}"
        )


def _utc(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ResearchSpecialistSchedulerGraphError(
            f"{name} must be a UTC timestamp ending in Z"
        )


__all__ = (
    "PROJECTION_SCHEMA",
    "ResearchProjectTaskDependency",
    "ResearchSpecialistPlanBinding",
    "ResearchSpecialistSchedulerGraphError",
    "ResearchSpecialistSchedulerGraphProjection",
    "SchedulerInitialGraphWriter",
    "project_specialist_plans_to_scheduler_graph",
    "register_research_specialist_scheduler_graph",
    "require_unique_sdf_pareto_candidate",
    "validate_specialist_handler_bindings",
)
