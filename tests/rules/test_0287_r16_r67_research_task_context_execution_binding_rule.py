from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BINDING = (
    ROOT / "src/context/github_research_love_canonical_ready_task_binding_0287.py"
)
RUNNER = (
    ROOT / "src/context/github_research_love_transactional_step_runner_0287.py"
)
LIFECYCLE = ROOT / "src/kernel/scheduler_handler_instance_lifecycle.py"


def test_contexte_scientifique_resolu_apres_selection_et_admission() -> None:
    binding = BINDING.read_text(encoding="utf-8")
    runner = RUNNER.read_text(encoding="utf-8")
    assert "SchedulerTaskState.READY" in binding
    assert "SchedulerAdmissionStatus.ADMITTED" in binding
    assert "resolve_research_task_context_cellular(" in binding
    assert '"kind": "laboratory.context.request"' in binding
    assert "PostgreSqlCellClient(scheduler_cell_access)" in binding
    assert "SchedulerTaskAdmissionPlanner" not in binding
    assert "SchedulerTaskAdmissionPlanner" not in runner
    assert "research_context_manifest" in runner


def test_manifeste_lie_a_la_tentative_reelle_et_remis_au_handler() -> None:
    runner = RUNNER.read_text(encoding="utf-8")
    lifecycle = LIFECYCLE.read_text(encoding="utf-8")
    assert "attempt_ref=ticket.attempt.attempt_ref" in runner
    assert "research_task_context=research_task_context" in runner
    assert "self.research_task_context" in lifecycle
    assert "EventBus(" not in BINDING.read_text(encoding="utf-8")
    assert "Dispatcher(" not in BINDING.read_text(encoding="utf-8")
