from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_specialist_station_rule_preserves_the_canonical_scheduler_boundaries() -> None:
    rule = (
        ROOT
        / "doc/history/code-rules/0302_specialist_station_component_rule.md"
    ).read_text(encoding="utf-8")
    station = (
        ROOT / "src/context/specialist_station_component.py"
    ).read_text(encoding="utf-8")
    scheduler = (
        ROOT / "src/context/autonomous_scheduler_openrc_service_0289.py"
    ).read_text(encoding="utf-8")
    assert "un unique Scheduler B" in rule
    assert "ComponentHierarchy" in rule
    assert "ComponentCellAccess.request_cell()" in rule
    assert "SPECIALIST_STATION_COMPONENT_REF" in station
    assert "children_of(self.name)" in station
    assert "request_cell(" in station
    assert "ComponentProxy(component, scheduler)" in scheduler
    assert "parent_component_ref=station_parent" in scheduler
