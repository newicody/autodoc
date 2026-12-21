from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULE = (
    ROOT
    / "doc/history/code-rules/0300_sdf_preadmission_scheduler_graph_handoff_rule.md"
)
RUNTIME = (
    ROOT
    / "src/context/github_research_love_externally_managed_runtime_0287.py"
)
GRAPH = ROOT / "src/context/research_specialist_scheduler_graph_0287.py"
CYCLE = ROOT / "src/kernel/scheduler_canonical_continuation.py"
POSTGRESQL_CLIENT = ROOT / "src/context/postgresql_cell_client_0287.py"
POSTGRESQL_COMPONENT = ROOT / "src/context/love_postgresql_authority_component_0287.py"
INTAKE = ROOT / "src/context/github_research_love_intake_persistence_0287.py"
SDF = ROOT / "src/experts/sdf_research_specialist.py"


def test_rule_locks_the_claim_to_preadmission_handoff_boundary() -> None:
    rule = RULE.read_text(encoding="utf-8")
    runtime = RUNTIME.read_text(encoding="utf-8")
    cycle = CYCLE.read_text(encoding="utf-8")

    assert "run_tick()" in rule
    assert "claim_or_resume_active()" in rule
    assert "cycle.run()" in rule
    assert runtime.index("claim_or_resume_active(") < runtime.index(
        "self.cycle.run("
    )
    assert "load_snapshot" in cycle
    assert "put_initial_graph" not in cycle
    assert "READY n'est pas ADMITTED" in rule


def test_rule_requires_cas_component_access_and_sdf_checkpoint_reconciliation() -> None:
    rule = RULE.read_text(encoding="utf-8")
    intake = INTAKE.read_text(encoding="utf-8")
    sdf = SDF.read_text(encoding="utf-8")

    for token in (
        "ComponentCellAccess",
        "supports_artifact_streams=True",
        "CELL_MESSAGE",
        "DataHandle",
        "memfd",
        "SDFRunIdentity",
        "get_latest_sdf_checkpoint()",
        "put_sdf_checkpoint()",
        "gateway",
        "readback",
    ):
        assert token in rule
    assert "def load_github_research_love_intake_cellular(" in intake
    assert "supports_artifact_streams" in intake
    assert "async def analyze(" in sdf
    assert "resume_checkpoint" in sdf
    assert "checkpoint_writer" in sdf


def test_pareto_selection_and_graph_projection_fail_closed_before_admission() -> None:
    rule = RULE.read_text(encoding="utf-8")
    graph = GRAPH.read_text(encoding="utf-8")

    for token in (
        "require_unique_sdf_pareto_candidate()",
        "project_specialist_plans_to_scheduler_graph()",
        "register_research_specialist_scheduler_graph()",
        "SchedulerHandlerCatalog",
        "put_initial_graph()",
        "handler_admission.enabled=false",
        "ne pas créer de graphe",
    ):
        assert token in rule
    assert "def require_unique_sdf_pareto_candidate(" in graph
    assert "def project_specialist_plans_to_scheduler_graph(" in graph
    assert "async def register_research_specialist_scheduler_graph(" in graph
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
