from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULE = (
    ROOT
    / "doc/history/code-rules/0298_specialist_semantic_memory_sql_authorization_rule.md"
)
POSTGRESQL_CLIENT = ROOT / "src/context/postgresql_cell_client_0287.py"
AUTHORIZER = ROOT / "src/context/specialist_memory_scope_authorizer.py"
AUTHORITY_COMPONENT = ROOT / "src/context/love_postgresql_authority_component_0287.py"
AUTHORITY_TESTS = ROOT / "tests/context/test_love_postgresql_authority_component_0287.py"
QDRANT_COMPONENT = ROOT / "src/context/specialist_memory_qdrant_component.py"
PROXY_BASE = ROOT / "src/runtime/component_proxy_base.py"
SQL_TESTS = (
    ROOT
    / "tests/context/test_postgresql_cell_client_specialist_memory_space.py"
)
AUTH_TESTS = ROOT / "tests/context/test_specialist_memory_scope_authorizer.py"
QDRANT_TESTS = ROOT / "tests/context/test_specialist_memory_qdrant_component.py"
LIVE_TESTS = ROOT / "tests/context/test_love_postgresql_live_cell_integration_0287.py"
MEMORY_DOC = ROOT / "doc/architecture/SPECIALIST_SEMANTIC_MEMORY.md"
ROADMAP = ROOT / "doc/ROADMAP.md"
SERVICE_PLAN = (
    ROOT
    / "doc/architecture/FUNCTIONAL_MINIMUM_SERVICE_AND_EXTENSION_PLAN.md"
)


def test_memory_space_persistence_reuses_sql_objects_and_revision_readback() -> None:
    rule = RULE.read_text(encoding="utf-8")
    client = POSTGRESQL_CLIENT.read_text(encoding="utf-8")
    tests = SQL_TESTS.read_text(encoding="utf-8")

    for token in (
        "context.object.put",
        "context.revision.put",
        "context.revision.get",
        "context.revision.bundle.read",
        "put_specialist_memory_space",
        "get_specialist_memory_space",
        "SpecialistMemorySpaceSqlSnapshot",
        "_specialist_memory_space_objects",
        "_specialist_memory_space_revision",
        "_require_specialist_memory_space_writer",
        "content_digest",
        "memory_space_digest",
        "idempotent_readback",
    ):
        assert token in client
    for token in (
        "immuables",
        "context.object.put",
        "context.revision.put",
        "context.revision.bundle.read",
        "AUTODOC_RUN_POSTGRESQL_INTEGRATION=1",
        "aucune table",
    ):
        assert token.casefold() in rule.casefold()
    for token in (
        "test_memory_space_and_e5_profiles_persist_read_back_and_replay",
        "test_memory_space_read_rejects_tampered_sql_object_body",
        "test_memory_space_read_rejects_missing_declared_profile",
        "test_memory_space_definition_cannot_be_replayed_with_changed_provenance",
        "test_memory_space_write_rejects_a_foreign_specialist_caller",
        "test_memory_space_write_rejects_unverified_scientist_identity_link",
    ):
        assert token in tests


def test_personal_scope_authorization_uses_sql_and_registered_ancestry() -> None:
    rule = RULE.read_text(encoding="utf-8")
    authorizer = AUTHORIZER.read_text(encoding="utf-8")
    authority = AUTHORITY_COMPONENT.read_text(encoding="utf-8")
    authority_tests = AUTHORITY_TESTS.read_text(encoding="utf-8")
    qdrant = QDRANT_COMPONENT.read_text(encoding="utf-8")
    proxy = PROXY_BASE.read_text(encoding="utf-8")
    tests = AUTH_TESTS.read_text(encoding="utf-8")

    for token in (
        "PostgreSqlCellClient",
        "get_specialist_memory_space",
        "component_hierarchy",
        "ancestors_of",
        "specialist_ref_for",
        "memory_space.validate_profiles",
        "memory_space.authorization_context_for",
        'memory_space.scope != "personal"',
        "validation_status",
        "data_operation",
    ):
        assert token in authorizer
    for token in (
        "bind_cell_access",
        "_authorize_specialist_memory_write",
        "_require_specialist_memory_writer",
        "_verify_specialist_memory_revision",
        "event.source",
        "ComponentHierarchy",
    ):
        assert token in authority
    for token in (
        "test_postgresql_authority_enforces_memory_object_and_manifest_ownership",
    ):
        assert token in authority_tests
    for token in (
        "LovePostgreSqlAuthorityComponent",
        "event.source",
        "context.object.put",
        "context.revision.put",
    ):
        assert token in rule
    for token in (
        "bool | Awaitable[bool]",
        "bind_cell_access",
        "inspect.isawaitable",
        "await authorization",
    ):
        assert token in qdrant
    for token in (
        "def component_hierarchy",
        "def specialist_ref_for",
        "def portable_specialist_ref",
    ):
        assert token in proxy
    for token in (
        "test_authorizer_uses_the_existing_postgresql_cell_client_after_binding",
        "test_owner_specialist_child_is_authorized_from_durable_scope_and_ancestry",
        "test_another_specialist_is_denied_even_with_owner_scope_claims",
        "test_personal_memory_authorization_rejects_tampered_scope_claims",
        "test_unverified_scientist_specialist_identity_link_is_denied",
        "test_project_and_shared_memory_are_closed_in_minimum_service",
    ):
        assert token in tests
    assert "project" in rule
    assert "shared" in rule


def test_qdrant_awaits_authorization_before_executing_and_live_sql_is_separate() -> None:
    rule = RULE.read_text(encoding="utf-8")
    qdrant = QDRANT_COMPONENT.read_text(encoding="utf-8")
    qdrant_tests = QDRANT_TESTS.read_text(encoding="utf-8")
    live_tests = LIVE_TESTS.read_text(encoding="utf-8")
    memory_doc = MEMORY_DOC.read_text(encoding="utf-8")
    roadmap = ROADMAP.read_text(encoding="utf-8")
    service_plan = SERVICE_PLAN.read_text(encoding="utf-8")

    assert qdrant.index("await authorization") < qdrant.index(
        "self._execute_without_abandoning_worker"
    )
    assert "test_qdrant_awaits_asynchronous_scope_authorization" in qdrant_tests
    assert "test_live_specialist_memory_space_and_e5_profiles_via_postgresql" in (
        live_tests
    )
    for source in (memory_doc, roadmap, service_plan, rule):
        assert "PostgreSqlSpecialistMemoryScopeAuthorizer" in source
    assert "AUTODOC_RUN_POSTGRESQL_INTEGRATION=1" in memory_doc
    assert "binding Qdrant réel" in memory_doc
    assert "handler_admission.enabled=false" in service_plan
