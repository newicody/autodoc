import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCH = ROOT / "doc/history/architecture/SCHEDULER_TASK_ADMISSION_0287_R16_R30.md"
RULE = ROOT / "doc/history/code-rules/0287_r16_r30_scheduler_task_admission_rule.md"
SOURCE = ROOT / "src/kernel/scheduler_task_admission.py"
SQL_SOURCE = ROOT / "src/context/scheduler_task_launch_sql_authority_0287.py"
CELL_CLIENT = ROOT / "src/context/postgresql_cell_client_0287.py"
PG_COMPONENT = ROOT / "src/context/love_postgresql_authority_component_0287.py"

POLICY_SOURCES = (
    ROOT / "src/context/github_research_love_scheduler_bootstrap_0287.py",
    ROOT / "src/context/github_research_love_grouped_specialist_pipeline_0287.py",
    ROOT
    / "src/context/github_research_love_grouped_recall_synthesis_deliverable_0287.py",
    ROOT / "src/context/github_research_love_grouped_publication_closure_0287.py",
)
POLICY_AUDIT = (
    ROOT
    / "doc/history/architecture/"
    "GITHUB_RESEARCH_LOVE_ADMISSION_REHYDRATION_AUDIT_R16_R67.md"
)
SCHEDULER_CONFIG = ROOT / "config/scheduler.ini"
COMPONENTS_CONFIG = ROOT / "config/components.ini"


def test_r16_r30_documents_lock_pure_scheduler_admission_boundary() -> None:
    architecture = ARCH.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    source = SOURCE.read_text(encoding="utf-8")
    for token in (
        "PostgreSQL reste l’autorité durable",
        "aucune file JSON ou JSONL",
        "prévention de famine",
        "aucun handler n’est exécuté",
        "VisPy reste observation-only",
    ):
        assert token in architecture
    for token in (
        "Le planificateur ne modifie jamais SchedulerTask",
        "Le budget global de commande",
        "Le profil de ressources",
        "Le backoff est entier, déterministe et borné",
        "Le Scheduler vivant applique seul le plan",
    ):
        assert token in rule
    assert "class SchedulerTaskAdmissionPlanner" in source
    assert "class SchedulerFairnessPolicy" in source
    assert "class SchedulerResourceReservation" in source
    assert "json.dumps" not in source
    assert "json.loads" not in source
    assert "asyncio" not in source


def test_admission_sql_snapshot_is_read_only_and_uses_the_existing_cell_path() -> None:
    architecture = ARCH.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    sql_source = SQL_SOURCE.read_text(encoding="utf-8")
    client = CELL_CLIENT.read_text(encoding="utf-8")
    component = PG_COMPONENT.read_text(encoding="utf-8")

    assert "class SchedulerTaskAdmissionSqlSnapshot" in sql_source
    assert "MAX_SCHEDULER_ADMISSION_INVENTORY_ITEMS = 256" in sql_source
    method_start = sql_source.index("def load_task_admission_inputs(")
    method_end = sql_source.index(
        "\n    def put_resource_inventory_item(",
        method_start,
    )
    read_method = sql_source[method_start:method_end]
    assert "SELECT" in read_method
    assert "INSERT" not in read_method
    assert "UPDATE" not in read_method
    assert "DELETE" not in read_method
    assert "claimed_by" in read_method
    assert "scheduler_resource_inventory" in read_method
    assert "load_task_admission_inputs" in client
    assert "scheduler.task.admission.inputs.read" in component
    normalized_rule = " ".join(rule.split())
    for token in (
        "lecture descriptive des budgets",
        "ne crée ni budget",
        "aucune fixture de test",
    ):
        assert token in normalized_rule
    assert "ne constitue pas encore une admission" in architecture


def test_all_ten_handler_policies_are_listed_in_the_admission_audit() -> None:
    audit = POLICY_AUDIT.read_text(encoding="utf-8")
    blocks: list[str] = []
    for path in POLICY_SOURCES:
        source = path.read_text(encoding="utf-8")
        blocks.extend(
            re.findall(
                r"EXECUTION_POLICY\s*=\s*HandlerExecutionPolicy\(([\s\S]*?)\n\s{4,}\)",
                source,
            )
        )

    assert len(blocks) == 10
    policies: list[tuple[str, str, str]] = []
    for block in blocks:
        values: list[str] = []
        for field in (
            "timeout_policy_ref",
            "retry_policy_ref",
            "resource_profile_ref",
        ):
            match = re.search(rf'{field}\s*=\s*"([^"]+)"', block)
            assert match is not None
            value = match.group(1)
            assert value in audit
            values.append(value)
        policies.append((values[0], values[1], values[2]))

    assert len({item[0] for item in policies}) == 10
    assert len({item[1] for item in policies}) == 10
    assert len({item[2] for item in policies}) == 9
    catalog_source = POLICY_SOURCES[-1].read_text(encoding="utf-8")
    assert "GITHUB_RESEARCH_LOVE_FULL_GROUPED_HANDLER_TYPES" in catalog_source


def test_global_retry_setting_is_not_mistaken_for_a_handler_policy() -> None:
    scheduler = SCHEDULER_CONFIG.read_text(encoding="utf-8")
    audit = POLICY_AUDIT.read_text(encoding="utf-8")
    assert "policy_ref = retry-policy:initial-exponential" in scheduler
    assert "ne correspond à aucune des dix références" in audit
    handler_retry_refs = {
        match.group(1)
        for path in POLICY_SOURCES
        for match in re.finditer(
            r'retry_policy_ref\s*=\s*"([^"]+)"',
            path.read_text(encoding="utf-8"),
        )
    }
    assert len(handler_retry_refs) == 10
    assert "retry-policy:initial-exponential" not in handler_retry_refs

    components = COMPONENTS_CONFIG.read_text(encoding="utf-8")
    assert re.search(r"^\s*execution_components\s*=\s*$", components, re.MULTILINE)
