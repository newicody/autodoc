"""SDF-owned, pre-admission research-laboratory blueprint contracts.

The blueprints describe candidate composition from authoritative cellular
inventories and the Gare descriptor. They do not create providers, visit
bindings, Scheduler tasks, reservations, or execution authority.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from context.sdf_laboratory_catalog_0303 import SDFLaboratoryCatalogSnapshot
from context.specialist_multitask_model_0287 import (
    SpecialistTaskPlan,
    SpecialistTaskRequest,
)
from contracts.event import Event, EventType
from contracts.sdf_specialist import SDFPlanCandidate

SDF_OWNED_EXECUTOR_CATALOG_SCHEMA = (
    "missipy.research.sdf_owned_executor_catalog.v1"
)
SDF_OWNED_EXECUTOR_ENTRY_SCHEMA = (
    "missipy.research.sdf_owned_executor_catalog_entry.v1"
)
SDF_RESEARCH_LABORATORY_BLUEPRINT_SCHEMA = (
    "missipy.research.sdf_research_laboratory_blueprint.v1"
)
SDF_RESEARCH_LABORATORY_BLUEPRINT_SNAPSHOT_SCHEMA = (
    "missipy.research.sdf_research_laboratory_blueprint_snapshot.v1"
)

_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")


class SDFResearchLaboratoryBlueprintError(ValueError):
    """Raised when an SDF laboratory blueprint cannot be validated."""


def _text(name: str, value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SDFResearchLaboratoryBlueprintError(
            f"{name} must be non-empty text"
        )
    return value


def _typed_ref(name: str, value: object, prefix: str) -> str:
    text = _text(name, value)
    if _TYPED_REF_RE.fullmatch(text) is None or not text.startswith(prefix):
        raise SDFResearchLaboratoryBlueprintError(
            f"{name} must be a typed {prefix} reference"
        )
    return text


def _string_tuple(name: str, values: object) -> tuple[str, ...]:
    if not isinstance(values, (tuple, list)):
        raise SDFResearchLaboratoryBlueprintError(
            f"{name} must be an array of strings"
        )
    result = tuple(values)
    if any(not isinstance(item, str) or not item.strip() for item in result):
        raise SDFResearchLaboratoryBlueprintError(
            f"{name} must contain non-empty strings"
        )
    if len(result) != len(set(result)):
        raise SDFResearchLaboratoryBlueprintError(
            f"{name} must not contain duplicates"
        )
    return result


@dataclass(frozen=True, slots=True)
class SDFOwnedExecutorContext:
    """Identity and declared capability context read from one Gare-owned proxy."""

    component_ref: str
    capability_owner_ref: str
    execution_laboratory_ref: str
    capabilities: tuple[str, ...]
    backend: str
    provider_ref: str | None
    proxy_state: str
    admission_authority: str

    def __post_init__(self) -> None:
        _typed_ref("component_ref", self.component_ref, "component:")
        _typed_ref("capability_owner_ref", self.capability_owner_ref, "specialist:")
        _typed_ref(
            "execution_laboratory_ref",
            self.execution_laboratory_ref,
            "laboratory:",
        )
        object.__setattr__(
            self,
            "capabilities",
            _string_tuple("capabilities", self.capabilities),
        )
        _text("backend", self.backend)
        if self.provider_ref is not None:
            _typed_ref("provider_ref", self.provider_ref, "provider:")
        if self.proxy_state != "RUNNING":
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor proxy is not RUNNING"
            )
        if self.admission_authority != "scheduler":
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor admission authority is not Scheduler"
            )

    @classmethod
    def from_cell_response(
        cls,
        component_ref: str,
        response: object,
        *,
        sdf_component_ref: str,
        specialist_ref: str,
    ) -> SDFOwnedExecutorContext:
        """Accept only a correlated ComponentProxy context reply."""
        _typed_ref("component_ref", component_ref, "component:")
        _typed_ref("sdf_component_ref", sdf_component_ref, "component:")
        _typed_ref("specialist_ref", specialist_ref, "specialist:")
        if not isinstance(response, Event) or response.type is not EventType.CELL_MESSAGE:
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor response is not CELL_MESSAGE"
            )
        if (
            response.source != component_ref
            or response.dest != sdf_component_ref
            or response.data_handles
        ):
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor response identity or payload boundary differs"
            )
        payload = response.payload
        if not isinstance(payload, Mapping) or payload.get("ok") is not True:
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor context request was not successful"
            )
        context = payload.get("context")
        if not isinstance(context, Mapping):
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor ComponentProxy context is missing"
            )
        component = context.get("component")
        if not isinstance(component, Mapping):
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor component context is missing"
            )
        if context.get("proxy_state") != "RUNNING":
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor proxy is not RUNNING"
            )
        if component.get("component_ref") != component_ref:
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor context belongs to another component"
            )
        if component.get("capability_owner_ref") != specialist_ref:
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor context names another specialist owner"
            )
        capabilities = component.get("capabilities")
        if not isinstance(capabilities, (tuple, list)):
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor capabilities are missing"
            )
        provider_ref = component.get("provider_ref")
        if provider_ref is not None and not isinstance(provider_ref, str):
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor provider_ref must be text or None"
            )
        return cls(
            component_ref=component_ref,
            capability_owner_ref=specialist_ref,
            execution_laboratory_ref=component.get("execution_laboratory_ref"),
            capabilities=tuple(capabilities),
            backend=component.get("backend"),
            provider_ref=provider_ref,
            proxy_state=str(context.get("proxy_state")),
            admission_authority=component.get("admission_authority"),
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": SDF_OWNED_EXECUTOR_ENTRY_SCHEMA,
            "component_ref": self.component_ref,
            "capability_owner_ref": self.capability_owner_ref,
            "execution_laboratory_ref": self.execution_laboratory_ref,
            "capabilities": list(self.capabilities),
            "backend": self.backend,
            "provider_ref": self.provider_ref,
            "proxy_state": self.proxy_state,
            "admission_authority": self.admission_authority,
            "execution_eligibility": "not_proven",
            "visit_dispatched": False,
        }


@dataclass(frozen=True, slots=True)
class SDFOwnedExecutorCatalogSnapshot:
    """Invocation-scoped live context inventory of the SDF's owned children."""

    invocation_ref: str
    expected_component_refs: tuple[str, ...]
    entries: tuple[SDFOwnedExecutorContext, ...]
    failed_component_refs: tuple[str, ...]
    captured_at: str
    digest: str

    def __post_init__(self) -> None:
        _text("invocation_ref", self.invocation_ref)
        _text("captured_at", self.captured_at)
        expected = tuple(
            _typed_ref("expected component ref", item, "component:")
            for item in self.expected_component_refs
        )
        if not expected or len(expected) != len(set(expected)):
            raise SDFResearchLaboratoryBlueprintError(
                "expected_component_refs must be non-empty and unique"
            )
        entries = tuple(self.entries)
        if not all(isinstance(item, SDFOwnedExecutorContext) for item in entries):
            raise TypeError("entries must contain SDFOwnedExecutorContext values")
        entry_refs = tuple(item.component_ref for item in entries)
        if len(entry_refs) != len(set(entry_refs)):
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor snapshot contains duplicate components"
            )
        if tuple(item for item in expected if item in entry_refs) != entry_refs:
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor entries are not in canonical owner order"
            )
        failures = tuple(
            _typed_ref("failed component ref", item, "component:")
            for item in self.failed_component_refs
        )
        if len(failures) != len(set(failures)):
            raise SDFResearchLaboratoryBlueprintError(
                "failed_component_refs contains duplicates"
            )
        if set(entry_refs).intersection(failures):
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor entry and failure refs conflict"
            )
        if set(entry_refs).union(failures) != set(expected):
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor snapshot is incomplete or ambiguous"
            )
        object.__setattr__(self, "expected_component_refs", expected)
        object.__setattr__(self, "entries", entries)
        object.__setattr__(self, "failed_component_refs", failures)
        expected_digest = _owned_executor_digest(
            self.invocation_ref, expected, entries, failures
        )
        if self.digest != expected_digest:
            raise SDFResearchLaboratoryBlueprintError(
                "owned executor catalogue digest differs from its content"
            )

    @property
    def complete(self) -> bool:
        return not self.failed_component_refs

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": SDF_OWNED_EXECUTOR_CATALOG_SCHEMA,
            "invocation_ref": self.invocation_ref,
            "expected_component_refs": list(self.expected_component_refs),
            "entries": [item.to_mapping() for item in self.entries],
            "failed_component_refs": list(self.failed_component_refs),
            "complete": self.complete,
            "captured_at": self.captured_at,
            "digest": self.digest,
        }


def build_sdf_owned_executor_catalog_snapshot(
    invocation_ref: str,
    responses: Mapping[str, object],
    *,
    expected_component_refs: Sequence[str],
    captured_at: str,
    sdf_component_ref: str,
    specialist_ref: str,
) -> SDFOwnedExecutorCatalogSnapshot:
    """Aggregate current ComponentProxy contexts without dispatching visits."""
    expected = tuple(expected_component_refs)
    entries: list[SDFOwnedExecutorContext] = []
    failures: list[str] = []
    for component_ref in expected:
        response = responses.get(component_ref)
        try:
            entries.append(
                SDFOwnedExecutorContext.from_cell_response(
                    component_ref,
                    response,
                    sdf_component_ref=sdf_component_ref,
                    specialist_ref=specialist_ref,
                )
            )
        except (SDFResearchLaboratoryBlueprintError, TypeError, ValueError):
            failures.append(component_ref)
    digest = _owned_executor_digest(
        invocation_ref, expected, tuple(entries), tuple(failures)
    )
    return SDFOwnedExecutorCatalogSnapshot(
        invocation_ref=invocation_ref,
        expected_component_refs=expected,
        entries=tuple(entries),
        failed_component_refs=tuple(failures),
        captured_at=captured_at,
        digest=digest,
    )


@dataclass(frozen=True, slots=True)
class SDFResearchTaskBlueprint:
    """Pre-admission laboratory candidate for one immutable specialist task."""

    task: SpecialistTaskRequest
    candidate_laboratory_refs: tuple[str, ...]
    laboratory_ref: str | None
    executor_component_ref: str | None
    provider_ref: str | None
    backend: str | None
    contract_status: str
    provider_status: str
    handler_catalog_binding_status: str
    resource_profile_status: str
    execution_eligibility: str
    blockers: tuple[str, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.task, SpecialistTaskRequest):
            raise TypeError("task must be SpecialistTaskRequest")
        candidates = tuple(
            _typed_ref("candidate laboratory ref", item, "laboratory:")
            for item in self.candidate_laboratory_refs
        )
        if len(candidates) != len(set(candidates)):
            raise SDFResearchLaboratoryBlueprintError(
                "candidate_laboratory_refs must be unique"
            )
        object.__setattr__(self, "candidate_laboratory_refs", candidates)
        if self.laboratory_ref is not None:
            _typed_ref("laboratory_ref", self.laboratory_ref, "laboratory:")
            if self.laboratory_ref not in candidates:
                raise SDFResearchLaboratoryBlueprintError(
                    "selected laboratory must be one of the explicit candidates"
                )
        if self.executor_component_ref is not None:
            _typed_ref(
                "executor_component_ref",
                self.executor_component_ref,
                "component:",
            )
        if self.provider_ref is not None:
            _typed_ref("provider_ref", self.provider_ref, "provider:")
        if self.backend is not None:
            _text("backend", self.backend)
        for name in (
            "contract_status",
            "provider_status",
            "handler_catalog_binding_status",
            "resource_profile_status",
            "execution_eligibility",
        ):
            _text(name, getattr(self, name))
        blockers = _string_tuple("blockers", self.blockers)
        if not blockers:
            raise SDFResearchLaboratoryBlueprintError(
                "pre-admission task blueprint must retain its unresolved blockers"
            )
        object.__setattr__(self, "blockers", blockers)

    @property
    def task_ref(self) -> str:
        return self.task.task_ref

    def to_mapping(self) -> dict[str, object]:
        return {
            "task_ref": self.task.task_ref,
            "task_type_ref": self.task.task_type_ref,
            "capability": self.task.capability,
            "input_contract_ref": self.task.input_contract_ref,
            "output_contract_ref": self.task.expected_output_contract_ref,
            "candidate_laboratory_refs": list(self.candidate_laboratory_refs),
            "laboratory_ref": self.laboratory_ref,
            "executor_component_ref": self.executor_component_ref,
            "provider_ref": self.provider_ref,
            "backend": self.backend,
            "contract_status": self.contract_status,
            "provider_status": self.provider_status,
            "handler_catalog_binding_status": self.handler_catalog_binding_status,
            "resource_profile_status": self.resource_profile_status,
            "execution_eligibility": self.execution_eligibility,
            "blockers": list(self.blockers),
            "scheduler_binding_created": False,
            "scheduler_graph_created": False,
            "scheduler_admission_performed": False,
            "visit_dispatched": False,
        }


@dataclass(frozen=True, slots=True)
class SDFResearchPlanLaboratoryBlueprint:
    """One plan-level laboratory composition proposal; never a Scheduler binding."""

    plan: SpecialistTaskPlan
    task_blueprints: tuple[SDFResearchTaskBlueprint, ...]
    candidate_laboratory_refs: tuple[str, ...]
    laboratory_ref: str | None
    status: str
    blockers: tuple[str, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.plan, SpecialistTaskPlan):
            raise TypeError("plan must be SpecialistTaskPlan")
        tasks = tuple(self.task_blueprints)
        if not tasks or not all(
            isinstance(item, SDFResearchTaskBlueprint) for item in tasks
        ):
            raise SDFResearchLaboratoryBlueprintError(
                "task_blueprints must be non-empty and typed"
            )
        if tuple(item.task_ref for item in tasks) != tuple(
            item.task_ref for item in self.plan.tasks
        ):
            raise SDFResearchLaboratoryBlueprintError(
                "task blueprints must preserve the source plan task order"
            )
        object.__setattr__(self, "task_blueprints", tasks)
        candidates = tuple(
            _typed_ref("candidate laboratory ref", item, "laboratory:")
            for item in self.candidate_laboratory_refs
        )
        if len(candidates) != len(set(candidates)):
            raise SDFResearchLaboratoryBlueprintError(
                "plan candidate_laboratory_refs must be unique"
            )
        object.__setattr__(self, "candidate_laboratory_refs", candidates)
        if self.laboratory_ref is not None:
            _typed_ref("laboratory_ref", self.laboratory_ref, "laboratory:")
            if self.laboratory_ref not in candidates:
                raise SDFResearchLaboratoryBlueprintError(
                    "plan laboratory_ref must be one of its candidates"
                )
        if self.status != "blocked":
            raise SDFResearchLaboratoryBlueprintError(
                "SDF laboratory blueprints remain blocked before HandlerCatalog handoff"
            )
        object.__setattr__(self, "blockers", _string_tuple("blockers", self.blockers))
        if not self.blockers:
            raise SDFResearchLaboratoryBlueprintError(
                "blocked plan blueprint must retain explicit blockers"
            )

    @property
    def plan_ref(self) -> str:
        return self.plan.plan_ref

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": SDF_RESEARCH_LABORATORY_BLUEPRINT_SCHEMA,
            "plan": self.plan.to_mapping(),
            "plan_ref": self.plan.plan_ref,
            "mission_ref": self.plan.mission_ref,
            "specialist_ref": self.plan.specialist_ref,
            "requested_parallelism": self.plan.requested_parallelism,
            "task_blueprints": [
                item.to_mapping() for item in self.task_blueprints
            ],
            "candidate_laboratory_refs": list(self.candidate_laboratory_refs),
            "laboratory_ref": self.laboratory_ref,
            "status": self.status,
            "blockers": list(self.blockers),
            "scheduler_binding_created": False,
            "scheduler_graph_created": False,
            "scheduler_admission_performed": False,
        }


@dataclass(frozen=True, slots=True)
class SDFResearchLaboratoryBlueprintSnapshot:
    """Invocation-scoped blueprints retained in the SDF living work graph."""

    invocation_ref: str
    candidate: SDFPlanCandidate
    candidate_ref: str
    work_package_ref: str
    source_proposal_ref: str
    laboratory_catalog_digest: str
    owned_executor_catalog_digest: str
    plans: tuple[SDFResearchPlanLaboratoryBlueprint, ...]
    captured_at: str
    digest: str

    def __post_init__(self) -> None:
        _text("invocation_ref", self.invocation_ref)
        if not isinstance(self.candidate, SDFPlanCandidate):
            raise TypeError("candidate must be SDFPlanCandidate")
        _typed_ref("candidate_ref", self.candidate_ref, "sdf-candidate:")
        if (
            self.candidate.candidate_ref != self.candidate_ref
            or self.candidate.work_package_ref != self.work_package_ref
            or self.candidate.source_proposal_ref != self.source_proposal_ref
        ):
            raise SDFResearchLaboratoryBlueprintError(
                "blueprint snapshot identity differs from its source candidate"
            )
        _typed_ref("work_package_ref", self.work_package_ref, "research-work-package:")
        _typed_ref("source_proposal_ref", self.source_proposal_ref, "")
        for name in (
            "laboratory_catalog_digest",
            "owned_executor_catalog_digest",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
                raise SDFResearchLaboratoryBlueprintError(
                    f"{name} must be a lowercase SHA-256 digest"
                )
        _text("captured_at", self.captured_at)
        plans = tuple(self.plans)
        if not plans or not all(
            isinstance(item, SDFResearchPlanLaboratoryBlueprint) for item in plans
        ):
            raise SDFResearchLaboratoryBlueprintError(
                "plans must contain typed SDF research plan blueprints"
            )
        plan_refs = tuple(item.plan_ref for item in plans)
        if tuple(item.plan for item in plans) != self.candidate.plans:
            raise SDFResearchLaboratoryBlueprintError(
                "blueprint plans differ from the immutable source candidate"
            )
        if len(plan_refs) != len(set(plan_refs)):
            raise SDFResearchLaboratoryBlueprintError(
                "blueprint plan refs must be unique"
            )
        object.__setattr__(self, "plans", plans)
        expected = _blueprint_snapshot_digest(
            self.invocation_ref,
            self.candidate,
            self.candidate_ref,
            self.work_package_ref,
            self.source_proposal_ref,
            self.laboratory_catalog_digest,
            self.owned_executor_catalog_digest,
            plans,
            self.captured_at,
        )
        if self.digest != expected:
            raise SDFResearchLaboratoryBlueprintError(
                "SDF blueprint snapshot digest differs from its content"
            )

    @property
    def blocked_plan_refs(self) -> tuple[str, ...]:
        return tuple(item.plan_ref for item in self.plans if item.status == "blocked")

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": SDF_RESEARCH_LABORATORY_BLUEPRINT_SNAPSHOT_SCHEMA,
            "invocation_ref": self.invocation_ref,
            "candidate": _candidate_provenance_mapping(self.candidate),
            "candidate_ref": self.candidate_ref,
            "work_package_ref": self.work_package_ref,
            "source_proposal_ref": self.source_proposal_ref,
            "laboratory_catalog_digest": self.laboratory_catalog_digest,
            "owned_executor_catalog_digest": self.owned_executor_catalog_digest,
            "plans": [item.to_mapping() for item in self.plans],
            "blocked_plan_refs": list(self.blocked_plan_refs),
            "captured_at": self.captured_at,
            "digest": self.digest,
            "research_laboratories_built_as_runtime_components": False,
            "scheduler_bindings_created": False,
            "scheduler_graph_created": False,
            "scheduler_admission_performed": False,
        }


def build_sdf_research_laboratory_blueprint_snapshot(
    *,
    invocation_ref: str,
    candidate: SDFPlanCandidate,
    laboratory_catalog: SDFLaboratoryCatalogSnapshot,
    owned_executor_catalog: SDFOwnedExecutorCatalogSnapshot,
    specialist_descriptor: object,
    captured_at: str,
    sdf_component_ref: str,
    specialist_ref: str,
) -> SDFResearchLaboratoryBlueprintSnapshot:
    """Compose conservative per-plan blueprints from exact declared/live matches."""
    _text("invocation_ref", invocation_ref)
    if not isinstance(candidate, SDFPlanCandidate):
        raise TypeError("candidate must be SDFPlanCandidate")
    if not isinstance(laboratory_catalog, SDFLaboratoryCatalogSnapshot):
        raise TypeError("laboratory_catalog must be SDFLaboratoryCatalogSnapshot")
    if not isinstance(owned_executor_catalog, SDFOwnedExecutorCatalogSnapshot):
        raise TypeError(
            "owned_executor_catalog must be SDFOwnedExecutorCatalogSnapshot"
        )
    if (
        laboratory_catalog.invocation_ref != invocation_ref
        or owned_executor_catalog.invocation_ref != invocation_ref
    ):
        raise SDFResearchLaboratoryBlueprintError(
            "inventory snapshots belong to another invocation"
        )
    _text("captured_at", captured_at)
    _typed_ref("sdf_component_ref", sdf_component_ref, "component:")
    _typed_ref("specialist_ref", specialist_ref, "specialist:")

    descriptor = _descriptor_mapping(specialist_descriptor)
    descriptor_metadata = (
        descriptor.get("metadata") if isinstance(descriptor, Mapping) else None
    )
    descriptor_valid = (
        descriptor is not None
        and descriptor.get("schema") == "missipy.specialist.descriptor.v1"
        and descriptor.get("specialist_ref") == specialist_ref
        and isinstance(descriptor_metadata, Mapping)
        and descriptor_metadata.get("component_ref") == sdf_component_ref
        and isinstance(descriptor.get("capabilities"), (tuple, list))
    )
    executor_by_ref = {
        item.component_ref: item for item in owned_executor_catalog.entries
    }

    plans: list[SDFResearchPlanLaboratoryBlueprint] = []
    for plan in candidate.plans:
        if plan.specialist_ref != specialist_ref:
            raise SDFResearchLaboratoryBlueprintError(
                "candidate plan belongs to another specialist"
            )
        task_blueprints = tuple(
            _build_task_blueprint(
                task,
                laboratory_catalog=laboratory_catalog,
                laboratory_inventory_complete=laboratory_catalog.complete,
                executor_by_ref=executor_by_ref,
                executor_inventory_complete=owned_executor_catalog.complete,
                descriptor=descriptor if descriptor_valid else None,
                specialist_ref=specialist_ref,
            )
            for task in plan.tasks
        )
        resolved_lab_refs = tuple(
            dict.fromkeys(
                item.laboratory_ref
                for item in task_blueprints
                if item.laboratory_ref is not None
            )
        )
        candidate_lab_refs = tuple(
            dict.fromkeys(
                ref
                for item in task_blueprints
                for ref in item.candidate_laboratory_refs
            )
        )
        plan_blockers = list(
            dict.fromkeys(
                blocker
                for item in task_blueprints
                for blocker in item.blockers
            )
        )
        all_tasks_resolved = all(
            item.laboratory_ref is not None for item in task_blueprints
        )
        plan_laboratory_ref: str | None = None
        if len(resolved_lab_refs) > 1 or len(candidate_lab_refs) > 1:
            plan_blockers.append(
                "plan_spans_multiple_laboratories_and_requires_explicit_split"
            )
        elif all_tasks_resolved and len(resolved_lab_refs) == 1:
            plan_laboratory_ref = resolved_lab_refs[0]
        else:
            plan_blockers.append("plan_laboratory_not_uniquely_resolved")
        if not laboratory_catalog.complete:
            plan_blockers.append("laboratory_catalog_incomplete")
        if not owned_executor_catalog.complete:
            plan_blockers.append("owned_executor_catalog_incomplete")
        if not descriptor_valid:
            plan_blockers.append("sdf_gare_specialist_descriptor_not_available")
        plan_blockers.append("scheduler_handler_catalog_mapping_unresolved")
        plan_blockers.append("scheduler_resource_profile_not_resolved")
        plan_blockers.append("scheduler_admission_required")
        plans.append(
            SDFResearchPlanLaboratoryBlueprint(
                plan=plan,
                task_blueprints=task_blueprints,
                candidate_laboratory_refs=candidate_lab_refs,
                laboratory_ref=plan_laboratory_ref,
                status="blocked",
                blockers=tuple(dict.fromkeys(plan_blockers)),
            )
        )

    plan_values = tuple(plans)
    digest = _blueprint_snapshot_digest(
        invocation_ref,
        candidate,
        candidate.candidate_ref,
        candidate.work_package_ref,
        candidate.source_proposal_ref,
        laboratory_catalog.digest,
        owned_executor_catalog.digest,
        plan_values,
        captured_at,
    )
    return SDFResearchLaboratoryBlueprintSnapshot(
        invocation_ref=invocation_ref,
        candidate=candidate,
        candidate_ref=candidate.candidate_ref,
        work_package_ref=candidate.work_package_ref,
        source_proposal_ref=candidate.source_proposal_ref,
        laboratory_catalog_digest=laboratory_catalog.digest,
        owned_executor_catalog_digest=owned_executor_catalog.digest,
        plans=plan_values,
        captured_at=captured_at,
        digest=digest,
    )


def _build_task_blueprint(
    task: SpecialistTaskRequest,
    *,
    laboratory_catalog: SDFLaboratoryCatalogSnapshot,
    laboratory_inventory_complete: bool,
    executor_by_ref: Mapping[str, SDFOwnedExecutorContext],
    executor_inventory_complete: bool,
    descriptor: Mapping[str, Any] | None,
    specialist_ref: str,
) -> SDFResearchTaskBlueprint:
    candidates: list[str] = []
    blockers: list[str] = []
    if not laboratory_inventory_complete or not executor_inventory_complete:
        blockers.append("cellular_inventory_incomplete")
    generic_matches = tuple(
        entry
        for entry in laboratory_catalog.entries
        if task.capability in entry.capabilities
    )
    for entry in generic_matches:
        if entry.laboratory_ref not in candidates:
            candidates.append(entry.laboratory_ref)
        if not entry.enabled or entry.availability != "declared":
            blockers.append("configured_laboratory_disabled_or_unavailable")
        if entry.load_status != "ready" or entry.execution_backend == "not_configured":
            blockers.append("configured_laboratory_provider_not_connected")
        blockers.append("configured_laboratory_io_contracts_not_declared")

    gare_matches: list[
        tuple[
            str,
            str,
            SDFOwnedExecutorContext | None,
            str,
            tuple[str, ...],
        ]
    ] = []
    if descriptor is not None:
        raw_capabilities = descriptor.get("capabilities")
        if isinstance(raw_capabilities, (tuple, list)):
            for raw in raw_capabilities:
                if not isinstance(raw, Mapping):
                    continue
                metadata = raw.get("metadata")
                if not isinstance(metadata, Mapping):
                    continue
                raw_aliases = metadata.get("executor_capabilities")
                aliases = (
                    tuple(item for item in raw_aliases.split(";") if item)
                    if isinstance(raw_aliases, str)
                    else ()
                )
                declared_capability = raw.get("capability")
                matched = (
                    task.capability == declared_capability
                    or task.capability in aliases
                )
                if not matched:
                    continue
                if (
                    metadata.get("declaring_specialist_ref") != specialist_ref
                    or metadata.get("dispatch_boundary") != "scheduler.cell_message"
                ):
                    blockers.append("gare_capability_ownership_or_dispatch_mismatch")
                    continue
                executor_ref = metadata.get("executor_component_ref")
                laboratory_ref = metadata.get("executor_laboratory_ref")
                if (
                    not isinstance(executor_ref, str)
                    or not executor_ref.startswith("component:")
                    or not isinstance(laboratory_ref, str)
                    or not laboratory_ref.startswith("laboratory:")
                ):
                    blockers.append("gare_capability_executor_or_laboratory_missing")
                    continue
                executor = executor_by_ref.get(executor_ref)
                accepted_inputs = raw.get("accepted_input_contract_refs")
                produced_outputs = raw.get("produced_output_contract_refs")
                if not isinstance(accepted_inputs, (tuple, list)) or not isinstance(
                    produced_outputs, (tuple, list)
                ):
                    contract_status = "not_declared"
                elif (
                    task.input_contract_ref in accepted_inputs
                    and task.expected_output_contract_ref in produced_outputs
                ):
                    contract_status = "declared_by_executor_group"
                else:
                    contract_status = "mismatch"
                gare_matches.append(
                    (
                        executor_ref,
                        laboratory_ref,
                        executor,
                        contract_status,
                        aliases,
                    )
                )
                if laboratory_ref not in candidates:
                    candidates.append(laboratory_ref)

    resolved_matches: list[
        tuple[str, str, SDFOwnedExecutorContext, str]
    ] = []
    for (
        executor_ref,
        laboratory_ref,
        executor,
        contract_status,
        grouped_capabilities,
    ) in gare_matches:
        if executor is None:
            blockers.append("gare_owned_executor_context_unavailable")
            continue
        if (
            executor.capability_owner_ref != specialist_ref
            or executor.execution_laboratory_ref != laboratory_ref
        ):
            blockers.append("gare_owned_executor_live_identity_mismatch")
            continue
        required_executor_capabilities = (
            grouped_capabilities
            if grouped_capabilities
            else (task.capability,)
        )
        if not set(required_executor_capabilities).issubset(
            executor.capabilities
        ):
            blockers.append("gare_owned_executor_does_not_confirm_capability")
            continue
        # The root descriptor's grouped contract is the only declared I/O
        # envelope for these aliases; no per-alias contract is fabricated.
        if contract_status != "declared_by_executor_group":
            blockers.append("gare_executor_group_io_contract_mismatch")
            continue
        if laboratory_inventory_complete and executor_inventory_complete:
            resolved_matches.append(
                (executor_ref, laboratory_ref, executor, contract_status)
            )
        else:
            blockers.append("cellular_inventory_incomplete")

    selected_laboratory_ref: str | None = None
    selected_executor_ref: str | None = None
    selected_provider_ref: str | None = None
    selected_backend: str | None = None
    contract_status = "not_resolved"
    provider_status = "not_proven"
    if len(resolved_matches) == 1 and len(candidates) == 1:
        (
            selected_executor_ref,
            selected_laboratory_ref,
            executor,
            contract_status,
        ) = resolved_matches[0]
        selected_provider_ref = executor.provider_ref
        selected_backend = executor.backend
        provider_status = (
            "provider_identity_observed"
            if executor.provider_ref is not None
            else "component_backend_observed"
        )
    elif len(resolved_matches) > 1 or len(candidates) > 1:
        blockers.append("laboratory_or_executor_candidate_is_ambiguous")
    elif gare_matches and not resolved_matches:
        blockers.append("gare_executor_capability_or_contract_not_confirmed")
    elif not generic_matches and not gare_matches:
        blockers.append("no_exact_laboratory_capability_match")

    blockers.extend(
        (
            "scheduler_handler_catalog_mapping_unresolved",
            "scheduler_resource_profile_not_resolved",
            "scheduler_admission_required",
            "provider_execution_not_proven",
        )
    )
    return SDFResearchTaskBlueprint(
        task=task,
        candidate_laboratory_refs=tuple(candidates),
        laboratory_ref=selected_laboratory_ref,
        executor_component_ref=selected_executor_ref,
        provider_ref=selected_provider_ref,
        backend=selected_backend,
        contract_status=contract_status,
        provider_status=provider_status,
        handler_catalog_binding_status="unresolved",
        resource_profile_status="unresolved",
        execution_eligibility="not_proven",
        blockers=tuple(dict.fromkeys(blockers)),
    )


def _descriptor_mapping(value: object) -> Mapping[str, Any] | None:
    if isinstance(value, Mapping):
        return value
    to_mapping = getattr(value, "to_mapping", None)
    if not callable(to_mapping):
        return None
    result = to_mapping()
    return result if isinstance(result, Mapping) else None


def _owned_executor_digest(
    invocation_ref: str,
    expected_component_refs: tuple[str, ...],
    entries: tuple[SDFOwnedExecutorContext, ...],
    failures: tuple[str, ...],
) -> str:
    payload = {
        "schema": SDF_OWNED_EXECUTOR_CATALOG_SCHEMA,
        "invocation_ref": invocation_ref,
        "expected_component_refs": list(expected_component_refs),
        "entries": [item.to_mapping() for item in entries],
        "failed_component_refs": list(failures),
    }
    encoded = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _candidate_provenance_mapping(
    candidate: SDFPlanCandidate,
) -> dict[str, object]:
    """Retain candidate provenance once; task plans are serialized by blueprints."""
    return {
        "schema": candidate.schema,
        "candidate_ref": candidate.candidate_ref,
        "source_proposal_ref": candidate.source_proposal_ref,
        "work_package_ref": candidate.work_package_ref,
        "created_at": candidate.created_at,
        "depth": candidate.depth,
        "rationale": candidate.rationale,
        "parent_candidate_ref": candidate.parent_candidate_ref,
        "context_refs": list(candidate.context_refs),
        "evidence_refs": list(candidate.evidence_refs),
    }


def _blueprint_snapshot_digest(
    invocation_ref: str,
    candidate: SDFPlanCandidate,
    candidate_ref: str,
    work_package_ref: str,
    source_proposal_ref: str,
    laboratory_catalog_digest: str,
    owned_executor_catalog_digest: str,
    plans: tuple[SDFResearchPlanLaboratoryBlueprint, ...],
    captured_at: str,
) -> str:
    payload = {
        "schema": SDF_RESEARCH_LABORATORY_BLUEPRINT_SNAPSHOT_SCHEMA,
        "invocation_ref": invocation_ref,
        "candidate": _candidate_provenance_mapping(candidate),
        "candidate_ref": candidate_ref,
        "work_package_ref": work_package_ref,
        "source_proposal_ref": source_proposal_ref,
        "laboratory_catalog_digest": laboratory_catalog_digest,
        "owned_executor_catalog_digest": owned_executor_catalog_digest,
        "plans": [item.to_mapping() for item in plans],
        "captured_at": captured_at,
    }
    encoded = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


__all__ = (
    "SDF_OWNED_EXECUTOR_CATALOG_SCHEMA",
    "SDF_OWNED_EXECUTOR_ENTRY_SCHEMA",
    "SDF_RESEARCH_LABORATORY_BLUEPRINT_SCHEMA",
    "SDF_RESEARCH_LABORATORY_BLUEPRINT_SNAPSHOT_SCHEMA",
    "SDFOwnedExecutorCatalogSnapshot",
    "SDFOwnedExecutorContext",
    "SDFResearchLaboratoryBlueprintError",
    "SDFResearchLaboratoryBlueprintSnapshot",
    "SDFResearchPlanLaboratoryBlueprint",
    "SDFResearchTaskBlueprint",
    "build_sdf_owned_executor_catalog_snapshot",
    "build_sdf_research_laboratory_blueprint_snapshot",
)
