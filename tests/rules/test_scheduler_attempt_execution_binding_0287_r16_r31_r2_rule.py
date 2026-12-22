from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "src/kernel/scheduler_task_model.py"
POLICY = ROOT / "src/kernel/scheduler_handler_contract.py"
LAUNCH = ROOT / "src/kernel/scheduler_task_launch_preparation.py"
SQL = ROOT / "src/context/scheduler_task_launch_sql_authority_0287.py"
CELL_CLIENT = ROOT / "src/context/postgresql_cell_client_0287.py"
PG_COMPONENT = ROOT / "src/context/love_postgresql_authority_component_0287.py"
NATIVE = ROOT / "src/context/native_love_laboratory_second_specialist_0287.py"
GROUPED = ROOT / "src/context/github_research_love_grouped_specialist_pipeline_0287.py"
FIRST_DISPATCH = ROOT / "src/context/github_research_love_first_visit_dispatch_0287.py"
ARCH = ROOT / "doc/history/architecture/SCHEDULER_ATTEMPT_EXECUTION_BINDING_0287_R16_R31_R2.md"
RULE = ROOT / "doc/history/code-rules/0287_r16_r31_r2_scheduler_attempt_execution_binding_rule.md"


def test_attempt_binding_uses_resolved_policy_and_persists_atomically() -> None:
    model = MODEL.read_text(encoding="utf-8")
    policy = POLICY.read_text(encoding="utf-8")
    launch = LAUNCH.read_text(encoding="utf-8")
    sql = SQL.read_text(encoding="utf-8")
    client = CELL_CLIENT.read_text(encoding="utf-8")
    component = PG_COMPONENT.read_text(encoding="utf-8")

    assert "class SchedulerExecutionBoundary" in model
    assert "provider_ref" in model
    assert '"execution_boundary", execution_boundary.value' in model
    assert "execution_boundary: SchedulerExecutionBoundary" in policy
    assert "binding.descriptor.execution_policy.provider_ref" in launch
    assert "binding.descriptor.execution_policy.execution_boundary" in launch
    assert '"provider_ref": attempt.provider_ref' in client
    assert '"execution_boundary": attempt.execution_boundary.value' in client
    assert '"scheduler.task.launch.commit"' in client
    assert "SchedulerExecutionBoundary(" in component
    assert "le provider ou sa frontière divergent de la tentative" in sql
    assert '"provider_ref"' in sql
    assert '"execution_boundary"' in sql
    assert "self._connection.commit()" in sql


def test_historical_rows_remain_unknown_and_no_recovery_is_inferred() -> None:
    sql = SQL.read_text(encoding="utf-8")
    architecture = ARCH.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")

    assert "ADD COLUMN execution_boundary TEXT NOT NULL DEFAULT 'unknown'" in sql
    assert "ADD COLUMN provider_ref TEXT NOT NULL DEFAULT ''" in sql
    assert "execution_boundary='unknown'" in architecture
    assert "deadline_at" in architecture
    assert "Ne jamais relancer une tentative RUNNING" in rule


def test_love_handler_identity_matches_the_receipt_provider() -> None:
    native = NATIVE.read_text(encoding="utf-8")
    grouped = GROUPED.read_text(encoding="utf-8")
    first_dispatch = FIRST_DISPATCH.read_text(encoding="utf-8")

    assert "provider:love-native-collaborative-v1" in native
    assert '"execution_boundary": self.execution_boundary.value' in native
    assert "provider_ref=NATIVE_LOVE_COLLABORATIVE_PROVIDER_REF" in grouped
    assert "first-provider-mismatch" in first_dispatch
