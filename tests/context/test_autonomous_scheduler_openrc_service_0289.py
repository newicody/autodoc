from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import Any, cast

import pytest

from context.application_configuration_0293 import load_application_configuration
from context.autonomous_scheduler_openrc_service_0289 import (
    AutonomousSchedulerOpenRcService,
    build_autonomous_scheduler,
    build_specialist_gare,
    build_specialist_gare_descriptors,
    build_specialist_memory_qdrant_component,
    validate_specialist_laboratory_bindings,
)
from context.configured_laboratory_component_0289 import (
    GareLaboratoryComponent,
)
from context.love_postgresql_authority_binding_0287 import (
    LovePostgreSqlAuthorityBinding,
)
from context.love_postgresql_authority_component_0287 import (
    LovePostgreSqlAuthorityComponent,
)
from context.specialist_memory_scope_authorizer import (
    PostgreSqlSpecialistMemoryScopeAuthorizer,
)
from contracts.component_hierarchy import ComponentResourceBudget
from kernel.scheduler import (
    LiveSpecialistComponentResolutionError,
    Scheduler,
)
from runtime.controlproxy_scheduler_handler import (
    ControlProxySchedulerRouteRequestHandler,
)


def _laboratory_catalogue_with_gare_overrides(**overrides: object) -> dict[str, object]:
    configuration = load_application_configuration()
    laboratories = dict(configuration.components["laboratories"])
    gare = dict(laboratories["gare"])
    gare.update(overrides)
    laboratories["gare"] = gare
    return {"laboratories": laboratories}


def test_specialist_laboratory_binding_matches_enabled_ini_profile() -> None:
    configuration = load_application_configuration()
    descriptors = build_specialist_gare_descriptors()

    assert validate_specialist_laboratory_bindings(
        descriptors,
        configuration.components,
    ) is None


def test_specialist_laboratory_binding_rejects_non_mapping_catalogue() -> None:
    with pytest.raises(TypeError, match="requires a laboratories mapping"):
        validate_specialist_laboratory_bindings(
            build_specialist_gare_descriptors(),
            {"laboratories": None},
        )


def test_specialist_laboratory_binding_rejects_disabled_laboratory() -> None:
    with pytest.raises(ValueError, match="bound to disabled laboratory"):
        validate_specialist_laboratory_bindings(
            build_specialist_gare_descriptors(),
            _laboratory_catalogue_with_gare_overrides(enabled="false"),
        )


def test_specialist_laboratory_binding_rejects_missing_required_capability() -> None:
    with pytest.raises(
        ValueError,
        match="does not provide required specialist capabilities",
    ):
        validate_specialist_laboratory_bindings(
            build_specialist_gare_descriptors(),
            _laboratory_catalogue_with_gare_overrides(
                capabilities="gare.research.environment",
            ),
        )


def test_specialist_laboratory_binding_rejects_missing_or_ambiguous_lab_ref() -> None:
    descriptors = build_specialist_gare_descriptors()
    with pytest.raises(ValueError, match="exactly one configured laboratory"):
        validate_specialist_laboratory_bindings(
            descriptors,
            _laboratory_catalogue_with_gare_overrides(
                ref="laboratory:another",
            ),
        )

    configuration = _laboratory_catalogue_with_gare_overrides()
    laboratories = configuration["laboratories"]
    assert isinstance(laboratories, dict)
    duplicate = dict(laboratories["gare"])
    laboratories["gare-copy"] = duplicate
    with pytest.raises(ValueError, match="exactly one configured laboratory"):
        validate_specialist_laboratory_bindings(
            descriptors,
            configuration,
        )


def test_scheduler_build_rejects_gare_without_required_specialist_capability() -> None:
    configuration = load_application_configuration()
    components = dict(configuration.components)
    laboratories = dict(components["laboratories"])
    gare = dict(laboratories["gare"])
    gare["capabilities"] = "gare.research.environment"
    laboratories["gare"] = gare
    components["laboratories"] = laboratories
    invalid_configuration = replace(configuration, components=components)

    with pytest.raises(
        ValueError,
        match="does not provide required specialist capabilities",
    ):
        build_autonomous_scheduler(
            application_configuration=invalid_configuration,
        )


def test_gare_declares_sdf_with_two_existing_component_capability_groups():
    from context.love_study_contracts_0287 import LOVE_STUDIES_LABORATORY_REF

    descriptors = build_specialist_gare_descriptors()

    assert set(descriptors) == {"component:sdf-research-specialist"}
    sdf = descriptors["component:sdf-research-specialist"]
    capabilities = {item.capability: item for item in sdf.capabilities}
    assert set(capabilities) == {
        "sdf.intake.validate",
        "sdf.invocation.persist",
        "love.concept_affect",
        "love.relational_dynamics",
    }
    assert sdf.specialist_ref == "specialist:sdf"
    assert len(sdf.laboratory_bindings) == 1
    gare_binding = sdf.laboratory_bindings[0]
    assert gare_binding.laboratory_ref == "laboratory:gare"
    assert gare_binding.specialist_ref == "specialist:sdf"
    assert gare_binding.visit_modes == ("resident", "visitor")
    assert gare_binding.required_laboratory_capabilities == (
        "specialist.multitask_execution",
    )
    assert sdf.availability == "declared"
    assert dict(sdf.metadata)["research_analysis"] == "not_connected"
    assert "gateway" not in dict(sdf.metadata)
    assert dict(sdf.metadata)["e5_profile"] == "not_configured"

    for capability in capabilities.values():
        metadata = dict(capability.metadata)
        assert metadata["declaring_specialist_ref"] == "specialist:sdf"
        assert "capability_owner_ref" not in metadata
        assert metadata["dispatch_boundary"] == "scheduler.cell_message"
        assert metadata["executor_component_ref"].startswith("component:")
        assert "activation_intake" not in metadata

    assert dict(capabilities["sdf.intake.validate"].metadata)[
        "executor_component_ref"
    ] == "component:sdf-research-specialist"
    assert dict(capabilities["sdf.invocation.persist"].metadata)[
        "executor_component_ref"
    ] == "component:sdf-research-specialist"

    concept_metadata = dict(capabilities["love.concept_affect"].metadata)
    assert concept_metadata["executor_component_ref"] == (
        "component:specialist-love-concept-affect"
    )
    assert concept_metadata["executor_capabilities"].split(";") == [
        "love.evidence_extraction",
        "love.concept_analysis",
        "love.affect_mapping",
        "analysis.local_synthesis",
    ]
    assert concept_metadata["executor_laboratory_ref"] == LOVE_STUDIES_LABORATORY_REF

    relational_metadata = dict(capabilities["love.relational_dynamics"].metadata)
    assert relational_metadata["executor_component_ref"] == (
        "component:specialist-love-relational-dynamics"
    )
    assert relational_metadata["executor_capabilities"].split(";") == [
        "love.relational_dynamics",
        "love.source_analysis_validation",
    ]
    assert relational_metadata["executor_laboratory_ref"] == LOVE_STUDIES_LABORATORY_REF

    gare = build_specialist_gare(descriptors=descriptors)
    assert tuple(specialist.name for specialist in gare.specialists) == (
        "component:sdf-research-specialist",
    )
    components = gare.registered_components()
    assert tuple(component.name for component, _ in components) == (
        "component:sdf-research-specialist",
        "component:specialist-love-concept-affect",
        "component:specialist-love-relational-dynamics",
    )
    assert tuple(parent for _, parent in components) == (None, None, None)
    assert gare.specialists[0].specialist_descriptor is sdf
    assert all(
        getattr(component, "specialist_descriptor", None) is None
        for component, _ in components[1:]
    )


def test_gare_composes_poubelle_as_an_independent_sdf_peer():
    from context.poubelle_component_0308 import PoubelleComponent
    from contracts.poubelle_intake import POUBELLE_COMPONENT_REF

    descriptors = build_specialist_gare_descriptors(
        include_e5=False,
        include_poubelle=True,
    )
    poubelle = PoubelleComponent(
        repository="newicody/projects",
        base_revision_ref="context-revision:sdf-base-test",
    )
    gare = build_specialist_gare(
        descriptors=descriptors,
        additional_standard_components=(poubelle,),
    )
    registered = gare.registered_components()
    assert registered[0][0].name == "component:sdf-research-specialist"
    assert registered[-1][0] is poubelle
    assert registered[-1][0].name == POUBELLE_COMPONENT_REF
    assert all(parent is None for _component, parent in registered)


def test_gare_composes_specialist_and_independent_standard_executors():
    from context.love_concept_affect_specialist_component_0289 import (
        LoveConceptAffectSpecialistComponent,
    )
    from context.love_relational_dynamics_specialist_component_0290 import (
        LoveRelationalDynamicsSpecialistComponent,
    )
    from context.sdf_research_specialist_component_0301 import (
        SDFResearchSpecialistComponent,
    )

    gare = build_specialist_gare()
    assert tuple(type(specialist) for specialist in gare.specialists) == (
        SDFResearchSpecialistComponent,
    )
    sdf = gare.specialists[0]
    assert tuple(type(component) for component, _ in gare.registered_components()[1:]) == (
        LoveConceptAffectSpecialistComponent,
        LoveRelationalDynamicsSpecialistComponent,
    )
    assert not hasattr(sdf, "owned_components")
    assert sdf.specialist_descriptor.specialist_ref == "specialist:sdf"


def test_specialist_memory_qdrant_uses_installed_named_collection_and_sql_scope():
    application_configuration = load_application_configuration()
    captured: dict[str, object] = {}

    class _Binding:
        def __init__(self, configuration):
            self.configuration = configuration
            self.executor = object()

        def close(self):
            return None

    def binding_builder(configuration):
        captured["configuration"] = configuration
        return _Binding(configuration)

    component = build_specialist_memory_qdrant_component(
        application_configuration,
        scoped_binding_builder=binding_builder,
    )
    binding = component._binding_factory()
    configuration = cast(Any, captured["configuration"])

    assert component._embedding_space_ref is None
    assert isinstance(component._scope_authorizer, PostgreSqlSpecialistMemoryScopeAuthorizer)
    qdrant_settings = application_configuration.manual_runtime_settings.qdrant
    assert configuration.target.collection_name == qdrant_settings.physical_collection
    assert configuration.target.collection_name != qdrant_settings.collection_alias
    assert application_configuration.runtime_factory_settings.qdrant_collection == (
        configuration.target.collection_name
    )
    assert configuration.target.vector_name == "dense_e5_v1"
    assert configuration.target.vector_dimension == 384
    assert configuration.connection.prefer_grpc is True
    assert configuration.connection.grpc_port == 6334
    assert configuration.requested_operations == ("projection", "recall")
    assert configuration.sql_authority_scope.store_kind == "postgresql"
    assert configuration.sql_authority_scope.authority_ref == (
        application_configuration.manual_runtime_settings.sql_authority_ref
    )
    assert configuration.effect_gate.allow_write is True
    assert configuration.effect_gate.allow_search is True
    binding.close()


def test_canonical_scheduler_injects_and_resolves_exact_handler_catalog():
    from context.scheduler_handler_admission_manifest_0287 import HANDLER_TYPES
    from context.scheduler_runtime_configuration_0287 import (
        load_scheduler_runtime_settings,
    )

    scheduler = _build_scheduler()
    catalog = scheduler.handler_catalog

    assert len(catalog) == 10
    assert tuple(
        binding.handler_type for binding in catalog.snapshot()
    ) == HANDLER_TYPES
    assert not hasattr(catalog, "register")

    for handler_type in HANDLER_TYPES:
        descriptor = handler_type.descriptor()
        binding = scheduler.resolve_handler_binding(
            command_type=descriptor.command_type,
            capability_ref=descriptor.capability_ref,
            contract_version=descriptor.contract_version,
        )
        assert binding.handler_type is handler_type
        assert binding.descriptor is descriptor

    descriptor = HANDLER_TYPES[0].descriptor()
    with pytest.raises(LookupError):
        scheduler.resolve_handler_binding(
            command_type=descriptor.command_type,
            capability_ref=descriptor.capability_ref,
            contract_version=descriptor.contract_version + 1,
        )
    with pytest.raises(LookupError):
        scheduler.resolve_handler_binding(
            command_type=object,
            capability_ref=descriptor.capability_ref,
            contract_version=descriptor.contract_version,
        )

    # Catalogue composition is static; admission remains separately disabled.
    assert load_scheduler_runtime_settings().handler_admission_enabled is False


def test_scheduler_registers_gare_executors_as_independent_roots():
    scheduler = _build_scheduler()
    assert scheduler.registry.hierarchy.children_of(
        "component:sdf-research-specialist"
    ) == ()
    assert scheduler.registry.hierarchy.placement_for(
        "component:specialist-love-concept-affect"
    ).parent_component_ref is None
    assert scheduler.registry.hierarchy.placement_for(
        "component:specialist-love-relational-dynamics"
    ).parent_component_ref is None
    assert scheduler.registry.hierarchy.placement_for(
        "component:specialist-sdf-e5"
    ).parent_component_ref is None


def _build_scheduler(**kwargs: Any) -> Scheduler:
    return build_autonomous_scheduler(
        application_configuration=load_application_configuration(),
        **kwargs,
    )


async def _wait_for_components_running(scheduler: Scheduler) -> None:
    """Wait until every registered component has attached its cellular inbox."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + 10.0
    while loop.time() < deadline:
        states = {
            name: proxy.state.name
            for name, proxy in scheduler.registry.all().items()
        }
        failed = {
            name: proxy.last_error
            for name, proxy in scheduler.registry.all().items()
            if proxy.state.name == "ERROR"
        }
        if failed:
            raise AssertionError(f"components failed during startup: {failed}")
        if states and all(state == "RUNNING" for state in states.values()):
            return
        await asyncio.sleep(0.01)
    raise AssertionError(f"components did not become ready: {states}")


@pytest.mark.asyncio
async def test_autonomous_scheduler_starts_without_managed_services_and_stops_cleanly():
    scheduler = _build_scheduler()
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    service_task = asyncio.create_task(service.run(stop_event))
    for _ in range(256):
        if scheduler.running:
            break
        await asyncio.sleep(0)
    assert scheduler.running
    stop_event.set()
    receipt = await asyncio.wait_for(service_task, timeout=2)
    assert receipt.scheduler_started and receipt.scheduler_stopped
    assert receipt.scheduler_task_joined and not receipt.running_after
    assert not receipt.managed_services_required
    assert not receipt.service_runtime_started
    assert scheduler.dispatcher is not None and scheduler.event_bus is not None
    assert scheduler.context_interval == 1.0
    route_handler = scheduler._scheduler_route_request_handler._delegate.route_request_handler
    assert str(route_handler.keywords["controlfs_root"]) == (
        load_application_configuration().paths["controlfs_root"]
    )
    laboratory = scheduler.registry.all()["component:laboratory-mathematics"]._real
    assert laboratory.config_path == (
        load_application_configuration().config_root / "components.ini"
    )
    assert isinstance(
        scheduler._scheduler_route_request_handler._delegate,
        ControlProxySchedulerRouteRequestHandler,
    )
    assert receipt.boundaries["git_exchange_artifact_watcher_owned"] is False


def test_controlfs_relative_path_is_anchored_to_repository_root(
    tmp_path,
) -> None:
    application_configuration = load_application_configuration()
    repository_root = tmp_path / "repository"
    paths = dict(application_configuration.paths)
    paths["repository_root"] = str(repository_root)
    paths["controlfs_root"] = ".var/state/controlfs"
    relocated_configuration = replace(application_configuration, paths=paths)

    scheduler = build_autonomous_scheduler(
        application_configuration=relocated_configuration,
    )

    route_handler = (
        scheduler._scheduler_route_request_handler._delegate.route_request_handler
    )
    assert route_handler.keywords["controlfs_root"] == (
        repository_root / ".var/state/controlfs"
    ).resolve()


@pytest.mark.asyncio
async def test_autonomous_scheduler_service_rejects_noncanonical_scheduler():
    service = AutonomousSchedulerOpenRcService(scheduler=cast(Scheduler, object()))
    with pytest.raises(TypeError, match="Scheduler canonique"):
        await service.run(asyncio.Event())


@pytest.mark.asyncio
async def test_autonomous_scheduler_registers_hardware_and_ebpf_as_components():
    scheduler = _build_scheduler()
    components = scheduler.registry.all()
    assert list(components).index("component:sdf-research-specialist") < list(
        components
    ).index("component:specialist-love-concept-affect")
    assert set(components) == {
        "component:specialist-love-concept-affect",
        "component:specialist-love-relational-dynamics",
        "component:specialist-sdf-e5",
        "component:sdf-research-specialist",
        "component:llm-access",
        "component:kernel-telemetry",
        "component:linux-hardware-collector",
        "component:laboratory-mechanical-analytical",
        "component:laboratory-physics",
        "component:laboratory-technical-drawing",
        "component:laboratory-mathematics",
        "component:laboratory-rendering-production",
        "component:laboratory-drawing",
        "component:laboratory-video",
        "component:laboratory-schematics",
        "component:laboratory-music",
        "component:laboratory-gare",
    }
    gare_proxy = components["component:laboratory-gare"]
    assert isinstance(gare_proxy._real, GareLaboratoryComponent)
    assert gare_proxy._real.__component_model_spec__.model_ref == (
        "model:missipy.laboratory.gare"
    )
    assert all(type(proxy).__name__ == "ComponentProxy" for proxy in components.values())
    hierarchy = scheduler.registry.hierarchy
    assert {item.component_ref for item in hierarchy.placements} == set(components)
    assert {item.component_ref for item in hierarchy.roots()} == (
        set(components)
        - set()
    )
    assert hierarchy.children_of("component:sdf-research-specialist") == ()
    assert hierarchy.placement_for(
        "component:specialist-love-concept-affect"
    ).parent_component_ref is None
    assert hierarchy.placement_for(
        "component:specialist-love-relational-dynamics"
    ).parent_component_ref is None
    llm_placement = hierarchy.placement_for(
        "component:llm-access"
    )
    assert llm_placement.parent_component_ref is None
    assert llm_placement.component_ref in {
        item.component_ref for item in hierarchy.roots()
    }
    assert not hasattr(scheduler, "hardware_collector")

    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    task = asyncio.create_task(service.run(stop_event))
    try:
        await _wait_for_components_running(scheduler)
        sdf_proxy = scheduler.registry.get("component:sdf-research-specialist")
        assert sdf_proxy is not None
        sdf_context = await sdf_proxy.context()
        assert sdf_context["component"]["status"] == "ready"
        assert sdf_context["component"]["sdf_engine"] == "not_started"
        assert sdf_proxy.portable_specialist_ref == "specialist:sdf"
        assert sdf_context["portable_specialist_descriptor"]["specialist_ref"] == (
            "specialist:sdf"
        )
        assert {
            item["capability"]
            for item in sdf_context["portable_specialist_descriptor"]["capabilities"]
        } == {
            "sdf.intake.validate",
            "sdf.invocation.persist",
            "love.concept_affect",
            "love.relational_dynamics",
            "sdf.semantic_memory.embedding",
            "sdf.semantic_memory.profile_identity",
        }
        assert set(sdf_context["component"]["capabilities"]) == {
            "sdf.intake.validate",
            "sdf.invocation.persist",
            "love.concept_affect",
            "love.relational_dynamics",
            "sdf.semantic_memory.embedding",
            "sdf.semantic_memory.profile_identity",
        }
        assert sdf_context["component"]["executor_component_refs"] == (
            "component:specialist-love-concept-affect",
            "component:specialist-love-relational-dynamics",
        )
        assert sdf_context["component"]["specialist_ref"] == "specialist:sdf"
        assert sdf_context["component"]["llm_access_model_bindings"] == (
            {
                "model_ref": "model:qwen3-1.7b-int4-ov",
                "component_ref": "component:llm-access",
                "qualification": "experimental",
                "production_qualified": False,
            },
        )
        assert sdf_context["component"]["llm_access_clients_bound"] == 1
        assert sdf_context["component"]["e5_client_bound"] is True
        e5_proxy = scheduler.registry.get("component:specialist-sdf-e5")
        assert e5_proxy is not None
        e5_context = await e5_proxy.context()
        assert e5_context["component"]["specialist_ref"] == "specialist:sdf"
        assert e5_context["component"]["runtime_status"] == "not_loaded"
        assert e5_context["component"]["pipeline_loaded"] is False
        laboratory_bindings = sdf_context[
            "portable_specialist_descriptor"
        ]["laboratory_bindings"]
        assert len(laboratory_bindings) == 1
        assert laboratory_bindings[0]["laboratory_ref"] == "laboratory:gare"
        assert laboratory_bindings[0]["specialist_ref"] == "specialist:sdf"
        assert laboratory_bindings[0]["visit_modes"] == ["resident", "visitor"]
        assert laboratory_bindings[0]["required_laboratory_capabilities"] == [
            "specialist.multitask_execution",
        ]
        history = None
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 3.0
        while loop.time() < deadline:
            try:
                payload = await scheduler.request_cell(
                    "component:linux-hardware-collector",
                    {
                        "kind": "hardware.history.request",
                        "limit": 1,
                        "pending_only": True,
                        "order": "newest",
                        "max_bytes": 65_536,
                    },
                    timeout=0.75,
                )
            except TimeoutError:
                await asyncio.sleep(0.01)
                continue
            if payload.get("ok") and payload.get("selected_count", 0):
                history = payload
                break
            await asyncio.sleep(0.01)

        assert history is not None, "hardware collector did not retain a sample"
        assert history["selected_count"] == 1
        samples = history["samples"]
        assert len(samples) == 1
        metric_names = {metric["metric"] for metric in samples[0]["metrics"]}
        assert {"cpu.logical_count", "memory.total"} <= metric_names
        assert history["pending_count"] >= 1
    finally:
        stop_event.set()
        await asyncio.wait_for(task, timeout=3)
    assert not scheduler.running


@pytest.mark.asyncio
async def test_configured_laboratory_answers_through_the_canonical_cell_bus():
    scheduler = _build_scheduler()
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    task = asyncio.create_task(service.run(stop_event))
    try:
        await _wait_for_components_running(scheduler)
        response = await scheduler.request_cell(
            "component:laboratory-mathematics",
            {"kind": "laboratory.context.request"},
            timeout=1.5,
        )
        assert response["ok"] is True
        assert response["context"]["laboratory_ref"] == "laboratory:mathematics"
    finally:
        stop_event.set()
        await asyncio.wait_for(task, timeout=3)



@pytest.mark.asyncio
async def test_git_exchange_is_registered_as_a_scheduler_component(tmp_path):
    from context.git_exchange_component_0289 import GitExchangeComponent

    with pytest.raises(ValueError, match="PostgreSQL authority component"):
        _build_scheduler(
            git_exchange_repository="newicody/projects",
            git_exchange_branch="master",
        )
    scheduler = _build_scheduler(
        postgresql_component=LovePostgreSqlAuthorityComponent(
            lambda: cast(LovePostgreSqlAuthorityBinding, object())
        ),
        git_exchange_repository="newicody/projects",
        git_exchange_branch="master",
        git_exchange_interval_seconds=12.0,
        poubelle_base_revision_ref="context-revision:love-base-test",
        poubelle_project_v2_id="PVT_optional",
        poubelle_project_v2_status_field_id="PVTSSF_status",
        local_process_allowed_caller_component_refs=(
            "component:laboratory-mathematics",
        ),
        component_resource_budgets={
            "component:git-exchange": ComponentResourceBudget(cpu_share=0.5),
            "component:local-process": ComponentResourceBudget(cpu_share=0.25),
        },
        local_process_cgroup_path="/missipy.autodoc/local-process",
        local_process_cgroup_mount_point=tmp_path,
    )
    poubelle = scheduler.registry.get("component:poubelle")
    assert poubelle is not None
    assert type(poubelle).__name__ == "ComponentProxy"
    assert poubelle.name == "component:poubelle"
    assert scheduler.registry.hierarchy.placement_for(
        "component:poubelle"
    ).parent_component_ref is None
    sdf = scheduler.registry.get("component:sdf-research-specialist")
    assert sdf is not None
    assert type(sdf).__name__ == "ComponentProxy"
    assert sdf.name != poubelle.name

    poubelle_context = await poubelle.context()
    assert poubelle_context["component"]["component_ref"] == "component:poubelle"
    assert poubelle_context["component"]["project_v2_association"]["project_id"] == (
        "PVT_optional"
    )
    assert poubelle_context["component"]["project_v2_association"]["controls_research_admission"] is False

    proxy = scheduler.registry.get("component:git-exchange")
    assert proxy is not None
    assert type(proxy).__name__ == "ComponentProxy"
    assert proxy.name == GitExchangeComponent.name
    assert scheduler.registry.hierarchy.placement_for(
        "component:git-exchange"
    ).parent_component_ref is None
    context = await proxy.context()
    assert context["component"]["schema"] == "missipy.git_exchange_component_context.v2"
    assert context["component"]["interval_seconds"] == 12.0
    local_process = scheduler.registry.get("component:local-process")
    assert local_process is not None
    assert type(local_process).__name__ == "ComponentProxy"
    placement = scheduler.registry.hierarchy.placement_for("component:local-process")
    assert placement.parent_component_ref == "component:poubelle"
    assert set(placement.inherited_attributes) == {
        "project_ref", "correlation_ref", "priority", "policy_refs"
    }

    local_process_context = await local_process.context()
    assert set(local_process_context["component"]["allowed_caller_component_refs"]) == {
        "component:poubelle",
        "component:git-exchange",
        "component:laboratory-mathematics",
    }
    assert (
        local_process_context["component"]["cgroup_path"]
        == "/missipy.autodoc/local-process"
    )
    assert local_process_context["component"]["cgroup_placement_configured"] is True
    assert local_process_context["component"]["cgroup_placement_verified"] is False
    effective_budget = scheduler.effective_component_resource_budget(
        "component:local-process"
    )
    assert effective_budget.cpu_share == pytest.approx(0.25)



@pytest.mark.asyncio
async def test_scheduler_resolves_live_gare_specialist_capabilities_through_sdf():
    from context.laboratory_framework_contract_0273 import (
        LABORATORY_VISIT_RESULT_SCHEMA,
    )
    from context.love_study_contracts_0287 import (
        LOVE_RELATIONAL_DYNAMICS_ANALYSIS_CONTRACT_REF,
        LOVE_STUDIES_LABORATORY_REF,
        LOVE_STUDY_REQUEST_CONTRACT_REF,
    )
    from contracts.sdf_intake_invocation_0301 import (
        SDF_INTAKE_INVOCATION_RESULT_SCHEMA,
        SDF_INTAKE_INVOCATION_SCHEMA,
    )

    scheduler = _build_scheduler()
    service = AutonomousSchedulerOpenRcService(scheduler)
    stop_event = asyncio.Event()
    service_task = asyncio.create_task(service.run(stop_event))
    try:
        await _wait_for_components_running(scheduler)
        concept_component_ref = await scheduler.resolve_live_specialist_component(
            specialist_ref="specialist:sdf",
            capability="love.concept_analysis",
            input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
            output_contract_ref=f"contract:{LABORATORY_VISIT_RESULT_SCHEMA}",
            laboratory_ref=LOVE_STUDIES_LABORATORY_REF,
        )
        assert concept_component_ref == "component:specialist-love-concept-affect"

        concept_group_component_ref = await scheduler.resolve_live_specialist_component(
            specialist_ref="specialist:sdf",
            capability="love.concept_affect",
            input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
            output_contract_ref=f"contract:{LABORATORY_VISIT_RESULT_SCHEMA}",
            laboratory_ref=LOVE_STUDIES_LABORATORY_REF,
        )
        assert concept_group_component_ref == concept_component_ref

        relational_component_ref = await scheduler.resolve_live_specialist_component(
            specialist_ref="specialist:sdf",
            capability="love.source_analysis_validation",
            input_contract_ref=LOVE_RELATIONAL_DYNAMICS_ANALYSIS_CONTRACT_REF,
            output_contract_ref=f"contract:{LABORATORY_VISIT_RESULT_SCHEMA}",
            laboratory_ref=LOVE_STUDIES_LABORATORY_REF,
        )
        assert relational_component_ref == "component:specialist-love-relational-dynamics"

        with pytest.raises(
            LiveSpecialistComponentResolutionError,
            match="does not declare exactly one matching capability",
        ):
            await scheduler.resolve_live_specialist_component(
                specialist_ref="specialist:sdf",
                capability="love.concept_analysis",
                input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
                output_contract_ref=f"contract:{SDF_INTAKE_INVOCATION_RESULT_SCHEMA}",
                laboratory_ref=LOVE_STUDIES_LABORATORY_REF,
            )

        with pytest.raises(
            LiveSpecialistComponentResolutionError,
            match="does not match the capability executor",
        ):
            await scheduler.resolve_live_specialist_component(
                specialist_ref="specialist:sdf",
                capability="love.concept_analysis",
                input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
                output_contract_ref=f"contract:{LABORATORY_VISIT_RESULT_SCHEMA}",
                laboratory_ref="laboratory:physics",
            )

        sdf_component_ref = await scheduler.resolve_live_specialist_component(
            specialist_ref="specialist:sdf",
            capability="sdf.intake.validate",
            input_contract_ref=f"contract:{SDF_INTAKE_INVOCATION_SCHEMA}",
            output_contract_ref=f"contract:{SDF_INTAKE_INVOCATION_RESULT_SCHEMA}",
        )
        assert sdf_component_ref == "component:sdf-research-specialist"

        concept_proxy = scheduler.registry.get(concept_component_ref)
        concept_context = await concept_proxy.context()
        assert concept_context["proxy_state"] == "RUNNING"
        assert concept_context["component"]["component_ref"] == concept_component_ref
        assert "capability_owner_ref" not in concept_context["component"]
        assert set(concept_context["component"]["capabilities"]) == {
            "love.evidence_extraction",
            "love.concept_analysis",
            "love.affect_mapping",
            "analysis.local_synthesis",
        }
        assert "specialist_ref" not in concept_context["component"]

        relational_proxy = scheduler.registry.get(relational_component_ref)
        relational_context = await relational_proxy.context()
        assert relational_context["proxy_state"] == "RUNNING"
        assert relational_context["component"]["component_ref"] == relational_component_ref
        assert "capability_owner_ref" not in relational_context["component"]
        assert set(relational_context["component"]["capabilities"]) == {
            "love.relational_dynamics",
            "love.source_analysis_validation",
        }
        assert "specialist_ref" not in relational_context["component"]

        await concept_proxy.stop()
        with pytest.raises(
            LiveSpecialistComponentResolutionError,
            match="no running capability executor confirmed",
        ):
            await scheduler.resolve_live_specialist_component(
                specialist_ref="specialist:sdf",
                capability="love.concept_analysis",
                input_contract_ref=LOVE_STUDY_REQUEST_CONTRACT_REF,
                output_contract_ref=f"contract:{LABORATORY_VISIT_RESULT_SCHEMA}",
                laboratory_ref=LOVE_STUDIES_LABORATORY_REF,
            )
    finally:
        stop_event.set()
        await asyncio.wait_for(service_task, timeout=3)


def test_gare_composes_dedicated_sdf_e5_as_an_independent_peer():
    from context.specialist_e5_component import (
        SPECIALIST_E5_EMBED_REQUEST_CONTRACT_REF,
        SPECIALIST_E5_EMBED_RESULT_CONTRACT_REF,
        SPECIALIST_E5_RUNTIME_IDENTITY_REQUEST_CONTRACT_REF,
        SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_CONTRACT_REF,
        SpecialistE5Runtime,
        build_configured_specialist_e5_component,
    )

    application_configuration = load_application_configuration()
    e5_component = build_configured_specialist_e5_component(
        application_configuration,
        specialist_key="sdf",
        runtime_factory=lambda: cast(SpecialistE5Runtime, object()),
    )
    specialist_settings = application_configuration.components["specialists"]["sdf"]
    descriptors = build_specialist_gare_descriptors(
        include_e5=True,
        e5_component_ref=e5_component.name,
        laboratory_ref=str(specialist_settings["laboratory_ref"]),
    )
    sdf = descriptors["component:sdf-research-specialist"]
    embedding_capability = next(
        item for item in sdf.capabilities
        if item.capability == "sdf.semantic_memory.embedding"
    )
    assert embedding_capability.accepted_input_contract_refs == (
        SPECIALIST_E5_EMBED_REQUEST_CONTRACT_REF,
    )
    assert embedding_capability.produced_output_contract_refs == (
        SPECIALIST_E5_EMBED_RESULT_CONTRACT_REF,
    )
    assert dict(embedding_capability.metadata)["executor_component_ref"] == (
        "component:specialist-sdf-e5"
    )
    identity_capability = next(
        item for item in sdf.capabilities
        if item.capability == "sdf.semantic_memory.profile_identity"
    )
    assert identity_capability.accepted_input_contract_refs == (
        SPECIALIST_E5_RUNTIME_IDENTITY_REQUEST_CONTRACT_REF,
    )
    assert identity_capability.produced_output_contract_refs == (
        SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_CONTRACT_REF,
    )
    assert dict(identity_capability.metadata)["executor_component_ref"] == (
        "component:specialist-sdf-e5"
    )

    gare = build_specialist_gare(
        descriptors=descriptors,
        e5_component=e5_component,
    )
    registered = gare.registered_components()
    assert tuple(component.name for component, _ in registered) == (
        "component:sdf-research-specialist",
        "component:specialist-love-concept-affect",
        "component:specialist-love-relational-dynamics",
        "component:specialist-sdf-e5",
    )
    assert tuple(parent for _, parent in registered) == (None, None, None, None)
    assert gare.specialists[0]._e5_component_ref == e5_component.name
    assert gare.specialists[0]._executor_component_refs == (
        "component:specialist-love-concept-affect",
        "component:specialist-love-relational-dynamics",
    )
