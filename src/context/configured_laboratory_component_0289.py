"""ConfigObj-backed declarative laboratory components for Scheduler B.

Each instance is an ordinary MissiPy Component.  The component reports its
declared domain, capabilities and detected software through its normal context
and cellular inbox.  It does not execute external applications or own
orchestration.
"""
from __future__ import annotations

import ast
import asyncio
import hashlib
import importlib
import importlib.util
import json
import shutil
from collections.abc import AsyncGenerator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from contracts.component import Component
from contracts.component_meta import COMPONENT_META_ROOT_SPEC
from contracts.component_model import (
    ComponentModelSpec,
    ComponentPropertyInheritance,
    ComponentPropertyMutability,
    ComponentPropertyScope,
    ComponentPropertySpec,
    ComponentPropertyTransmission,
    ComponentPropertyVisibility,
)
from contracts.component_types import (
    ComponentScalarType,
    ComponentTypeGraphSpec,
    ComponentTypeKind,
    ComponentTypeSpec,
)
from contracts.event import Event, EventType
from contracts.laboratory_research_consultation import (
    LABORATORY_RESEARCH_CONSULTATION_KIND,
    LaboratoryResearchConsultationRequest,
    LaboratoryResearchConsultationResult,
)
from contracts.sdf_intake_invocation_0301 import SDF_RESEARCH_SPECIALIST_COMPONENT_REF

CONFIGURED_LABORATORY_COMPONENT_VERSION = "0289.r2"
DEFAULT_COMPONENTS_CONFIG = (
    Path(__file__).resolve().parents[2] / "config" / "components.ini"
)
EXPECTED_LABORATORY_IDS = (
    "mechanical-analytical",
    "physics",
    "technical-drawing",
    "mathematics",
    "rendering-production",
    "drawing",
    "video",
    "schematics",
    "music",
    "gare",
)
_SYMPY_CONSULTATION_PROVIDER = "sympy-symbolic-v1"
_SYMPY_PROVIDER_REF = "provider:mathematics-sympy-symbolic.v1"
_SYMPY_METHOD_REF = "method:sympy-symbolic-simplification.v1"
_SYMPY_OBJECTIVE_PREFIX = "sympy.simplify:"

LABORATORY_TYPE_GRAPH = ComponentTypeGraphSpec(
    graph_ref="type-graph:missipy.laboratory.v1",
    types=(
        ComponentTypeSpec(
            type_ref="type:missipy.laboratory.identifier.v1",
            kind=ComponentTypeKind.SCALAR,
            scalar_type=ComponentScalarType.STRING,
            description="Normalized identifier of a configured laboratory.",
            min_length=1,
            max_length=128,
        ),
        ComponentTypeSpec(
            type_ref="type:missipy.configuration.digest.v1",
            kind=ComponentTypeKind.SCALAR,
            scalar_type=ComponentScalarType.STRING,
            description=(
                "SHA-256 digest of the INI configuration supplied to a laboratory."
            ),
            max_length=64,
        ),
    ),
)

LABORATORY_COMPONENT_MODEL = ComponentModelSpec(
    model_ref="model:missipy.laboratory.configured",
    version=1,
    metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
    purpose="Common generated model for INI-configured research laboratories.",
    type_graph_ref=LABORATORY_TYPE_GRAPH.graph_ref,
    properties=(
        ComponentPropertySpec(
            name="laboratory_id",
            type_ref="type:missipy.laboratory.identifier.v1",
            description=(
                "Stable INI catalogue key identifying this laboratory instance."
            ),
            scope=ComponentPropertyScope.INSTANCE,
            mutability=ComponentPropertyMutability.IMMUTABLE,
            visibility=ComponentPropertyVisibility.INTERNAL,
            inheritance=ComponentPropertyInheritance.DEFAULT,
            transmission=ComponentPropertyTransmission.LOCAL_ONLY,
            provenance_refs=("source:config.components.ini",),
        ),
        ComponentPropertySpec(
            name="config_digest",
            type_ref="type:missipy.configuration.digest.v1",
            description=(
                "Digest of the INI configuration from which this laboratory was built."
            ),
            scope=ComponentPropertyScope.INSTANCE,
            mutability=ComponentPropertyMutability.IMMUTABLE,
            visibility=ComponentPropertyVisibility.INTERNAL,
            inheritance=ComponentPropertyInheritance.DEFAULT,
            transmission=ComponentPropertyTransmission.LOCAL_ONLY,
            provenance_refs=("source:config.components.ini",),
        ),
    ),
    capability_refs=(
        "capability:laboratory.configuration",
        "capability:laboratory.software.catalogue",
        "capability:laboratory.software.probe",
        "capability:laboratory.context.report",
        "capability:laboratory.context.update",
    ),
    communication_profile_refs=("communication:cell.message",),
    lifecycle_profile_ref="lifecycle:cooperative.message-driven",
    provenance_refs=(
        "source:context.configured_laboratory_component_0289",
        "source:config.components.ini",
    ),
)

GARE_LABORATORY_MODEL = ComponentModelSpec(
    model_ref="model:missipy.laboratory.gare",
    version=1,
    metaclass_ref=COMPONENT_META_ROOT_SPEC.metaclass_ref,
    purpose=(
        "Gare development laboratory for the SDF and the wider Autodoc project."
    ),
    type_graph_ref=LABORATORY_TYPE_GRAPH.graph_ref,
    capability_refs=(
        "capability:gare.research.environment",
        "capability:gare.sdf.development",
        "capability:gare.sdf.integration",
    ),
    communication_profile_refs=("communication:cell.message",),
    lifecycle_profile_ref="lifecycle:cooperative.message-driven",
    parent_model_ref=LABORATORY_COMPONENT_MODEL.model_ref,
    parent_model_version=LABORATORY_COMPONENT_MODEL.version,
    provenance_refs=(
        "source:config.components.ini",
        "source:context.configured_laboratory_component_0289",
    ),
)


@dataclass(frozen=True, slots=True)
class LaboratorySoftwareProbe:
    """One configured executable or Python-module availability probe."""

    software_ref: str
    probe_kind: str
    target: str
    purpose: str
    available: bool
    resolved_path: str | None

    def to_mapping(self) -> dict[str, object]:
        return {
            "software_ref": self.software_ref,
            "probe_kind": self.probe_kind,
            "target": self.target,
            "purpose": self.purpose,
            "available": self.available,
            "resolved_path": self.resolved_path,
        }


def _sympy_expression_from_ast(sympy: Any, node: ast.AST) -> Any:
    """Build a SymPy expression from a deliberately small, non-executable AST."""
    if isinstance(node, ast.Expression):
        return _sympy_expression_from_ast(sympy, node.body)
    if isinstance(node, ast.Constant):
        value = node.value
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError("only integer and real numeric constants are supported")
        if isinstance(value, int):
            return sympy.Integer(value)
        return sympy.Rational(str(value))
    if isinstance(node, ast.Name):
        if node.id.startswith("_") or not node.id.isidentifier():
            raise ValueError("private or invalid symbols are not supported")
        return sympy.Symbol(node.id)
    if isinstance(node, ast.UnaryOp):
        operand = _sympy_expression_from_ast(sympy, node.operand)
        if isinstance(node.op, ast.UAdd):
            return operand
        if isinstance(node.op, ast.USub):
            return -operand
        raise ValueError("unsupported unary operator")
    if isinstance(node, ast.BinOp):
        left = _sympy_expression_from_ast(sympy, node.left)
        right = _sympy_expression_from_ast(sympy, node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
        if isinstance(node.op, ast.Pow):
            return left ** right
        raise ValueError("unsupported binary operator")
    raise ValueError("expression contains unsupported syntax")


class ConfiguredLaboratoryComponent(Component):
    """One domain laboratory configured by a ConfigObj INI file.

    The component is deliberately generic: domain-specific software and
    capabilities live in configuration, while lifecycle and cellular
    communication use the common Component/ComponentProxy/EventBus contracts.
    """

    __component_type_graph__ = LABORATORY_TYPE_GRAPH
    __component_model_spec__ = LABORATORY_COMPONENT_MODEL

    def __init__(
        self,
        laboratory_id: str,
        *,
        configuration: Mapping[str, object] | None = None,
        config_digest: str = "",
        config_path: str | Path = DEFAULT_COMPONENTS_CONFIG,
    ) -> None:
        if not isinstance(laboratory_id, str) or not laboratory_id.strip():
            raise ValueError("laboratory_id must be non-empty")
        normalized = laboratory_id.strip().lower().replace("_", "-")
        if any(not (char.isalnum() or char == "-") for char in normalized):
            raise ValueError("laboratory_id may contain only letters, digits and hyphens")
        self.laboratory_id = normalized
        self.name = f"component:laboratory-{normalized}"
        self.config_path = Path(config_path)
        self.config_digest = config_digest
        self._configuration = configuration
        self._laboratory_ref = f"laboratory:{normalized}"
        self._display_name = normalized.replace("-", " ").title()
        self._domain = normalized
        self._role = "specialist research laboratory"
        self._capabilities: tuple[str, ...] = ()
        self._enabled = True
        self._availability = "unavailable"
        self._software: tuple[LaboratorySoftwareProbe, ...] = ()
        self._consultation_provider: str | None = None
        self._config_error: str | None = None
        self._observed_at: str | None = None
        self._context_updates: dict[str, dict[str, object]] = {}

    async def initialize(self) -> None:
        """Apply the laboratory section already loaded by the application main()."""
        try:
            if not isinstance(self._configuration, Mapping):
                raise TypeError("laboratory configuration was not supplied by application main()")
            laboratory = self._configuration
            software = laboratory.get("software")
            if not isinstance(software, Mapping):
                raise TypeError("laboratory configuration requires [software]")

            laboratory_ref = laboratory.get("ref")
            display_name = laboratory.get("display_name")
            domain = laboratory.get("domain")
            role = laboratory.get("role")
            if (
                not isinstance(laboratory_ref, str) or not laboratory_ref.strip()
                or not isinstance(display_name, str) or not display_name.strip()
                or not isinstance(domain, str) or not domain.strip()
                or not isinstance(role, str) or not role.strip()
            ):
                raise ValueError(
                    "laboratory ref, display_name, domain and role are required"
                )
            if not laboratory_ref.startswith("laboratory:"):
                raise ValueError("laboratory ref must use the laboratory: prefix")

            capabilities = laboratory.get("capabilities", [])
            if isinstance(capabilities, str):
                capabilities = [item.strip() for item in capabilities.split(",")]
            if not isinstance(capabilities, (list, tuple)) or any(
                not isinstance(item, str) or not item.strip() for item in capabilities
            ):
                raise ValueError("capabilities must be a list of non-empty strings")

            enabled_value = str(laboratory.get("enabled", "true")).strip().casefold()
            if enabled_value not in {"true", "false", "yes", "no", "1", "0"}:
                raise ValueError("laboratory enabled must be a boolean")
            enabled = enabled_value in {"true", "yes", "1"}

            probes = software.get("probes", [])
            if isinstance(probes, str):
                probes = [item.strip() for item in probes.split(",")]
            if not isinstance(probes, (list, tuple)):
                raise TypeError("software probes must be a list")

            discovered: list[LaboratorySoftwareProbe] = []
            for entry in probes:
                if not isinstance(entry, str):
                    raise TypeError("each software probe must be a string")
                fields = [part.strip() for part in entry.split("|", 3)]
                if len(fields) != 4 or not all(fields):
                    raise ValueError(
                        "software probe format is ref|command-or-module|target|purpose"
                    )
                software_ref, probe_kind, target, purpose = fields
                if probe_kind == "command":
                    resolved = shutil.which(target)
                elif probe_kind == "python_module":
                    try:
                        resolved = importlib.util.find_spec(target)
                    except (ImportError, ValueError, ModuleNotFoundError):
                        resolved = None
                    resolved_path = getattr(resolved, "origin", None) if resolved else None
                    discovered.append(LaboratorySoftwareProbe(
                        software_ref, probe_kind, target, purpose,
                        resolved is not None,
                        str(resolved_path) if resolved_path else None,
                    ))
                    continue
                else:
                    raise ValueError(f"unsupported software probe kind: {probe_kind}")
                discovered.append(LaboratorySoftwareProbe(
                    software_ref, probe_kind, target, purpose,
                    resolved is not None, str(resolved) if resolved else None,
                ))

            self._laboratory_ref = laboratory_ref
            self._display_name = display_name
            self._domain = domain
            self._role = role
            consultation_provider = laboratory.get("consultation_provider")
            if consultation_provider is not None and (
                not isinstance(consultation_provider, str)
                or consultation_provider.strip()
                != _SYMPY_CONSULTATION_PROVIDER
                or self.laboratory_id != "mathematics"
                or "mathematics.symbolic" not in capabilities
                or not any(
                    item.software_ref == "sympy"
                    and item.probe_kind == "python_module"
                    for item in discovered
                )
            ):
                raise ValueError(
                    "consultation_provider must be the declared mathematics "
                    "SymPy symbolic provider with its matching capability and probe"
                )

            self._laboratory_ref = laboratory_ref
            self._display_name = display_name
            self._domain = domain
            self._role = role
            self._capabilities = tuple(str(item) for item in capabilities)
            self._enabled = enabled
            self._software = tuple(discovered)
            self._consultation_provider = consultation_provider
            self._availability = "declared" if enabled else "disabled"
            self._config_error = None
        except Exception as exc:  # noqa: BLE001 - one invalid lab must not stop Scheduler siblings
            self._availability = "unavailable"
            self._config_error = f"{type(exc).__name__}: {exc}"
        self._observed_at = datetime.now(UTC).isoformat()

    async def tick(self) -> AsyncGenerator[Event, Any]:
        """Remain a cooperative, message-driven component; no private polling loop."""
        if False:
            yield Event(EventType.TICK, source=self.name)
        await asyncio.Event().wait()

    async def context(self) -> dict[str, Any]:
        available_count = sum(item.available for item in self._software)
        return {
            "schema": "missipy.configured_laboratory_context.v1",
            "component_ref": self.name,
            "laboratory_ref": self._laboratory_ref,
            "display_name": self._display_name,
            "domain": self._domain,
            "role": self._role,
            "enabled": self._enabled,
            "availability": self._availability,
            "capabilities": list(self._capabilities),
            "software": [item.to_mapping() for item in self._software],
            "software_probe_count": len(self._software),
            "load": {
                "status": "not_connected",
                "active_visits": None,
                "queued_visits": None,
                "reason": "laboratory visit execution is not yet bound to a provider",
            },
            "software_available_count": available_count,
            "config_path": str(self.config_path),
            "config_digest": self.config_digest,
            "observed_at": self._observed_at,
            "config_error": self._config_error,
            "pending_context_updates": len(self._context_updates),
            "execution_backend": "not_configured",
            "execution_authority": "scheduler",
        }

    def _sympy_research_consultation(
        self,
        request: LaboratoryResearchConsultationRequest,
    ) -> LaboratoryResearchConsultationResult:
        """Run only the explicitly requested symbolic simplifications in-process."""
        probe = next(
            (
                item for item in self._software
                if item.software_ref == "sympy"
                and item.probe_kind == "python_module"
            ),
            None,
        )
        if probe is None or not probe.available:
            return LaboratoryResearchConsultationResult(
                request_ref=request.request_ref,
                run_ref=request.run_ref,
                candidate_ref=request.candidate_ref,
                laboratory_ref=self._laboratory_ref,
                status="unavailable",
                method_ref="method:mathematics-sympy-provider-readiness.v1",
                recommendation=(
                    "Le provider symbolique est déclaré, mais le module SymPy "
                    "n'est pas disponible dans cet environnement."
                ),
                constraints=(
                    "reason=research_provider_software_unavailable",
                    "software_probe=sympy:absent",
                    "scientific_analysis_performed=false",
                    "proposal_only=true",
                    "execution_eligibility=not_proven",
                ),
                evidence_refs=(),
                scientific_analysis_performed=False,
                provider_ref=_SYMPY_PROVIDER_REF,
            )
        try:
            sympy = importlib.import_module("sympy")
        except Exception:  # noqa: BLE001 - a broken optional provider is unavailable
            return LaboratoryResearchConsultationResult(
                request_ref=request.request_ref,
                run_ref=request.run_ref,
                candidate_ref=request.candidate_ref,
                laboratory_ref=self._laboratory_ref,
                status="unavailable",
                method_ref="method:mathematics-sympy-provider-readiness.v1",
                recommendation=(
                    "Le module SymPy a été détecté mais ne peut pas être chargé ; "
                    "aucune analyse symbolique n'a été exécutée."
                ),
                constraints=(
                    "reason=research_provider_import_failed",
                    "software_probe=sympy:present_but_unloadable",
                    "scientific_analysis_performed=false",
                    "proposal_only=true",
                    "execution_eligibility=not_proven",
                ),
                evidence_refs=(),
                scientific_analysis_performed=False,
                provider_ref=_SYMPY_PROVIDER_REF,
            )

        findings: list[tuple[str, str, str]] = []
        evidence_refs: list[str] = []
        evidence_payloads: list[str] = []
        unsupported_task_refs: list[str] = []
        for task in request.tasks:
            objective = task.objective.strip()
            if (
                task.capability != "mathematics.symbolic"
                or not objective.startswith(_SYMPY_OBJECTIVE_PREFIX)
            ):
                unsupported_task_refs.append(task.task_ref)
                continue
            expression_source = objective.removeprefix(
                _SYMPY_OBJECTIVE_PREFIX
            ).strip()
            if not expression_source:
                unsupported_task_refs.append(task.task_ref)
                continue
            try:
                expression_tree = ast.parse(expression_source, mode="eval")
                expression = _sympy_expression_from_ast(sympy, expression_tree)
                simplified = sympy.simplify(expression)
            except Exception:  # noqa: BLE001 - malformed input stays a partial result
                unsupported_task_refs.append(task.task_ref)
                continue

            simplified_text = str(simplified)
            evidence_payload = {
                "schema": "missipy.laboratory.mathematics.symbolic_evidence.v1",
                "request_ref": request.request_ref,
                "run_ref": request.run_ref,
                "candidate_ref": request.candidate_ref,
                "source_proposal_ref": request.source_proposal_ref,
                "laboratory_ref": request.laboratory_ref,
                "task_ref": task.task_ref,
                "capability": task.capability,
                "input_expression": expression_source,
                "simplified_expression": simplified_text,
                "sympy_srepr": sympy.srepr(simplified),
                "sympy_version": str(getattr(sympy, "__version__", "unknown")),
                "method_ref": _SYMPY_METHOD_REF,
                "provider_ref": _SYMPY_PROVIDER_REF,
                "proposal_only": True,
                "execution_authorized": False,
                "execution_eligibility": "not_proven",
            }
            evidence_json = json.dumps(
                evidence_payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
            evidence_digest = hashlib.sha256(
                evidence_json.encode("utf-8")
            ).hexdigest()
            evidence_refs.append(f"laboratory-evidence:{evidence_digest}")
            evidence_payloads.append(evidence_json)
            findings.append((task.task_ref, expression_source, simplified_text))

        if not findings:
            return LaboratoryResearchConsultationResult(
                request_ref=request.request_ref,
                run_ref=request.run_ref,
                candidate_ref=request.candidate_ref,
                laboratory_ref=self._laboratory_ref,
                status="partial",
                method_ref="method:mathematics-sympy-input-screening.v1",
                recommendation=(
                    "Le provider SymPy est disponible, mais aucune tâche ne "
                    "contient une expression symbolique dans le format consultatif "
                    "'sympy.simplify:<expression>'. Aucune analyse scientifique "
                    "n'est revendiquée."
                ),
                constraints=(
                    "reason=research_provider_input_not_supported",
                    f"provider_ref={_SYMPY_PROVIDER_REF}",
                    "supported_capability=mathematics.symbolic",
                    "supported_objective_prefix=sympy.simplify:",
                    "scientific_analysis_performed=false",
                    "proposal_only=true",
                    "execution_eligibility=not_proven",
                    *(
                        f"unsupported_task_ref={task_ref}"
                        for task_ref in unsupported_task_refs
                    ),
                ),
                evidence_refs=(),
                scientific_analysis_performed=False,
                provider_ref=_SYMPY_PROVIDER_REF,
            )

        constraints = [
            "reason=consultation_scope_limited",
            f"provider_ref={_SYMPY_PROVIDER_REF}",
            f"method_ref={_SYMPY_METHOD_REF}",
            "supported_capability=mathematics.symbolic",
            "supported_objective_prefix=sympy.simplify:",
            "scientific_analysis_performed=true",
            "proposal_only=true",
            "execution_authorized=false",
            "execution_eligibility=not_proven",
        ]
        constraints.extend(
            f"evidence_payload_json={payload}" for payload in evidence_payloads
        )
        constraints.extend(
            f"unsupported_task_ref={task_ref}"
            for task_ref in unsupported_task_refs
        )
        rendered_findings = "; ".join(
            f"{task_ref}: {expression} → {simplified}"
            for task_ref, expression, simplified in findings
        )
        return LaboratoryResearchConsultationResult(
            request_ref=request.request_ref,
            run_ref=request.run_ref,
            candidate_ref=request.candidate_ref,
            laboratory_ref=self._laboratory_ref,
            status="partial",
            method_ref=_SYMPY_METHOD_REF,
            recommendation=(
                "SymPy a effectivement simplifié les expressions indiquées : "
                f"{rendered_findings}. Le résultat reste partiel : le provider "
                "ne valide pas à lui seul l'ensemble des critères de réussite "
                "de la tâche."
            ),
            constraints=tuple(constraints),
            evidence_refs=tuple(evidence_refs),
            scientific_analysis_performed=True,
            provider_ref=_SYMPY_PROVIDER_REF,
        )

    async def on_cell_message(self, event: Event) -> dict[str, Any]:
        """Answer targeted EventBus requests using this component's current context."""
        payload = event.payload
        kind = payload.get("kind") if isinstance(payload, Mapping) else None
        if kind is None and isinstance(event.metadata, Mapping):
            kind = event.metadata.get("operation")
        if kind == "laboratory.context.update":
            notification = payload.get("notification")
            if (
                payload.get("schema") != "missipy.context.impact_laboratory_notification.v1"
                or not isinstance(notification, Mapping)
                or notification.get("schema")
                != "missipy.context.impact_laboratory_notification.v1"
            ):
                return {"ok": False, "error": "invalid_context_notification"}
            if notification.get("laboratory_ref") != self._laboratory_ref:
                return {"ok": False, "error": "context_notification_target_mismatch"}
            task_ref = notification.get("task_ref")
            target_revision_ref = notification.get("target_revision_ref")
            notification_ref = notification.get("notification_ref")
            if not all(
                isinstance(value, str) and value.strip()
                for value in (task_ref, target_revision_ref, notification_ref)
            ):
                return {"ok": False, "error": "invalid_context_notification_refs"}
            self._context_updates[task_ref] = dict(notification)
            return {
                "ok": True,
                "accepted": True,
                "notification_ref": notification_ref,
                "task_ref": task_ref,
                "target_revision_ref": target_revision_ref,
            }
        if kind == LABORATORY_RESEARCH_CONSULTATION_KIND:
            if (
                event.type is not EventType.CELL_MESSAGE
                or event.dest != self.name
                or event.source != SDF_RESEARCH_SPECIALIST_COMPONENT_REF
            ):
                raise PermissionError(
                    "research consultations must be cellular requests from SDF"
                )
            request = LaboratoryResearchConsultationRequest.from_mapping(payload)
            if (
                request.laboratory_ref != self._laboratory_ref
                or event.metadata.get("operation")
                != LABORATORY_RESEARCH_CONSULTATION_KIND
                or event.metadata.get("request_ref") != request.request_ref
                or event.metadata.get("run_ref") != request.run_ref
                or event.metadata.get("candidate_ref") != request.candidate_ref
                or event.metadata.get("laboratory_ref") != request.laboratory_ref
                or not isinstance(event.correlation_id, str)
                or not event.correlation_id.strip()
            ):
                raise PermissionError(
                    "laboratory research consultation identity is not correlated"
                )
            if self._availability in {"disabled", "unavailable"}:
                result = LaboratoryResearchConsultationResult(
                    request_ref=request.request_ref,
                    run_ref=request.run_ref,
                    candidate_ref=request.candidate_ref,
                    laboratory_ref=self._laboratory_ref,
                    status="unavailable",
                    method_ref="method:laboratory-consultation-availability.v1",
                    recommendation=(
                        "Le laboratoire est indisponible pour cette consultation ; "
                        "aucun résultat scientifique n'a été produit."
                    ),
                    constraints=(
                        f"availability={self._availability}",
                        "scientific_analysis_performed=false",
                        "execution_eligibility=not_proven",
                    ),
                    evidence_refs=(),
                    scientific_analysis_performed=False,
                )
            else:
                if self._consultation_provider == _SYMPY_CONSULTATION_PROVIDER:
                    result = self._sympy_research_consultation(request)
                else:
                    context = await self.context()
                    software = context["software"]
                    result = LaboratoryResearchConsultationResult(
                        request_ref=request.request_ref,
                        run_ref=request.run_ref,
                        candidate_ref=request.candidate_ref,
                        laboratory_ref=self._laboratory_ref,
                        status="partial",
                        method_ref="method:laboratory-catalogue-only.v1",
                        recommendation=(
                            "Consultation cellulaire reçue. Le laboratoire fournit "
                            "uniquement son catalogue déclaratif et ses sondes logicielles ; "
                            "aucun fournisseur de recherche scientifique n'est configuré, "
                            "donc aucun résultat scientifique ou d'exécution n'est avancé."
                        ),
                        constraints=(
                            "reason=research_provider_not_configured",
                            f"availability={context['availability']}",
                            f"load_status={context['load']['status']}",
                            f"execution_backend={context['execution_backend']}",
                            "scientific_analysis_performed=false",
                            "execution_eligibility=not_proven",
                            *(
                                f"declared_capability={value}"
                                for value in context["capabilities"]
                            ),
                            *(
                                "software_probe="
                                f"{item['software_ref']}:"
                                f"{'present' if item['available'] else 'absent'}"
                                for item in software
                            ),
                        ),
                        evidence_refs=(),
                        scientific_analysis_performed=False,
                    )
            return {"ok": True, "result": result.to_mapping()}
        if kind in {"laboratory.context.request", "laboratory.capabilities.request"}:
            return {"ok": True, "context": await self.context()}
        if kind == "laboratory.software.request":
            context = await self.context()
            return {
                "ok": True,
                "laboratory_ref": self._laboratory_ref,
                "software": context["software"],
            }
        return {
            "ok": False,
            "error": "unsupported_laboratory_message",
            "laboratory_ref": self._laboratory_ref,
        }


class GareLaboratoryComponent(ConfiguredLaboratoryComponent):
    """Gare as a generated laboratory specialization, not a runtime owner."""

    __component_type_graph__ = LABORATORY_TYPE_GRAPH
    __component_model_spec__ = GARE_LABORATORY_MODEL


def build_configured_laboratory_components(
    configuration: Mapping[str, object],
    *,
    config_digest: str,
    config_path: str | Path = DEFAULT_COMPONENTS_CONFIG,
) -> tuple[ConfiguredLaboratoryComponent, ...]:
    """Build laboratory components from the configuration loaded by main()."""
    laboratories = configuration.get("laboratories")
    if not isinstance(laboratories, Mapping):
        raise TypeError("components.ini requires [laboratories]")
    if set(laboratories) != set(EXPECTED_LABORATORY_IDS):
        raise ValueError(
            "components.ini must declare exactly the ten configured laboratories"
        )
    components: list[ConfiguredLaboratoryComponent] = []
    for laboratory_id in EXPECTED_LABORATORY_IDS:
        component_type = (
            GareLaboratoryComponent
            if laboratory_id == "gare"
            else ConfiguredLaboratoryComponent
        )
        components.append(component_type(
            laboratory_id,
            configuration=laboratories[laboratory_id],
            config_digest=config_digest,
            config_path=config_path,
        ))
    return tuple(components)
