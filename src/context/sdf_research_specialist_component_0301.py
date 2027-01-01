"""Cellular intake boundary for the first SDF analysis request."""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import struct
from collections.abc import AsyncGenerator, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any, cast

from context.context_revision_sql_authority_0287 import (
    CONTEXT_AUTHORITY_OBJECT_SCHEMA,
    CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    VECTOR_PROJECTION_METADATA_SCHEMA,
    ContextAuthorityObject,
    ContextRevision,
    ContextRevisionMembership,
    VectorProjectionMetadata,
)
from context.github_research_love_intake_persistence_0287 import (
    load_github_research_love_intake_cellular,
)
from context.llm_access_component_0302 import LLMAccessCellClient
from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from context.sdf_initial_analysis_persistence_0307 import (
    SDFInitialAnalysisIntent,
    SDFInitialAnalysisResult,
    load_sdf_initial_analysis_intent_cellular,
    load_sdf_initial_analysis_result_cellular,
    persist_sdf_initial_analysis_intent_cellular,
    persist_sdf_initial_analysis_result_cellular,
)
from context.sdf_intake_invocation_persistence_0301 import (
    load_sdf_intake_invocation_cellular,
    load_sdf_intake_invocation_status_cellular,
    persist_sdf_intake_invocation_status_cellular,
)
from context.sdf_laboratory_catalog_0303 import (
    SDF_LABORATORY_COMPONENT_REFS,
    SDFLaboratoryCatalogSnapshot,
    build_sdf_laboratory_catalog_snapshot,
)
from context.sdf_research_laboratory_blueprint import (
    SDFOwnedExecutorCatalogSnapshot,
    SDFResearchLaboratoryBlueprintSnapshot,
    build_sdf_owned_executor_catalog_snapshot,
    build_sdf_research_laboratory_blueprint_snapshot,
)
from context.sdf_search_operation_persistence_0308 import (
    load_sdf_cell_operation_result_cellular,
    persist_sdf_cell_operation_result_cellular,
)
from context.specialist_e5_cell_client import (
    SpecialistE5CellClient,
    SpecialistE5Embedding,
)
from context.specialist_e5_component import (
    SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_KIND,
    SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_SCHEMA,
    SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_KIND,
    SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_SCHEMA,
    SPECIALIST_SDF_E5_COMPONENT_REF,
)
from context.specialist_laboratory_request_codec_0289 import (
    specialist_task_request_from_mapping,
)
from context.specialist_memory_qdrant_cell_client import (
    SpecialistMemoryQdrantCellClient,
)
from context.specialist_multitask_model_0287 import (
    SPECIALIST_TASK_PLAN_SCHEMA,
    SpecialistTaskPlan,
)
from contracts.component import Component
from contracts.event import CellMessageResponse, Event, EventType, Request
from contracts.inference import InferenceResult
from contracts.laboratory_research_consultation import (
    LABORATORY_RESEARCH_CONSULTATION_KIND,
    LaboratoryResearchConsultationContractError,
    LaboratoryResearchConsultationRequest,
    LaboratoryResearchConsultationResult,
    LaboratoryResearchConsultationTask,
)
from contracts.poubelle_intake import (
    GIT_EXCHANGE_COMPONENT_REF,
    POUBELLE_COMPONENT_REF,
    POUBELLE_INTAKE_PARAMETERS_SCHEMA,
    POUBELLE_INTAKE_REQUEST_KIND,
    POUBELLE_INTAKE_REQUEST_SCHEMA,
    POUBELLE_INTAKE_REQUEST_TIMEOUT_SECONDS,
    POUBELLE_INTAKE_RESULT_KIND,
    POUBELLE_INTAKE_RESULT_SCHEMA,
    SDF_POUBELLE_CANDIDATE_KIND,
    SDF_POUBELLE_CANDIDATE_SCHEMA,
)
from contracts.research_scientist import ResearchScientist
from contracts.sdf_initial_analysis_0307 import (
    SDFInitialAnalysisContractError,
    sdf_initial_analysis_from_json,
)
from contracts.sdf_intake_invocation_0301 import (
    SDF_INTAKE_INVOCATION_ACK_KIND,
    SDF_INTAKE_INVOCATION_ACK_SCHEMA,
    SDF_INTAKE_INVOCATION_COMMAND_KIND,
    SDF_INTAKE_INVOCATION_COMMAND_SCHEMA,
    SDF_INTAKE_INVOCATION_RESULT_SCHEMA,
    SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
    SDFIntakeInvocationRequest,
    sdf_intake_invocation_request_from_mapping,
)
from contracts.sdf_specialist import (
    SDF_ASSESSMENT_SCHEMA,
    SDF_CANDIDATE_SCHEMA,
    SDF_CONSULTATION_SCHEMA,
    SDF_SCORE_SCHEMA,
    SDF_SEARCH_BUDGET_SCHEMA,
    SDFCandidateAssessment,
    SDFConsultation,
    SDFMetricScore,
    SDFPlanCandidate,
    SDFSearchBudget,
)
from contracts.sdf_specialist_codec import sdf_plan_candidate_to_mapping
from contracts.sdf_specialist_recovery import build_sdf_intake_run_identity
from contracts.sdf_scheduler_report_0311 import (
    build_sdf_scheduler_report_submission,
)
from contracts.sdf_specialist_recovery_codec import sdf_canonical_mapping_digest
from contracts.specialist_e5_profile import (
    E5DistanceMetric,
    E5EmbeddingSpace,
    E5MemoryType,
    E5Pooling,
    SpecialistE5Profile,
)
from contracts.specialist_memory_space import SpecialistMemorySpace
from experts.sdf_research_specialist import (
    SDFResearchSpecialist,
    SDFVariantBatch,
    sdf_research_result_from_finished_checkpoint,
)
from experts.sdf_research_specialist_codec import sdf_research_result_to_mapping

SDF_E5_RUNTIME_IDENTITY_TIMEOUT_SECONDS = 180.0
SDF_PROBLEM_PASSAGE_SCHEMA = "missipy.sdf.specialist_memory_passage.problems.v1"
SDF_PROBLEM_PASSAGE_RECEIPT_SCHEMA = "missipy.sdf.specialist_memory_passage_receipt.v1"
SDF_SPECIALIST_MEMORY_RECALL_SCHEMA = "missipy.sdf.specialist_memory_recall.v1"


@dataclass(frozen=True, slots=True)
class _SDFInitialAnalysisSettings:
    model_ref: str
    allow_experimental: bool
    timeout_seconds: float
    max_calls_per_invocation: int
    max_prompt_chars: int


def _config_bool(name: str, value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in {"true", "yes", "1", "on"}:
            return True
        if normalized in {"false", "no", "0", "off"}:
            return False
    raise ValueError(f"{name} must be an explicit boolean")


def _config_int(name: str, value: object) -> int:
    if isinstance(value, bool):
        raise TypeError(f"{name} must be an integer")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        normalized = value.strip()
        if normalized.isdecimal():
            return int(normalized)
    raise ValueError(f"{name} must be an integer")


def _initial_analysis_settings(
    raw: Mapping[str, Any] | None,
    llm_bindings: tuple[tuple[str, str, str], ...],
) -> _SDFInitialAnalysisSettings | None:
    if raw is None:
        return None
    if not isinstance(raw, Mapping):
        raise TypeError("initial_analysis settings must be a mapping")
    enabled = _config_bool("initial_analysis.enabled", raw.get("enabled"))
    if not enabled:
        return None
    model_ref = raw.get("model_ref")
    allow_experimental = _config_bool(
        "initial_analysis.allow_experimental",
        raw.get("allow_experimental"),
    )
    timeout_value = raw.get("timeout_seconds")
    calls_value = raw.get("max_calls_per_invocation")
    prompt_limit_value = raw.get("max_prompt_chars")
    try:
        timeout_seconds = float(timeout_value)
    except (TypeError, ValueError) as exc:
        raise ValueError("initial_analysis.timeout_seconds must be numeric") from exc
    if (
        isinstance(timeout_value, bool)
        or not math.isfinite(timeout_seconds)
        or timeout_seconds <= 0
    ):
        raise ValueError("initial_analysis.timeout_seconds must be positive")
    max_calls = _config_int(
        "initial_analysis.max_calls_per_invocation",
        calls_value,
    )
    max_prompt_chars = _config_int(
        "initial_analysis.max_prompt_chars",
        prompt_limit_value,
    )
    if max_calls != 1:
        raise ValueError(
            "initial_analysis.max_calls_per_invocation must equal one"
        )
    if max_prompt_chars < 1:
        raise ValueError("initial_analysis.max_prompt_chars must be positive")
    if (
        not isinstance(model_ref, str)
        or not model_ref.startswith("model:")
        or any(character.isspace() for character in model_ref)
    ):
        raise ValueError("initial_analysis.model_ref must be a model reference")
    binding = next(
        (item for item in llm_bindings if item[0] == model_ref),
        None,
    )
    if binding is not None and binding[2] == "experimental" and not allow_experimental:
        raise ValueError(
            "an experimental SDF LLM requires explicit allow_experimental=true"
        )
    return _SDFInitialAnalysisSettings(
        model_ref=model_ref,
        allow_experimental=allow_experimental,
        timeout_seconds=timeout_seconds,
        max_calls_per_invocation=max_calls,
        max_prompt_chars=max_prompt_chars,
    )



def _sdf_search_budget_settings(
    raw: Mapping[str, Any] | None,
) -> SDFSearchBudget | None:
    """Load operator-supplied business limits; never invent production values."""
    if raw is None:
        return None
    if not isinstance(raw, Mapping):
        raise TypeError("[specialists][sdf][research] must be a mapping")
    required = {
        "max_candidates",
        "max_depth",
        "max_model_calls",
        "max_consultations",
        "max_tool_calls",
    }
    if set(raw) != required:
        raise ValueError(
            "[specialists][sdf][research] must define exactly the five "
            "SDFSearchBudget limits; no production defaults are available"
        )
    return SDFSearchBudget(
        schema=SDF_SEARCH_BUDGET_SCHEMA,
        max_candidates=_config_int("research.max_candidates", raw["max_candidates"]),
        max_depth=_config_int("research.max_depth", raw["max_depth"]),
        max_model_calls=_config_int(
            "research.max_model_calls", raw["max_model_calls"]
        ),
        max_consultations=_config_int(
            "research.max_consultations", raw["max_consultations"]
        ),
        max_tool_calls=_config_int("research.max_tool_calls", raw["max_tool_calls"]),
    )


def _build_sdf_initial_analysis_prompt(
    *,
    request: SDFIntakeInvocationRequest,
    authoritative_issue: Mapping[str, Any],
    parsed_request: Mapping[str, Any],
    orientation: Mapping[str, Any],
    task: Any,
    laboratory_catalog: SDFLaboratoryCatalogSnapshot,
    owned_executor_catalog: SDFOwnedExecutorCatalogSnapshot,
    blueprints: SDFResearchLaboratoryBlueprintSnapshot,
    memory_provision_status: str,
    problem_memory_status: str,
    problem_memory_recall: Mapping[str, Any] | None,
    machine_context: Mapping[str, object],
    max_prompt_chars: int,
) -> str:
    """Build a bounded prompt from verified inputs and partial inventories."""
    task_context = {
        "task_ref": getattr(task, "task_ref", None),
        "objective": getattr(task, "objective", None),
        "capability": getattr(task, "capability", None),
        "task_type_ref": getattr(task, "task_type_ref", None),
        "context_refs": list(getattr(task, "context_refs", ())),
        "evidence_refs": list(getattr(task, "evidence_refs", ())),
    }
    source_context = {
        "schema": "missipy.research.sdf_initial_analysis_input.v1",
        "invocation_ref": request.invocation_ref,
        "human_authoritative_request": {
            "issue_ref": authoritative_issue.get("issue_ref"),
            "title": authoritative_issue.get("title"),
            "body": authoritative_issue.get("body"),
            "parsed_request": dict(parsed_request),
        },
        "copilot_orientation_hint": {
            "authority": "advisory_only",
            "proposal": dict(orientation),
        },
        "research_task": task_context,
        "laboratory_catalog": laboratory_catalog.to_mapping(),
        "owned_executor_catalog": owned_executor_catalog.to_mapping(),
        "laboratory_blueprints": blueprints.to_mapping(),
        "machine_context": dict(machine_context),
        "memory": {
            "provision_status": memory_provision_status,
            "problem_passage_status": problem_memory_status,
            "recall_status": (
                problem_memory_recall.get("status", "not_requested")
                if isinstance(problem_memory_recall, Mapping)
                else "not_requested"
            ),
            "recalled_problem_passages": (
                list(problem_memory_recall.get("results", []))
                if isinstance(problem_memory_recall, Mapping)
                and isinstance(problem_memory_recall.get("results", []), list)
                else []
            ),
        },
        "optional_services": [
            {
                "name": "Relay",
                "required": False,
                "availability": "not_observed",
                "component_ref": None,
                "purpose": (
                    "potential equipment and development-learning environment "
                    "for the first Gare laboratory; verify before relying on it"
                ),
            },
            {
                "name": "Metro Opera",
                "required": False,
                "availability": "not_observed",
                "component_ref": None,
                "purpose": (
                    "potential optional services; verify before relying on them"
                ),
            },
            {
                "name": "Kiosk",
                "required": False,
                "availability": "not_observed",
                "component_ref": None,
                "purpose": (
                    "potential immutable component and capability catalogue; "
                    "verify before relying on it"
                ),
            },
        ],
    }
    instructions = (
        "Tu es le spécialiste scientifique SDF. Analyse la demande humaine "
        "autorisée et l'orientation Copilot consultative fournie séparément. "
        "La demande humaine est l'autorité ; Copilot n'est qu'une piste à "
        "examiner, éventuellement contredire. Les inventaires de laboratoires "
        "et d'exécutants peuvent être partiels : une entrée absente, échouée, "
        "déclarée ou non vérifiée ne prouve jamais une capacité exécutable. "
        "Relay, Metro Opera et Kiosk sont facultatifs et non observés dans "
        "ce runtime : ne suppose pas qu'ils sont déployés ou joignables. Leur "
        "absence ou leur indisponibilité ne doit pas empêcher ton analyse. "
        "Les mesures matérielles sont des observations physiques uniquement : "
        "elles ne prouvent jamais une capacité ou une admission Scheduler. "
        "La télémétrie noyau est résumée par des compteurs ; n'infère aucune "
        "identité de processus et ne demande ni PID ni ligne de commande. "
        "Une source machine absente ou indisponible limite le contexte sans "
        "bloquer l'analyse. Les souvenirs récupérés sont des expériences "
        "antérieures sourcées, pas des vérités définitives. N'invente ni "
        "composant, ni logiciel disponible, ni preuve, ni visite, ni autorisation. "
        "Produis une proposition scientifique initiale, pas un plan admis ni "
        "une exécution. Réponds uniquement par un objet JSON strict contenant "
        "exactement les clés schema, understanding, orientation_assessment, "
        "research_axes, assumptions, unknowns, questions, next_steps et "
        "resource_needs. schema vaut missipy.research.sdf_initial_analysis.v1. "
        "research_axes contient de 1 à 6 objets title/objective/rationale. "
        "Les cinq autres champs de liste contiennent au plus 8 chaînes ; "
        "next_steps en contient au moins une. Aucun champ d'autorisation ou "
        "de disponibilité ne doit être ajouté.\n\n"
        "DONNÉES SOURCÉES (JSON) :\n"
    )
    prompt = instructions + json.dumps(
        source_context,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    if len(prompt) > max_prompt_chars:
        memory_context = source_context["memory"]
        if memory_context["recalled_problem_passages"]:
            memory_context["recalled_problem_passages"] = []
            memory_context["recall_status"] = "omitted_prompt_limit"
            if isinstance(problem_memory_recall, dict):
                problem_memory_recall["status"] = "omitted_prompt_limit"
                problem_memory_recall["results"] = []
                problem_memory_recall["receipt"] = {
                    "status": "omitted_prompt_limit",
                    "source_refs": [],
                    "prompt_limit_applied": True,
                }
            prompt = instructions + json.dumps(
                source_context,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
    if len(prompt) > max_prompt_chars:
        raise ValueError(
            "SDF initial-analysis prompt exceeds its configured character limit"
        )
    return prompt


_SDF_E5_MEMORY_TYPES = (
    "concepts",
    "methods",
    "evidence",
    "experiences",
    "problems",
    "evaluation",
)
_SDF_E5_IDENTITY_FIELDS = frozenset(
    {
        "model_id",
        "model_revision",
        "tokenizer_id",
        "tokenizer_revision",
        "preprocessing_revision",
        "pooling",
        "dimension",
        "normalized",
        "query_prefix",
        "passage_prefix",
        "max_sequence_length",
        "distance_metric",
    }
)


class SDFResearchSpecialistComponentError(RuntimeError):
    """Raised when an SDF intake message fails its durable provenance checks."""


class SDFResearchSpecialistComponent(Component):
    """Validate intake and produce a pre-admission SDF research interpretation.

    The initial structured proposal uses existing proxy-bound LLM, E5,
    PostgreSQL and optional Qdrant clients. Optional services and incomplete
    catalogues enrich the context but never gate the analysis.
    """

    name = SDF_RESEARCH_SPECIALIST_COMPONENT_REF

    def __init__(
        self,
        *,
        llm_access_bindings: tuple[tuple[str, str, str], ...] = (),
        executor_component_refs: tuple[str, ...] = (
            "component:specialist-love-concept-affect",
            "component:specialist-love-relational-dynamics",
        ),
        qdrant_memory_enabled: bool = False,
        e5_component_ref: str = SPECIALIST_SDF_E5_COMPONENT_REF,
        initial_analysis_settings: Mapping[str, Any] | None = None,
        research_settings: Mapping[str, Any] | None = None,
    ) -> None:
        if not isinstance(qdrant_memory_enabled, bool):
            raise TypeError("qdrant_memory_enabled must be a boolean")
        if (
            not isinstance(e5_component_ref, str)
            or not e5_component_ref.startswith("component:")
            or any(character.isspace() for character in e5_component_ref)
        ):
            raise ValueError("e5_component_ref must be a typed component reference")
        self._qdrant_memory_enabled = qdrant_memory_enabled
        self._e5_component_ref = e5_component_ref
        executor_refs = tuple(executor_component_refs)
        if (
            any(
                not isinstance(ref, str)
                or not ref.startswith("component:")
                or any(character.isspace() for character in ref)
                for ref in executor_refs
            )
            or len(executor_refs) != len(set(executor_refs))
        ):
            raise ValueError(
                "executor_component_refs must be unique component references"
            )
        self._executor_component_refs = executor_refs
        bindings = tuple(llm_access_bindings)
        seen_models: set[str] = set()
        seen_components: set[str] = set()
        for binding in bindings:
            if (
                not isinstance(binding, tuple)
                or len(binding) != 3
                or not isinstance(binding[0], str)
                or not binding[0].startswith("model:")
                or not isinstance(binding[1], str)
                or not binding[1].startswith("component:")
                or binding[2] not in {"experimental", "qualified"}
            ):
                raise ValueError(
                    "LLM bindings must be (model_ref, component_ref, qualification)"
                )
            if binding[0] in seen_models:
                raise ValueError("LLM model references must be unique")
            seen_models.add(binding[0])
            if binding[1] in seen_components:
                raise ValueError("each LLM model must have its own component")
            seen_components.add(binding[1])
        self._llm_access_bindings = bindings
        self._initial_analysis_settings = _initial_analysis_settings(
            initial_analysis_settings,
            bindings,
        )
        self._research_budget = _sdf_search_budget_settings(research_settings)
        initial_model_bound = (
            self._initial_analysis_settings is not None
            and any(
                item[0] == self._initial_analysis_settings.model_ref
                for item in bindings
            )
        )
        self._initial_analysis_model_bound = initial_model_bound
        self._initial_analysis_status = (
            "ready"
            if initial_model_bound
            else "waiting_model_binding"
            if self._initial_analysis_settings is not None
            else "disabled"
        )
        self._last_initial_analysis: dict[str, object] | None = None
        self._last_initial_analysis_receipt: dict[str, object] | None = None
        self._last_initial_analysis_error_type: str | None = None
        self._last_research_status = (
            "waiting_budget_configuration"
            if self._initial_analysis_settings is not None
            else "disabled"
        )
        self._last_research_result: dict[str, object] | None = None
        self._last_research_error_type: str | None = None
        self._last_research_checkpoint: dict[str, object] | None = None
        self._last_scheduler_report_receipt: dict[str, object] | None = None
        self._initial_analysis_lock = asyncio.Lock()
        self._llm_access_clients: dict[str, LLMAccessCellClient] = {}
        self._e5_client: SpecialistE5CellClient | None = None
        self._qdrant_client: SpecialistMemoryQdrantCellClient | None = None
        self._cell_access: Any | None = None
        self._status = "created"
        self._received = 0
        self._blocked = 0
        self._last_receipt: dict[str, object] | None = None
        self._last_run_ref: str | None = None
        self._last_candidate_ref: str | None = None
        self._last_laboratory_catalog: SDFLaboratoryCatalogSnapshot | None = None
        self._last_consultation_target_refs: tuple[str, ...] = ()
        self._last_owned_executor_catalog: SDFOwnedExecutorCatalogSnapshot | None = None
        self._last_machine_context: dict[str, object] | None = None
        self._last_laboratory_blueprints: (
            SDFResearchLaboratoryBlueprintSnapshot | None
        ) = None
        self._memory_space_ref: str | None = None
        self._memory_profile_refs: tuple[str, ...] = ()
        self._memory_provision_receipt: dict[str, object] | None = None
        self._last_problem_memory_passage_receipt: dict[str, object] | None = None
        self._last_problem_memory_passage_error_type: str | None = None
        self._last_problem_memory_recall_receipt: dict[str, object] | None = None
        self._last_problem_memory_recall_error_type: str | None = None
        self._last_problem_memory_recall_status = "not_requested"

    def bind_cell_access(self, cell_access: Any) -> None:
        """Receive the proxy-owned PostgreSQL/memfd request surface."""
        if not callable(getattr(cell_access, "request_cell", None)):
            raise TypeError("cell_access must expose request_cell()")
        data_blocks = getattr(cell_access, "data_blocks", None)
        if not callable(getattr(data_blocks, "iter_chunks", None)):
            raise TypeError("cell_access must expose component-scoped memfd access")
        if self._cell_access is not None:
            raise RuntimeError("SDF component cell access is already bound")
        self._cell_access = cell_access
        self._llm_access_clients = {
            model_ref: LLMAccessCellClient(
                cell_access,
                component_ref=component_ref,
                model_ref=model_ref,
            )
            for model_ref, component_ref, _qualification in self._llm_access_bindings
        }
        self._e5_client = SpecialistE5CellClient(
            cell_access,
            component_ref=self._e5_component_ref,
        )
        if self._qdrant_memory_enabled:
            self._qdrant_client = SpecialistMemoryQdrantCellClient(cell_access)

    async def discover_laboratory_catalog(
        self,
        *,
        invocation_ref: str,
        captured_at: str | None = None,
        timeout: float = 5.0,
    ) -> SDFLaboratoryCatalogSnapshot:
        """Read the configured laboratory catalogues over the canonical cell bus.

        This is catalogue discovery only. It never treats a software probe or
        declared capability as an active provider or scheduler handler.
        """
        if self._cell_access is None:
            raise RuntimeError("SDF component cell access is not bound")
        if not isinstance(invocation_ref, str) or not invocation_ref.strip():
            raise ValueError("invocation_ref must be non-empty")
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError(
                "laboratory catalogue timeout must be finite and positive"
            )
        replies = await asyncio.gather(
            *(
                self._cell_access.request_cell(
                    component_ref,
                    {"kind": "laboratory.context.request"},
                    timeout=timeout,
                    metadata={
                        "request_purpose": "sdf_laboratory_catalog_discovery",
                        "sdf_invocation_ref": invocation_ref,
                    },
                )
                for component_ref in SDF_LABORATORY_COMPONENT_REFS
            ),
            return_exceptions=True,
        )
        response_by_component: dict[str, object] = {}
        for component_ref, reply in zip(
            SDF_LABORATORY_COMPONENT_REFS, replies, strict=True
        ):
            if isinstance(reply, asyncio.CancelledError):
                raise reply
            if isinstance(reply, Event) and reply.data_handles:
                for handle in reply.data_handles:
                    self._cell_access.data_blocks.release(handle.handle_id)
            response_by_component[component_ref] = reply
        observed_at = captured_at or datetime.now(UTC).isoformat()
        snapshot = build_sdf_laboratory_catalog_snapshot(
            invocation_ref,
            response_by_component,
            captured_at=observed_at,
            sdf_component_ref=self.name,
        )
        self._last_laboratory_catalog = snapshot
        self._last_consultation_target_refs = ()
        return snapshot

    async def discover_executor_catalog(
        self,
        *,
        invocation_ref: str,
        captured_at: str | None = None,
        timeout: float = 5.0,
    ) -> SDFOwnedExecutorCatalogSnapshot:
        """Read independent Gare-composed executors through Scheduler B cells.

        This obtains component context only. It never submits a specialist visit
        or treats a running proxy as Scheduler admission.
        """
        if self._cell_access is None:
            raise RuntimeError("SDF component cell access is not bound")
        if not isinstance(invocation_ref, str) or not invocation_ref.strip():
            raise ValueError("invocation_ref must be non-empty")
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError(
                "executor catalogue timeout must be finite and positive"
            )
        component_refs = self._executor_component_refs
        if not component_refs:
            raise RuntimeError("no independent executor components are configured")
        replies = await asyncio.gather(
            *(
                self._cell_access.request_cell(
                    component_ref,
                    {"kind": "component.context.request"},
                    timeout=timeout,
                    metadata={
                        "request_purpose": "sdf_executor_context_discovery",
                        "sdf_invocation_ref": invocation_ref,
                    },
                )
                for component_ref in component_refs
            ),
            return_exceptions=True,
        )
        response_by_component: dict[str, object] = {}
        for component_ref, reply in zip(component_refs, replies, strict=True):
            if isinstance(reply, asyncio.CancelledError):
                raise reply
            if isinstance(reply, Event) and reply.data_handles:
                for handle in reply.data_handles:
                    self._cell_access.data_blocks.release(handle.handle_id)
            response_by_component[component_ref] = reply
        observed_at = captured_at or datetime.now(UTC).isoformat()
        snapshot = build_sdf_owned_executor_catalog_snapshot(
            invocation_ref,
            response_by_component,
            expected_component_refs=component_refs,
            captured_at=observed_at,
            sdf_component_ref=self.name,
            specialist_ref="specialist:sdf",
        )
        self._last_owned_executor_catalog = snapshot
        return snapshot

    async def discover_machine_context(
        self,
        *,
        invocation_ref: str,
        captured_at: str | None = None,
    ) -> dict[str, object]:
        """Read bounded hardware and kernel summaries from existing peer cells.

        Physical measurements never imply Scheduler capacity. Kernel process
        identities and raw event records are deliberately not collected.
        Both sources are optional: transport or response failures are retained
        as unavailable summaries and never gate the SDF analysis.
        """
        if self._cell_access is None:
            raise RuntimeError("SDF component cell access is not bound")
        if not isinstance(invocation_ref, str) or not invocation_ref.strip():
            raise ValueError("invocation_ref must be non-empty")
        observed_at = captured_at or datetime.now(UTC).isoformat().replace(
            "+00:00", "Z"
        )
        hardware_ref = "component:linux-hardware-collector"
        kernel_ref = "component:kernel-telemetry"
        requests = (
            (
                hardware_ref,
                {"kind": "hardware.snapshot.request"},
                "sdf_hardware_snapshot",
            ),
            (
                kernel_ref,
                {"kind": "kernel.telemetry.status.request"},
                "sdf_kernel_telemetry_status",
            ),
        )
        replies = await asyncio.gather(
            *(
                self._cell_access.request_cell(
                    component_ref,
                    payload,
                    metadata={
                        "request_purpose": purpose,
                        "sdf_invocation_ref": invocation_ref,
                    },
                )
                for component_ref, payload, purpose in requests
            ),
            return_exceptions=True,
        )

        def read_payload(
            component_ref: str,
            reply: object,
        ) -> tuple[Mapping[str, Any] | None, str | None]:
            if isinstance(reply, asyncio.CancelledError):
                raise reply
            if isinstance(reply, Exception):
                return None, type(reply).__name__
            if (
                not isinstance(reply, Event)
                or reply.type is not EventType.CELL_MESSAGE
                or reply.source != component_ref
                or reply.dest != self.name
            ):
                if isinstance(reply, Event) and reply.data_handles:
                    for handle in reply.data_handles:
                        self._cell_access.data_blocks.release(handle.handle_id)
                return None, "InvalidCellResponseEnvelope"
            if reply.data_handles:
                for handle in reply.data_handles:
                    self._cell_access.data_blocks.release(handle.handle_id)
                return None, "UnexpectedDataHandles"
            payload = reply.payload
            if not isinstance(payload, Mapping):
                return None, "InvalidCellResponsePayload"
            return payload, None

        hardware_payload, hardware_error = read_payload(
            hardware_ref, replies[0]
        )
        kernel_payload, kernel_error = read_payload(kernel_ref, replies[1])

        hardware: dict[str, object] = {
            "component_ref": hardware_ref,
            "status": "unavailable",
            "reason": hardware_error or "no_sample",
            "authority": "physical_measurement_only",
            "scheduler_capacity_inferred": False,
            "metrics": [],
            "metric_count": 0,
        }
        if hardware_payload is not None:
            raw_snapshot = hardware_payload.get("snapshot")
            if isinstance(raw_snapshot, Mapping) and (
                hardware_payload.get("ok") is True
                or raw_snapshot.get("status") == "unavailable"
            ):
                raw_sample = raw_snapshot.get("sample")
                if isinstance(raw_sample, Mapping):
                    raw_metrics = raw_sample.get("metrics")
                    sample_status = raw_sample.get("status")
                    metric_values: list[dict[str, object]] = []
                    valid_sample = (
                        raw_sample.get("schema") == "missipy.hardware_sample.v1"
                        and isinstance(raw_sample.get("sample_id"), str)
                        and len(raw_sample["sample_id"]) <= 256
                        and raw_sample["sample_id"].startswith("hardware-sample:")
                        and isinstance(raw_sample.get("host_ref"), str)
                        and len(raw_sample["host_ref"]) <= 256
                        and raw_sample["host_ref"].startswith("host:")
                        and isinstance(raw_sample.get("source_ref"), str)
                        and len(raw_sample["source_ref"]) <= 256
                        and raw_sample["source_ref"].startswith("hardware-source:")
                        and isinstance(raw_sample.get("observed_at"), str)
                        and len(raw_sample["observed_at"]) <= 64
                        and isinstance(sample_status, str)
                        and sample_status in {"complete", "partial", "unavailable", "error"}
                        and isinstance(raw_metrics, (tuple, list))
                    )
                    if valid_sample:
                        for raw_metric in raw_metrics[:32]:
                            if not isinstance(raw_metric, Mapping):
                                valid_sample = False
                                break
                            metric = raw_metric.get("metric")
                            resource_ref = raw_metric.get("resource_ref")
                            source_ref = raw_metric.get("source_ref")
                            unit = raw_metric.get("unit")
                            value = raw_metric.get("value")
                            try:
                                finite_value = (
                                    not isinstance(value, bool)
                                    and isinstance(value, (int, float))
                                    and math.isfinite(float(value))
                                )
                            except OverflowError:
                                finite_value = False
                            if (
                                not isinstance(metric, str)
                                or not metric
                                or len(metric) > 96
                                or not isinstance(resource_ref, str)
                                or len(resource_ref) > 256
                                or not resource_ref.startswith("resource:")
                                or not isinstance(source_ref, str)
                                or source_ref != raw_sample["source_ref"]
                                or not isinstance(unit, str)
                                or not unit
                                or len(unit) > 48
                                or not finite_value
                            ):
                                valid_sample = False
                                break
                            metric_values.append(
                                {
                                    "metric": metric,
                                    "resource_ref": resource_ref,
                                    "source_ref": source_ref,
                                    "unit": unit,
                                    "value": value,
                                }
                            )
                    if valid_sample:
                        raw_errors = raw_sample.get("errors", ())
                        error_types = [
                            item.get("error_type")[:96]
                            for item in raw_errors[:8]
                            if isinstance(item, Mapping)
                            and isinstance(item.get("error_type"), str)
                        ] if isinstance(raw_errors, (tuple, list)) else []
                        hardware = {
                            "component_ref": hardware_ref,
                            "status": sample_status,
                            "sample_id": raw_sample["sample_id"],
                            "host_ref": raw_sample["host_ref"],
                            "source_ref": raw_sample["source_ref"],
                            "observed_at": raw_sample["observed_at"],
                            "metric_count": len(raw_metrics),
                            "metrics": metric_values,
                            "metrics_truncated": len(raw_metrics) > len(metric_values),
                            "error_types": error_types,
                            "authority": "physical_measurement_only",
                            "scheduler_capacity_inferred": False,
                        }
                    else:
                        hardware["reason"] = "InvalidHardwareSample"
                elif raw_snapshot.get("status") == "unavailable":
                    hardware["reason"] = "no_sample"
                else:
                    hardware["reason"] = "InvalidHardwareSnapshot"
            elif hardware_payload.get("ok") is False:
                hardware["reason"] = "source_not_ready"

        kernel: dict[str, object] = {
            "component_ref": kernel_ref,
            "status": "unavailable",
            "availability": "unknown",
            "reason": kernel_error or "no_status",
            "retained_event_count": 0,
            "active_process_count": 0,
            "raw_process_details_included": False,
        }
        if kernel_payload is not None:
            raw_status = kernel_payload.get("status")
            retained_count = kernel_payload.get("retained_event_count")
            active_count = kernel_payload.get("active_process_count")
            valid_kernel = (
                kernel_payload.get("ok") is True
                and isinstance(raw_status, str)
                and len(raw_status) <= 64
                and isinstance(retained_count, int)
                and not isinstance(retained_count, bool)
                and retained_count >= 0
                and isinstance(active_count, int)
                and not isinstance(active_count, bool)
                and active_count >= 0
            )
            if valid_kernel:
                availability = (
                    "available"
                    if raw_status == "running"
                    else "unavailable"
                    if raw_status in {"unavailable", "error", "stopped"}
                    else "unknown"
                )
                kernel = {
                    "component_ref": kernel_ref,
                    "status": raw_status,
                    "availability": availability,
                    "observed_at": observed_at,
                    "retained_event_count": retained_count,
                    "active_process_count": active_count,
                    "raw_process_details_included": False,
                }
            else:
                kernel["reason"] = (
                    "source_not_ready"
                    if kernel_payload.get("ok") is not True
                    else "InvalidKernelTelemetryStatus"
                )

        snapshot: dict[str, object] = {
            "schema": "missipy.research.sdf_machine_context.v1",
            "invocation_ref": invocation_ref,
            "captured_at": observed_at,
            "hardware": hardware,
            "kernel_telemetry": kernel,
        }
        canonical = json.dumps(
            snapshot,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        snapshot["digest"] = hashlib.sha256(canonical).hexdigest()
        self._last_machine_context = snapshot
        return dict(snapshot)

    async def initialize(self) -> None:
        self._status = "ready"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)
        await asyncio.Event().wait()

    async def context(self) -> dict[str, Any]:
        return {
            "schema": "missipy.sdf.specialist_component_context.v1",
            "component_ref": self.name,
            "specialist_ref": "specialist:sdf",
            "status": self._status,
            "capabilities": (
                "sdf.intake.validate",
                "sdf.invocation.persist",
                "sdf.research.initial_analysis",
                "love.concept_affect",
                "love.relational_dynamics",
                "sdf.semantic_memory.embedding",
                "sdf.semantic_memory.profile_identity",
            ),
            "executor_component_refs": self._executor_component_refs,
            "e5_component_ref": self._e5_component_ref,
            "e5_client_bound": self._e5_client is not None,
            "qdrant_memory_enabled": self._qdrant_memory_enabled,
            "qdrant_client_bound": self._qdrant_client is not None,
            "memory_space_ref": self._memory_space_ref,
            "memory_profile_refs": self._memory_profile_refs,
            "memory_space_provision_status": (
                "not_provisioned"
                if self._memory_provision_receipt is None
                else "accepted"
            ),
            "memory_space_provision_receipt": (
                dict(self._memory_provision_receipt)
                if self._memory_provision_receipt is not None
                else None
            ),
            "problem_memory_passage_status": (
                "projected"
                if (
                    self._last_problem_memory_passage_receipt is not None
                    and self._last_problem_memory_passage_receipt.get(
                        "qdrant_projection_verified"
                    ) is True
                )
                else "embedded"
                if self._last_problem_memory_passage_receipt is not None
                else "failed"
                if self._last_problem_memory_passage_error_type is not None
                else "not_created"
            ),
            "problem_memory_passage_receipt": (
                dict(self._last_problem_memory_passage_receipt)
                if self._last_problem_memory_passage_receipt is not None
                else None
            ),
            "problem_memory_passage_error_type": (
                self._last_problem_memory_passage_error_type
            ),
            "problem_memory_recall_status": (
                "not_configured"
                if self._qdrant_client is None
                else self._last_problem_memory_recall_status
            ),
            "problem_memory_recall_receipt": (
                dict(self._last_problem_memory_recall_receipt)
                if self._last_problem_memory_recall_receipt is not None
                else None
            ),
            "problem_memory_recall_error_type": (
                self._last_problem_memory_recall_error_type
            ),
            "sdf_engine": (
                "not_started"
                if self._initial_analysis_settings is None
                else "waiting_model_binding"
                if self._initial_analysis_status
                in {"waiting_model_binding", "sdf_initial_analysis_model_not_bound"}
                else "pre_admission_initial_analysis"
                if self._initial_analysis_status == "started"
                else "not_started"
                if self._initial_analysis_status == "ready"
                else "analysis_blocked"
            ),
            "research_analysis": self._initial_analysis_status,
            "generation_backend": (
                self._initial_analysis_settings.model_ref
                if self._initial_analysis_model_bound
                and self._initial_analysis_settings is not None
                else "not_configured"
            ),
            "laboratory_component_refs": SDF_LABORATORY_COMPONENT_REFS,
            "consultation_targets": self._last_consultation_target_refs,
            "research_status": self._last_research_status,
            "research_budget_configured": self._research_budget is not None,
            "research_result": (
                dict(self._last_research_result)
                if self._last_research_result is not None
                else None
            ),
            "research_error_type": self._last_research_error_type,
            "research_checkpoint": (
                dict(self._last_research_checkpoint)
                if self._last_research_checkpoint is not None
                else None
            ),
            "scheduler_report_receipt": (
                dict(self._last_scheduler_report_receipt)
                if self._last_scheduler_report_receipt is not None
                else None
            ),
            "laboratory_catalog": (
                self._last_laboratory_catalog.to_mapping()
                if self._last_laboratory_catalog is not None
                else None
            ),
            "laboratory_catalog_status": (
                "not_loaded"
                if self._last_laboratory_catalog is None
                else "complete"
                if self._last_laboratory_catalog.complete
                else "partial"
            ),
            "owned_executor_catalog": (
                self._last_owned_executor_catalog.to_mapping()
                if self._last_owned_executor_catalog is not None
                else None
            ),
            "owned_executor_catalog_status": (
                "not_loaded"
                if self._last_owned_executor_catalog is None
                else "complete"
                if self._last_owned_executor_catalog.complete
                else "partial"
            ),
            "machine_context": (
                dict(self._last_machine_context)
                if self._last_machine_context is not None
                else None
            ),
            "laboratory_blueprints": (
                self._last_laboratory_blueprints.to_mapping()
                if self._last_laboratory_blueprints is not None
                else None
            ),
            "laboratory_blueprints_status": (
                "not_built"
                if self._last_laboratory_blueprints is None
                else "blocked"
            ),
            "received_invocations": self._received,
            "blocked_invocations": self._blocked,
            "last_run_ref": self._last_run_ref,
            "last_candidate_ref": self._last_candidate_ref,
            "last_invocation_receipt": (
                dict(self._last_receipt)
                if self._last_receipt is not None
                else None
            ),
            "llm_access_model_bindings": tuple(
                {
                    "model_ref": model_ref,
                    "component_ref": component_ref,
                    "qualification": qualification,
                    "production_qualified": qualification == "qualified",
                }
                for model_ref, component_ref, qualification in self._llm_access_bindings
            ),
            "llm_access_clients_bound": len(self._llm_access_clients),
            "initial_analysis_configuration": (
                "enabled"
                if self._initial_analysis_settings is not None
                else "disabled"
            ),
            "initial_analysis_status": self._initial_analysis_status,
            "initial_analysis_result": (
                dict(self._last_initial_analysis)
                if self._last_initial_analysis is not None
                else None
            ),
            "initial_analysis_receipt": (
                dict(self._last_initial_analysis_receipt)
                if self._last_initial_analysis_receipt is not None
                else None
            ),
            "initial_analysis_error_type": self._last_initial_analysis_error_type,
            "scheduler_admission_authority": "scheduler",
        }

    async def provision_personal_memory_space(
        self,
        *,
        provenance_refs: tuple[str, ...],
        created_at: str,
        timeout: float = SDF_E5_RUNTIME_IDENTITY_TIMEOUT_SECONDS,
    ) -> dict[str, object]:
        """Create or verify SDF's immutable personal E5 space through cell services."""
        if self._cell_access is None:
            raise RuntimeError("SDF component cell access is not bound")
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError(
                "SDF memory provisioning timeout must be finite and positive"
            )
        provenance = tuple(dict.fromkeys(provenance_refs))
        if not provenance or any(
            not isinstance(item, str) or not item.strip() for item in provenance
        ):
            raise ValueError(
                "SDF memory provisioning requires typed provenance references"
            )
        if not isinstance(created_at, str) or not created_at.endswith("Z"):
            raise ValueError("SDF memory provisioning created_at must be UTC ISO-8601")

        identity_response = await self._cell_access.request_cell(
            self._e5_component_ref,
            {
                "kind": SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_KIND,
                "schema": SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_SCHEMA,
                "operation": "runtime_identity",
            },
            timeout=float(timeout),
            metadata={
                "request_purpose": "specialist_memory_profile_provisioning",
                "data_operation": "e5.specialist_memory.runtime_identity",
            },
        )
        if (
            not isinstance(identity_response, Event)
            or identity_response.type is not EventType.CELL_MESSAGE
            or identity_response.source != self._e5_component_ref
            or identity_response.data_handles
            or not isinstance(identity_response.payload, Mapping)
        ):
            raise SDFResearchSpecialistComponentError(
                "SDF E5 runtime-identity response has an invalid cellular envelope"
            )
        identity_payload = identity_response.payload
        identity = identity_payload.get("runtime_identity")
        if (
            identity_payload.get("kind")
            != SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_KIND
            or identity_payload.get("schema")
            != SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_SCHEMA
            or identity_payload.get("specialist_ref") != "specialist:sdf"
            or identity_payload.get("cloud_fallback") is not False
            or not isinstance(identity, Mapping)
            or set(identity) != _SDF_E5_IDENTITY_FIELDS
        ):
            raise SDFResearchSpecialistComponentError(
                "SDF E5 runtime identity does not match the declared contract"
            )

        identity_mapping = dict(identity)
        identity_digest = sdf_canonical_mapping_digest(identity_mapping)
        version = identity_digest[:20]
        embedding_space_ref = (
            f"embedding-space:sdf-multilingual-e5-small-{version}"
        )
        try:
            embedding_space = E5EmbeddingSpace(
                embedding_space_ref=embedding_space_ref,
                model_id=cast(str, identity_mapping["model_id"]),
                model_revision=cast(str, identity_mapping["model_revision"]),
                tokenizer_id=cast(str, identity_mapping["tokenizer_id"]),
                tokenizer_revision=cast(
                    str, identity_mapping["tokenizer_revision"]
                ),
                preprocessing_revision=cast(
                    str, identity_mapping["preprocessing_revision"]
                ),
                pooling=cast(E5Pooling, identity_mapping["pooling"]),
                dimension=cast(int, identity_mapping["dimension"]),
                normalized=cast(bool, identity_mapping["normalized"]),
                query_prefix=cast(str, identity_mapping["query_prefix"]),
                passage_prefix=cast(str, identity_mapping["passage_prefix"]),
                max_sequence_length=cast(
                    int, identity_mapping["max_sequence_length"]
                ),
                distance_metric=cast(
                    E5DistanceMetric, identity_mapping["distance_metric"]
                ),
            )
        except (TypeError, ValueError) as exc:
            raise SDFResearchSpecialistComponentError(
                "SDF E5 runtime identity is not a valid embedding-space contract"
            ) from exc

        profiles = tuple(
            SpecialistE5Profile(
                profile_ref=(
                    f"specialist-e5-profile:sdf-{memory_type}-{version}"
                ),
                specialist_ref="specialist:sdf",
                instance_ref=f"e5-instance:sdf-{memory_type}-{version}",
                memory_type=cast(E5MemoryType, memory_type),
                embedding_space=embedding_space,
            )
            for memory_type in _SDF_E5_MEMORY_TYPES
        )
        memory_space = SpecialistMemorySpace(
            memory_space_ref=f"specialist-memory-space:sdf-personal-e5-{version}",
            scope="personal",
            profile_refs=tuple(profile.profile_ref for profile in profiles),
            owner_specialist_ref="specialist:sdf",
        )
        client = PostgreSqlCellClient(self._cell_access)
        existing = await client.get_specialist_memory_space(
            memory_space.memory_space_ref
        )
        if existing is None:
            receipt = await client.put_specialist_memory_space(
                memory_space,
                profiles,
                created_at=created_at,
                provenance_refs=provenance,
            )
            snapshot = await client.get_specialist_memory_space(
                memory_space.memory_space_ref
            )
            if snapshot is None:
                raise SDFResearchSpecialistComponentError(
                    "SDF memory-space provisioning did not produce an accepted SQL readback"
                )
            if (
                snapshot.memory_space != memory_space
                or snapshot.profiles != profiles
                or snapshot.revision.validation_status != "accepted"
                or not snapshot.provenance_refs
            ):
                raise SDFResearchSpecialistComponentError(
                    "SDF memory-space provisioning readback differs from its immutable definition"
                )
            result = {
                **receipt,
                "embedding_space_ref": embedding_space_ref,
                "identity_digest": f"sha256:{identity_digest}",
                "profile_count": len(profiles),
                "created": True,
            }
        else:
            if (
                existing.memory_space != memory_space
                or existing.profiles != profiles
                or existing.revision.validation_status != "accepted"
                or not existing.provenance_refs
            ):
                raise SDFResearchSpecialistComponentError(
                    "existing SDF personal memory space conflicts with the local E5 identity"
                )
            result = {
                "memory_space_ref": memory_space.memory_space_ref,
                "revision_ref": existing.revision.revision_ref,
                "profile_refs": list(memory_space.profile_refs),
                "provenance_refs": list(existing.provenance_refs),
                "validation_status": existing.revision.validation_status,
                "idempotent_readback": True,
                "embedding_space_ref": embedding_space_ref,
                "identity_digest": f"sha256:{identity_digest}",
                "profile_count": len(profiles),
                "created": False,
            }

        self._memory_space_ref = memory_space.memory_space_ref
        self._memory_profile_refs = memory_space.profile_refs
        self._memory_provision_receipt = dict(result)
        return dict(result)

    async def embed_specialist_memory_text(
        self,
        *,
        memory_space_ref: str,
        profile_ref: str,
        request_ref: str,
        text: str,
        role: str,
        timeout: float,
    ) -> SpecialistE5Embedding:
        """Read an accepted personal profile from PostgreSQL and use SDF's E5 peer."""
        if self._cell_access is None or self._e5_client is None:
            raise RuntimeError("SDF E5 cell client is not bound")
        if (
            not isinstance(timeout, (int, float))
            or isinstance(timeout, bool)
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("E5 request timeout must be finite and positive")
        snapshot = await PostgreSqlCellClient(
            self._cell_access
        ).get_specialist_memory_space(memory_space_ref)
        if snapshot is None:
            raise LookupError("SDF specialist memory space is not present in PostgreSQL")
        memory_space = snapshot.memory_space
        profiles = tuple(snapshot.profiles)
        if (
            not isinstance(memory_space, SpecialistMemorySpace)
            or memory_space.scope != "personal"
            or memory_space.owner_specialist_ref != "specialist:sdf"
            or memory_space.owner_scientist_ref is not None
            or snapshot.revision.validation_status != "accepted"
            or not snapshot.provenance_refs
            or snapshot.provenance_refs != snapshot.revision.evidence_refs
        ):
            raise PermissionError("SDF E5 requires an accepted personal memory space")
        memory_space.validate_profiles(profiles)
        profile = next(
            (
                item for item in profiles
                if isinstance(item, SpecialistE5Profile)
                and item.profile_ref == profile_ref
            ),
            None,
        )
        if profile is None or profile.specialist_ref != "specialist:sdf":
            raise LookupError("requested E5 profile does not belong to SDF")
        return await self._e5_client.embed_text(
            text,
            role=role,
            request_ref=request_ref,
            memory_space=memory_space,
            profile=profile,
            timeout=float(timeout),
        )

    async def persist_and_embed_problem_memory_passage(
        self,
        *,
        request: SDFIntakeInvocationRequest,
        objective: str,
        memory_space_ref: str,
        timeout: float = SDF_E5_RUNTIME_IDENTITY_TIMEOUT_SECONDS,
    ) -> dict[str, object]:
        """Persist the verified human objective and embed it with SDF's problems profile.

        The passage is an immutable SQL authority object. E5 receives only its
        objective text; the Issue body, Copilot orientation and identifiers are
        retained as provenance or references, never concatenated into the text.
        """
        if self._cell_access is None:
            raise RuntimeError("SDF cell access is not bound")
        if (
            not isinstance(timeout, (int, float))
            or isinstance(timeout, bool)
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("SDF problem-passage timeout must be finite and positive")
        if not isinstance(objective, str) or not objective.strip():
            raise ValueError("the authoritative SDF objective must not be empty")
        passage_text = objective.strip()
        if (
            request.authoritative_request_ref == ""
            or request.authoritative_request_digest == ""
            or request.intake_revision_ref == ""
            or request.subject_artifact_ref == ""
        ):
            raise SDFResearchSpecialistComponentError(
                "problem passage lacks authoritative intake provenance"
            )

        sql_client = PostgreSqlCellClient(self._cell_access)
        memory_snapshot = await sql_client.get_specialist_memory_space(
            memory_space_ref
        )
        if memory_snapshot is None:
            raise LookupError("SDF personal memory space is absent from PostgreSQL")
        memory_space = memory_snapshot.memory_space
        profiles = tuple(memory_snapshot.profiles)
        if (
            not isinstance(memory_space, SpecialistMemorySpace)
            or memory_space.scope != "personal"
            or memory_space.owner_specialist_ref != "specialist:sdf"
            or memory_space.owner_scientist_ref is not None
            or memory_snapshot.revision.validation_status != "accepted"
            or not memory_snapshot.provenance_refs
            or memory_snapshot.provenance_refs
            != memory_snapshot.revision.evidence_refs
        ):
            raise PermissionError(
                "SDF problem passage requires its accepted personal memory space"
            )
        memory_space.validate_profiles(profiles)
        profile = next(
            (
                item for item in profiles
                if isinstance(item, SpecialistE5Profile)
                and item.memory_type == "problems"
            ),
            None,
        )
        if profile is None or profile.specialist_ref != "specialist:sdf":
            raise LookupError("accepted SDF problems E5 profile is absent")

        content_bytes = passage_text.encode("utf-8")
        content_digest = "sha256:" + hashlib.sha256(content_bytes).hexdigest()
        identity_digest = sdf_canonical_mapping_digest(
            {
                "schema": SDF_PROBLEM_PASSAGE_SCHEMA,
                "invocation_ref": request.invocation_ref,
                "intake_revision_ref": request.intake_revision_ref,
                "memory_space_ref": memory_space.memory_space_ref,
                "profile_ref": profile.profile_ref,
                "content_digest": content_digest,
            }
        )
        suffix = identity_digest[:32]
        passage_ref = f"sdf-memory-passage:{suffix}"
        context_ref = f"context:sdf-problem-memory-{suffix}"
        revision_ref = f"context-revision:sdf-problem-memory-{suffix}"
        projection_ref = f"vector-projection:sdf-problem-{suffix}"
        point_id = f"qdrant-point:sdf-problem-{suffix}"
        provenance_refs = (
            request.intake_revision_ref,
            request.authoritative_request_ref,
            request.subject_artifact_ref,
            request.work_package_ref,
        )
        passage_object = ContextAuthorityObject(
            schema=CONTEXT_AUTHORITY_OBJECT_SCHEMA,
            object_ref=passage_ref,
            object_kind="sdf_memory_passage",
            content_schema_ref=SDF_PROBLEM_PASSAGE_SCHEMA,
            content_digest=content_digest,
            title=f"SDF problem statement {suffix[:12]}",
            body=passage_text,
            media_type="text/plain; charset=utf-8",
            byte_count=len(content_bytes),
            metadata={
                "specialist_ref": "specialist:sdf",
                "specialist_memory_space_ref": memory_space.memory_space_ref,
                "memory_profile_ref": profile.profile_ref,
                "memory_type": "problems",
                "source_field": "study.objective",
                "source_authority": "human",
                "invocation_ref": request.invocation_ref,
                "intake_ref": request.intake_ref,
                "intake_revision_ref": request.intake_revision_ref,
                "work_package_ref": request.work_package_ref,
                "authoritative_request_ref": request.authoritative_request_ref,
                "authoritative_request_digest": request.authoritative_request_digest,
                "subject_artifact_ref": request.subject_artifact_ref,
                "copilot_orientation_embedded": False,
                "embedding_role": "passage",
            },
        )
        object_write = await sql_client.execute(
            "context.object.put",
            passage_object.to_mapping(),
        )
        if object_write.get("entity_ref") != passage_ref:
            raise SDFResearchSpecialistComponentError(
                "PostgreSQL did not confirm the SDF problem passage object"
            )

        embedding_request_ref = f"embedding-request:sdf-problems-{suffix}"
        embedding = await self.embed_specialist_memory_text(
            memory_space_ref=memory_space.memory_space_ref,
            profile_ref=profile.profile_ref,
            request_ref=embedding_request_ref,
            text=passage_text,
            role="passage",
            timeout=float(timeout),
        )
        if (
            embedding.request_ref != embedding_request_ref
            or embedding.role != "passage"
            or embedding.profile_ref != profile.profile_ref
            or embedding.embedding_space_ref != profile.embedding_space_ref
            or embedding.dimension != profile.embedding_space.dimension
            or embedding.normalized is not profile.embedding_space.normalized
        ):
            raise SDFResearchSpecialistComponentError(
                "E5 problem-passage embedding identity differs from its SQL profile"
            )
        vector_bytes = struct.pack(
            f"<{embedding.dimension}f",
            *embedding.values,
        )
        vector_digest = "sha256:" + hashlib.sha256(vector_bytes).hexdigest()
        embedding_ref = f"embedding:{vector_digest.removeprefix('sha256:')}"

        revision = ContextRevision(
            schema=CONTEXT_REVISION_SCHEMA,
            revision_ref=revision_ref,
            context_ref=context_ref,
            parent_revision_refs=(request.intake_revision_ref,),
            memberships=(
                ContextRevisionMembership(
                    schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                    object_ref=passage_ref,
                    state="active",
                ),
            ),
            validation_status="accepted",
            significance="material",
            evidence_refs=provenance_refs,
            producer_specialist_ref="specialist:sdf",
            created_at=request.created_at,
            metadata={
                "invocation_ref": request.invocation_ref,
                "intake_ref": request.intake_ref,
                "intake_revision_ref": request.intake_revision_ref,
                "memory_profile_ref": profile.profile_ref,
                "memory_type": "problems",
                "source_field": "study.objective",
                "source_authority": "human",
                "copilot_orientation_embedded": False,
                "content_digest": content_digest,
                "embedding_state": "completed",
                "embedding_request_ref": embedding.request_ref,
                "embedding_ref": embedding_ref,
                "embedding_vector_digest": vector_digest,
                "embedding_role": embedding.role,
                "embedding_space_ref": embedding.embedding_space_ref,
                "tokenizer_truncation": "longest_first",
                "model_revision": embedding.model_revision,
                "tokenizer_revision": embedding.tokenizer_revision,
                "preprocessing_revision": embedding.preprocessing_revision,
                "pooling": embedding.pooling,
                "dimension": embedding.dimension,
                "normalized": embedding.normalized,
                "max_sequence_length": profile.embedding_space.max_sequence_length,
            },
        )
        revision_write = await sql_client.execute(
            "context.revision.put",
            revision.to_mapping(),
        )
        if revision_write.get("entity_ref") != revision_ref:
            raise SDFResearchSpecialistComponentError(
                "PostgreSQL did not confirm the SDF problem passage revision"
            )
        bundle = await sql_client.execute(
            "context.revision.bundle.read",
            {"revision_ref": revision_ref},
        )
        stored_revision = bundle.get("revision")
        stored_objects = bundle.get("objects")
        if (
            not isinstance(stored_revision, Mapping)
            or dict(stored_revision) != revision.to_mapping()
            or not isinstance(stored_objects, list)
        ):
            raise SDFResearchSpecialistComponentError(
                "SDF problem-passage SQL revision readback is incomplete"
            )
        matching_objects = [
            item for item in stored_objects
            if isinstance(item, Mapping)
            and item.get("object_ref") == passage_ref
        ]
        if (
            len(matching_objects) != 1
            or dict(matching_objects[0]) != passage_object.to_mapping()
        ):
            raise SDFResearchSpecialistComponentError(
                "SDF problem-passage SQL object readback differs from its source"
            )

        qdrant_projection: dict[str, object] = {
            "status": "not_composed",
            "performed": False,
            "verified": False,
        }
        if self._qdrant_client is not None:
            qdrant_write_acknowledged = False
            try:
                raw_projection = await self._qdrant_client.project(
                    embedding.values,
                    point_id=point_id,
                    embedding_ref=embedding_ref,
                    source_ref=passage_ref,
                    sql_context_ref=f"sql:{passage_ref}",
                    memory_space=memory_space,
                    profile=profile,
                )
                projection_result = raw_projection.get("projection")
                if not isinstance(projection_result, Mapping):
                    raise SDFResearchSpecialistComponentError(
                        "Qdrant projection receipt is absent"
                    )
                target = projection_result.get("target")
                point_ids = projection_result.get("point_ids")
                if (
                    projection_result.get("acknowledged") is not True
                    or point_ids != [point_id]
                    or not isinstance(target, Mapping)
                    or target.get("vector_dimension") != embedding.dimension
                    or not isinstance(target.get("collection_name"), str)
                    or not str(target.get("collection_name")).strip()
                ):
                    raise SDFResearchSpecialistComponentError(
                        "Qdrant projection acknowledgement differs from the E5 passage"
                    )
                qdrant_write_acknowledged = True
                target_vector_name = target.get("vector_name")
                has_named_vector = (
                    isinstance(target_vector_name, str)
                    and bool(target_vector_name.strip())
                )
                vector_name = (
                    cast(str, target_vector_name)
                    if has_named_vector
                    else "default"
                )
                collection_name = cast(str, target["collection_name"])
                projection_metadata = VectorProjectionMetadata(
                    schema=VECTOR_PROJECTION_METADATA_SCHEMA,
                    projection_ref=projection_ref,
                    source_ref=passage_ref,
                    source_content_digest=content_digest,
                    embedding_profile_ref=profile.profile_ref,
                    model_ref=f"model:{profile.embedding_space.model_id}",
                    model_revision=embedding.model_revision,
                    dimension=embedding.dimension,
                    normalized=embedding.normalized,
                    vector_name=vector_name,
                    collection_name=collection_name,
                    point_id=point_id,
                    projection_state="active",
                    metadata={
                        "memory_space_ref": memory_space.memory_space_ref,
                        "revision_ref": revision_ref,
                        "embedding_ref": embedding_ref,
                        "embedding_request_ref": embedding.request_ref,
                        "embedding_space_ref": embedding.embedding_space_ref,
                        "embedding_vector_digest": vector_digest,
                        "embedding_role": "passage",
                        "vector_name_binding": (
                            "named" if has_named_vector else "unnamed_default"
                        ),
                    },
                )
                projection_values = projection_metadata.to_mapping()
                projection_values.pop("vector_values_stored", None)
                projection_write = await sql_client.execute(
                    "context.vector_projection.put",
                    projection_values,
                )
                if projection_write.get("entity_ref") != projection_ref:
                    raise SDFResearchSpecialistComponentError(
                        "PostgreSQL did not confirm the Qdrant projection metadata"
                    )
                projection_read = await sql_client.execute(
                    "context.vector_projection.get",
                    {"projection_ref": projection_ref},
                )
                stored_projection = projection_read.get("projection")
                if (
                    not isinstance(stored_projection, Mapping)
                    or dict(stored_projection) != projection_metadata.to_mapping()
                ):
                    raise SDFResearchSpecialistComponentError(
                        "Qdrant projection SQL readback differs from its receipt"
                    )
                projected_bundle = await sql_client.execute(
                    "context.revision.bundle.read",
                    {"revision_ref": revision_ref},
                )
                stored_projections = projected_bundle.get("projections")
                if (
                    not isinstance(stored_projections, list)
                    or sum(
                        1
                        for item in stored_projections
                        if isinstance(item, Mapping)
                        and item.get("projection_ref") == projection_ref
                        and dict(item) == projection_metadata.to_mapping()
                    ) != 1
                ):
                    raise SDFResearchSpecialistComponentError(
                        "SDF passage revision bundle does not rehydrate its Qdrant projection"
                    )
                qdrant_projection = {
                    "status": "active",
                    "performed": True,
                    "verified": True,
                    "projection_ref": projection_ref,
                    "point_id": point_id,
                    "collection_name": collection_name,
                    "vector_name": vector_name,
                    "sql_readback_verified": True,
                    "idempotent_replay": bool(
                        projection_write.get("idempotent_replay")
                    ),
                }
            # Projection is deliberately best-effort after the accepted SQL
            # revision is committed. Cell transport and the optional external
            # Qdrant SDK may raise provider-specific Exception subclasses;
            # cancellation remains outside Exception and is not swallowed.
            except Exception as exc:  # noqa: BLE001
                qdrant_projection = {
                    "status": (
                        "sql_metadata_failed"
                        if qdrant_write_acknowledged
                        else "failed"
                    ),
                    "performed": qdrant_write_acknowledged,
                    "verified": False,
                    "projection_ref": projection_ref,
                    "point_id": point_id,
                    "error_type": type(exc).__name__,
                }

        receipt: dict[str, object] = {
            "schema": SDF_PROBLEM_PASSAGE_RECEIPT_SCHEMA,
            "passage_ref": passage_ref,
            "revision_ref": revision_ref,
            "content_digest": content_digest,
            "byte_count": len(content_bytes),
            "memory_space_ref": memory_space.memory_space_ref,
            "profile_ref": profile.profile_ref,
            "memory_type": "problems",
            "source_field": "study.objective",
            "source_authority": "human",
            "source_refs": list(provenance_refs),
            "copilot_orientation_embedded": False,
            "sql_readback_verified": True,
            "object_idempotent_replay": bool(object_write.get("idempotent_replay")),
            "revision_idempotent_replay": bool(
                revision_write.get("idempotent_replay")
            ),
            "embedding": {
                "request_ref": embedding.request_ref,
                "embedding_ref": embedding_ref,
                "vector_digest": vector_digest,
                "role": embedding.role,
                "profile_ref": embedding.profile_ref,
                "embedding_space_ref": embedding.embedding_space_ref,
                "model_revision": embedding.model_revision,
                "tokenizer_revision": embedding.tokenizer_revision,
                "preprocessing_revision": embedding.preprocessing_revision,
                "pooling": embedding.pooling,
                "dimension": embedding.dimension,
                "normalized": embedding.normalized,
                "max_sequence_length": profile.embedding_space.max_sequence_length,
                "tokenizer_truncation": "longest_first",
                "vector_values_stored_in_sql": False,
            },
            "qdrant_projection_performed": qdrant_projection["performed"],
            "qdrant_projection_verified": qdrant_projection["verified"],
            "qdrant_projection": qdrant_projection,
        }
        self._last_problem_memory_passage_receipt = dict(receipt)
        self._last_problem_memory_passage_error_type = None
        return receipt

    async def recall_specialist_memory_passages(
        self,
        *,
        memory_space_ref: str,
        profile_ref: str,
        query_ref: str,
        request_ref: str,
        text: str,
        limit: int = 8,
        timeout: float = SDF_E5_RUNTIME_IDENTITY_TIMEOUT_SECONDS,
    ) -> dict[str, object]:
        """Recall Qdrant candidates and return only SQL-authoritative passages."""
        if self._cell_access is None or self._qdrant_client is None:
            raise RuntimeError("SDF Qdrant memory client is not composed")
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("SDF memory recall timeout must be finite and positive")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("SDF memory recall text must not be empty")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("SDF memory recall limit must be a positive integer")

        sql_client = PostgreSqlCellClient(self._cell_access)
        snapshot = await sql_client.get_specialist_memory_space(memory_space_ref)
        if snapshot is None:
            raise LookupError("SDF personal memory space is absent from PostgreSQL")
        memory_space = snapshot.memory_space
        if (
            not isinstance(memory_space, SpecialistMemorySpace)
            or memory_space.scope != "personal"
            or memory_space.owner_specialist_ref != "specialist:sdf"
            or memory_space.owner_scientist_ref is not None
            or snapshot.revision.validation_status != "accepted"
            or not snapshot.provenance_refs
            or snapshot.provenance_refs != snapshot.revision.evidence_refs
        ):
            raise PermissionError("SDF recall requires its accepted personal memory space")
        memory_space.validate_profiles(snapshot.profiles)
        profile = next(
            (
                item for item in snapshot.profiles
                if isinstance(item, SpecialistE5Profile)
                and item.profile_ref == profile_ref
            ),
            None,
        )
        if (
            profile is None
            or profile.specialist_ref != "specialist:sdf"
            or profile.memory_type != "problems"
        ):
            raise LookupError("SDF problems E5 profile is absent or incompatible")

        query_embedding = await self.embed_specialist_memory_text(
            memory_space_ref=memory_space_ref,
            profile_ref=profile_ref,
            request_ref=request_ref,
            text=text.strip(),
            role="query",
            timeout=float(timeout),
        )
        recalled = await self._qdrant_client.recall(
            query_embedding.values,
            query_ref=query_ref,
            memory_space=memory_space,
            profile=profile,
            limit=limit,
        )
        expected_memory_metadata = memory_space.point_metadata_for(profile)
        if (
            dict(recalled.get("memory_metadata", {})) != expected_memory_metadata
            or recalled.get("embedding_space_ref") != profile.embedding_space_ref
            or recalled.get("requires_postgresql_hydration") is not True
        ):
            raise SDFResearchSpecialistComponentError(
                "Qdrant recall response differs from the accepted SDF memory profile"
            )
        recall = recalled.get("recall")
        raw_hits = recall.get("hits") if isinstance(recall, Mapping) else None
        if not isinstance(raw_hits, list):
            raise SDFResearchSpecialistComponentError(
                "Qdrant recall response does not contain typed candidates"
            )

        hydrated: list[dict[str, object]] = []
        rejected_candidates = 0
        seen_sources: set[str] = set()
        for hit in raw_hits:
            if not isinstance(hit, Mapping):
                rejected_candidates += 1
                continue
            source_ref = hit.get("source_ref")
            sql_context_ref = hit.get("sql_context_ref")
            point_ref = hit.get("point_id")
            score = hit.get("score")
            if (
                not isinstance(source_ref, str)
                or not source_ref.startswith("sdf-memory-passage:")
                or sql_context_ref != f"sql:{source_ref}"
                or not isinstance(point_ref, str)
                or not point_ref.startswith("qdrant-point:")
                or isinstance(score, bool)
                or not isinstance(score, (int, float))
                or not math.isfinite(score)
                or not 0.0 <= score <= 1.0
                or source_ref in seen_sources
            ):
                rejected_candidates += 1
                continue
            seen_sources.add(source_ref)

            object_result = await sql_client.execute(
                "context.object.get",
                {"object_ref": source_ref},
            )
            raw_object = object_result.get("object")
            if not isinstance(raw_object, Mapping):
                rejected_candidates += 1
                continue
            try:
                passage_object = ContextAuthorityObject(**dict(raw_object))
            except (TypeError, ValueError):
                rejected_candidates += 1
                continue
            body = passage_object.body
            object_metadata = passage_object.metadata
            if (
                not isinstance(body, str)
                or not body.strip()
                or "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()
                != passage_object.content_digest
                or passage_object.object_ref != source_ref
                or object_metadata.get("specialist_ref") != "specialist:sdf"
                or object_metadata.get("specialist_memory_space_ref")
                != memory_space_ref
                or object_metadata.get("memory_profile_ref") != profile_ref
                or object_metadata.get("memory_type") != "problems"
            ):
                rejected_candidates += 1
                continue
            source_suffix = source_ref.removeprefix("sdf-memory-passage:")
            if (
                len(source_suffix) != 32
                or any(
                    character not in "0123456789abcdef"
                    for character in source_suffix
                )
            ):
                rejected_candidates += 1
                continue
            context_ref = f"context:sdf-problem-memory-{source_suffix}"
            revision_ref = (
                f"context-revision:sdf-problem-memory-{source_suffix}"
            )
            projection_ref = f"vector-projection:sdf-problem-{source_suffix}"

            bundle = await sql_client.execute(
                "context.revision.bundle.read",
                {"revision_ref": revision_ref},
            )
            revision = bundle.get("revision")
            memberships = revision.get("memberships") if isinstance(
                revision, Mapping
            ) else None
            bundle_objects = bundle.get("objects")
            if (
                not isinstance(revision, Mapping)
                or revision.get("context_ref") != context_ref
                or revision.get("validation_status") != "accepted"
                or revision.get("producer_specialist_ref") != "specialist:sdf"
                or not isinstance(memberships, list)
                or not any(
                    isinstance(item, Mapping)
                    and item.get("object_ref") == source_ref
                    and item.get("state") == "active"
                    for item in memberships
                )
                or not isinstance(bundle_objects, list)
                or sum(
                    1 for item in bundle_objects
                    if isinstance(item, Mapping)
                    and item.get("object_ref") == source_ref
                    and dict(item) == passage_object.to_mapping()
                ) != 1
            ):
                rejected_candidates += 1
                continue

            projections = bundle.get("projections")
            revision_metadata = revision.get("metadata")
            if (
                not isinstance(projections, list)
                or not isinstance(revision_metadata, Mapping)
                or revision_metadata.get("embedding_state") != "completed"
                or revision_metadata.get("embedding_role") != "passage"
                or revision_metadata.get("memory_profile_ref") != profile_ref
                or revision_metadata.get("embedding_space_ref")
                != profile.embedding_space_ref
                or revision_metadata.get("dimension")
                != profile.embedding_space.dimension
                or revision_metadata.get("normalized")
                is not profile.embedding_space.normalized
            ):
                rejected_candidates += 1
                continue
            matching_projections = [
                item for item in projections
                if isinstance(item, Mapping)
                and item.get("projection_ref") == projection_ref
                and item.get("source_ref") == source_ref
                and item.get("point_id") == point_ref
                and item.get("source_content_digest")
                == passage_object.content_digest
                and item.get("embedding_profile_ref") == profile_ref
                and item.get("model_revision")
                == revision_metadata.get("model_revision")
                and item.get("projection_state") == "active"
                and item.get("dimension") == profile.embedding_space.dimension
                and item.get("normalized") is profile.embedding_space.normalized
                and isinstance(item.get("metadata"), Mapping)
                and item["metadata"].get("memory_space_ref") == memory_space_ref
                and item["metadata"].get("revision_ref") == revision_ref
                and item["metadata"].get("embedding_ref")
                == revision_metadata.get("embedding_ref")
                and item["metadata"].get("embedding_request_ref")
                == revision_metadata.get("embedding_request_ref")
                and item["metadata"].get("embedding_space_ref")
                == profile.embedding_space_ref
                and item["metadata"].get("embedding_vector_digest")
                == revision_metadata.get("embedding_vector_digest")
                and item["metadata"].get("embedding_role") == "passage"
            ]
            if len(matching_projections) != 1:
                rejected_candidates += 1
                continue
            hydrated.append(
                {
                    "source_ref": source_ref,
                    "revision_ref": revision_ref,
                    "projection_ref": projection_ref,
                    "point_id": point_ref,
                    "score": float(score),
                    "content_digest": passage_object.content_digest,
                    "body": body,
                    "source_refs": list(revision.get("evidence_refs", ())),
                }
            )

        return {
            "schema": SDF_SPECIALIST_MEMORY_RECALL_SCHEMA,
            "query_ref": query_ref,
            "embedding_request_ref": query_embedding.request_ref,
            "embedding_role": query_embedding.role,
            "embedding_space_ref": query_embedding.embedding_space_ref,
            "memory_space_ref": memory_space_ref,
            "profile_ref": profile_ref,
            "candidate_count": len(raw_hits),
            "rejected_candidate_count": rejected_candidates,
            "results": hydrated,
            "sql_rehydrated": True,
            "qdrant_authoritative_content_included": False,
        }

    async def generate_with_llm(
        self,
        *,
        model_ref: str,
        request_ref: str,
        prompt: str,
        context: Mapping[str, Any] | None = None,
        timeout: float,
        allow_experimental: bool = False,
    ) -> InferenceResult:
        """Use a selected model component through this specialist's cell identity."""
        if self._cell_access is None:
            raise RuntimeError("SDF component cell access is not bound")
        binding = next(
            (
                item
                for item in self._llm_access_bindings
                if item[0] == model_ref
            ),
            None,
        )
        if binding is None:
            raise LookupError(
                f"LLM model is not configured for this specialist: {model_ref}"
            )
        if binding[2] != "qualified" and not allow_experimental:
            raise PermissionError(
                f"LLM model is not production-qualified: {model_ref}"
            )
        client = self._llm_access_clients.get(model_ref)
        if client is None:
            raise RuntimeError("SDF LLM access client is not bound")
        result = await client.generate(
            request_ref=request_ref,
            prompt=prompt,
            context=context,
            timeout=timeout,
        )
        if (
            result.metadata.get("qualification") != binding[2]
            or result.metadata.get("production_qualified") != (
                binding[2] == "qualified"
            )
            or result.metadata.get("model_revision") is None
        ):
            raise RuntimeError("LLM response qualification or model provenance mismatch")
        return result

    async def _trigger_poubelle_intake(
        self,
        event: Event,
        payload: Mapping[str, Any],
    ) -> CellMessageResponse:
        """Initiate a Poubelle intake from the correlated GitExchange candidate."""
        if (
            payload.get("kind") != SDF_POUBELLE_CANDIDATE_KIND
            or payload.get("schema") != SDF_POUBELLE_CANDIDATE_SCHEMA
            or event.metadata.get("operation") != SDF_POUBELLE_CANDIDATE_KIND
        ):
            raise ValueError("unsupported GitExchange Poubelle candidate notification")
        candidate_kind = payload.get("candidate_kind")
        artifact = payload.get("artifact")
        source_revision = payload.get("source_revision")
        if (
            candidate_kind not in {"copilot_orientation", "legacy_server_plan"}
            or not isinstance(artifact, Mapping)
            or not isinstance(source_revision, str)
            or not source_revision.startswith("git-commit:")
            or event.metadata.get("candidate_kind") != candidate_kind
            or event.metadata.get("source_revision") != source_revision
            or event.metadata.get("scheduler_authorization_granted") is not False
        ):
            raise PermissionError("GitExchange candidate provenance is invalid")
        artifact_ref = artifact.get("artifact_ref")
        digest = artifact.get("payload_digest")
        if (
            not isinstance(artifact_ref, str)
            or not artifact_ref.strip()
            or not isinstance(digest, str)
            or len(digest) != 64
            or any(character not in "0123456789abcdef" for character in digest)
        ):
            raise ValueError("candidate must bind a canonical artifact reference and digest")
        request_ref = (
            "poubelle-intake-request:"
            + sdf_canonical_mapping_digest({
                "candidate_kind": candidate_kind,
                "artifact_ref": artifact_ref,
                "payload_digest": digest,
                "source_revision": source_revision,
            })[:24]
        )
        if candidate_kind == "copilot_orientation":
            predecessor = payload.get("server_context")
            if not isinstance(predecessor, Mapping):
                raise TypeError("orientation candidate requires server_context")
            predecessor_payload = {"server_context": dict(predecessor)}
        else:
            predecessor = payload.get("initial_artifact")
            if not isinstance(predecessor, Mapping):
                raise TypeError("legacy candidate requires initial_artifact")
            predecessor_payload = {"initial_artifact": dict(predecessor)}

        response = await self._cell_access.request_cell(
            POUBELLE_COMPONENT_REF,
            {
                "kind": POUBELLE_INTAKE_REQUEST_KIND,
                "schema": POUBELLE_INTAKE_REQUEST_SCHEMA,
                "request_ref": request_ref,
                "candidate_kind": candidate_kind,
                "artifact": dict(artifact),
                "source_revision": source_revision,
                **predecessor_payload,
                "parameters": {
                    "schema": POUBELLE_INTAKE_PARAMETERS_SCHEMA,
                    "approval_state": "proposed",
                    "require_human_approval": False,
                    "analysis_enabled": candidate_kind == "copilot_orientation",
                    "scheduler_admission_enabled": False,
                },
            },
            timeout=POUBELLE_INTAKE_REQUEST_TIMEOUT_SECONDS,
            metadata={
                "operation": POUBELLE_INTAKE_REQUEST_KIND,
                "request_ref": request_ref,
                "candidate_kind": candidate_kind,
                "source_revision": source_revision,
                "scheduler_authorization_granted": False,
            },
        )
        if response.source != POUBELLE_COMPONENT_REF or response.dest != self.name:
            raise SDFResearchSpecialistComponentError(
                "Poubelle response source or destination identity mismatch"
            )
        result = response.payload
        if (
            not isinstance(result, Mapping)
            or result.get("kind") != POUBELLE_INTAKE_RESULT_KIND
            or result.get("schema") != POUBELLE_INTAKE_RESULT_SCHEMA
            or result.get("request_ref") != request_ref
            or result.get("candidate_kind") != candidate_kind
            or result.get("status") != "proposed"
            or result.get("approval_state") != "proposed"
            or result.get("readback_verified") is not True
            or result.get("project_snapshot_readback_verified") is not True
            or (
                candidate_kind == "copilot_orientation"
                and result.get("sdf_invocation_readback_verified") is not True
            )
            or result.get("analysis_dispatched") is not False
            or result.get("invocation_dispatched")
            is not (candidate_kind == "copilot_orientation")
            or result.get("scheduler_authorization_granted") is not False
        ):
            raise SDFResearchSpecialistComponentError(
                "Poubelle did not return the correlated durable intake receipt"
            )
        invocation_ref = result.get("sdf_invocation_ref")
        if candidate_kind == "copilot_orientation" and (
            not isinstance(invocation_ref, str)
            or not invocation_ref.startswith("sdf-intake-invocation:")
        ):
            raise SDFResearchSpecialistComponentError(
                "Poubelle did not return the dispatched SDF invocation reference"
            )
        snapshot_ref = result.get("snapshot_ref")
        revision_ref = result.get("revision_ref")
        if (
            not isinstance(snapshot_ref, str)
            or not snapshot_ref.startswith("research-project-snapshot:")
            or not isinstance(revision_ref, str)
            or not revision_ref.startswith("context-revision:")
        ):
            raise SDFResearchSpecialistComponentError(
                "Poubelle receipt lacks durable snapshot/revision references"
            )
        self._received += 1
        invocation_dispatched = candidate_kind == "copilot_orientation"
        immediate_status = (
            "invocation_dispatched" if invocation_dispatched else "intake_proposed"
        )
        previous_receipt = self._last_receipt
        command_already_processed = (
            invocation_dispatched
            and isinstance(previous_receipt, Mapping)
            and previous_receipt.get("invocation_ref") == invocation_ref
        )
        if not command_already_processed:
            self._status = immediate_status
            self._last_receipt = {
                "request_ref": request_ref,
                "candidate_kind": candidate_kind,
                "poubelle_component_ref": POUBELLE_COMPONENT_REF,
                "approval_state": "proposed",
                "snapshot_ref": snapshot_ref,
                "revision_ref": revision_ref,
                "sdf_invocation_ref": invocation_ref,
                "invocation_dispatched": invocation_dispatched,
                "project_snapshot_readback_verified": (
                    result.get("project_snapshot_readback_verified") is True
                ),
                "sdf_invocation_readback_verified": (
                    result.get("sdf_invocation_readback_verified") is True
                ),
                "readback_verified": True,
                "analysis_dispatched": False,
                "scheduler_admission_granted": False,
            }
        return CellMessageResponse(
            payload={
                "kind": "sdf.poubelle.intake.ack",
                "schema": "missipy.sdf.poubelle_intake_ack.v1",
                "poubelle_component_ref": POUBELLE_COMPONENT_REF,
                "request_ref": request_ref,
                "candidate_kind": candidate_kind,
                "approval_state": "proposed",
                "snapshot_ref": snapshot_ref,
                "revision_ref": revision_ref,
                "sdf_invocation_ref": invocation_ref,
                "invocation_dispatched": invocation_dispatched,
                "project_snapshot_readback_verified": (
                    result.get("project_snapshot_readback_verified") is True
                ),
                "sdf_invocation_readback_verified": (
                    result.get("sdf_invocation_readback_verified") is True
                ),
                "readback_verified": True,
                "analysis_dispatched": False,
                "scheduler_admission_granted": False,
                "status": immediate_status,
            }
        )

    async def _recall_problem_memory_for_initial_analysis(
        self,
        *,
        request: SDFIntakeInvocationRequest,
        objective: str,
        exclude_source_ref: str | None,
    ) -> dict[str, object]:
        """Best-effort E5/Qdrant recall; PostgreSQL remains the content authority."""
        self._last_problem_memory_recall_receipt = None
        self._last_problem_memory_recall_error_type = None
        if self._qdrant_client is None:
            self._last_problem_memory_recall_status = "not_configured"
            return {"status": "not_configured", "results": []}
        if self._memory_space_ref is None or not self._memory_profile_refs:
            self._last_problem_memory_recall_status = "unavailable"
            self._last_problem_memory_recall_error_type = "MemorySpaceUnavailable"
            return {
                "status": "unavailable",
                "error_type": self._last_problem_memory_recall_error_type,
                "results": [],
            }
        profile_ref = next(
            (
                ref
                for ref in self._memory_profile_refs
                if ref.startswith("specialist-e5-profile:sdf-problems-")
            ),
            None,
        )
        if profile_ref is None:
            self._last_problem_memory_recall_status = "unavailable"
            self._last_problem_memory_recall_error_type = "MissingProblemsProfile"
            return {
                "status": "unavailable",
                "error_type": self._last_problem_memory_recall_error_type,
                "results": [],
            }
        try:
            recalled = await self.recall_specialist_memory_passages(
                memory_space_ref=self._memory_space_ref,
                profile_ref=profile_ref,
                query_ref=f"qdrant-query:sdf-initial-analysis-{request.suffix}",
                request_ref=(
                    f"embedding-request:sdf-initial-analysis-{request.suffix}"
                ),
                text=objective,
                limit=4,
            )
        except Exception as exc:  # noqa: BLE001 - recall must not gate analysis
            self._last_problem_memory_recall_status = "unavailable"
            self._last_problem_memory_recall_error_type = type(exc).__name__
            return {
                "status": "unavailable",
                "error_type": self._last_problem_memory_recall_error_type,
                "results": [],
            }
        raw_results = recalled.get("results")
        if (
            recalled.get("sql_rehydrated") is not True
            or recalled.get("qdrant_authoritative_content_included") is not False
            or not isinstance(raw_results, list)
        ):
            self._last_problem_memory_recall_status = "unavailable"
            self._last_problem_memory_recall_error_type = (
                "InvalidMemoryRecallReceipt"
            )
            return {
                "status": "unavailable",
                "error_type": self._last_problem_memory_recall_error_type,
                "results": [],
            }
        results: list[dict[str, object]] = []
        for item in raw_results:
            if (
                not isinstance(item, Mapping)
                or item.get("source_ref") == exclude_source_ref
            ):
                continue
            body = item.get("body")
            source_ref = item.get("source_ref")
            revision_ref = item.get("revision_ref")
            digest = item.get("content_digest")
            if not all(
                isinstance(value, str) and value.strip()
                for value in (body, source_ref, revision_ref, digest)
            ):
                continue
            results.append(
                {
                    "source_ref": source_ref,
                    "revision_ref": revision_ref,
                    "content_digest": digest,
                    "score": item.get("score"),
                    "body": body[:3000],
                    "body_truncated": len(body) > 3000,
                }
            )
        recall_status = "recalled" if results else "empty"
        receipt = {
            "status": recall_status,
            "schema": recalled.get("schema"),
            "query_ref": recalled.get("query_ref"),
            "candidate_count": recalled.get("candidate_count"),
            "rejected_candidate_count": recalled.get(
                "rejected_candidate_count"
            ),
            "result_count": len(results),
            "source_refs": [item["source_ref"] for item in results],
            "sql_rehydrated": True,
            "qdrant_authoritative_content_included": False,
        }
        self._last_problem_memory_recall_status = recall_status
        self._last_problem_memory_recall_receipt = receipt
        return {
            "status": recall_status,
            "results": results,
            "receipt": receipt,
        }

    async def _run_initial_analysis(
        self,
        *,
        client: PostgreSqlCellClient,
        request: SDFIntakeInvocationRequest,
        authoritative_issue: Mapping[str, Any],
        parsed_request: Mapping[str, Any],
        orientation: Mapping[str, Any],
        task: Any,
        candidate_ref: str,
        laboratory_catalog: SDFLaboratoryCatalogSnapshot,
        owned_executor_catalog: SDFOwnedExecutorCatalogSnapshot,
        blueprints: SDFResearchLaboratoryBlueprintSnapshot,
        machine_context: Mapping[str, object],
        memory_provision_status: str,
        problem_memory_status: str,
        exclude_memory_source_ref: str | None,
    ) -> dict[str, object]:
        """Run or replay the single durable first interpretation call."""
        self._last_problem_memory_recall_receipt = None
        self._last_problem_memory_recall_error_type = None
        self._last_problem_memory_recall_status = "not_requested"

        def restore_memory_recall(intent: SDFInitialAnalysisIntent) -> None:
            self._last_problem_memory_recall_status = intent.memory_recall_status
            self._last_problem_memory_recall_error_type = (
                intent.memory_recall_error_type
            )
            if intent.memory_recall_status in {"recalled", "empty"}:
                self._last_problem_memory_recall_receipt = {
                    "status": intent.memory_recall_status,
                    "source_refs": list(intent.memory_source_refs),
                    "result_count": len(intent.memory_source_refs),
                    "sql_rehydrated": True,
                    "qdrant_authoritative_content_included": False,
                    "replayed_from_intent": True,
                }
            elif intent.memory_recall_status == "unavailable":
                self._last_problem_memory_recall_receipt = {
                    "status": "unavailable",
                    "error_type": intent.memory_recall_error_type,
                    "source_refs": [],
                    "replayed_from_intent": True,
                }
            else:
                self._last_problem_memory_recall_receipt = None

        async def persist_status(
            status: str,
            reason: str | None,
        ) -> dict[str, object]:
            receipt = await persist_sdf_intake_invocation_status_cellular(
                client,
                request,
                status=status,
                reason=reason,
                observed_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            )
            return receipt.to_mapping()

        async def blocked(
            reason: str,
            *,
            analysis_started: bool = False,
            intent_ref: str | None = None,
            result_revision_ref: str | None = None,
            result_receipt: Mapping[str, object] | None = None,
            error_type: str | None = None,
            analysis: Mapping[str, Any] | None = None,
        ) -> dict[str, object]:
            status_receipt = await persist_status("blocked", reason)
            self._initial_analysis_status = reason
            self._last_initial_analysis_error_type = error_type
            self._last_initial_analysis = (
                dict(analysis) if analysis is not None else None
            )
            self._last_initial_analysis_receipt = (
                dict(result_receipt) if result_receipt is not None else None
            )
            return {
                "status": "blocked",
                "reason": reason,
                "analysis_started": analysis_started,
                "intent_ref": intent_ref,
                "result_revision_ref": result_revision_ref,
                "result_readback_verified": (
                    result_receipt.get("record_kind") == "result"
                    and result_receipt.get("readback_verified") is True
                    if result_receipt is not None
                    else False
                ),
                "analysis": dict(analysis) if analysis is not None else None,
                "error_type": error_type,
                "status_receipt": status_receipt,
            }

        existing_result = await load_sdf_initial_analysis_result_cellular(
            client,
            request,
        )
        if existing_result is not None:
            intent, result = existing_result
            restore_memory_recall(intent)
            if result.outcome == "valid" and result.analysis is not None:
                latest_status = await load_sdf_intake_invocation_status_cellular(
                    client,
                    request,
                )
                if latest_status.status == "completed":
                    status_receipt = latest_status.to_mapping()
                    invocation_state = "completed"
                else:
                    status_receipt = await persist_status("started", None)
                    invocation_state = "started"
                self._initial_analysis_status = "started"
                self._last_initial_analysis = dict(result.analysis)
                self._last_initial_analysis_error_type = None
                receipt_mapping = {
                    "intent_ref": intent.intent_ref,
                    "revision_ref": intent.result_revision_ref,
                    "record_kind": "result",
                    "readback_verified": True,
                    "replayed": True,
                }
                self._last_initial_analysis_receipt = receipt_mapping
                return {
                    "status": invocation_state,
                    "reason": None,
                    "analysis_started": True,
                    "intent_ref": intent.intent_ref,
                    "result_revision_ref": intent.result_revision_ref,
                    "result_readback_verified": True,
                    "analysis": dict(result.analysis),
                    "outcome": result.outcome,
                    "error_type": None,
                    "result_receipt": receipt_mapping,
                    "status_receipt": status_receipt,
                }
            reason = (
                "sdf_initial_analysis_output_invalid"
                if result.outcome == "invalid"
                else "sdf_initial_analysis_outcome_ambiguous"
            )
            return await blocked(
                reason,
                analysis_started=True,
                intent_ref=intent.intent_ref,
                result_revision_ref=intent.result_revision_ref,
                result_receipt={
                    "intent_ref": intent.intent_ref,
                    "revision_ref": intent.result_revision_ref,
                    "record_kind": "result",
                    "readback_verified": True,
                    "replayed": True,
                },
                error_type=result.validation_error or result.error_type,
            )

        existing_intent = await load_sdf_initial_analysis_intent_cellular(
            client,
            request,
        )
        if existing_intent is not None:
            restore_memory_recall(existing_intent)
            return await blocked(
                "sdf_initial_analysis_outcome_ambiguous",
                analysis_started=True,
                intent_ref=existing_intent.intent_ref,
                error_type="MissingDurableResult",
            )

        settings = self._initial_analysis_settings
        if settings is None:
            return await blocked("sdf_initial_analysis_disabled")

        binding = next(
            (
                item
                for item in self._llm_access_bindings
                if item[0] == settings.model_ref
            ),
            None,
        )
        if binding is None:
            return await blocked(
                "sdf_initial_analysis_model_not_bound",
                error_type="MissingLLMBinding",
            )

        problem_memory_recall = await self._recall_problem_memory_for_initial_analysis(
            request=request,
            objective=task.objective,
            exclude_source_ref=exclude_memory_source_ref,
        )
        try:
            prompt = _build_sdf_initial_analysis_prompt(
                request=request,
                authoritative_issue=authoritative_issue,
                parsed_request=parsed_request,
                orientation=orientation,
                task=task,
                laboratory_catalog=laboratory_catalog,
                owned_executor_catalog=owned_executor_catalog,
                blueprints=blueprints,
                machine_context=machine_context,
                memory_provision_status=memory_provision_status,
                problem_memory_status=problem_memory_status,
                problem_memory_recall=problem_memory_recall,
                max_prompt_chars=settings.max_prompt_chars,
            )
            memory_recall_results = problem_memory_recall.get("results", [])
            memory_source_refs = tuple(
                item["source_ref"]
                for item in memory_recall_results
                if isinstance(item, Mapping)
                and isinstance(item.get("source_ref"), str)
            ) if isinstance(memory_recall_results, list) else ()
            memory_recall_status = str(
                problem_memory_recall.get("status", "not_configured")
            )
            memory_recall_error_type = problem_memory_recall.get("error_type")
            self._last_problem_memory_recall_status = str(
                problem_memory_recall.get("status", "not_configured")
            )
            if isinstance(problem_memory_recall.get("receipt"), Mapping):
                self._last_problem_memory_recall_receipt = dict(
                    problem_memory_recall["receipt"]
                )
            elif self._last_problem_memory_recall_status == "omitted_prompt_limit":
                self._last_problem_memory_recall_receipt = {
                    "status": "omitted_prompt_limit",
                    "source_refs": [],
                    "prompt_limit_applied": True,
                }
        except (TypeError, ValueError) as exc:
            return await blocked(
                "sdf_initial_analysis_prompt_invalid",
                error_type=type(exc).__name__,
            )

        request_ref = (
            f"llm-request:sdf-initial-analysis-{request.suffix}"
        )
        intent = SDFInitialAnalysisIntent(
            invocation_ref=request.invocation_ref,
            request_ref=request_ref,
            model_ref=settings.model_ref,
            model_component_ref=binding[1],
            qualification=binding[2],
            prompt_digest=hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            timeout_seconds=settings.timeout_seconds,
            created_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            memory_recall_status=cast(Any, memory_recall_status),
            memory_source_refs=memory_source_refs,
            memory_recall_error_type=(
                memory_recall_error_type
                if isinstance(memory_recall_error_type, str)
                else None
            ),
        )
        intent_receipt = await persist_sdf_initial_analysis_intent_cellular(
            client,
            request,
            intent,
        )
        if intent_receipt.replayed:
            restored = await load_sdf_initial_analysis_result_cellular(
                client,
                request,
            )
            if restored is None:
                return await blocked(
                    "sdf_initial_analysis_outcome_ambiguous",
                    analysis_started=True,
                    intent_ref=intent.intent_ref,
                    error_type="ConcurrentOrInterruptedCall",
                )
            restored_intent, restored_result = restored
            if restored_intent != intent:
                raise SDFResearchSpecialistComponentError(
                    "replayed initial-analysis intent differs from the current prompt"
                )
            if (
                restored_result.outcome == "valid"
                and restored_result.analysis is not None
            ):
                status_receipt = await persist_status("started", None)
                self._initial_analysis_status = "started"
                self._last_initial_analysis = dict(restored_result.analysis)
                result_receipt = {
                    **intent_receipt.to_mapping(),
                    "revision_ref": intent.result_revision_ref,
                    "record_kind": "result",
                    "replayed": True,
                }
                self._last_initial_analysis_receipt = result_receipt
                self._last_initial_analysis_error_type = None
                return {
                    "status": "started",
                    "reason": None,
                    "analysis_started": True,
                    "intent_ref": intent.intent_ref,
                    "result_revision_ref": intent.result_revision_ref,
                    "result_readback_verified": True,
                    "analysis": dict(restored_result.analysis),
                    "outcome": restored_result.outcome,
                    "error_type": None,
                    "result_receipt": result_receipt,
                    "status_receipt": status_receipt,
                }
            reason = (
                "sdf_initial_analysis_output_invalid"
                if restored_result.outcome == "invalid"
                else "sdf_initial_analysis_outcome_ambiguous"
            )
            return await blocked(
                reason,
                analysis_started=True,
                intent_ref=intent.intent_ref,
                result_revision_ref=intent.result_revision_ref,
                error_type=(
                    restored_result.validation_error
                    or restored_result.error_type
                ),
            )

        self._last_initial_analysis_error_type = None
        try:
            inference = await self.generate_with_llm(
                model_ref=settings.model_ref,
                request_ref=request_ref,
                prompt=prompt,
                context={
                    "invocation_ref": request.invocation_ref,
                    "intake_ref": request.intake_ref,
                    "candidate_ref": candidate_ref,
                    "proposal_only": True,
                    "scheduler_authorization_granted": False,
                },
                timeout=settings.timeout_seconds,
                allow_experimental=settings.allow_experimental,
            )
        except Exception as exc:  # noqa: BLE001 - persisted intent forbids blind retry
            result = SDFInitialAnalysisResult(
                intent_ref=intent.intent_ref,
                outcome="indeterminate",
                observed_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                raw_output=None,
                analysis=None,
                validation_error=None,
                error_type=type(exc).__name__,
                backend=None,
                model_revision=None,
                qualification=binding[2],
            )
        else:
            response_metadata = getattr(inference, "metadata", None)
            model_revision = (
                response_metadata.get("model_revision")
                if isinstance(response_metadata, Mapping)
                else None
            )
            response_backend = getattr(inference, "backend", None)
            response_text = getattr(inference, "text", None)
            provenance_complete = (
                isinstance(model_revision, str)
                and bool(model_revision.strip())
                and isinstance(response_backend, str)
                and bool(response_backend.strip())
                and isinstance(response_text, str)
            )
            if not provenance_complete:
                result = SDFInitialAnalysisResult(
                    intent_ref=intent.intent_ref,
                    outcome="indeterminate",
                    observed_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                    raw_output=None,
                    analysis=None,
                    validation_error=None,
                    error_type="IncompleteLLMResponseProvenance",
                    backend=(
                        response_backend
                        if isinstance(response_backend, str)
                        and response_backend.strip()
                        else None
                    ),
                    model_revision=(
                        model_revision
                        if isinstance(model_revision, str)
                        and model_revision.strip()
                        else None
                    ),
                    qualification=binding[2],
                )
            else:
                try:
                    analysis = sdf_initial_analysis_from_json(response_text)
                except SDFInitialAnalysisContractError as exc:
                    result = SDFInitialAnalysisResult(
                        intent_ref=intent.intent_ref,
                        outcome="invalid",
                        observed_at=datetime.now(UTC).isoformat().replace(
                            "+00:00", "Z"
                        ),
                        raw_output=response_text,
                        analysis=None,
                        validation_error=type(exc).__name__,
                        error_type=None,
                        backend=response_backend,
                        model_revision=model_revision,
                        qualification=binding[2],
                    )
                else:
                    result = SDFInitialAnalysisResult(
                        intent_ref=intent.intent_ref,
                        outcome="valid",
                        observed_at=datetime.now(UTC).isoformat().replace(
                            "+00:00", "Z"
                        ),
                        raw_output=response_text,
                        analysis=analysis.to_mapping(),
                        validation_error=None,
                        error_type=None,
                        backend=response_backend,
                        model_revision=model_revision,
                        qualification=binding[2],
                    )

        result_receipt = await persist_sdf_initial_analysis_result_cellular(
            client,
            request,
            intent,
            result,
        )
        result_receipt_mapping = result_receipt.to_mapping()
        if result.outcome == "valid" and result.analysis is not None:
            started_status_receipt = await persist_status("started", None)
            self._initial_analysis_status = "started"
            self._last_initial_analysis = dict(result.analysis)
            self._last_initial_analysis_error_type = None
            self._last_initial_analysis_receipt = result_receipt_mapping
            return {
                "status": "started",
                "reason": None,
                "analysis_started": True,
                "intent_ref": intent.intent_ref,
                "result_revision_ref": intent.result_revision_ref,
                "result_readback_verified": result_receipt.readback_verified,
                "analysis": dict(result.analysis),
                "outcome": result.outcome,
                "error_type": None,
                "result_receipt": result_receipt_mapping,
                "status_receipt": started_status_receipt,
            }
        reason = (
            "sdf_initial_analysis_output_invalid"
            if result.outcome == "invalid"
            else "sdf_initial_analysis_outcome_ambiguous"
        )
        return await blocked(
            reason,
            analysis_started=True,
            intent_ref=intent.intent_ref,
            result_revision_ref=intent.result_revision_ref,
            result_receipt=result_receipt_mapping,
            error_type=result.validation_error or result.error_type,
        )


    def _ordered_research_laboratory_targets(
        self,
        candidate: SDFPlanCandidate,
    ) -> tuple[tuple[str, tuple[LaboratoryResearchConsultationTask, ...]], ...]:
        """Match requested task capabilities against the verified lab snapshot."""
        snapshot = self._last_laboratory_catalog
        if snapshot is None:
            raise RuntimeError("sdf_laboratory_catalog_not_discovered")

        tasks_by_ref: dict[str, LaboratoryResearchConsultationTask] = {}
        for plan in candidate.plans:
            for task in plan.tasks:
                consultation_task = LaboratoryResearchConsultationTask(
                    task_ref=task.task_ref,
                    capability=task.capability,
                    objective=task.objective,
                    constraints=tuple(task.constraints),
                    success_criteria=tuple(task.success_criteria),
                )
                previous = tasks_by_ref.get(consultation_task.task_ref)
                if previous is not None and previous != consultation_task:
                    raise RuntimeError(
                        "candidate reuses a task reference with conflicting consultation data"
                    )
                tasks_by_ref.setdefault(
                    consultation_task.task_ref,
                    consultation_task,
                )

        requested_tasks = tuple(tasks_by_ref.values())
        entries_by_component = {
            entry.component_ref: entry for entry in snapshot.entries
        }
        targets: list[
            tuple[str, tuple[LaboratoryResearchConsultationTask, ...]]
        ] = []
        for component_ref in SDF_LABORATORY_COMPONENT_REFS:
            entry = entries_by_component.get(component_ref)
            if entry is None:
                continue
            matched_tasks = tuple(
                task
                for task in requested_tasks
                if task.capability in entry.capabilities
            )
            if matched_tasks:
                # Disabled/unavailable entries remain addressable when their
                # declared catalogue still identifies a relevant capability:
                # the cell returns the authoritative unavailable outcome.
                targets.append((component_ref, matched_tasks))
        return tuple(targets)

    async def _consult_research_laboratories(
        self,
        *,
        candidate: SDFPlanCandidate,
        run_ref: str,
        max_consultations: int,
    ) -> tuple[SDFConsultation, ...]:
        """Send typed pre-admission consultation requests to configured lab cells."""
        if self._cell_access is None:
            raise RuntimeError("SDF component cell access is not bound")
        if (
            isinstance(max_consultations, bool)
            or not isinstance(max_consultations, int)
            or max_consultations < 0
        ):
            raise ValueError("max_consultations must be a non-negative integer")
        targets_with_tasks = self._ordered_research_laboratory_targets(
            candidate
        )[:max_consultations]
        targets = tuple(component_ref for component_ref, _tasks in targets_with_tasks)
        self._last_consultation_target_refs = targets
        if not targets_with_tasks:
            return ()
        replies = await asyncio.gather(
            *(
                self._request_laboratory_consultation(
                    component_ref=component_ref,
                    candidate=candidate,
                    run_ref=run_ref,
                    tasks=tasks,
                )
                for component_ref, tasks in targets_with_tasks
            ),
            return_exceptions=True,
        )
        received_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        consultations: list[SDFConsultation] = []
        for component_ref, reply_result in zip(targets, replies, strict=True):
            if isinstance(reply_result, asyncio.CancelledError):
                raise reply_result
            if isinstance(reply_result, Exception):
                expected_request_ref = None
                reply = reply_result
            else:
                expected_request_ref, reply = reply_result
            if isinstance(reply, Event) and reply.data_handles:
                for handle in reply.data_handles:
                    self._cell_access.data_blocks.release(handle.handle_id)
            source_ref = (
                "laboratory:" + component_ref.removeprefix("component:laboratory-")
            )
            fallback_method_ref = "method:sdf-laboratory-consultation-cell.v1"
            try:
                if expected_request_ref is None:
                    raise LaboratoryResearchConsultationContractError(
                        "laboratory consultation request did not return"
                    )
                result = self._parse_laboratory_consultation_reply(
                    reply,
                    expected_request_ref=expected_request_ref,
                )
                if (
                    result.laboratory_ref != source_ref
                    or result.run_ref != run_ref
                    or result.candidate_ref != candidate.candidate_ref
                ):
                    raise LaboratoryResearchConsultationContractError(
                        "laboratory consultation result lineage differs from its request"
                    )
            except (
                LaboratoryResearchConsultationContractError,
                TypeError,
                ValueError,
            ):
                status = "unavailable"
                method_ref = fallback_method_ref
                recommendation = (
                    "Aucune réponse de consultation cellulaire vérifiable n'a été "
                    "reçue de ce laboratoire."
                )
                constraints = (
                    "consultation_status=unavailable",
                    "reason=cellular_response_unavailable_or_invalid",
                    "scientific_analysis_performed=false",
                    "execution_eligibility=not_proven",
                )
                evidence_refs: tuple[str, ...] = ()
                source_digest = sdf_canonical_mapping_digest(
                    {
                        "run_ref": run_ref,
                        "candidate_ref": candidate.candidate_ref,
                        "component_ref": component_ref,
                        "status": status,
                    }
                )
            else:
                status = result.status
                method_ref = result.method_ref
                recommendation = result.recommendation
                constraints = (
                    f"consultation_status={result.status}",
                    f"scientific_analysis_performed={str(result.scientific_analysis_performed).lower()}",
                    f"execution_eligibility={result.execution_eligibility}",
                    *result.constraints,
                )
                evidence_refs = result.evidence_refs
                source_digest = sdf_canonical_mapping_digest(result.to_mapping())
            consultation_digest = sdf_canonical_mapping_digest(
                {
                    "candidate_ref": candidate.candidate_ref,
                    "source_ref": source_ref,
                    "source_digest": source_digest,
                    "method_ref": method_ref,
                }
            )
            consultations.append(
                SDFConsultation(
                    schema=SDF_CONSULTATION_SCHEMA,
                    consultation_ref=f"sdf-consultation:{consultation_digest[:24]}",
                    candidate_ref=candidate.candidate_ref,
                    source_ref=source_ref,
                    source_kind="laboratory",
                    received_at=received_at,
                    method_ref=method_ref,
                    recommendation=recommendation,
                    constraints=constraints,
                    evidence_refs=evidence_refs,
                )
            )
        return tuple(consultations)

    async def _request_laboratory_consultation(
        self,
        *,
        component_ref: str,
        candidate: SDFPlanCandidate,
        run_ref: str,
        tasks: tuple[LaboratoryResearchConsultationTask, ...],
    ) -> tuple[str, object]:
        identity = {
            "run_ref": run_ref,
            "candidate_ref": candidate.candidate_ref,
            "source_proposal_ref": candidate.source_proposal_ref,
            "work_package_ref": candidate.work_package_ref,
            "laboratory_ref": (
                "laboratory:" + component_ref.removeprefix("component:laboratory-")
            ),
            "tasks": [item.to_mapping() for item in tasks],
        }
        request_digest = sdf_canonical_mapping_digest(identity)
        request = LaboratoryResearchConsultationRequest(
            request_ref=f"laboratory-consultation-request:{request_digest[:24]}",
            run_ref=run_ref,
            candidate_ref=candidate.candidate_ref,
            source_proposal_ref=candidate.source_proposal_ref,
            work_package_ref=candidate.work_package_ref,
            laboratory_ref=identity["laboratory_ref"],
            tasks=tasks,
        )
        reply = await self._cell_access.request_cell(
            component_ref,
            request.to_mapping(),
            metadata={
                "operation": LABORATORY_RESEARCH_CONSULTATION_KIND,
                "request_ref": request.request_ref,
                "run_ref": request.run_ref,
                "candidate_ref": request.candidate_ref,
                "laboratory_ref": request.laboratory_ref,
            },
        )
        return request.request_ref, reply

    def _parse_laboratory_consultation_reply(
        self,
        reply: object,
        *,
        expected_request_ref: str,
    ) -> LaboratoryResearchConsultationResult:
        if (
            not isinstance(reply, Event)
            or reply.type is not EventType.CELL_MESSAGE
            or not isinstance(reply.source, str)
            or not reply.source.startswith("component:laboratory-")
            or reply.dest != self.name
            or reply.data_handles
        ):
            raise LaboratoryResearchConsultationContractError(
                "laboratory consultation response envelope is invalid"
            )
        payload = reply.payload
        if (
            not isinstance(payload, Mapping)
            or payload.get("ok") is not True
            or not isinstance(payload.get("result"), Mapping)
        ):
            raise LaboratoryResearchConsultationContractError(
                "laboratory consultation response result is missing"
            )
        result = LaboratoryResearchConsultationResult.from_mapping(
            payload["result"]
        )
        expected_lab_ref = (
            "laboratory:"
            + reply.source.removeprefix("component:laboratory-")
        )
        if (
            result.laboratory_ref != expected_lab_ref
            or result.request_ref != expected_request_ref
        ):
            raise LaboratoryResearchConsultationContractError(
                "laboratory consultation response correlation differs"
            )
        return result

    async def _generate_research_json(
        self,
        *,
        operation: str,
        idempotency_key: str,
        run_ref: str,
        candidate_ref: str,
        instruction: str,
        input_mapping: Mapping[str, object],
    ) -> Mapping[str, Any]:
        settings = self._initial_analysis_settings
        if settings is None:
            raise RuntimeError("SDF cellular LLM settings are not configured")
        prompt = (
            instruction
            + "\n\nDONNÉES SOURCÉES (JSON) :\n"
            + json.dumps(
                dict(input_mapping),
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
        )
        if len(prompt) > settings.max_prompt_chars:
            raise ValueError(
                f"SDF {operation} prompt exceeds the configured character limit"
            )
        request_digest = hashlib.sha256(
            idempotency_key.encode("utf-8")
        ).hexdigest()
        inference = await self.generate_with_llm(
            model_ref=settings.model_ref,
            request_ref=f"llm-request:sdf-{operation}-{request_digest[:24]}",
            prompt=prompt,
            context={
                "operation": f"sdf.research.{operation}",
                "run_ref": run_ref,
                "candidate_ref": candidate_ref,
                "proposal_only": True,
                "execution_authorized": False,
                "scheduler_authorization_granted": False,
            },
            timeout=settings.timeout_seconds,
            allow_experimental=settings.allow_experimental,
        )
        if (
            not isinstance(inference.backend, str)
            or not inference.backend.strip()
            or not isinstance(inference.text, str)
            or not inference.text.strip()
        ):
            raise RuntimeError(
                "SDF research LLM response lacks text/backend provenance"
            )
        try:
            decoded = json.loads(inference.text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"SDF {operation} response is not strict JSON") from exc
        if not isinstance(decoded, Mapping):
            raise TypeError(f"SDF {operation} response must be a JSON object")
        return decoded

    @staticmethod
    def _research_dimensions(
        candidate: SDFPlanCandidate,
    ) -> tuple[dict[str, str], ...]:
        dimensions: dict[str, dict[str, str]] = {}
        for plan in candidate.plans:
            for task in plan.tasks:
                for criterion in task.success_criteria:
                    digest = sdf_canonical_mapping_digest(
                        {
                            "plan_ref": plan.plan_ref,
                            "task_ref": task.task_ref,
                            "criterion": criterion,
                        }
                    )
                    dimension_ref = f"sdf-dimension:criterion-{digest[:24]}"
                    dimensions[dimension_ref] = {
                        "dimension_ref": dimension_ref,
                        "plan_ref": plan.plan_ref,
                        "task_ref": task.task_ref,
                        "criterion": criterion,
                    }
        return tuple(dimensions.values())

    async def _assess_research_candidate(
        self,
        *,
        client: PostgreSqlCellClient,
        run_ref: str,
        candidate: SDFPlanCandidate,
        consultations: tuple[SDFConsultation, ...],
        initial_analysis: Mapping[str, object],
        authoritative_evidence_refs: tuple[str, ...],
        max_model_calls: int,
        recipient_ref: str,
        idempotency_key: str,
        request_digest: str,
    ):
        settings = self._initial_analysis_settings
        if settings is None:
            raise RuntimeError("SDF research LLM settings are not configured")
        if max_model_calls < 1:
            raise ValueError("SDF assessment has no remaining model-call budget")
        dimensions = self._research_dimensions(candidate)
        if not dimensions:
            raise ValueError("SDF candidate has no success-criteria dimensions")
        allowed_evidence_refs = tuple(authoritative_evidence_refs)
        if not allowed_evidence_refs or not set(allowed_evidence_refs).issubset(
            set(candidate.evidence_refs)
        ):
            raise ValueError(
                "SDF assessment evidence is not bound to the authoritative intake"
            )
        output = await self._generate_research_json(
            operation="assess",
            idempotency_key=idempotency_key,
            run_ref=run_ref,
            candidate_ref=candidate.candidate_ref,
            instruction=(
                "Tu réalises une évaluation SDF pré-admission, provisoire et "
                "multidimensionnelle. Évalue chaque critère fourni, sans ajouter "
                "de dimension, de preuve, de capacité ou de résultat expérimental. "
                "Les catalogues de laboratoire sont descriptifs : une disponibilité "
                "déclarée ou une sonde logicielle ne prouve jamais une capacité "
                "d'exécution. La confiance est une estimation du modèle, pas une "
                "mesure calibrée. Réponds uniquement en JSON strict avec exactement "
                "schema, summary et scores. schema vaut "
                "missipy.research.sdf_candidate_assessment_generation.v1. scores "
                "contient exactement un objet par dimension, chacun avec exactement "
                "dimension_ref, direction, value, confidence, rationale et evidence_refs. "
                "direction vaut maximize ou minimize et correspond au sens du critère ; "
                "value et confidence sont compris entre 0 et 1. Pour minimize, une "
                "valeur plus faible est meilleure. Chaque score cite au moins une "
                "référence d'évidence autorisée. L'analyse initiale reste une "
                "proposition LLM, pas une preuve."
            ),
            input_mapping={
                "schema": "missipy.research.sdf_candidate_assessment_input.v1",
                "candidate": sdf_plan_candidate_to_mapping(candidate),
                "initial_analysis": {
                    "role": "proposal_only",
                    "authority": "non_authoritative",
                    "content": dict(initial_analysis),
                },
                "consultations": [
                    {
                        "schema": item.schema,
                        "consultation_ref": item.consultation_ref,
                        "source_ref": item.source_ref,
                        "recommendation": item.recommendation,
                        "constraints": list(item.constraints),
                    }
                    for item in consultations
                ],
                "dimensions": list(dimensions),
                "allowed_evidence_refs": list(allowed_evidence_refs),
            },
        )
        if set(output) != {"schema", "summary", "scores"} or output.get(
            "schema"
        ) != "missipy.research.sdf_candidate_assessment_generation.v1":
            raise ValueError("SDF assessment response has an unsupported shape")
        summary = output.get("summary")
        raw_scores = output.get("scores")
        if (
            not isinstance(summary, str)
            or not summary.strip()
            or not isinstance(raw_scores, list)
            or len(raw_scores) != len(dimensions)
        ):
            raise ValueError("SDF assessment response omits its summary or scores")
        dimension_refs = {item["dimension_ref"] for item in dimensions}
        scores: list[SDFMetricScore] = []
        assessed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        for raw_score in raw_scores:
            if (
                not isinstance(raw_score, Mapping)
                or set(raw_score)
                != {
                    "dimension_ref",
                    "direction",
                    "value",
                    "confidence",
                    "rationale",
                    "evidence_refs",
                }
            ):
                raise ValueError("SDF assessment score has an invalid shape")
            dimension_ref = raw_score.get("dimension_ref")
            direction = raw_score.get("direction")
            rationale = raw_score.get("rationale")
            raw_evidence = raw_score.get("evidence_refs")
            if (
                not isinstance(dimension_ref, str)
                or dimension_ref not in dimension_refs
                or direction not in {"maximize", "minimize"}
                or not isinstance(rationale, str)
                or not rationale.strip()
                or not isinstance(raw_evidence, list)
                or not raw_evidence
                or any(not isinstance(item, str) for item in raw_evidence)
                or len(raw_evidence) != len(set(raw_evidence))
                or not set(raw_evidence).issubset(set(allowed_evidence_refs))
            ):
                raise ValueError(
                    "SDF assessment score cites an unknown dimension/evidence"
                )
            scores.append(
                SDFMetricScore(
                    schema=SDF_SCORE_SCHEMA,
                    dimension_ref=dimension_ref,
                    value=raw_score.get("value"),
                    direction=direction,
                    confidence=raw_score.get("confidence"),
                    assessor_ref=settings.model_ref,
                    method_ref="method:sdf-llm-provisional-assessment.v1",
                    assessed_at=assessed_at,
                    evidence_refs=tuple(raw_evidence),
                    rationale=rationale,
                )
            )
        if {item.dimension_ref for item in scores} != dimension_refs:
            raise ValueError("SDF assessment does not cover every success criterion")
        assessment_digest = sdf_canonical_mapping_digest(
            {
                "candidate_ref": candidate.candidate_ref,
                "request_digest": request_digest,
                "scores": [
                    {
                        "dimension_ref": item.dimension_ref,
                        "direction": item.direction,
                        "value": item.value,
                        "confidence": item.confidence,
                    }
                    for item in scores
                ],
            }
        )
        assessment = SDFCandidateAssessment(
            schema=SDF_ASSESSMENT_SCHEMA,
            assessment_ref=f"sdf-assessment:{assessment_digest[:24]}",
            candidate_ref=candidate.candidate_ref,
            assessed_at=assessed_at,
            scores=tuple(scores),
            evidence_refs=tuple(
                dict.fromkeys(ref for score in scores for ref in score.evidence_refs)
            ),
            summary=summary,
            model_call_count=1,
            tool_call_count=0,
        )
        return await persist_sdf_cell_operation_result_cellular(
            client,
            run_ref=run_ref,
            operation="assess",
            candidate_ref=candidate.candidate_ref,
            recipient_ref=recipient_ref,
            idempotency_key=idempotency_key,
            request_digest=request_digest,
            value=assessment,
            model_calls_used=1,
            tool_calls_used=0,
            evidence_refs=tuple(
                dict.fromkeys((*candidate.evidence_refs, *assessment.evidence_refs))
            ),
            created_at=assessed_at,
        )

    async def _propose_research_variants(
        self,
        *,
        client: PostgreSqlCellClient,
        run_ref: str,
        candidate: SDFPlanCandidate,
        assessment: SDFCandidateAssessment,
        consultations: tuple[SDFConsultation, ...],
        next_depth: int,
        max_candidates: int,
        max_model_calls: int,
        recipient_ref: str,
        idempotency_key: str,
        request_digest: str,
    ):
        if max_model_calls < 1:
            raise ValueError("SDF variant generation has no remaining model-call budget")
        task_descriptors = tuple(
            {
                "plan_ref": plan.plan_ref,
                "task_ref": task.task_ref,
                "objective": task.objective,
                "constraints": list(task.constraints),
                "success_criteria": list(task.success_criteria),
            }
            for plan in candidate.plans
            for task in plan.tasks
        )
        output = await self._generate_research_json(
            operation="propose-variants",
            idempotency_key=idempotency_key,
            run_ref=run_ref,
            candidate_ref=candidate.candidate_ref,
            instruction=(
                "Tu proposes des variantes de plan SDF pré-admission. Tu ne crées "
                "aucun spécialiste, composant, capacité, logiciel, visite ou tâche "
                "exécutable. Tu peux uniquement reformuler/améliorer objective, "
                "constraints et success_criteria des tâches déjà fournies. Préserve "
                "leurs identités et leurs contrats. Retourne zéro variante si aucune "
                "amélioration défendable n'est possible. Réponds uniquement en JSON "
                "strict avec exactement schema et variants. schema vaut "
                "missipy.research.sdf_variant_generation.v1. variants est une liste "
                "de longueur au plus max_candidates ; chaque variante contient "
                "exactement rationale et task_updates. Chaque task_update contient "
                "exactement plan_ref, task_ref, objective, constraints et "
                "success_criteria, pour chaque tâche fournie exactement une fois."
            ),
            input_mapping={
                "schema": "missipy.research.sdf_variant_generation_input.v1",
                "candidate": sdf_plan_candidate_to_mapping(candidate),
                "assessment": {
                    "assessment_ref": assessment.assessment_ref,
                    "summary": assessment.summary,
                    "scores": [
                        {
                            "dimension_ref": item.dimension_ref,
                            "value": item.value,
                            "direction": item.direction,
                            "confidence": item.confidence,
                            "rationale": item.rationale,
                        }
                        for item in assessment.scores
                    ],
                },
                "consultations": [
                    {
                        "source_ref": item.source_ref,
                        "recommendation": item.recommendation,
                        "constraints": list(item.constraints),
                    }
                    for item in consultations
                ],
                "task_descriptors": list(task_descriptors),
                "next_depth": next_depth,
                "max_candidates": max_candidates,
            },
        )
        if set(output) != {"schema", "variants"} or output.get(
            "schema"
        ) != "missipy.research.sdf_variant_generation.v1":
            raise ValueError("SDF variant response has an unsupported shape")
        raw_variants = output.get("variants")
        if (
            not isinstance(raw_variants, list)
            or len(raw_variants) > max_candidates
        ):
            raise ValueError("SDF variant response exceeds the candidate budget")
        expected_task_keys = {
            (item["plan_ref"], item["task_ref"]) for item in task_descriptors
        }
        original_task_by_key = {
            (plan.plan_ref, task.task_ref): task
            for plan in candidate.plans
            for task in plan.tasks
        }
        stamp = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        variants: list[SDFPlanCandidate] = []
        for raw_variant in raw_variants:
            if (
                not isinstance(raw_variant, Mapping)
                or set(raw_variant) != {"rationale", "task_updates"}
                or not isinstance(raw_variant.get("rationale"), str)
                or not raw_variant.get("rationale", "").strip()
                or not isinstance(raw_variant.get("task_updates"), list)
            ):
                raise ValueError("SDF variant has an invalid shape")
            updates: dict[tuple[str, str], Mapping[str, Any]] = {}
            for raw_update in raw_variant["task_updates"]:
                if (
                    not isinstance(raw_update, Mapping)
                    or set(raw_update)
                    != {
                        "plan_ref",
                        "task_ref",
                        "objective",
                        "constraints",
                        "success_criteria",
                    }
                ):
                    raise ValueError("SDF variant task update has an invalid shape")
                key = (raw_update.get("plan_ref"), raw_update.get("task_ref"))
                objective = raw_update.get("objective")
                constraints = raw_update.get("constraints")
                success_criteria = raw_update.get("success_criteria")
                if (
                    key not in expected_task_keys
                    or key in updates
                    or not isinstance(objective, str)
                    or not objective.strip()
                    or not isinstance(constraints, list)
                    or any(
                        not isinstance(item, str) or not item.strip()
                        for item in constraints
                    )
                    or not isinstance(success_criteria, list)
                    or not success_criteria
                    or any(
                        not isinstance(item, str) or not item.strip()
                        for item in success_criteria
                    )
                ):
                    raise ValueError("SDF variant task update is incomplete or unbound")
                original = original_task_by_key[key]
                if (
                    objective == original.objective
                    and tuple(constraints) == original.constraints
                    and tuple(success_criteria) == original.success_criteria
                ):
                    raise ValueError("SDF variant does not change its parent plan")
                updates[key] = raw_update
            if set(updates) != expected_task_keys:
                raise ValueError("SDF variant must preserve every original task")
            ordered_updates = [dict(updates[key]) for key in sorted(updates)]
            variant_seed = sdf_canonical_mapping_digest(
                {
                    "parent_candidate_ref": candidate.candidate_ref,
                    "updates": ordered_updates,
                }
            )
            plan_variants: list[SpecialistTaskPlan] = []
            for plan in candidate.plans:
                plan_seed = sdf_canonical_mapping_digest(
                    {
                        "variant_seed": variant_seed,
                        "parent_plan_ref": plan.plan_ref,
                    }
                )
                new_plan_ref = f"specialist-task-plan:sdf-variant-{plan_seed[:24]}"
                task_ref_map = {
                    task.task_ref: (
                        "specialist-task:sdf-variant-"
                        + sdf_canonical_mapping_digest(
                            {
                                "variant_seed": variant_seed,
                                "plan_ref": plan.plan_ref,
                                "task_ref": task.task_ref,
                            }
                        )[:24]
                    )
                    for task in plan.tasks
                }
                updated_tasks = []
                for task in plan.tasks:
                    update = updates[(plan.plan_ref, task.task_ref)]
                    task_seed = sdf_canonical_mapping_digest(
                        {
                            "variant_seed": variant_seed,
                            "plan_ref": plan.plan_ref,
                            "task_ref": task.task_ref,
                        }
                    )
                    updated_tasks.append(
                        replace(
                            task,
                            task_ref=task_ref_map[task.task_ref],
                            plan_ref=new_plan_ref,
                            objective=update["objective"],
                            constraints=tuple(update["constraints"]),
                            success_criteria=tuple(update["success_criteria"]),
                            idempotency_key=f"sdf-variant-task:{task_seed[:24]}",
                            metadata={
                                **dict(task.metadata),
                                "sdf_parent_task_ref": task.task_ref,
                                "sdf_parent_candidate_ref": candidate.candidate_ref,
                            },
                        )
                    )
                dependencies = tuple(
                    replace(
                        dependency,
                        task_ref=task_ref_map[dependency.task_ref],
                        depends_on_task_ref=task_ref_map[
                            dependency.depends_on_task_ref
                        ],
                    )
                    for dependency in plan.dependencies
                )
                plan_variants.append(
                    SpecialistTaskPlan(
                        schema=SPECIALIST_TASK_PLAN_SCHEMA,
                        plan_ref=new_plan_ref,
                        mission_ref=plan.mission_ref,
                        specialist_ref=plan.specialist_ref,
                        tasks=tuple(updated_tasks),
                        dependencies=dependencies,
                        requested_parallelism=plan.requested_parallelism,
                    )
                )
            variants.append(
                SDFPlanCandidate(
                    schema=SDF_CANDIDATE_SCHEMA,
                    candidate_ref=f"sdf-candidate:{variant_seed[:24]}",
                    source_proposal_ref=candidate.source_proposal_ref,
                    work_package_ref=candidate.work_package_ref,
                    created_at=stamp,
                    depth=next_depth,
                    plans=tuple(plan_variants),
                    rationale=raw_variant["rationale"],
                    parent_candidate_ref=candidate.candidate_ref,
                    context_refs=tuple(
                        dict.fromkeys(
                            (
                                *candidate.context_refs,
                                assessment.assessment_ref,
                                *(item.consultation_ref for item in consultations),
                            )
                        )
                    ),
                    evidence_refs=tuple(
                        dict.fromkeys(
                            (
                                *candidate.evidence_refs,
                                *assessment.evidence_refs,
                            )
                        )
                    ),
                )
            )
        batch = SDFVariantBatch(
            candidates=tuple(variants),
            model_calls_used=1,
            tool_calls_used=0,
        )
        return await persist_sdf_cell_operation_result_cellular(
            client,
            run_ref=run_ref,
            operation="propose_variants",
            candidate_ref=candidate.candidate_ref,
            recipient_ref=recipient_ref,
            idempotency_key=idempotency_key,
            request_digest=request_digest,
            value=batch,
            model_calls_used=1,
            tool_calls_used=0,
            evidence_refs=tuple(
                dict.fromkeys(
                    (
                        *candidate.evidence_refs,
                        *assessment.evidence_refs,
                    )
                )
            ),
            created_at=stamp,
        )

    async def _submit_sdf_report_to_scheduler(
        self,
        *,
        request: SDFIntakeInvocationRequest,
        checkpoint: Any,
        result: Any,
    ) -> dict[str, object]:
        """Submit a reference-only report notification and await Scheduler B's SQL receipt."""
        access = self._cell_access
        emit_event = getattr(access, "emit_event", None)
        if not callable(emit_event):
            raise SDFResearchSpecialistComponentError(
                "SDF report handoff requires the proxy-owned Scheduler event surface"
            )
        submission = build_sdf_scheduler_report_submission(
            invocation_ref=request.invocation_ref,
            checkpoint=checkpoint,
            report=result.report,
        )
        reply: asyncio.Future[object] = asyncio.get_running_loop().create_future()
        event = Event(
            type=EventType.SDF_RESEARCH_REPORT,
            source=self.name,
            dest="scheduler",
            payload=submission.to_mapping(),
            correlation_id=submission.submission_ref,
            request=Request(reply=reply),
            metadata={
                "schema": submission.schema,
                "submission_ref": submission.submission_ref,
                "payload_digest": submission.payload_digest,
            },
        )
        await emit_event(event)
        response = await reply
        if (
            not isinstance(response, Mapping)
            or response.get("schema")
            != "missipy.scheduler.sdf_research_report_ack.v1"
            or response.get("status") not in {"recorded", "replay"}
            or response.get("submission_ref") != submission.submission_ref
            or response.get("report_ref") != result.report.report_ref
            or response.get("checkpoint_ref") != checkpoint.checkpoint_ref
            or response.get("readback_verified") is not True
            or response.get("proposal_only") is not True
            or response.get("execution_authorized") is not False
            or response.get("scheduler_admission_performed") is not False
            or response.get("candidate_graph_created") is not False
            or response.get("specialist_execution_started") is not False
            or not isinstance(response.get("receipt_ref"), str)
            or not isinstance(response.get("receipt_revision_ref"), str)
        ):
            raise SDFResearchSpecialistComponentError(
                "Scheduler B did not return the exact pre-admission SDF report receipt"
            )
        return dict(response)

    async def _run_sdf_research_pipeline(
        self,
        *,
        client: PostgreSqlCellClient,
        request: SDFIntakeInvocationRequest,
        run_identity: Any,
        candidate: SDFPlanCandidate,
        initial_analysis: Mapping[str, object],
    ) -> dict[str, object]:
        budget = self._research_budget
        settings = self._initial_analysis_settings
        if budget is None:
            raise RuntimeError("sdf_search_budget_not_configured")
        if settings is None or settings.model_ref not in self._llm_access_clients:
            raise RuntimeError("sdf_research_llm_not_bound")
        model_component_ref = self._llm_access_clients[settings.model_ref].component_ref
        operation_identity: dict[str, str] = {}

        def recipient_ref(
            operation: str,
            active_candidate: SDFPlanCandidate,
        ) -> str:
            operation_identity["operation"] = operation
            operation_identity["candidate_ref"] = active_candidate.candidate_ref
            return self.name if operation == "consult" else model_component_ref

        async def find_operation_receipt(
            *,
            recipient_ref: str,
            idempotency_key: str,
            request_digest: str,
        ):
            operation = operation_identity.get("operation")
            candidate_ref = operation_identity.get("candidate_ref")
            if operation is None or candidate_ref is None:
                raise RuntimeError("SDF operation receipt lookup lacks its lineage")
            return await load_sdf_cell_operation_result_cellular(
                client,
                run_ref=run_identity.run_ref,
                operation=operation,
                candidate_ref=candidate_ref,
                recipient_ref=recipient_ref,
                idempotency_key=idempotency_key,
                request_digest=request_digest,
            )

        async def checkpoint_writer(checkpoint):
            return await client.put_sdf_checkpoint(checkpoint)

        async def consult_operation(
            active_candidate: SDFPlanCandidate,
            *,
            max_consultations: int,
            recipient_ref: str,
            idempotency_key: str,
            request_digest: str,
        ):
            consultations = await self._consult_research_laboratories(
                candidate=active_candidate,
                run_ref=run_identity.run_ref,
                max_consultations=max_consultations,
            )
            operation_evidence_refs = tuple(
                dict.fromkeys(
                    (
                        *active_candidate.evidence_refs,
                        *(
                            evidence_ref
                            for consultation in consultations
                            for evidence_ref in consultation.evidence_refs
                        ),
                    )
                )
            )
            return await persist_sdf_cell_operation_result_cellular(
                client,
                run_ref=run_identity.run_ref,
                operation="consult",
                candidate_ref=active_candidate.candidate_ref,
                recipient_ref=recipient_ref,
                idempotency_key=idempotency_key,
                request_digest=request_digest,
                value=consultations,
                model_calls_used=0,
                tool_calls_used=0,
                evidence_refs=operation_evidence_refs,
                created_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            )

        async def assess_operation(
            active_candidate: SDFPlanCandidate,
            consultations: tuple[SDFConsultation, ...],
            *,
            max_model_calls: int,
            max_tool_calls: int,
            recipient_ref: str,
            idempotency_key: str,
            request_digest: str,
        ):
            del max_tool_calls
            return await self._assess_research_candidate(
                client=client,
                run_ref=run_identity.run_ref,
                candidate=active_candidate,
                consultations=consultations,
                initial_analysis=initial_analysis,
                authoritative_evidence_refs=tuple(
                    dict.fromkeys(
                        (
                            request.authoritative_request_ref,
                            request.subject_artifact_ref,
                            request.intake_revision_ref,
                        )
                    )
                ),
                max_model_calls=max_model_calls,
                recipient_ref=recipient_ref,
                idempotency_key=idempotency_key,
                request_digest=request_digest,
            )

        async def propose_variants_operation(
            active_candidate: SDFPlanCandidate,
            assessment: SDFCandidateAssessment,
            consultations: tuple[SDFConsultation, ...],
            *,
            next_depth: int,
            max_candidates: int,
            max_model_calls: int,
            max_tool_calls: int,
            recipient_ref: str,
            idempotency_key: str,
            request_digest: str,
        ):
            del max_tool_calls
            return await self._propose_research_variants(
                client=client,
                run_ref=run_identity.run_ref,
                candidate=active_candidate,
                assessment=assessment,
                consultations=consultations,
                next_depth=next_depth,
                max_candidates=max_candidates,
                max_model_calls=max_model_calls,
                recipient_ref=recipient_ref,
                idempotency_key=idempotency_key,
                request_digest=request_digest,
            )

        scientist = ResearchScientist(
            scientist_ref=request.scientist_ref,
            display_name="SDF",
            created_at=request.created_at,
        )
        specialist = SDFResearchSpecialist(scientist=scientist)
        resume_checkpoint = await client.get_latest_sdf_checkpoint(
            run_ref=run_identity.run_ref
        )
        if resume_checkpoint is not None and resume_checkpoint.stage == "finished":
            budget = resume_checkpoint.budget
        result = await specialist.analyze(
            candidate,
            budget=budget,
            run_identity=run_identity,
            checkpoint_writer=checkpoint_writer,
            recipient_ref=recipient_ref,
            find_operation_receipt=find_operation_receipt,
            consult_operation=consult_operation,
            assess_operation=assess_operation,
            propose_variants_operation=propose_variants_operation,
            resume_checkpoint=resume_checkpoint,
        )
        final_checkpoint = await client.get_latest_sdf_checkpoint(
            run_ref=run_identity.run_ref
        )
        if (
            final_checkpoint is None
            or final_checkpoint.stage != "finished"
            or final_checkpoint.final_report_ref != result.report.report_ref
        ):
            raise RuntimeError(
                "SDF final report is not backed by its finished checkpoint"
            )
        scheduler_report_receipt = await self._submit_sdf_report_to_scheduler(
            request=request,
            checkpoint=final_checkpoint,
            result=result,
        )
        return {
            "status": "completed",
            "scheduler_report_receipt": scheduler_report_receipt,
            "result": sdf_research_result_to_mapping(result),
            "report_ref": result.report.report_ref,
            "stop_reason": result.report.stop_reason,
            "checkpoint_ref": final_checkpoint.checkpoint_ref,
            "checkpoint_sequence": final_checkpoint.sequence,
            "checkpoint_revision_ref": (
                "context-revision:sdf-run-"
                f"{run_identity.run_ref.removeprefix('sdf-run:')}:"
                f"{final_checkpoint.sequence}"
            ),
            "model_calls_used": result.report.model_calls_used,
            "consultations_used": result.report.consultations_used,
            "tool_calls_used": result.report.tool_calls_used,
            "candidate_count": len(result.candidates),
            "assessment_count": len(result.assessments),
            "consultation_count": len(result.consultations),
        }

    async def on_cell_message(self, event: Event) -> CellMessageResponse:
        """Handle GitExchange candidates and Poubelle-triggered SDF invocations."""
        if self._cell_access is None:
            raise RuntimeError("SDF component cell access is not bound")
        if event.dest != self.name:
            raise ValueError("SDF intake targets another component")
        payload = event.payload
        if not isinstance(payload, Mapping):
            raise TypeError("SDF intake message must be an object")
        if event.source == GIT_EXCHANGE_COMPONENT_REF:
            return await self._trigger_poubelle_intake(event, payload)
        if event.source != POUBELLE_COMPONENT_REF:
            raise PermissionError("SDF scientific invocation must originate from Poubelle")
        if (
            payload.get("kind") != SDF_INTAKE_INVOCATION_COMMAND_KIND
            or payload.get("schema") != SDF_INTAKE_INVOCATION_COMMAND_SCHEMA
        ):
            raise ValueError("unsupported SDF intake invocation command")
        raw_request = payload.get("request")
        if not isinstance(raw_request, Mapping):
            raise TypeError("SDF invocation command must carry a typed request")
        request = sdf_intake_invocation_request_from_mapping(raw_request)
        authoritative_issue = payload.get("authoritative_issue")
        if not isinstance(authoritative_issue, Mapping):
            raise TypeError("SDF invocation must carry the transformed authoritative Issue")
        parsed_request = authoritative_issue.get("parsed_request")
        issue_body = authoritative_issue.get("body")
        issue_digest = (
            hashlib.sha256(issue_body.encode("utf-8")).hexdigest()
            if isinstance(issue_body, str) else None
        )
        if (
            authoritative_issue.get("schema") != "missipy.github.issue.source_snapshot.v1"
            or not isinstance(authoritative_issue.get("repository"), str)
            or not isinstance(authoritative_issue.get("issue_ref"), str)
            or not isinstance(authoritative_issue.get("title"), str)
            or not isinstance(issue_body, str)
            or not isinstance(parsed_request, Mapping)
            or not isinstance(parsed_request.get("objective"), str)
            or not isinstance(parsed_request.get("success_criteria"), list)
            or not isinstance(parsed_request.get("constraints"), list)
            or not isinstance(parsed_request.get("context_level"), str)
            or authoritative_issue.get("request_artifact_ref")
            != request.authoritative_request_ref
            or authoritative_issue.get("body_sha256")
            != request.authoritative_request_digest
            or issue_digest != request.authoritative_request_digest
        ):
            raise SDFResearchSpecialistComponentError(
                "pushed authoritative Issue payload is malformed or has a mismatched digest"
            )
        if (
            event.request is not None
            or event.correlation_id != request.invocation_ref
            or event.metadata.get("operation")
            != SDF_INTAKE_INVOCATION_COMMAND_KIND
            or payload.get("invocation_ref") != request.invocation_ref
            or event.metadata.get("invocation_ref") != request.invocation_ref
            or event.metadata.get("intake_ref") != request.intake_ref
            or event.metadata.get("work_package_ref") != request.work_package_ref
            or event.metadata.get("authoritative_request_digest")
            != request.authoritative_request_digest
            or event.metadata.get("scheduler_authorization_granted") is not False
        ):
            raise PermissionError("SDF command metadata does not match the durable request")

        client = PostgreSqlCellClient(self._cell_access)
        durable_request = await load_sdf_intake_invocation_cellular(
            client,
            request.invocation_ref,
        )
        if durable_request != request:
            raise SDFResearchSpecialistComponentError(
                "cellular request differs from the immutable PostgreSQL invocation"
            )
        intake = await load_github_research_love_intake_cellular(
            client,
            request.work_package_ref,
        )
        authoritative_request = intake.work_package.get("authoritative_request")
        if not isinstance(authoritative_request, Mapping):
            raise SDFResearchSpecialistComponentError(
                "verified intake lacks its authoritative human request reference"
            )
        orientation = intake.work_package.get("copilot_orientation")
        if not isinstance(orientation, Mapping):
            raise SDFResearchSpecialistComponentError(
                "verified intake lacks its separate Copilot hint provenance"
            )
        actual_digest = hashlib.sha256(intake.subject_text.encode("utf-8")).hexdigest()
        if (
            intake.intake_ref != request.intake_ref
            or intake.revision_ref != request.intake_revision_ref
            or intake.work_package_ref != request.work_package_ref
            or intake.source_proposal_ref != request.source_proposal_ref
            or intake.subject_artifact_ref != request.subject_artifact_ref
            or authoritative_request.get("artifact_ref")
            != request.authoritative_request_ref
            or authoritative_request.get("body_sha256")
            != request.authoritative_request_digest
            or authoritative_request.get("authoritative") is not True
            or authoritative_request.get("advisory_content_embedded") is not False
            or intake.work_package.get("request_authoritative") is not True
            or actual_digest != request.authoritative_request_digest
            or intake.subject_text != issue_body
            or authoritative_request.get("artifact_ref")
            != authoritative_issue.get("request_artifact_ref")
            or authoritative_issue.get("issue_ref")
            != intake.work_package.get("source_issue_ref")
            or parsed_request.get("objective") != intake.study.get("objective")
            or orientation.get("proposal_only") is not True
            or orientation.get("execution_authorized") is not False
            or orientation.get("trusted") is not False
            or orientation.get("usable_as_hint") is not True
            or orientation.get("usable_as_authority") is not False
            or intake.work_package.get("orientation_used_as_hint_only") is not True
        ):
            raise SDFResearchSpecialistComponentError(
                "SDF request does not match the verified human-authoritative intake"
            )

        task = specialist_task_request_from_mapping(intake.specialist_task)
        # The durable Love task supplies the scientific request and
        # capability contract. Adapt it into an SDF-owned research-plan task;
        # the source specialist identity remains explicit provenance.
        sdf_task_digest = sdf_canonical_mapping_digest(
            {
                "invocation_ref": request.invocation_ref,
                "source_task_ref": task.task_ref,
                "source_specialist_ref": task.specialist_ref,
                "specialist_ref": "specialist:sdf",
            }
        )[:24]
        sdf_plan_ref = f"specialist-task-plan:sdf-intake-{sdf_task_digest}"
        sdf_task_ref = f"specialist-task:sdf-intake-{sdf_task_digest}"
        task = replace(
            task,
            task_ref=sdf_task_ref,
            plan_ref=sdf_plan_ref,
            specialist_ref="specialist:sdf",
            idempotency_key=f"sdf-intake:{sdf_task_digest}",
            metadata={
                **task.metadata,
                "source_task_ref": task.task_ref,
                "source_specialist_ref": task.specialist_ref,
                "sdf_plan_owner": "specialist:sdf",
            },
        )
        plan = SpecialistTaskPlan(
            schema=SPECIALIST_TASK_PLAN_SCHEMA,
            plan_ref=sdf_plan_ref,
            mission_ref=task.mission_ref,
            specialist_ref="specialist:sdf",
            tasks=(task,),
            requested_parallelism=1,
        )
        provenance_digest = sdf_canonical_mapping_digest(
            {
                "schema": "missipy.research.sdf_intake_provenance_root.v1",
                "intake_ref": request.intake_ref,
                "intake_revision_ref": request.intake_revision_ref,
                "work_package_ref": request.work_package_ref,
                "authoritative_request_ref": request.authoritative_request_ref,
                "authoritative_request_digest": request.authoritative_request_digest,
                "subject_artifact_ref": request.subject_artifact_ref,
                "source_proposal_ref": request.source_proposal_ref,
                "copilot_orientation_hint_only": True,
            }
        )
        run_identity = build_sdf_intake_run_identity(
            intake_ref=request.intake_ref,
            intake_revision_ref=request.intake_revision_ref,
            authoritative_request_ref=request.authoritative_request_ref,
            authoritative_request_digest=request.authoritative_request_digest,
            work_package_ref=request.work_package_ref,
            source_proposal_ref=request.source_proposal_ref,
            provenance_root_digest=provenance_digest,
            scientist_ref=request.scientist_ref,
        )
        candidate_seed = sdf_canonical_mapping_digest(
            {
                "schema": SDF_CANDIDATE_SCHEMA,
                "invocation_ref": request.invocation_ref,
                "plan_ref": plan.plan_ref,
                "task_ref": task.task_ref,
                "source_proposal_ref": request.source_proposal_ref,
                "work_package_ref": request.work_package_ref,
            }
        )
        candidate = SDFPlanCandidate(
            schema=SDF_CANDIDATE_SCHEMA,
            candidate_ref=f"sdf-candidate:intake-{candidate_seed[:24]}",
            source_proposal_ref=request.source_proposal_ref,
            work_package_ref=request.work_package_ref,
            created_at=request.created_at,
            depth=0,
            plans=(plan,),
            rationale=(
                "Candidat racine dérivé du payload Issue humain transformé et "
                "recoupé avec l'intake durable ; l'orientation Copilot reste un hint."
            ),
            context_refs=tuple(dict.fromkeys((
                *task.context_refs,
                request.intake_revision_ref,
                request.revision_ref,
            ))),
            evidence_refs=tuple(dict.fromkeys((
                *task.evidence_refs,
                request.intake_revision_ref,
                request.authoritative_request_ref,
                request.subject_artifact_ref,
            ))),
        )
        if (
            candidate.source_proposal_ref != run_identity.source_proposal_ref
            or candidate.work_package_ref != run_identity.work_package_ref
            or task.objective != intake.study.get("objective")
            or task.metadata.get("proposal_only") is not True
            or task.metadata.get("execution_authorized") is not False
            or request.authoritative_request_digest != actual_digest
        ):
            raise SDFResearchSpecialistComponentError(
                "SDF root candidate does not match the human-authoritative intake"
            )
        self._last_run_ref = run_identity.run_ref
        self._last_candidate_ref = candidate.candidate_ref
        memory_provision_receipt: dict[str, object] | None = None
        memory_provision_error_type: str | None = None
        memory_passage_receipt: dict[str, object] | None = None
        memory_passage_error_type: str | None = None
        try:
            memory_provision_receipt = await self.provision_personal_memory_space(
                provenance_refs=(
                    request.intake_revision_ref,
                    request.authoritative_request_ref,
                    request.subject_artifact_ref,
                    request.work_package_ref,
                    request.source_proposal_ref,
                ),
                created_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            )
        except Exception as exc:  # noqa: BLE001 - preserve the failure without blocking analysis
            memory_provision_error_type = type(exc).__name__

        self._last_problem_memory_passage_receipt = None
        self._last_problem_memory_passage_error_type = None
        if memory_provision_receipt is not None:
            try:
                objective = intake.study.get("objective")
                if not isinstance(objective, str) or objective.strip() != task.objective:
                    raise SDFResearchSpecialistComponentError(
                        "SDF problems passage source differs from the verified task objective"
                    )
                memory_passage_receipt = (
                    await self.persist_and_embed_problem_memory_passage(
                        request=request,
                        objective=objective,
                        memory_space_ref=str(
                            memory_provision_receipt["memory_space_ref"]
                        ),
                    )
                )
            except Exception as exc:  # noqa: BLE001 - preserve the failure without blocking analysis
                memory_passage_error_type = type(exc).__name__
                self._last_problem_memory_passage_error_type = memory_passage_error_type

        laboratory_catalog = await self.discover_laboratory_catalog(
            invocation_ref=request.invocation_ref,
        )
        owned_executor_catalog = await self.discover_executor_catalog(
            invocation_ref=request.invocation_ref,
        )
        blueprints = build_sdf_research_laboratory_blueprint_snapshot(
            invocation_ref=request.invocation_ref,
            candidate=candidate,
            laboratory_catalog=laboratory_catalog,
            owned_executor_catalog=owned_executor_catalog,
            specialist_descriptor=getattr(self, "specialist_descriptor", None),
            captured_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            sdf_component_ref=self.name,
            specialist_ref="specialist:sdf",
        )
        self._last_laboratory_blueprints = blueprints
        machine_context = await self.discover_machine_context(
            invocation_ref=request.invocation_ref,
        )

        memory_provision_status = (
            "accepted" if memory_provision_receipt is not None else "unavailable"
        )
        problem_memory_status = (
            "embedded"
            if memory_passage_receipt is not None
            else "unavailable"
            if memory_provision_receipt is None
            or memory_passage_error_type is not None
            else "not_created"
        )
        async with self._initial_analysis_lock:
            analysis_run = await self._run_initial_analysis(
                client=client,
                request=request,
                authoritative_issue=authoritative_issue,
                parsed_request=parsed_request,
                orientation=orientation,
                task=task,
                candidate_ref=candidate.candidate_ref,
                laboratory_catalog=laboratory_catalog,
                owned_executor_catalog=owned_executor_catalog,
                blueprints=blueprints,
                machine_context=machine_context,
                memory_provision_status=memory_provision_status,
                problem_memory_status=problem_memory_status,
                exclude_memory_source_ref=(
                    str(memory_passage_receipt["passage_ref"])
                    if isinstance(memory_passage_receipt, Mapping)
                    and isinstance(memory_passage_receipt.get("passage_ref"), str)
                    else None
                ),
            )
        invocation_status = str(analysis_run["status"])
        blocked_reason = analysis_run.get("reason")
        status_receipt = analysis_run["status_receipt"]
        if not isinstance(status_receipt, Mapping):
            raise SDFResearchSpecialistComponentError(
                "initial-analysis status receipt is malformed"
            )
        analysis_started = analysis_run.get("analysis_started") is True
        initial_analysis = analysis_run.get("analysis")
        research_run: dict[str, object] = {
            "status": "not_started",
            "report_ref": None,
            "checkpoint_ref": None,
            "checkpoint_sequence": None,
            "checkpoint_revision_ref": None,
            "error_type": None,
        }
        if (
            analysis_started
            and isinstance(initial_analysis, Mapping)
            and analysis_run.get("result_readback_verified") is True
        ):
            analysis_revision_ref = analysis_run.get("result_revision_ref")
            if not isinstance(analysis_revision_ref, str):
                raise SDFResearchSpecialistComponentError(
                    "verified initial analysis lacks its result revision"
                )
            candidate = replace(
                candidate,
                context_refs=tuple(
                    dict.fromkeys((*candidate.context_refs, analysis_revision_ref))
                ),
                evidence_refs=tuple(
                    dict.fromkeys((*candidate.evidence_refs, analysis_revision_ref))
                ),
            )
            if invocation_status == "completed" and self._research_budget is None:
                checkpoint = await client.get_latest_sdf_checkpoint(
                    run_ref=run_identity.run_ref
                )
                if (
                    checkpoint is None
                    or checkpoint.stage != "finished"
                    or checkpoint.final_report_ref is None
                ):
                    raise SDFResearchSpecialistComponentError(
                        "completed SDF invocation lacks its final search checkpoint"
                    )
                result = sdf_research_result_from_finished_checkpoint(checkpoint)
                scheduler_report_receipt = await self._submit_sdf_report_to_scheduler(
                    request=request,
                    checkpoint=checkpoint,
                    result=result,
                )
                research_run = {
                    "status": "completed",
                    "scheduler_report_receipt": scheduler_report_receipt,
                    "report_ref": checkpoint.final_report_ref,
                    "checkpoint_ref": checkpoint.checkpoint_ref,
                    "checkpoint_sequence": checkpoint.sequence,
                    "checkpoint_revision_ref": (
                        "context-revision:sdf-run-"
                        f"{run_identity.run_ref.removeprefix('sdf-run:')}:"
                        f"{checkpoint.sequence}"
                    ),
                    "stop_reason": checkpoint.stop_reason,
                    "result": sdf_research_result_to_mapping(result),
                }
            elif self._research_budget is None:
                blocked_reason = "sdf_search_budget_not_configured"
                status_receipt = await persist_sdf_intake_invocation_status_cellular(
                    client,
                    request,
                    status="blocked",
                    reason=blocked_reason,
                    observed_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                )
                invocation_status = "blocked"
                research_run = {
                    **research_run,
                    "status": "waiting_budget_configuration",
                }
            else:
                try:
                    research_run = await self._run_sdf_research_pipeline(
                        client=client,
                        request=request,
                        run_identity=run_identity,
                        candidate=candidate,
                        initial_analysis=initial_analysis,
                    )
                except Exception as exc:  # noqa: BLE001 - checkpoints preserve ambiguous effects
                    research_error_type = type(exc).__name__
                    blocked_reason = f"sdf_research_pipeline:{research_error_type}"
                    if invocation_status != "completed":
                        status_receipt = await persist_sdf_intake_invocation_status_cellular(
                            client,
                            request,
                            status="failed",
                            reason=blocked_reason[:512],
                            observed_at=datetime.now(UTC).isoformat().replace(
                                "+00:00", "Z"
                            ),
                        )
                        invocation_status = "failed"
                    research_run = {
                        **research_run,
                        "status": "failed",
                        "error_type": research_error_type,
                    }
                else:
                    status_receipt = await persist_sdf_intake_invocation_status_cellular(
                        client,
                        request,
                        status="completed",
                        reason=None,
                        observed_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                    )
                    invocation_status = "completed"
                    blocked_reason = None
        scheduler_report_receipt = research_run.get("scheduler_report_receipt")
        self._last_scheduler_report_receipt = (
            dict(scheduler_report_receipt)
            if isinstance(scheduler_report_receipt, Mapping)
            else None
        )
        self._last_research_status = str(research_run.get("status", "not_started"))
        self._last_research_error_type = (
            str(research_run["error_type"])
            if isinstance(research_run.get("error_type"), str)
            else None
        )
        self._last_research_result = (
            dict(research_run["result"])
            if isinstance(research_run.get("result"), Mapping)
            else None
        )
        self._last_research_checkpoint = {
            key: value
            for key, value in research_run.items()
            if key in {
                "report_ref",
                "checkpoint_ref",
                "checkpoint_sequence",
                "checkpoint_revision_ref",
                "stop_reason",
                "model_calls_used",
                "consultations_used",
                "tool_calls_used",
                "candidate_count",
                "assessment_count",
                "consultation_count",
            }
            and value is not None
        }
        self._received += 1
        if invocation_status in {"blocked", "failed"}:
            self._blocked += 1
        self._status = (
            "research_complete"
            if invocation_status == "completed"
            else "research_blocked"
            if invocation_status in {"blocked", "failed"}
            else "analysis_started"
        )
        self._last_receipt = {
            **dict(status_receipt),
            "run_ref": run_identity.run_ref,
            "candidate_ref": candidate.candidate_ref,
            "memory_space_provisioning": (
                dict(memory_provision_receipt)
                if memory_provision_receipt is not None
                else None
            ),
            "memory_space_provisioning_error_type": memory_provision_error_type,
            "problem_memory_passage": (
                dict(memory_passage_receipt)
                if memory_passage_receipt is not None
                else None
            ),
            "problem_memory_passage_error_type": memory_passage_error_type,
            "problem_memory_recall_status": (
                self._last_problem_memory_recall_status
            ),
            "problem_memory_recall": (
                dict(self._last_problem_memory_recall_receipt)
                if self._last_problem_memory_recall_receipt is not None
                else None
            ),
            "problem_memory_recall_error_type": (
                self._last_problem_memory_recall_error_type
            ),
            "laboratory_catalog_digest": laboratory_catalog.digest,
            "laboratory_catalog_complete": laboratory_catalog.complete,
            "laboratory_catalog_entry_count": len(laboratory_catalog.entries),
            "laboratory_catalog_failed_component_refs": list(
                laboratory_catalog.failed_component_refs
            ),
            "owned_executor_catalog_digest": owned_executor_catalog.digest,
            "owned_executor_catalog_complete": owned_executor_catalog.complete,
            "owned_executor_catalog_entry_count": len(owned_executor_catalog.entries),
            "owned_executor_catalog_failed_component_refs": list(
                owned_executor_catalog.failed_component_refs
            ),
            "laboratory_blueprint_digest": blueprints.digest,
            "laboratory_blueprint_plan_count": len(blueprints.plans),
            "laboratory_blueprint_blocked_plan_refs": list(
                blueprints.blocked_plan_refs
            ),
            "initial_analysis": (
                dict(initial_analysis)
                if isinstance(initial_analysis, Mapping)
                else None
            ),
            "initial_analysis_outcome": analysis_run.get("outcome"),
            "initial_analysis_error_type": analysis_run.get("error_type"),
            "initial_analysis_intent_ref": analysis_run.get("intent_ref"),
            "initial_analysis_result_revision_ref": analysis_run.get(
                "result_revision_ref"
            ),
            "initial_analysis_result_readback_verified": (
                analysis_run.get("result_readback_verified") is True
            ),
            "research_status": research_run.get("status"),
            "research_report_ref": research_run.get("report_ref"),
            "research_checkpoint_ref": research_run.get("checkpoint_ref"),
            "research_checkpoint_sequence": research_run.get("checkpoint_sequence"),
            "research_checkpoint_revision_ref": research_run.get(
                "checkpoint_revision_ref"
            ),
            "research_stop_reason": research_run.get("stop_reason"),
            "research_error_type": research_run.get("error_type"),
            "research_result": (
                dict(research_run["result"])
                if isinstance(research_run.get("result"), Mapping)
                else None
            ),
        }
        published_ack_handles = await self._cell_access.emit_event(
            Event(
                type=EventType.CELL_MESSAGE,
                source=self.name,
                dest=POUBELLE_COMPONENT_REF,
                payload={
                    "kind": SDF_INTAKE_INVOCATION_ACK_KIND,
                    "schema": SDF_INTAKE_INVOCATION_ACK_SCHEMA,
                    "invocation_ref": request.invocation_ref,
                    "intake_ref": request.intake_ref,
                    "status": invocation_status,
                    "reason": blocked_reason,
                    "status_revision_ref": status_receipt.get("revision_ref"),
                    "status_sequence": status_receipt.get("sequence"),
                    "readback_verified": status_receipt.get("readback_verified"),
                    "run_ref": run_identity.run_ref,
                    "candidate_ref": candidate.candidate_ref,
                    "analysis_started": analysis_started,
                    "research_status": research_run.get("status"),
                    "research_report_ref": research_run.get("report_ref"),
                    "research_checkpoint_ref": research_run.get("checkpoint_ref"),
                    "research_checkpoint_sequence": research_run.get(
                        "checkpoint_sequence"
                    ),
                    "research_stop_reason": research_run.get("stop_reason"),
                    "scheduler_report_receipt": (
                        dict(research_run["scheduler_report_receipt"])
                        if isinstance(
                            research_run.get("scheduler_report_receipt"), Mapping
                        )
                        else None
                    ),
                    "research_error_type": research_run.get("error_type"),
                    "scheduler_admission_granted": False,
                },
                correlation_id=request.invocation_ref,
                metadata={
                    "operation": SDF_INTAKE_INVOCATION_ACK_KIND,
                    "invocation_ref": request.invocation_ref,
                    "scheduler_authorization_granted": False,
                },
            )
        )
        release_data_block = getattr(self._cell_access.data_blocks, "release", None)
        if callable(release_data_block):
            for handle in published_ack_handles:
                release_data_block(handle.handle_id)
        return CellMessageResponse(
            payload={
                "kind": "sdf.intake.invocation.result",
                "schema": SDF_INTAKE_INVOCATION_RESULT_SCHEMA,
                "invocation_ref": request.invocation_ref,
                "intake_ref": request.intake_ref,
                "run_ref": run_identity.run_ref,
                "candidate_ref": candidate.candidate_ref,
                "status": invocation_status,
                "reason": blocked_reason,
                "memory_space_provisioning": (
                    dict(memory_provision_receipt)
                    if memory_provision_receipt is not None
                    else None
                ),
                "memory_space_provisioning_error_type": memory_provision_error_type,
                "problem_memory_passage": (
                    dict(memory_passage_receipt)
                    if memory_passage_receipt is not None
                    else None
                ),
                "problem_memory_passage_error_type": memory_passage_error_type,
                "problem_memory_recall_status": (
                    self._last_problem_memory_recall_status
                ),
                "problem_memory_recall": (
                    dict(self._last_problem_memory_recall_receipt)
                    if self._last_problem_memory_recall_receipt is not None
                    else None
                ),
                "problem_memory_recall_error_type": (
                    self._last_problem_memory_recall_error_type
                ),
                "initial_analysis": (
                    dict(initial_analysis)
                    if isinstance(initial_analysis, Mapping)
                    else None
                ),
                "initial_analysis_outcome": analysis_run.get("outcome"),
                "initial_analysis_error_type": analysis_run.get("error_type"),
                "initial_analysis_intent_ref": analysis_run.get("intent_ref"),
                "initial_analysis_result_revision_ref": analysis_run.get(
                    "result_revision_ref"
                ),
                "initial_analysis_result_readback_verified": (
                    analysis_run.get("result_readback_verified") is True
                ),
                "status_revision_ref": status_receipt.get("revision_ref"),
                "status_sequence": status_receipt.get("sequence"),
                "readback_verified": status_receipt.get("readback_verified"),
                "replayed": status_receipt.get("replayed"),
                "analysis_started": analysis_started,
                "research_status": research_run.get("status"),
                "research_report_ref": research_run.get("report_ref"),
                "research_checkpoint_ref": research_run.get("checkpoint_ref"),
                "research_checkpoint_sequence": research_run.get(
                    "checkpoint_sequence"
                ),
                "research_checkpoint_revision_ref": research_run.get(
                    "checkpoint_revision_ref"
                ),
                "research_stop_reason": research_run.get("stop_reason"),
                "research_error_type": research_run.get("error_type"),
                "research_result": (
                    dict(research_run["result"])
                    if isinstance(research_run.get("result"), Mapping)
                    else None
                ),
                "scheduler_admission_granted": False,
            }
        )


__all__ = (
    "SDF_INTAKE_INVOCATION_COMMAND_KIND",
    "SDF_RESEARCH_SPECIALIST_COMPONENT_REF",
    "SDFResearchSpecialistComponent",
    "SDFResearchSpecialistComponentError",
)
