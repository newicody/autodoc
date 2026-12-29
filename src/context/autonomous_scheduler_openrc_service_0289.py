"""Lifecycle boundary for the canonical MissiPy Scheduler process.

OpenRC starts and stops this process. Git Exchange is registered as a
cooperative component in the canonical Scheduler B composition.
"""
from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from types import MappingProxyType

from context.application_configuration_0293 import ApplicationConfiguration
from context.configured_laboratory_component_0289 import (
    build_configured_laboratory_components,
)
from context.llm_access_component_0302 import build_llm_access_components
from context.love_postgresql_authority_component_0287 import (
    LovePostgreSqlAuthorityComponent,
)
from context.portable_specialist_contract_0284 import (
    PORTABLE_SPECIALIST_DESCRIPTOR_SCHEMA,
    SPECIALIST_CAPABILITY_SCHEMA,
    SPECIALIST_EXECUTION_PROFILE_SCHEMA,
    SPECIALIST_LABORATORY_BINDING_SCHEMA,
    PortableSpecialistDescriptor,
    SpecialistCapabilityContract,
    SpecialistExecutionProfile,
    SpecialistLaboratoryBinding,
)
from context.specialist_memory_qdrant_component import (
    SpecialistMemoryQdrantComponent,
)
from context.specialist_memory_scope_authorizer import (
    PostgreSqlSpecialistMemoryScopeAuthorizer,
)
from contracts.component import Component
from contracts.component_hierarchy import ComponentResourceBudget
from inference.qdrant_client_projection_executor import (
    QdrantClientConnectionConfig,
    QdrantClientEffectGate,
)
from inference.qdrant_projection_adapter import (
    QdrantProjectionPolicy,
    QdrantProjectionTarget,
)
from inference.qdrant_real_binding_configuration_0283 import (
    QdrantRealBindingConfigurationCommand,
    QdrantRealBindingConfigurationPolicy,
    QdrantRealBindingConfigurationResult,
    build_qdrant_real_binding_configuration,
)
from inference.qdrant_scoped_executor_factory_0283 import (
    QdrantScopedExecutorBinding,
    build_qdrant_scoped_executor_binding,
)
from inference.qdrant_sql_authority_scope import (
    QdrantSqlAuthorityScope,
    QdrantStrictGrpcTransportPolicy,
)
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from observability.kernel_telemetry import KernelTelemetry
from observability.linux_hardware_collector import LinuxHardwareCollector
from observability.telemetry import SchedulerTelemetry
from runtime.component import ComponentProxy
from runtime.controlproxy_scheduler_adapter import handle_scheduler_route_request
from runtime.controlproxy_scheduler_handler import (
    ControlProxySchedulerRouteRequestHandler,
)

SCHEDULER_CORE_SERVICE_REF = "service:missipy-scheduler-core"


class AutonomousSchedulerServiceError(RuntimeError):
    """The autonomous Scheduler process could not start or stop cleanly."""


@dataclass(frozen=True, slots=True)
class AutonomousSchedulerReceipt:
    status: str
    scheduler_started: bool
    scheduler_stopped: bool
    scheduler_task_joined: bool
    running_after: bool
    managed_services_required: bool
    service_runtime_started: bool
    boundaries: Mapping[str, bool]

    def to_mapping(self) -> Mapping[str, object]:
        return MappingProxyType({
            "status": self.status,
            "service_ref": SCHEDULER_CORE_SERVICE_REF,
            "scheduler_ref": "scheduler:main",
            "scheduler_started": self.scheduler_started,
            "scheduler_stopped": self.scheduler_stopped,
            "scheduler_task_joined": self.scheduler_task_joined,
            "running_after": self.running_after,
            "managed_services_required": self.managed_services_required,
            "service_runtime_started": self.service_runtime_started,
            "boundaries": dict(self.boundaries),
        })


def _specialist_capability(
    capability: str,
    description: str,
    accepted_inputs: tuple[str, ...],
    produced_outputs: tuple[str, ...],
    *,
    specialist_ref: str,
    executor_component_ref: str,
    executor_capabilities: tuple[str, ...] = (),
    executor_laboratory_ref: str | None = None,
    executor_catalog_required: bool = True,
) -> SpecialistCapabilityContract:
    metadata = (
        ("declaring_specialist_ref", specialist_ref),
        ("dispatch_boundary", "scheduler.cell_message"),
        ("executor_component_ref", executor_component_ref),
    )
    if executor_capabilities:
        metadata += (("executor_capabilities", ";".join(executor_capabilities)),)
    if executor_laboratory_ref is not None:
        metadata += (("executor_laboratory_ref", executor_laboratory_ref),)
    if not executor_catalog_required:
        metadata += (("executor_catalog_required", "false"),)
    return SpecialistCapabilityContract(
        schema=SPECIALIST_CAPABILITY_SCHEMA,
        capability=capability,
        description=description,
        accepted_input_contract_refs=accepted_inputs,
        produced_output_contract_refs=produced_outputs,
        metadata=metadata,
    )


def _specialist_descriptor(
    *,
    component_ref: str,
    specialist_ref: str,
    display_name: str,
    specialist_version: str,
    capabilities: tuple[SpecialistCapabilityContract, ...],
    laboratory_ref: str | None,
    metadata: tuple[tuple[str, str], ...],
) -> PortableSpecialistDescriptor:
    accepted_inputs = tuple(dict.fromkeys(
        contract_ref
        for capability in capabilities
        for contract_ref in capability.accepted_input_contract_refs
    ))
    produced_outputs = tuple(dict.fromkeys(
        contract_ref
        for capability in capabilities
        for contract_ref in capability.produced_output_contract_refs
    ))
    bindings = ()
    if laboratory_ref is not None:
        bindings = (
            SpecialistLaboratoryBinding(
                schema=SPECIALIST_LABORATORY_BINDING_SCHEMA,
                specialist_ref=specialist_ref,
                laboratory_ref=laboratory_ref,
                visit_modes=("resident", "visitor"),
                required_laboratory_capabilities=(
                    "specialist.multitask_execution",
                ),
                priority=10,
            ),
        )
    return PortableSpecialistDescriptor(
        schema=PORTABLE_SPECIALIST_DESCRIPTOR_SCHEMA,
        specialist_ref=specialist_ref,
        display_name=display_name,
        specialist_version=specialist_version,
        capabilities=capabilities,
        accepted_input_contract_refs=accepted_inputs,
        produced_output_contract_refs=produced_outputs,
        execution_profile=SpecialistExecutionProfile(
            schema=SPECIALIST_EXECUTION_PROFILE_SCHEMA,
            preferred_execution_boundaries=("in_process",),
            determinism_preference="preferred",
            max_parallel_visits=1,
            network_allowed=False,
            max_external_calls_per_visit=0,
            accelerator_required=False,
            metadata=(("component_ref", component_ref),),
        ),
        laboratory_bindings=bindings,
        availability="declared",
        metadata=(
            ("component_ref", component_ref),
            ("transport", "component_proxy.cell_message"),
            *metadata,
        ),
    )


@dataclass(frozen=True, slots=True)
class SpecialistGare:
    """Temporary Scheduler-factory bundle for independent specialist components.

    This bundle is not the Gare laboratory Component. Scheduler B registers every
    contained Component independently and manages its own ComponentProxy.
    """

    specialists: tuple[Component, ...]
    standard_components: tuple[Component, ...] = ()

    def __post_init__(self) -> None:
        specialists = tuple(self.specialists)
        if not specialists or any(not isinstance(item, Component) for item in specialists):
            raise TypeError("Gare specialists must be a non-empty tuple of Components")
        refs = tuple(item.name for item in specialists)
        if len(refs) != len(set(refs)):
            raise ValueError("a specialist root can appear only once in the Gare")
        standard_components = tuple(self.standard_components)
        if any(not isinstance(item, Component) for item in standard_components):
            raise TypeError("Gare standard components must be Components")
        object.__setattr__(self, "specialists", specialists)
        object.__setattr__(self, "standard_components", standard_components)

    def registered_components(self) -> tuple[tuple[Component, str | None], ...]:
        """Return specialist roots and independent standard components as peers."""
        entries: list[tuple[Component, str | None]] = []
        registered_refs: set[str] = set()
        for component in (*self.specialists, *self.standard_components):
            if not isinstance(component, Component):
                raise TypeError("Gare runtime entries must be Components")
            component_ref = component.name
            if (
                not isinstance(component_ref, str)
                or not component_ref.startswith("component:")
                or any(character.isspace() for character in component_ref)
            ):
                raise ValueError("Gare components need valid component references")
            if component_ref in registered_refs:
                raise ValueError(
                    f"Gare component is declared more than once: {component_ref}"
                )
            registered_refs.add(component_ref)
            entries.append((component, None))
        return tuple(entries)


def build_specialist_gare_descriptors(
    *,
    include_e5: bool = False,
    include_poubelle: bool = False,
    e5_component_ref: str | None = None,
    laboratory_ref: str = "laboratory:gare",
) -> Mapping[str, PortableSpecialistDescriptor]:
    """Describe each implemented specialist at its root component boundary."""
    from context.laboratory_framework_contract_0273 import (
        LABORATORY_VISIT_REQUEST_SCHEMA,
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
        LOVE_STUDIES_LABORATORY_REF,
        LOVE_STUDY_REQUEST_CONTRACT_REF,
    )
    from context.specialist_multitask_model_0287 import (
        SPECIALIST_TASK_REQUEST_SCHEMA,
    )
    from contracts.poubelle_intake import POUBELLE_COMPONENT_REF
    from contracts.sdf_intake_invocation_0301 import (
        SDF_INTAKE_INVOCATION_COMMAND_SCHEMA,
        SDF_INTAKE_INVOCATION_RESULT_SCHEMA,
        SDF_INTAKE_INVOCATION_SCHEMA,
        SDF_INTAKE_INVOCATION_STATUS_SCHEMA,
        SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
    )
    from experts.sdf_research_specialist import SDF_SPECIALIST_REF

    if include_e5:
        from context.specialist_e5_component import (
            SPECIALIST_E5_EMBED_REQUEST_CONTRACT_REF,
            SPECIALIST_E5_EMBED_RESULT_CONTRACT_REF,
            SPECIALIST_E5_RUNTIME_IDENTITY_REQUEST_CONTRACT_REF,
            SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_CONTRACT_REF,
        )

    if (
        not isinstance(laboratory_ref, str)
        or not laboratory_ref.startswith("laboratory:")
        or any(character.isspace() for character in laboratory_ref)
    ):
        raise ValueError("laboratory_ref must be a typed laboratory reference")
    if include_e5 and (
        not isinstance(e5_component_ref, str)
        or not e5_component_ref.startswith("component:")
        or any(character.isspace() for character in e5_component_ref)
    ):
        raise ValueError("include_e5 requires a stable typed e5_component_ref")

    task_request = f"contract:{SPECIALIST_TASK_REQUEST_SCHEMA}"
    visit_request = f"contract:{LABORATORY_VISIT_REQUEST_SCHEMA}"
    visit_result = f"contract:{LABORATORY_VISIT_RESULT_SCHEMA}"
    sdf_request = f"contract:{SDF_INTAKE_INVOCATION_SCHEMA}"
    sdf_command = f"contract:{SDF_INTAKE_INVOCATION_COMMAND_SCHEMA}"

    capabilities = (
        _specialist_capability(
            "sdf.intake.validate",
            "Verify the immutable human-authoritative intake and its provenance.",
            (sdf_request, sdf_command),
            (f"contract:{SDF_INTAKE_INVOCATION_RESULT_SCHEMA}",),
            specialist_ref=SDF_SPECIALIST_REF,
            executor_component_ref=SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
        ),
        _specialist_capability(
            "sdf.invocation.persist",
            "Persist and verify the current pre-admission SDF invocation status.",
            (sdf_request,),
            (f"contract:{SDF_INTAKE_INVOCATION_STATUS_SCHEMA}",),
            specialist_ref=SDF_SPECIALIST_REF,
            executor_component_ref=SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
        ),
        _specialist_capability(
            "love.concept_affect",
            "Use the existing Love evidence, concept, affect and local-synthesis capabilities.",
            (
                LOVE_STUDY_REQUEST_CONTRACT_REF,
                visit_request,
                task_request,
                LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
            ),
            (
                visit_result,
                LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
            ),
            specialist_ref=SDF_SPECIALIST_REF,
            executor_component_ref=LOVE_CONCEPT_AFFECT_COMPONENT_REF,
            executor_capabilities=(
                "love.evidence_extraction",
                "love.concept_analysis",
                "love.affect_mapping",
                "analysis.local_synthesis",
            ),
            executor_laboratory_ref=LOVE_STUDIES_LABORATORY_REF,
        ),
        _specialist_capability(
            "love.relational_dynamics",
            "Use the existing Love relational-dynamics and source-validation capabilities.",
            (
                LOVE_STUDY_REQUEST_CONTRACT_REF,
                LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
                LOVE_RELATIONAL_DYNAMICS_ANALYSIS_CONTRACT_REF,
                visit_request,
                task_request,
            ),
            (
                visit_result,
                LOVE_RELATIONAL_DYNAMICS_ANALYSIS_CONTRACT_REF,
            ),
            specialist_ref=SDF_SPECIALIST_REF,
            executor_component_ref=LOVE_RELATIONAL_DYNAMICS_COMPONENT_REF,
            executor_capabilities=(
                "love.relational_dynamics",
                "love.source_analysis_validation",
            ),
            executor_laboratory_ref=LOVE_STUDIES_LABORATORY_REF,
        ),
    )
    if include_poubelle:
        capabilities += (
            _specialist_capability(
                "sdf.github_intake",
                "Initiate GitHub intake through the independent Poubelle component.",
                ("contract:missipy.poubelle.intake_request.v1",),
                ("contract:missipy.poubelle.intake_result.v1",),
                specialist_ref=SDF_SPECIALIST_REF,
                executor_component_ref=POUBELLE_COMPONENT_REF,
                executor_capabilities=(
                    "github.issue.intake",
                    "github.issue.lineage.verify",
                    "github.issue.read",
                    "github.intake.persist",
                    "github.project_v2.status.reconcile",
                ),
                executor_catalog_required=False,
            ),
        )
    if include_e5:
        capabilities += (
            _specialist_capability(
                "sdf.semantic_memory.profile_identity",
                "Read the dedicated local E5 identity to provision the specialist-owned memory profile.",
                (SPECIALIST_E5_RUNTIME_IDENTITY_REQUEST_CONTRACT_REF,),
                (SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_CONTRACT_REF,),
                specialist_ref=SDF_SPECIALIST_REF,
                executor_component_ref=e5_component_ref,
                executor_capabilities=("runtime.identity.specialist",),
            ),
            _specialist_capability(
                "sdf.semantic_memory.embedding",
                "Generate query and passage vectors through the dedicated SDF E5 component.",
                (SPECIALIST_E5_EMBED_REQUEST_CONTRACT_REF,),
                (SPECIALIST_E5_EMBED_RESULT_CONTRACT_REF,),
                specialist_ref=SDF_SPECIALIST_REF,
                executor_component_ref=e5_component_ref,
                executor_capabilities=("embedding.query", "embedding.passage"),
            ),
        )
    return MappingProxyType({
        SDF_RESEARCH_SPECIALIST_COMPONENT_REF: _specialist_descriptor(
            component_ref=SDF_RESEARCH_SPECIALIST_COMPONENT_REF,
            specialist_ref=SDF_SPECIALIST_REF,
            display_name="SDF research scientist",
            specialist_version="0301",
            capabilities=capabilities,
            laboratory_ref=laboratory_ref,
            metadata=(
                ("capability_execution_model", "scheduler_addressed_components"),
                ("pre_admission", "true"),
                ("research_analysis", "not_connected"),
                ("generation_backend", "not_configured"),
                (
                    "e5_profile",
                    "dedicated_component" if include_e5 else "not_configured",
                ),
            ),
        ),
    })


def validate_specialist_laboratory_bindings(
    descriptors: Mapping[str, PortableSpecialistDescriptor],
    component_configuration: Mapping[str, object],
) -> None:
    """Validate specialist bindings against the loaded laboratory INI catalogue."""
    laboratories = component_configuration.get("laboratories")
    if not isinstance(laboratories, Mapping):
        raise TypeError("components.ini requires a laboratories mapping")

    for descriptor in descriptors.values():
        if not isinstance(descriptor, PortableSpecialistDescriptor):
            raise TypeError("specialist descriptors must be portable descriptors")
        for binding in descriptor.laboratory_bindings:
            matches = tuple(
                (laboratory_id, section)
                for laboratory_id, section in laboratories.items()
                if isinstance(section, Mapping)
                and section.get("ref") == binding.laboratory_ref
            )
            if len(matches) != 1:
                raise ValueError(
                    f"specialist {descriptor.specialist_ref} requires exactly one "
                    f"configured laboratory {binding.laboratory_ref}"
                )

            laboratory_id, section = matches[0]
            enabled_value = section.get("enabled", "true")
            if isinstance(enabled_value, bool):
                enabled = enabled_value
            else:
                normalized_enabled = str(enabled_value).strip().casefold()
                if normalized_enabled not in {
                    "true", "false", "yes", "no", "1", "0",
                }:
                    raise ValueError(
                        f"laboratory {laboratory_id} has an invalid enabled value"
                    )
                enabled = normalized_enabled in {"true", "yes", "1"}
            if not enabled:
                raise ValueError(
                    f"specialist {descriptor.specialist_ref} is bound to disabled "
                    f"laboratory {binding.laboratory_ref}"
                )

            configured_capabilities = section.get("capabilities", ())
            if isinstance(configured_capabilities, str):
                capabilities = tuple(
                    item.strip() for item in configured_capabilities.split(",")
                )
            elif isinstance(configured_capabilities, (list, tuple)):
                capabilities = tuple(configured_capabilities)
            else:
                raise TypeError(
                    f"laboratory {laboratory_id} capabilities must be a sequence"
                )
            if any(
                not isinstance(item, str) or not item.strip()
                for item in capabilities
            ):
                raise ValueError(
                    f"laboratory {laboratory_id} has invalid capability declarations"
                )

            missing = (
                set(binding.required_laboratory_capabilities)
                - set(capabilities)
            )
            if missing:
                raise ValueError(
                    f"laboratory {binding.laboratory_ref} does not provide "
                    "required specialist capabilities: "
                    + ", ".join(sorted(missing))
                )


def _attach_specialist_descriptor(
    component: Component,
    descriptors: Mapping[str, PortableSpecialistDescriptor],
) -> None:
    descriptor = descriptors.get(component.name)
    if descriptor is None:
        raise ValueError(
            f"specialist component has no Gare descriptor: {component.name}"
        )
    if not isinstance(descriptor, PortableSpecialistDescriptor):
        raise TypeError("Gare descriptors must be PortableSpecialistDescriptor values")
    component.specialist_descriptor = descriptor


def build_specialist_gare(
    *,
    descriptors: Mapping[str, PortableSpecialistDescriptor] | None = None,
    llm_access_bindings: tuple[tuple[str, str, str], ...] = (),
    e5_component: Component | None = None,
    additional_standard_components: tuple[Component, ...] = (),
    qdrant_memory_enabled: bool = False,
) -> SpecialistGare:
    """Build the specialist registration bundle, not the Gare laboratory."""
    from context.love_concept_affect_specialist_component_0289 import (
        LoveConceptAffectSpecialistComponent,
    )
    from context.love_relational_dynamics_specialist_component_0290 import (
        LoveRelationalDynamicsSpecialistComponent,
    )
    from context.sdf_research_specialist_component_0301 import (
        SDFResearchSpecialistComponent,
    )
    from context.specialist_e5_component import (
        SPECIALIST_SDF_E5_COMPONENT_REF,
        SpecialistE5EmbeddingComponent,
    )

    if not isinstance(qdrant_memory_enabled, bool):
        raise TypeError("qdrant_memory_enabled must be a boolean")
    if not isinstance(additional_standard_components, tuple) or any(
        not isinstance(component, Component)
        for component in additional_standard_components
    ):
        raise TypeError("additional_standard_components must be a tuple of Components")
    additional_refs = tuple(component.name for component in additional_standard_components)
    if len(additional_refs) != len(set(additional_refs)):
        raise ValueError("additional Gare components must have unique identities")
    if e5_component is not None and (
        not isinstance(e5_component, SpecialistE5EmbeddingComponent)
        or not e5_component.name.startswith("component:")
        or any(character.isspace() for character in e5_component.name)
        or e5_component.specialist_ref != "specialist:sdf"
    ):
        raise TypeError("Gare E5 component must be the configured E5 dedicated to SDF")
    catalogue = (
        build_specialist_gare_descriptors(
            include_e5=e5_component is not None,
            e5_component_ref=e5_component.name if e5_component is not None else None,
            include_poubelle=any(
                component.name == "component:poubelle"
                for component in additional_standard_components
            ),
        )
        if descriptors is None
        else descriptors
    )
    if not isinstance(catalogue, Mapping):
        raise TypeError("the Gare descriptor catalogue must be a mapping")

    # Keep specialist roots and executors independent in the Scheduler bundle.
    executor_components: tuple[Component, ...] = (
        LoveConceptAffectSpecialistComponent(),
        LoveRelationalDynamicsSpecialistComponent(),
        *((e5_component,) if e5_component is not None else ()),
    )
    # E5 is an embedding service, not a laboratory visit executor.
    executor_component_refs = tuple(
        component.name
        for component in executor_components
        if component is not e5_component
    )
    specialists: tuple[Component, ...] = (
        SDFResearchSpecialistComponent(
            llm_access_bindings=llm_access_bindings,
            executor_component_refs=executor_component_refs,
            qdrant_memory_enabled=qdrant_memory_enabled,
            e5_component_ref=(
                e5_component.name
                if e5_component is not None
                else SPECIALIST_SDF_E5_COMPONENT_REF
            ),
        ),
    )
    specialist_refs = {specialist.name for specialist in specialists}
    if set(catalogue) != specialist_refs:
        raise ValueError(
            "Gare descriptors must match the implemented specialist roots"
        )

    specialist_identities: set[str] = set()
    for specialist in specialists:
        descriptor = catalogue[specialist.name]
        if not isinstance(descriptor, PortableSpecialistDescriptor):
            raise TypeError(
                f"the descriptor for {specialist.name} must be PortableSpecialistDescriptor"
            )
        if descriptor.specialist_ref in specialist_identities:
            raise ValueError("a specialist identity can have only one Gare root")
        specialist_identities.add(descriptor.specialist_ref)
        if dict(descriptor.metadata).get("component_ref") != specialist.name:
            raise ValueError("the specialist descriptor targets another root component")
        _attach_specialist_descriptor(specialist, catalogue)

        declared_executors: set[str] = set()
        declared_services: set[str] = set()
        for capability in descriptor.capabilities:
            metadata = dict(capability.metadata)
            if metadata.get("declaring_specialist_ref") != descriptor.specialist_ref:
                raise ValueError("every Gare capability must belong to its specialist")
            if metadata.get("dispatch_boundary") != "scheduler.cell_message":
                raise ValueError("every Gare capability must use Scheduler cell dispatch")
            executor_ref = metadata.get("executor_component_ref")
            if (
                not isinstance(executor_ref, str)
                or not executor_ref.startswith("component:")
                or any(character.isspace() for character in executor_ref)
            ):
                raise ValueError("every Gare capability needs an explicit component executor")
            if metadata.get("executor_catalog_required", "true") != "false":
                declared_executors.add(executor_ref)
            else:
                declared_services.add(executor_ref)

        if declared_services != set(additional_refs):
            raise ValueError(
                "Gare additional standard components do not match service capabilities: "
                + ", ".join(sorted(declared_services ^ set(additional_refs)))
            )
        actual_executors = {component.name for component in executor_components}
        expected_executors = declared_executors - {specialist.name}
        if actual_executors != expected_executors:
            raise ValueError(
                f"Gare standard components do not match {descriptor.specialist_ref}: "
                + ", ".join(sorted(expected_executors ^ actual_executors))
            )

    gare = SpecialistGare(
        specialists,
        (*executor_components, *additional_standard_components),
    )
    gare.registered_components()
    return gare


def build_specialist_memory_qdrant_component(
    application_configuration: ApplicationConfiguration,
    *,
    scoped_binding_builder: Callable[
        [QdrantRealBindingConfigurationResult], QdrantScopedExecutorBinding
    ] | None = None,
) -> SpecialistMemoryQdrantComponent:
    """Compose the shared Qdrant service from the validated installed runtime.

    The SDK client remains lazy: the binding factory is invoked by the component
    during its normal ComponentProxy initialization. Specialist embedding spaces
    are checked per request against their SQL-backed profile, not pinned globally.
    """

    manual = application_configuration.manual_runtime_settings
    runtime = application_configuration.runtime_factory_settings
    qdrant = manual.qdrant
    if manual.sql_authority_ref != runtime.sql_authority_ref:
        raise ValueError("Qdrant and installed runtime SQL authority refs differ")
    if runtime.embedding_dimension != qdrant.dimension:
        raise ValueError("Qdrant dimension differs from the installed E5 dimension")
    if runtime.qdrant_search_allowed is not True:
        raise ValueError("specialist-memory Qdrant requires the configured search effect")

    # The named collection alias is deliberately deferred until the
    # physical collection's projection/readback path has been validated.
    # Until then, bind directly to the operator-provisioned physical target.
    collection_name = (
        qdrant.physical_collection
        if qdrant.named_vectors_enabled
        else qdrant.collection
    )
    vector_name = qdrant.dense_vector_name if qdrant.named_vectors_enabled else None
    if runtime.qdrant_collection != qdrant.physical_collection:
        raise ValueError(
            "Qdrant physical collection differs from the installed runtime attestation"
        )

    requested_operations = ["recall"]
    if runtime.qdrant_point_write_allowed:
        requested_operations.append("projection")
    connection = QdrantClientConnectionConfig(
        url=qdrant.url,
        timeout_seconds=qdrant.timeout_seconds,
        prefer_grpc=True,
        grpc_port=qdrant.grpc_port,
        wait_for_write=True,
        check_compatibility=True,
    )
    effect_gate = QdrantClientEffectGate(
        policy_decision_id=runtime.service_policy_decision_id,
        allow_write=runtime.qdrant_point_write_allowed,
        allow_search=runtime.qdrant_search_allowed,
    )
    transport_policy = QdrantStrictGrpcTransportPolicy(
        rest_admin_url=qdrant.url,
        grpc_port=qdrant.grpc_port,
        prefer_grpc=True,
        strict_data_grpc=True,
    )
    target = QdrantProjectionTarget(
        collection_name=collection_name,
        endpoint_ref=runtime.retrieval_backend_ref,
        vector_dimension=qdrant.dimension,
        distance=qdrant.distance,
        vector_name=vector_name,
    )
    command = QdrantRealBindingConfigurationCommand(
        connection=connection,
        effect_gate=effect_gate,
        sql_authority_scope=QdrantSqlAuthorityScope(
            authority_ref=manual.sql_authority_ref,
            store_kind="postgresql",
            namespace=manual.runtime_ref,
        ),
        transport_policy=transport_policy,
        target=target,
        projection_policy=QdrantProjectionPolicy(),
        requested_operations=tuple(requested_operations),
        api_key_env_var=qdrant.api_key_env,
        recall_oversample_factor=4,
    )
    configuration = build_qdrant_real_binding_configuration(
        command,
        QdrantRealBindingConfigurationPolicy(
            allowed_collection_names=(collection_name,),
            allowed_vector_dimensions=(qdrant.dimension,),
        ),
    )
    if not configuration.valid:
        raise ValueError(
            "Qdrant real binding configuration is invalid: "
            + "; ".join(configuration.issues)
        )

    binding_builder = scoped_binding_builder or build_qdrant_scoped_executor_binding
    return SpecialistMemoryQdrantComponent(
        binding_factory=lambda: binding_builder(configuration),
        scope_authorizer=PostgreSqlSpecialistMemoryScopeAuthorizer(),
    )


def build_autonomous_scheduler(
    *,
    postgresql_component: LovePostgreSqlAuthorityComponent | None = None,
    specialist_memory_qdrant_component: SpecialistMemoryQdrantComponent | None = None,
    git_exchange_repository: str | None = None,
    git_exchange_branch: str | None = None,
    git_exchange_interval_seconds: float = 30.0,
    poubelle_project_v2_id: str | None = None,
    poubelle_project_v2_status_field_id: str | None = None,
    poubelle_base_revision_ref: str | None = None,
    local_process_allowed_caller_component_refs: tuple[str, ...] = (),
    local_process_cgroup_path: str | None = None,
    local_process_cgroup_mount_point: str = "/sys/fs/cgroup",
    component_resource_budgets: Mapping[str, ComponentResourceBudget] | None = None,
    application_configuration: ApplicationConfiguration,
) -> Scheduler:
    """Build the canonical core and register explicitly enabled backend components."""
    from context.scheduler_handler_admission_manifest_0287 import HANDLER_TYPES
    from kernel.scheduler_handler_catalog import SchedulerHandlerCatalog

    # Static descriptors only: this does not instantiate handlers or enable admission.
    handler_catalog = SchedulerHandlerCatalog(HANDLER_TYPES)
    event_bus = EventBus()
    dispatcher = Dispatcher(event_bus)
    registry = Registry()
    scheduler = Scheduler(
        queue=PriorityQueue(),
        dispatcher=dispatcher,
        event_bus=event_bus,
        registry=registry,
        context_interval=application_configuration.scheduler.poll_interval_seconds,
        telemetry=SchedulerTelemetry(),
        handler_catalog=handler_catalog,
    )
    repository_root_value = str(
        application_configuration.paths.get("repository_root", "")
    ).strip()
    if not repository_root_value:
        raise ValueError("repository_root must be configured in paths.ini")
    repository_root = Path(repository_root_value).expanduser()
    if not repository_root.is_absolute():
        repository_root = Path(__file__).resolve().parents[2] / repository_root
    repository_root = repository_root.resolve()

    controlfs_root_value = str(
        application_configuration.paths.get("controlfs_root", "")
    ).strip()
    if not controlfs_root_value:
        raise ValueError("controlfs_root must be configured in paths.ini")
    controlfs_root = Path(controlfs_root_value).expanduser()
    if not controlfs_root.is_absolute():
        controlfs_root = repository_root / controlfs_root
    controlfs_root = controlfs_root.resolve()
    scheduler.bind_route_request_handler(
        ControlProxySchedulerRouteRequestHandler(
            route_request_handler=partial(
                handle_scheduler_route_request,
                controlfs_root=controlfs_root,
            )
        )
    )
    if (git_exchange_repository is None) != (git_exchange_branch is None):
        raise ValueError("git_exchange_repository et git_exchange_branch doivent être fournis ensemble")
    poubelle_component: Component | None = None
    if git_exchange_repository is not None:
        if postgresql_component is None:
            raise ValueError(
                "Poubelle requires the PostgreSQL authority component for durable GitHub intake"
            )
        if (
            not isinstance(poubelle_base_revision_ref, str)
            or not poubelle_base_revision_ref.startswith("context-revision:")
        ):
            raise ValueError(
                "Poubelle requires the configured accepted intake base_revision_ref"
            )
        from context.poubelle_component_0308 import PoubelleComponent
        poubelle_component = PoubelleComponent(
            repository=git_exchange_repository,
            base_revision_ref=poubelle_base_revision_ref,
            project_v2_id=poubelle_project_v2_id,
            project_v2_status_field_id=poubelle_project_v2_status_field_id,
            interval_seconds=git_exchange_interval_seconds,
        )
    elif (
        poubelle_project_v2_id is not None
        or poubelle_project_v2_status_field_id is not None
        or poubelle_base_revision_ref is not None
    ):
        raise ValueError("Poubelle configuration requires Git Exchange artifact polling")

    # Each enabled generation model is a separate root component.
    # Scheduler B registers components for cellular EventBus dispatch; the
    # components do not own proxies. Each LLM instance gets the Gare allowlist.
    from context.specialist_e5_component import build_configured_specialist_e5_component

    specialists_configuration = application_configuration.components.get("specialists")
    sdf_configuration = (
        specialists_configuration.get("sdf")
        if isinstance(specialists_configuration, Mapping)
        else None
    )
    if not isinstance(sdf_configuration, Mapping):
        raise TypeError("components.ini requires [specialists][sdf]")
    if (
        str(sdf_configuration.get("ref", "")).strip() != "specialist:sdf"
        or str(sdf_configuration.get("component_ref", "")).strip()
        != "component:sdf-research-specialist"
    ):
        raise ValueError("[specialists][sdf] identity differs from the implemented SDF")
    configured_e5_component_ref = str(
        sdf_configuration.get("e5_component_ref", "")
    ).strip()
    configured_laboratory_ref = str(
        sdf_configuration.get("laboratory_ref", "")
    ).strip()
    specialist_descriptors = build_specialist_gare_descriptors(
        include_e5=True,
        include_poubelle=poubelle_component is not None,
        e5_component_ref=configured_e5_component_ref,
        laboratory_ref=configured_laboratory_ref,
    )
    validate_specialist_laboratory_bindings(
        specialist_descriptors,
        application_configuration.components,
    )
    sdf_e5_component = build_configured_specialist_e5_component(
        application_configuration,
        specialist_key="sdf",
    )
    llm_access_components = build_llm_access_components(
        application_configuration,
        allowed_caller_component_refs=tuple(specialist_descriptors),
    )
    llm_access_bindings = tuple(
        component.cell_binding for component in llm_access_components
    )

    # The Scheduler factory registers specialist roots separately from the Gare lab.
    specialist_gare = build_specialist_gare(
        descriptors=specialist_descriptors,
        llm_access_bindings=llm_access_bindings,
        e5_component=sdf_e5_component,
        additional_standard_components=(
            (poubelle_component,) if poubelle_component is not None else ()
        ),
        qdrant_memory_enabled=specialist_memory_qdrant_component is not None,
    )
    specialist_component_entries = specialist_gare.registered_components()
    specialist_components = tuple(
        component for component, _ in specialist_component_entries
    )
    specialist_component_parents = {
        component.name: parent_ref
        for component, parent_ref in specialist_component_entries
        if parent_ref is not None
    }

    components: list[Component] = [
        KernelTelemetry(),
        LinuxHardwareCollector(),
        *llm_access_components,
        *specialist_components,
        *build_configured_laboratory_components(
            application_configuration.components,
            config_digest=application_configuration.components_digest,
            config_path=application_configuration.config_root / "components.ini",
        ),
    ]
    if postgresql_component is not None:
        if not isinstance(postgresql_component, LovePostgreSqlAuthorityComponent):
            raise TypeError("postgresql_component doit être LovePostgreSqlAuthorityComponent")
        components.append(postgresql_component)
    if specialist_memory_qdrant_component is not None:
        if not isinstance(
            specialist_memory_qdrant_component,
            SpecialistMemoryQdrantComponent,
        ):
            raise TypeError(
                "specialist_memory_qdrant_component doit être "
                "SpecialistMemoryQdrantComponent"
            )
        components.append(specialist_memory_qdrant_component)
    if not isinstance(local_process_allowed_caller_component_refs, tuple):
        raise TypeError("local_process_allowed_caller_component_refs must be a tuple")
    local_process_callers = tuple(local_process_allowed_caller_component_refs)
    if component_resource_budgets is None:
        resource_budgets: dict[str, ComponentResourceBudget] = {}
    elif isinstance(component_resource_budgets, Mapping):
        resource_budgets = dict(component_resource_budgets)
    else:
        raise TypeError("component_resource_budgets must be a mapping")
    if any(not isinstance(budget, ComponentResourceBudget) for budget in resource_budgets.values()):
        raise TypeError("component_resource_budgets values must be ComponentResourceBudget")

    if git_exchange_repository is not None and git_exchange_branch is not None:
        from context.git_exchange_component_0289 import GitExchangeComponent
        from context.local_process_component_0289 import LocalProcessComponent

        # GitExchange and Poubelle are independent Gare roots. GitExchange
        # reports candidates to SDF; SDF then addresses Poubelle via CELL_MESSAGE.
        components.append(GitExchangeComponent(
            repository=git_exchange_repository,
            branch=git_exchange_branch,
            interval_seconds=git_exchange_interval_seconds,
        ))
        local_process_callers = tuple(dict.fromkeys(
            (*local_process_allowed_caller_component_refs, "component:git-exchange")
        ))
        components.append(LocalProcessComponent(
            parent_component_ref="component:poubelle",
            repository=git_exchange_repository,
            allowed_caller_component_refs=local_process_callers,
            cgroup_path=local_process_cgroup_path,
            cgroup_mount_point=local_process_cgroup_mount_point,
        ))
    elif local_process_allowed_caller_component_refs or local_process_cgroup_path is not None:
        raise ValueError(
            "LocalProcess configuration requires GitExchange and Poubelle composition"
        )


    registered_component_refs = {component.name for component in components}
    unknown_budget_refs = set(resource_budgets) - registered_component_refs
    if unknown_budget_refs:
        raise ValueError(
            "resource budgets reference unregistered components: "
            + ", ".join(sorted(unknown_budget_refs))
        )
    unknown_local_process_callers = (
        set(local_process_callers) - registered_component_refs
    )
    if unknown_local_process_callers:
        raise ValueError(
            "LocalProcess callers are not registered: "
            + ", ".join(sorted(unknown_local_process_callers))
        )

    for component in components:
        # Scheduler B owns the dispatch adapter; the component itself only
        # participates in the shared cellular EventBus contract.
        proxy = ComponentProxy(component, scheduler)
        if proxy.name == "component:local-process":
            registry.register(
                proxy.name,
                proxy,
                parent_component_ref="component:poubelle",
                inherited_attributes=(
                    "project_ref",
                    "correlation_ref",
                    "priority",
                    "policy_refs",
                ),
                resource_budget=resource_budgets.get(proxy.name),
            )
        else:
            registry.register(
                proxy.name,
                proxy,
                parent_component_ref=specialist_component_parents.get(proxy.name),
                resource_budget=resource_budgets.get(proxy.name),
            )
    return scheduler


@dataclass(slots=True)
class AutonomousSchedulerOpenRcService:
    scheduler: Scheduler

    async def run(self, stop_event: asyncio.Event) -> AutonomousSchedulerReceipt:
        if not isinstance(self.scheduler, Scheduler):
            raise TypeError("le Scheduler canonique est requis")
        if not isinstance(stop_event, asyncio.Event):
            raise TypeError("stop_event doit être asyncio.Event")
        if self.scheduler.running:
            raise AutonomousSchedulerServiceError("le Scheduler est déjà actif")

        scheduler_task = asyncio.create_task(
            self.scheduler.run(), name="missipy-autonomous-scheduler"
        )
        started = stopped = joined = False
        try:
            for _ in range(256):
                if self.scheduler.running:
                    started = True
                    break
                if scheduler_task.done():
                    await scheduler_task
                await asyncio.sleep(0)
            if not started:
                raise AutonomousSchedulerServiceError(
                    "le Scheduler canonique ne devient pas actif"
                )

            stop_task = asyncio.create_task(stop_event.wait())
            done, _pending = await asyncio.wait(
                (scheduler_task, stop_task), return_when=asyncio.FIRST_COMPLETED
            )
            if scheduler_task in done and not stop_event.is_set():
                await scheduler_task
                raise AutonomousSchedulerServiceError(
                    "Scheduler.run() s'est terminé sans demande d'arrêt"
                )
            stop_task.cancel()
            try:
                await stop_task
            except asyncio.CancelledError:
                pass
        finally:
            if self.scheduler.running:
                await self.scheduler.shutdown()
                stopped = True
            await scheduler_task
            joined = True

        if self.scheduler.running:
            raise AutonomousSchedulerServiceError(
                "le Scheduler reste actif après son arrêt"
            )
        return AutonomousSchedulerReceipt(
            status="stopped",
            scheduler_started=started,
            scheduler_stopped=stopped,
            scheduler_task_joined=joined,
            running_after=self.scheduler.running,
            managed_services_required=False,
            service_runtime_started=False,
            boundaries=MappingProxyType({
                "openrc_owns_process": True,
                "canonical_scheduler_reused": True,
                "new_scheduler_created_by_runtime": False,
                "managed_services_loaded": False,
                "managed_service_runtime_required": False,
                "dispatcher_is_scheduler_owned": True,
                "event_bus_is_scheduler_owned": True,
                "postgresql_authority_replaced": False,
                "qdrant_or_openvino_required_for_core_start": False,
                "background_operational_polling": False,
                "background_cell_polling": True,
                "git_exchange_artifact_watcher_owned": (
                    "component:git-exchange" in self.scheduler.registry.all()
                ),
            }),
        )
