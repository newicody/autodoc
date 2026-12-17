from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCH = ROOT / "doc/history/architecture/SCHEDULER_TASK_ADMISSION_0287_R16_R30.md"
RULE = ROOT / "doc/history/code-rules/0287_r16_r30_scheduler_task_admission_rule.md"
SOURCE = ROOT / "src/kernel/scheduler_task_admission.py"
SQL_SOURCE = ROOT / "src/context/scheduler_task_launch_sql_authority_0287.py"
CELL_CLIENT = ROOT / "src/context/postgresql_cell_client_0287.py"
PG_COMPONENT = ROOT / "src/context/love_postgresql_authority_component_0287.py"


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
    for token in (
        "lecture descriptive",
        "ne crée ni budget",
        "aucune fixture de",
    ):
        assert token in rule
    assert "ne constitue pas encore une admission" in architecture
