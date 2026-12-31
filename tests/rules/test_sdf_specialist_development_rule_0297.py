from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLAN = ROOT / "doc/architecture/SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md"
RULE = ROOT / "doc/history/code-rules/0297_sdf_specialist_development_rule.md"
CODE_RULE = ROOT / "doc/history/code-rules/code_rule.md"
AUDIT = ROOT / "doc/history/architecture/SDF_SPECIALIST_WIRING_AUDIT_0297.md"
ROADMAP = ROOT / "doc/ROADMAP.md"
KERNEL = ROOT / "doc/architecture/KERNEL_AND_SCHEDULER.md"
LABORATORIES = ROOT / "doc/architecture/LABORATORIES_AND_RESEARCH_EXECUTION.md"
CODEC = ROOT / "src/contracts/sdf_specialist_codec.py"
CODEC_TESTS = ROOT / "tests/test_sdf_specialist_codec.py"
EXPERT_CODEC = ROOT / "src/experts/sdf_research_specialist_codec.py"
RECOVERY = ROOT / "src/contracts/sdf_specialist_recovery.py"
RECOVERY_CODEC = ROOT / "src/contracts/sdf_specialist_recovery_codec.py"
POSTGRESQL_CLIENT = ROOT / "src/context/postgresql_cell_client_0287.py"
PERSISTENCE_TESTS = (
    ROOT / "tests/context/test_postgresql_cell_client_sdf_checkpoint_0297.py"
)
LIVE_POSTGRESQL_TESTS = (
    ROOT / "tests/context/test_love_postgresql_live_cell_integration_0287.py"
)
ENGINE_TESTS = ROOT / "tests/test_sdf_research_specialist.py"
SEARCH_PERSISTENCE = (
    ROOT / "src/context/sdf_search_operation_persistence_0308.py"
)
SEARCH_PERSISTENCE_TESTS = (
    ROOT / "tests/context/test_sdf_search_operation_persistence_0308.py"
)


def test_sdf_plan_keeps_scope_and_single_scheduler_authority() -> None:
    plan = PLAN.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    audit = AUDIT.read_text(encoding="utf-8")
    roadmap = ROADMAP.read_text(encoding="utf-8")
    kernel = KERNEL.read_text(encoding="utf-8")
    laboratories = LABORATORIES.read_text(encoding="utf-8")

    for token in (
        "research-scientist:sdf",
        "SDFResearchGateway",
        "build_autonomous_scheduler()",
        "PostgreSqlCellClient",
        "DataHandle",
        "handler_admission.enabled=false",
        "Étape A",
        "Étape G",
        "copilot-orientation.json",
        "Les neuf autres handlers",
        "OpenVINO/E5",
        "execution_backend=not_configured",
        "pré-admission",
        "GitHubResearchSchedulerCommand",
        "SCHEDULER_RESEARCH_PROPOSAL",
        "SpecialistLaboratoryMessageV2",
        "read_revision_bundle()",
        "checkpoint",
        "LLMSpecialistAdapter",
        "FakeLLMExecutor",
        "RealOpenVINORuntime",
        "SchedulerCanonicalBoundedCycle.run()",
        "run_tick()",
        "register_research_specialist_scheduler_graph()",
        "ResearchSpecialistPlanBinding",
        "put_initial_graph()",
        "source_proposal_ref",
        "Pareto",
        "14 étapes Love",
        "laboratory.context.request",
        "component:specialist-love-concept-affect",
        "component:specialist-love-relational-dynamics",
        "load.status=not_connected",
        "SDFConsultation",
        "SpecialistLaboratoryMessageV2",
        "contract-only",
        "specialist_task_plan_from_mapping()",
        "SDFVariantBatch",
        "SDFResearchResult",
        "report_ref",
        "get_latest_sdf_checkpoint",
        "checkpoint_writer",
        "resume_checkpoint",
        "## 15. A8",
        "load_github_research_love_intake_cellular()",
        "build_copilot_source_proposal_ref",
        "orientation_work_package.v1",
        "build_copilot_orientation_source_proposal_ref",
        "acceptation humaine explicite",
        "context.artifact.get",
        "context.revision.bundle.read",
        "ContextRevisionMembership.object_ref",
        "checkpoint",
        "clé contractuelle stable",
    ):
        assert token in plan
    for token in (
        "specialist:sdf",
        "Scheduler B",
        "server-context.json",
        "copilot-orientation.json",
        "PostgreSqlCellClient",
        "handler_admission.enabled=false",
        "pré-admission",
        "GitHubResearchSchedulerCommand",
        "SpecialistLaboratoryMessageV2",
        "dix handlers",
        "checkpoint",
        "LLMSpecialistExecutor",
        "FakeLLMExecutor",
        "RealOpenVINORuntime",
        "SchedulerCanonicalBoundedCycle.run()",
        "run_tick()",
        "register_research_specialist_scheduler_graph()",
        "put_initial_graph()",
        "Pareto",
        "source_proposal_ref",
        "ResearchSpecialistPlanBinding",
        "laboratory.context.request",
        "scheduler_admission_status=admitted",
        "contract-only",
        "SDFConsultation",
        "specialist_task_plan_from_mapping()",
        "SDFVariantBatch",
        "SDFResearchResult",
        "report_ref",
        "context.artifact.put",
        "context.revision.bundle.read",
        "ContextRevisionMembership",
        "clé stable",
        "appel dont l'exécution/réponse est ambiguë",
        "copilot-proposal:",
        "ticket_revision_id",
        "usable_as_hint=true",
        "usable_as_authority=false",
        "context.artifact.get",
        "load_github_research_love_intake_cellular()",
        "supports_artifact_streams=True",
        "client Scheduler-only",
        "89. Le work package corrélé v2",
        "90. `copilot-orientation.json` est une proposition",
        "91. Le work package d'orientation",
        "92. L'Issue source peut recevoir une projection d'activité ProjectV2",
        "acceptation humaine explicite",
    ):
        assert token in rule
    assert "SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md" in roadmap
    assert "SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md" in kernel
    assert "SDF_SPECIALIST_DEVELOPMENT_PLAN_0297.md" in laboratories
    for token in (
        "Gateway de production",
        "load.status=not_connected",
        "SDFResearchGateway",
        "PostgreSqlCellClient",
        "A1 à A6",
        "déjà sélectionnée, déjà admise et réservée",
        "SCHEDULER_RESEARCH_PROPOSAL",
        "context.revision",
        "dix handlers",
        "LLMSpecialistAdapter",
        "FakeLLMExecutor",
        "OpenVINOModelProfile",
        "RealOpenVINORuntime",
        "SchedulerCanonicalBoundedCycle.run()",
        "run_tick()",
        "register_research_specialist_scheduler_graph()",
        "PostgreSqlCellClient",
        "put_initial_graph()",
        "ResearchSpecialistPlanBinding",
        "14 étapes Love",
        "laboratory.context.request",
        "component:specialist-love-concept-affect",
        "component:specialist-love-relational-dynamics",
        "scheduler_admission_status",
        "contract-only",
        "laboratory.capabilities.request",
        "SDFMetricScore",
        "SDFCandidateAssessment",
        "SDFSearchBudget",
        "SDFSearchReport",
        "SDFVariantBatch",
        "SDFResearchResult",
        "specialist_task_plan_from_mapping()",
        "started_at",
        "finished_at",
        "context.object.put/get",
        "context.relation.put/get",
        "context.revision.put/get/list",
        "context.artifact.put/get",
        "context.revision.bundle.read",
        "ContextRevisionMembership.object_ref",
        "objets non référencés",
        "deque de candidats",
        "propose_variants()",
        "## 17. A8",
        "## 18. Correction A8",
        "## 19. Correction de la relecture",
        "## 20. Readback de l'évidence source",
        "## 21. Séparation des espaces d'identifiants Issue",
        "orientation_work_package.v1",
        "build_copilot_orientation_source_proposal_ref()",
        "acceptation humaine explicite",
        "source_proposal_ref",
        "load_github_research_love_intake_cellular()",
        "DataHandle",
    ):
        assert token in audit
    assert "SDF_SPECIALIST_WIRING_AUDIT_0297.md" in plan
    assert "execution_backend=not_configured" in rule
    assert "A4" in plan and "A5" in plan
    assert "Audit A4" in audit and "Audit A5" in audit
    assert "65." in rule
    assert "92." in rule
    assert "93. Pour un `orientation_work_package.v1`" in rule
    assert "94. Le work package d'orientation" in rule
    assert "94. Le work package d'orientation" in rule
    assert "normalize_authoritative_issue_body()" in rule
    assert "request_revision_timestamp" in rule

    codec = CODEC.read_text(encoding="utf-8")
    codec_tests = CODEC_TESTS.read_text(encoding="utf-8")
    for token in (
        "sdf_plan_candidate_to_mapping",
        "sdf_plan_candidate_from_mapping",
        "sdf_metric_score_to_mapping",
        "sdf_metric_score_from_mapping",
        "sdf_candidate_assessment_to_mapping",
        "sdf_consultation_from_mapping",
        "sdf_search_budget_from_mapping",
        "sdf_search_report_from_mapping",
        "specialist_task_plan_from_mapping",
    ):
        assert token in codec
    assert "test_sdf_contract_codecs_round_trip_canonically" in codec_tests
    assert (
        "test_sdf_codecs_reject_wrong_schema_and_boolean_numeric_values"
        in codec_tests
    )


def test_sdf_expert_result_codec_is_versioned_and_round_tripped() -> None:
    expert_codec = EXPERT_CODEC.read_text(encoding="utf-8")
    expert_tests = CODEC_TESTS.read_text(encoding="utf-8")
    for token in (
        "SDF_VARIANT_BATCH_SCHEMA",
        "SDF_RESEARCH_RESULT_SCHEMA",
        "sdf_variant_batch_to_mapping",
        "sdf_variant_batch_from_mapping",
        "sdf_research_result_to_mapping",
        "sdf_research_result_from_mapping",
        "ResearchScientistStatus",
    ):
        assert token in expert_codec
    assert "test_sdf_variant_batch_and_research_result_round_trip" in expert_tests
    assert (
        "test_sdf_result_codecs_reject_unknown_schema_and_noncanonical_scientist"
        in expert_tests
    )


def test_sdf_recovery_identity_receipts_and_checkpoints_are_versioned() -> None:
    recovery = RECOVERY.read_text(encoding="utf-8")
    recovery_codec = RECOVERY_CODEC.read_text(encoding="utf-8")
    codec_tests = CODEC_TESTS.read_text(encoding="utf-8")
    engine_tests = ENGINE_TESTS.read_text(encoding="utf-8")
    plan = PLAN.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    audit = AUDIT.read_text(encoding="utf-8")
    roadmap = ROADMAP.read_text(encoding="utf-8")

    for token in (
        "SDFRunIdentity",
        "scheduler_command_ref",
        "work_package_ref",
        "source_proposal_ref",
        "provenance_root_digest",
        "build_sdf_run_identity",
        "SDFCellOperationReceipt",
        "build_sdf_cell_operation_idempotency_key",
        "prepared",
        "ambiguous",
        "acknowledged",
        "SDFSearchCheckpoint",
        "frontier_candidate_refs",
        "previous_revision_ref",
        "budget_digest",
        "requires_cell_receipt_reconciliation",
    ):
        assert token in recovery
    for token in (
        "sdf_canonical_json_bytes",
        "sdf_canonical_mapping_digest",
        "sdf_run_identity_to_mapping",
        "sdf_cell_operation_receipt_to_mapping",
        "sdf_search_checkpoint_to_mapping",
        "sdf_search_checkpoint_from_mapping",
    ):
        assert token in recovery_codec
    for token in (
        "test_sdf_run_identity_is_stable_and_bound_to_reloaded_provenance",
        "test_sdf_cell_idempotency_key_is_recipient_scoped_and_reversible",
        "test_sdf_checkpoint_round_trip_preserves_frontier_order_and_usage",
        "test_sdf_ambiguous_cell_operation_blocks_automatic_resume",
        "test_sdf_checkpoint_rejects_mismatched_budget_and_noncanonical_fields",
        "test_sdf_canonical_json_digest_rejects_non_finite_numbers",
    ):
        assert token in codec_tests
    assert "budget_stopped" in codec_tests
    for token in (
        "test_sdf_search_consults_and_returns_pareto_frontier",
        "test_sdf_checkpoint_writer_must_confirm_readback_before_cell_calls",
        "test_sdf_final_checkpoint_is_identical_after_uncommitted_object",
        "test_sdf_budget_final_checkpoint_replay_does_not_consume_pending_frontier",
        "test_sdf_resume_reconciles_committed_cell_receipt_after_lost_reply",
        "test_sdf_resume_rejects_receipt_digest_that_does_not_match_saved_result",
        "test_sdf_finished_resume_returns_same_report_without_cell_calls",
    ):
        assert token in engine_tests
    for token in (
        "SDFRunIdentity",
        "SDFGatewayOperationReceipt",
        "SDFSearchCheckpoint",
        "run_ref",
        "ambiguous",
        "checkpoint_ref",
        "readback",
        "put_sdf_checkpoint",
        "get_sdf_checkpoint",
        "get_latest_sdf_checkpoint",
        "checkpoint_writer",
        "resume_checkpoint",
    ):
        assert token in plan
    for token in (
        "source_proposal_ref",
        "Une clé d'idempotence d'opération",
        "checkpoint complet",
        "collision immuable",
        "reçu",
        "put_sdf_checkpoint",
        "get_sdf_checkpoint",
    ):
        assert token in rule
    for token in (
        "Audit A5",
        "Première livraison A6",
        "put_sdf_checkpoint",
        "get_sdf_checkpoint",
        "SDFRunIdentity",
        "SDFGatewayOperationReceipt",
        "SDFSearchCheckpoint",
        "requires_gateway_receipt_reconciliation",
        "n'écrit aucun objet/révision/artefact",
    ):
        assert token in audit
    assert "front en mémoire" in roadmap
    assert "put_sdf_checkpoint" in roadmap
    assert "## 14. A7" in plan
    assert "## 16. A7" in audit
    assert "88." in rule
    assert "A8" in roadmap


def test_sdf_source_proposal_and_intake_readback_use_existing_cell_authority() -> None:
    work_package = (
        ROOT / "src/context/correlated_research_work_package_0287.py"
    ).read_text(encoding="utf-8")
    intake = (
        ROOT / "src/context/github_research_love_intake_persistence_0287.py"
    ).read_text(encoding="utf-8")
    work_package_tests = (
        ROOT / "tests/context/test_correlated_research_work_package_0287.py"
    ).read_text(encoding="utf-8")
    intake_tests = (
        ROOT / "tests/context/test_github_research_love_intake_persistence_0287.py"
    ).read_text(encoding="utf-8")
    live_postgresql_tests = LIVE_POSTGRESQL_TESTS.read_text(encoding="utf-8")
    postgresql_client = POSTGRESQL_CLIENT.read_text(encoding="utf-8")

    for token in (
        "WORK_PACKAGE_SCHEMA =",
        "build_copilot_source_proposal_ref",
        "verified_copilot_source_proposal_ref_from_work_package",
        "copilot-proposal:",
        "request_is_authority",
        "advisory_is_authority",
        "ticket_revision_id",
        "usable_as_hint",
        "usable_as_authority",
    ):
        assert token in work_package
    for token in (
        "INTAKE_SCHEMA =",
        "source_proposal_ref",
        "load_github_research_love_intake_cellular",
        "GitHubResearchLoveIntakeSnapshot",
        "context.revision.bundle.read",
        "context.artifact.get",
        "ContextRevisionMembership",
        "DataHandle.from_mapping",
        "iter_artifact_chunks",
        "release_artifact",
        "supports_artifact_streams",
        'request = work_package.get("authoritative_request")',
        'authoritative_body = _required_text(request, "body")',
        'body = study.get("subject_text")',
        "authoritative_body_sha256",
        "SDF intake requires a verified Copilot source proposal",
        "component-scoped PostgreSQL memfd access",
    ):
        assert token in intake
    assert "supports_artifact_streams" in postgresql_client
    assert "test_source_proposal_ref_binds_exact_request_and_advisory_digests" in work_package_tests
    assert "test_work_package_rejects_tampered_source_proposal_reference" in work_package_tests
    assert "test_bundle_rejects_work_package_without_verified_source_proposal" in intake_tests
    assert "test_cellular_loader_rehydrates_verified_proposal_and_subject_from_sql" in intake_tests
    assert "test_bundle_rejects_subject_text_different_from_authoritative_issue_body" in intake_tests
    assert "test_cellular_loader_rejects_tampered_authoritative_body_digest" in intake_tests
    assert "test_cellular_loader_rejects_tampered_source_proposal_identity" in intake_tests
    assert "test_cellular_loader_rejects_scheduler_scoped_client_before_sql_read" in intake_tests
    assert (
        "test_live_sdf_intake_provenance_and_subject_readback_via_openrc_scheduler_b"
        in live_postgresql_tests
    )


def test_sdf_checkpoint_persistence_uses_existing_postgresql_cell_authority() -> None:
    client = POSTGRESQL_CLIENT.read_text(encoding="utf-8")
    persistence_tests = PERSISTENCE_TESTS.read_text(encoding="utf-8")
    for token in (
        "put_sdf_checkpoint",
        "get_sdf_checkpoint",
        "context.object.put",
        "context.revision.put",
        "context.revision.get",
        "context.revision.bundle.read",
        "context.revision.list",
        "get_latest_sdf_checkpoint",
        "sdf_search_checkpoint_from_mapping",
        "sdf_canonical_mapping_digest",
    ):
        assert token in client
    for token in (
        "test_sdf_checkpoint_persists_reads_back_and_replays_idempotently",
        "test_sdf_checkpoint_read_rejects_tampered_sql_object_body",
        "test_sdf_latest_checkpoint_loads_highest_contiguous_sequence",
        "test_sdf_latest_checkpoint_rejects_a_missing_sequence",
        "context.revision.get",
        "idempotent_readback",
    ):
        assert token in persistence_tests
    assert "put_sdf_checkpoint" in PLAN.read_text(encoding="utf-8")
    assert "put_sdf_checkpoint" in ROADMAP.read_text(encoding="utf-8")
    assert "put_sdf_checkpoint" in AUDIT.read_text(encoding="utf-8")

def test_sdf_go_scope_reuses_machine_state_and_defers_lab_runtime() -> None:
    plan = PLAN.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    audit = AUDIT.read_text(encoding="utf-8")
    roadmap = ROADMAP.read_text(encoding="utf-8")
    laboratories = LABORATORIES.read_text(encoding="utf-8")
    code_rule = (ROOT / "doc/history/code-rules/code_rule.md").read_text(
        encoding="utf-8"
    )
    server_processor = (
        ROOT / "src/context/git_exchange_server_processor.py"
    ).read_text(encoding="utf-8")
    hardware = (
        ROOT / "src/observability/linux_hardware_collector.py"
    ).read_text(encoding="utf-8")
    kernel_telemetry = (
        ROOT / "src/observability/kernel_telemetry.py"
    ).read_text(encoding="utf-8")

    for document in (plan, rule, audit, roadmap, code_rule):
        for token in (
            "Relay",
            "Kiosk",
            "Metro Opera",
            "Bibliothèque",
            "paramètres appris",
            "pré-admission",
        ):
            assert token in document

    for token in (
        "GitExchangeServerProcessor",
        "ServerComponentStateSnapshot",
        "CONTEXT_REQUEST",
        "registered_components",
    ):
        assert token in server_processor
    assert "class LinuxHardwareCollector" in hardware
    assert "class KernelTelemetry" in kernel_telemetry
    assert "aucun nouveau composant" in audit.casefold()
    assert "phase ultérieure" in laboratories.casefold()
    assert "développer la proposition" in plan.casefold()
    assert "ne crée pas le graphe scheduler exécutable" in rule.casefold()


def test_sdf_initial_llm_path_uses_durable_cellular_result_contract() -> None:
    component = (
        ROOT / "src/context/sdf_research_specialist_component_0301.py"
    ).read_text(encoding="utf-8")
    llm_component = (
        ROOT / "src/context/llm_access_component_0302.py"
    ).read_text(encoding="utf-8")
    persistence = (
        ROOT / "src/context/sdf_intake_invocation_persistence_0301.py"
    ).read_text(encoding="utf-8")
    models = (ROOT / "config/language_models.ini").read_text(encoding="utf-8")
    audit = (
        ROOT / "doc/history/architecture/SDF_INITIAL_LLM_ANALYSIS_READINESS_0304.md"
    ).read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    intake_handler = component.split(
        "async def on_cell_message", maxsplit=1
    )[1]
    assert "_run_initial_analysis(" in intake_handler
    assert "generate_with_llm(" in component
    assert "persist_sdf_initial_analysis_intent_cellular" in component
    assert "persist_sdf_initial_analysis_result_cellular" in component
    assert "timeout: float" in component
    assert "allow_experimental: bool = False" in component
    assert "timeout=timeout" in llm_component
    assert "persist_sdf_intake_invocation_status_cellular" in persistence
    assert "qualification = experimental" in models
    assert "model_revision = local-installation-unpinned" in models
    assert "116." in rule
    for token in (
        "ne l'appelle pas encore",
        "reçu durable",
        "budget d'appels",
        "readback exact",
        "résultat ambigu",
    ):
        assert token in audit



def test_sdf_equipment_and_library_remain_independent_components() -> None:
    code_rule = CODE_RULE.read_text(encoding="utf-8")

    assert (
        "Relay, Kiosk et Metro Opera sont trois composants standard indépendants"
        in code_rule
    )
    assert "Le SDF ne les instancie ni ne les possède" in code_rule
    assert (
        "Bibliothèque est un composant standard autonome, indépendant et extérieur aux laboratoires"
        in code_rule
    )
    assert "Metro Opera est un composant possédé par le SDF" not in code_rule
    assert "propre à un laboratoire qui en a besoin" not in code_rule
    assert "GitExchangeServerProcessor" in code_rule
    assert "KernelTelemetry" in code_rule


def test_sdf_gateway_port_is_superseded_by_the_standard_component_model() -> None:
    rule = RULE.read_text(encoding="utf-8")
    component = (ROOT / "src/context/sdf_research_specialist_component_0301.py").read_text(
        encoding="utf-8"
    )
    expert = (ROOT / "src/experts/sdf_research_specialist.py").read_text(
        encoding="utf-8"
    )
    assert "117." in rule
    assert "5. Le SDF est un composant standard MissiPy." in rule
    assert "101. Le composant SDF ne possède aucun Gateway" in rule
    assert "aucun protocole ou port Gateway propre au SDF" in rule
    assert "sdf_gateway_not_composed" not in rule
    assert "ComponentCellAccess" in rule
    assert "SDFResearchGateway" not in component
    assert "SDFResearchGateway" not in expert
    assert "class SDFResearchSpecialist" in expert
    assert "recipient_ref: SDFRecipientResolver" in expert
    assert '"research_analysis": self._initial_analysis_status' in component
    assert "_run_initial_analysis(" in component
    assert "generate_with_llm(" in component

def test_poubelle_is_an_independent_intake_peer_and_owns_github_operations() -> None:
    code_rule = CODE_RULE.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    scheduler = (
        ROOT / "src/context/autonomous_scheduler_openrc_service_0289.py"
    ).read_text(encoding="utf-8")
    git_exchange = (
        ROOT / "src/context/git_exchange_component_0289.py"
    ).read_text(encoding="utf-8")
    poubelle = (
        ROOT / "src/context/poubelle_component_0308.py"
    ).read_text(encoding="utf-8")
    processor = (
        ROOT / "src/context/poubelle_intake_processor_0308.py"
    ).read_text(encoding="utf-8")

    assert "Poubelle" in code_rule
    assert "GitExchange → SDF → Poubelle" in code_rule
    assert "## 118. Poubelle" in rule
    assert "GitExchange → SDF → Poubelle" in rule
    assert "class PoubelleComponent(Component)" in poubelle
    assert 'name = POUBELLE_COMPONENT_REF' in poubelle
    assert "event.source != SDF_RESEARCH_SPECIALIST_COMPONENT_REF" in poubelle
    assert "POUBELLE_INTAKE_REQUEST_KIND" in poubelle
    assert "PoubelleComponent(" in scheduler
    assert "additional_standard_components" in scheduler
    assert 'parent_component_ref="component:poubelle"' in scheduler
    assert "GitExchangeServerPlanProjectIntakePublisher" not in git_exchange
    assert "GitHubIssueProjectGraphQLLineageResolver" not in git_exchange
    assert "GitHubProjectV2StatusReconciler" not in git_exchange
    assert "persist_sdf_intake_invocation_cellular" not in processor
    assert '"approval_state": "proposed"' in processor
    assert '"analysis_dispatched": False' in processor




def test_sdf_operation_results_use_the_existing_sql_authority() -> None:
    persistence = SEARCH_PERSISTENCE.read_text(encoding="utf-8")
    tests = SEARCH_PERSISTENCE_TESTS.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    plan = PLAN.read_text(encoding="utf-8")

    for token in (
        "build_sdf_cell_operation_idempotency_key",
        "SDF_CELL_OPERATION_RESULT_SCHEMA",
        "context.object.put",
        "context.revision.put",
        "context.revision.get",
        "context.revision.bundle.read",
        "sdf_canonical_json_bytes",
        "sdf_canonical_mapping_digest",
        "sdf_candidate_assessment_from_mapping",
        "sdf_consultation_from_mapping",
        "sdf_variant_batch_from_mapping",
        "scheduler_authorization_granted",
        "load_sdf_cell_operation_result_cellular",
    ):
        assert token in persistence

    for token in (
        "test_sdf_assessment_result_is_committed_read_back_and_replayed",
        "test_sdf_consultation_result_round_trips_as_a_typed_tuple",
        "test_sdf_empty_variant_batch_round_trips_as_a_typed_result",
        "test_sdf_persistence_rejects_an_idempotency_key_for_another_lineage",
        "test_sdf_operation_result_lookup_rejects_a_different_request_digest",
        "test_sdf_operation_result_lookup_rejects_a_tampered_object_body",
        "test_missing_sdf_operation_result_returns_none",
    ):
        assert token in tests

    assert "## 119. Persistance des résultats d'opérations de recherche SDF" in rule
    assert (
        "Aucune approbation humaine explicite ne précède cette première analyse"
        in rule
    )
    assert "ne constitue pas une barrière d'approbation" in rule
    assert "sdf_search_operation_persistence_0308.py" in plan
    assert "le résultat n'a pas été enregistré avant une interruption" in plan
