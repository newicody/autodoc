from pathlib import Path
    git_exchange = (ROOT / "src/context/git_exchange_server_plan_project_cellular_intake_0289.py").read_text(encoding="utf-8")
    sdf = (ROOT / "src/context/sdf_research_specialist_component_0301.py").read_text(encoding="utf-8")
    assert '"authoritative_issue": authoritative_issue_payload' in git_exchange
    assert 'payload.get("authoritative_issue")' in sdf
    assert "intake.subject_text != issue_body" in sdf

ROOT = Path(__file__).resolve().parents[2]
RULE = (
    ROOT
    / "doc/history/code-rules/0300_sdf_preadmission_scheduler_graph_handoff_rule.md"
)
INTAKE = ROOT / "src/context/git_exchange_server_plan_project_cellular_intake_0289.py"
INVOCATION = ROOT / "src/context/sdf_intake_invocation_persistence_0301.py"
SDF_COMPONENT = ROOT / "src/context/sdf_research_specialist_component_0301.py"
BLUEPRINT = ROOT / "src/context/sdf_research_laboratory_blueprint.py"
SDF_CONTRACT = ROOT / "src/contracts/sdf_intake_invocation_0301.py"
SDF_IDENTITY = ROOT / "src/contracts/sdf_specialist_recovery.py"
SDF_IDENTITY_CODEC = ROOT / "src/contracts/sdf_specialist_recovery_codec.py"
SDF = ROOT / "src/experts/sdf_research_specialist.py"
SCHEDULER = ROOT / "src/context/autonomous_scheduler_openrc_service_0289.py"
KERNEL_SCHEDULER = ROOT / "src/kernel/scheduler.py"
GRAPH = ROOT / "src/context/research_specialist_scheduler_graph_0287.py"
CYCLE = ROOT / "src/kernel/scheduler_canonical_continuation.py"
POSTGRESQL_CLIENT = ROOT / "src/context/postgresql_cell_client_0287.py"
POSTGRESQL_COMPONENT = ROOT / "src/context/love_postgresql_authority_component_0287.py"


def test_rule_locks_immediate_sdf_invocation_to_durable_intake() -> None:
    rule = RULE.read_text(encoding="utf-8")
    intake = INTAKE.read_text(encoding="utf-8")
    scheduler = SCHEDULER.read_text(encoding="utf-8")
    component = SDF_COMPONENT.read_text(encoding="utf-8")
    contract = SDF_CONTRACT.read_text(encoding="utf-8")

    assert "Aucun `run_tick()`" in rule
    assert "accept_orientation()" in rule
    orientation_intake = intake[intake.index("async def accept_orientation("):]
    assert "run_tick()" not in orientation_intake
    assert "await persist_sdf_intake_invocation_cellular(" in orientation_intake
    assert "await self.cell_access.request_cell(" in orientation_intake
    assert "await self.receiver(" in orientation_intake
    assert (
        orientation_intake.index("await persist_sdf_intake_invocation_cellular(")
        < orientation_intake.index("await self.cell_access.request_cell(")
        < orientation_intake.index("await self.receiver(")
    )
    assert "def build_specialist_gare(" in scheduler
    assert (
        "SDFResearchSpecialistComponent(llm_access_bindings=llm_access_bindings)"
        in scheduler
    )
    assert "def registered_components(" in scheduler
    assert 'owned_components = getattr(specialist, "owned_components", ())' in scheduler
    assert "for component, parent_ref in ((specialist, None), *owned_entries)" in scheduler
    assert "specialist_gare = build_specialist_gare(" in scheduler
    assert "specialist_component_entries = specialist_gare.registered_components()" in scheduler
    assert "specialist_components = tuple(" in scheduler
    assert "        *specialist_components," in scheduler
    assert "specialist_component_parents = {" in scheduler
    assert "proxy = ComponentProxy(component, scheduler)" in scheduler
    assert "parent_component_ref=specialist_component_parents.get(proxy.name)" in scheduler
    assert "components: list[Component]" in scheduler
    assert "build_specialist_gare()" in rule
    assert "SpecialistGare.registered_components()" in rule
    assert "SDF_RESEARCH_SPECIALIST_COMPONENT_REF" in component
    assert '"component:sdf-research-specialist"' in contract
    assert "sdf_gateway_not_composed" in component
    assert "analysis_started" in component
    assert "scheduler_admission_granted" in component
    assert "READY n'est pas ADMITTED" in rule


def test_rule_requires_human_authority_and_immutable_cellular_invocation() -> None:
    rule = RULE.read_text(encoding="utf-8")
    intake = INTAKE.read_text(encoding="utf-8")
    invocation = INVOCATION.read_text(encoding="utf-8")
    contract = SDF_CONTRACT.read_text(encoding="utf-8")
    component = SDF_COMPONENT.read_text(encoding="utf-8")

    for token in (
        "SDFIntakeInvocationRequest",
        "intake_revision_ref",
        "authoritative_request_ref",
        "authoritative_request_digest",
        "source_proposal_ref",
        "invocation_ref",
        "context.object",
        "context.revision",
        "CELL_MESSAGE",
        "DataHandle",
        "memfd",
        "hint-only",
        "sdf_gateway_not_composed",
    ):
        assert token in rule
    for token in (
        "persist_sdf_intake_invocation_cellular",
        "load_sdf_intake_invocation_cellular",
        "persist_sdf_intake_invocation_status_cellular",
        "context.revision.bundle.read",
        "readback mismatch",
        "immutable",
    ):
        assert token in invocation
    assert "SDF_INTAKE_INVOCATION_COMMAND_SCHEMA" in contract
    assert "authoritative_request_ref" in intake
    assert "actual_digest" in component
    assert "usable_as_authority" in component
    assert "orientation_used_as_hint_only" in component
    assert "async def analyze(" in SDF.read_text(encoding="utf-8")


def test_rule_uses_intake_run_identity_and_existing_sdf_checkpoints() -> None:
    rule = RULE.read_text(encoding="utf-8")
    identity = SDF_IDENTITY.read_text(encoding="utf-8")
    codec = SDF_IDENTITY_CODEC.read_text(encoding="utf-8")
    engine = SDF.read_text(encoding="utf-8")
    client = POSTGRESQL_CLIENT.read_text(encoding="utf-8")

    for token in (
        "SDFIntakeRunIdentity",
        "build_sdf_intake_run_identity",
        "intake_revision_ref",
        "authoritative_request_ref",
    ):
        assert token in identity
    assert "SDFIntakeRunIdentity" in codec
    assert "SDFIntakeRunIdentity" in engine
    assert "checkpoint.run_identity.evidence_refs" in client
    assert "get_latest_sdf_checkpoint()" in rule
    assert "put_sdf_checkpoint()" in rule
    assert "aucune connexion, table, queue, worker SQL ou store" in rule


def test_sdf_owns_research_laboratory_construction_not_gare() -> None:
    rule = RULE.read_text(encoding="utf-8")
    component_model = (
        ROOT / "doc/architecture/COMPONENT_LABORATORY_SPECIALIST_MODEL.md"
    ).read_text(encoding="utf-8")
    semantic_memory = (
        ROOT / "doc/architecture/SPECIALIST_SEMANTIC_MEMORY.md"
    ).read_text(encoding="utf-8")
    assert "SDFResearchGateway" in rule
    assert "pas à la Gare" in rule
    assert "ResearchSpecialistPlanBinding" in rule
    assert "execution_backend=not_configured" in rule
    assert "SDFResearchGateway" in component_model
    assert "composant standard dédié à chaque spécialiste" in component_model
    assert "composant de service global partagé" in component_model
    assert "composant E5 standard dédié" in semantic_memory


def test_pareto_selection_and_graph_projection_fail_closed_before_admission() -> None:
    rule = RULE.read_text(encoding="utf-8")
    graph = GRAPH.read_text(encoding="utf-8")
    cycle = CYCLE.read_text(encoding="utf-8")

    for token in (
        "require_unique_sdf_pareto_candidate()",
        "project_specialist_plans_to_scheduler_graph()",
        "register_research_specialist_scheduler_graph()",
        "SchedulerHandlerCatalog",
        "put_initial_graph()",
        "handler_admission.enabled=false",
        "ne pas créer de graphe",
        "READY n'est pas ADMITTED",
        "cycle.run()",
    ):
        assert token in rule
    assert "def require_unique_sdf_pareto_candidate(" in graph
    assert "def project_specialist_plans_to_scheduler_graph(" in graph
    assert "async def register_research_specialist_scheduler_graph(" in graph
    assert "load_snapshot" in cycle
    assert "put_initial_graph" not in cycle

    client = POSTGRESQL_CLIENT.read_text(encoding="utf-8")
    component = POSTGRESQL_COMPONENT.read_text(encoding="utf-8")
    assert "async def put_initial_graph(" in client
    assert "PostgreSqlCellClient.put_initial_graph()" in rule
    for token in (
        "scheduler.continuation.graph.initial.put",
        "missipy.scheduler.continuation_graph_initial_put.v1",
    ):
        assert token in client
        assert token in rule
    for token in (
        'if operation == "scheduler.continuation.graph.initial.put":',
        "missipy.scheduler.continuation_graph_initial_put.v1",
        'register = getattr(continuation_store, "put_initial_graph", None)',
        "if not callable(register):",
        "snapshot = register(",
        "encode_scheduler_snapshot(snapshot)",
    ):
        assert token in component
    assert "DbApiGitHubResearchLovePostgreSqlContinuationStore" in rule
    assert "ne doit pas être appelé directement" in rule


def test_sdf_blueprints_use_live_owned_executor_context_and_fail_closed() -> None:
    rule = RULE.read_text(encoding="utf-8")
    component = SDF_COMPONENT.read_text(encoding="utf-8")
    blueprint = BLUEPRINT.read_text(encoding="utf-8")

    for token in (
        "discover_owned_executor_catalog()",
        "component.context.request",
        "SDFOwnedExecutorCatalogSnapshot",
        "SDFResearchLaboratoryBlueprintSnapshot",
        "task_type_ref",
        "capability_ref",
        "HandlerCatalog",
        "`ResearchSpecialistPlanBinding`",
        "scheduler_resource_profile_not_resolved",
    ):
        assert token in rule
    for token in (
        "async def discover_owned_executor_catalog(",
        '{"kind": "component.context.request"}',
        "build_sdf_owned_executor_catalog_snapshot(",
        "build_sdf_research_laboratory_blueprint_snapshot(",
        "self._last_laboratory_blueprints = blueprints",
    ):
        assert token in component
    for token in (
        "class SDFOwnedExecutorContext",
        "proxy_state != \"RUNNING\"",
        "capability_owner_ref",
        "executor_inventory_complete",
        "task.capability in entry.capabilities",
        "task.capability in aliases",
        "scheduler_handler_catalog_mapping_unresolved",
        "scheduler_resource_profile_not_resolved",
        "plan_spans_multiple_laboratories_and_requires_explicit_split",
        '"execution_eligibility": "not_proven"',
        '"scheduler_binding_created": False',
        '"scheduler_graph_created": False',
        '"scheduler_admission_performed": False',
    ):
        assert token in blueprint
    assert "ResearchSpecialistPlanBinding" not in blueprint
    assert "project_specialist_plans_to_scheduler_graph" not in blueprint



def test_sdf_handler_resolution_uses_full_key_and_requires_real_mapping() -> None:
    rule = RULE.read_text(encoding="utf-8")
    graph = GRAPH.read_text(encoding="utf-8")
    openrc = SCHEDULER.read_text(encoding="utf-8")
    kernel = KERNEL_SCHEDULER.read_text(encoding="utf-8")

    for token in (
        "command_type + capability_ref + contract_version",
        "`command_type_by_task_type`",
        "catalog.resolve()",
        "Scheduler.__init__()",
        "build_autonomous_scheduler()",
        "Ils ne sont pas des handlers SDF",
        "handler_admission.enabled=false",
    ):
        assert token in rule
    for token in (
        "command_type_by_task_type: Mapping[str, type[object]]",
        "catalog.resolve(",
        "missing Scheduler command type",
        "missing Scheduler contract version",
        "contract_version_by_task_type: Mapping[str, int]",
    ):
        assert token in graph
    assert "contract_versions.get(" not in graph
    assert "SchedulerHandlerCatalog(HANDLER_TYPES)" in openrc
    assert "handler_catalog=handler_catalog" in openrc
    assert "handler_catalog: SchedulerHandlerCatalog | None = None" in kernel
    assert "def resolve_handler_binding(" in kernel
    assert "return self._handler_catalog.resolve(" in kernel
    assert "ExplicitSchedulerHandlerFactory" not in openrc
    assert "handler_admission.enabled=false" in rule
    scheduler_config = (ROOT / "config/scheduler.ini").read_text(encoding="utf-8")
    assert "enabled = false" in scheduler_config
