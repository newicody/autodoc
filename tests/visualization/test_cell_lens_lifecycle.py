from __future__ import annotations

from contracts.cell import CellState
from visualization.cell_lens_projection import project_cell_snapshot


def _state(status: str) -> CellState:
    return CellState(
        cell_id="cell:task:42",
        component_id="component:research-handler",
        activity_type="task",
        observed_at="2026-12-01T08:00:00Z",
        activity={"status": status},
        load={},
        task_id="task:42",
        source_class="scheduler-handler",
    )


def test_running_task_projects_as_live_cell() -> None:
    point = project_cell_snapshot(_state("running"))
    assert point.lifecycle_state == "running"


def test_stopped_task_projects_as_terminal_dead_cell() -> None:
    point = project_cell_snapshot(_state("stopped"))
    assert point.lifecycle_state == "cancelled"


def test_completed_task_remains_a_terminal_cell() -> None:
    point = project_cell_snapshot(_state("completed"))
    assert point.lifecycle_state == "completed"


def test_failed_task_remains_distinct_from_normal_cell_death() -> None:
    point = project_cell_snapshot(_state("failed"))
    assert point.lifecycle_state == "failed"


def test_unknown_status_is_not_guessed_as_running_or_dead() -> None:
    point = project_cell_snapshot(_state("unknown-status"))
    assert point.lifecycle_state == "observed"


def test_scheduler_handler_started_phase_is_live() -> None:
    assert project_cell_snapshot(_state("started")).lifecycle_state == "running"


def test_scheduler_handler_succeeded_phase_is_dead_but_retained() -> None:
    assert project_cell_snapshot(_state("succeeded")).lifecycle_state == "completed"


def test_scheduler_handler_closed_phase_is_dead() -> None:
    assert project_cell_snapshot(_state("closed")).lifecycle_state == "cancelled"
