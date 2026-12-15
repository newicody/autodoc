from __future__ import annotations

from pathlib import Path

import pytest

from context.configured_laboratory_component_0289 import (
    DEFAULT_LABORATORY_CONFIG_DIR,
    ConfiguredLaboratoryComponent,
    build_configured_laboratory_components,
)
from contracts.event import Event, EventType

EXPECTED_LABORATORY_IDS = (
    "mechanical-analytical",
    "physics",
    "technical-drawing",
    "mathematics",
    "rendering-production",
    "drawing",
    "video",
    "schematics",
    "music",
)


@pytest.mark.asyncio
async def test_nine_laboratory_configs_load_and_report_software_probes() -> None:
    components = build_configured_laboratory_components()
    assert tuple(item.laboratory_id for item in components) == EXPECTED_LABORATORY_IDS
    for component in components:
        await component.initialize()
        context = await component.context()
        assert context["laboratory_ref"] == f"laboratory:{component.laboratory_id}"
        assert context["availability"] == "declared"
        assert context["config_error"] is None
        assert context["role"]
        assert context["capabilities"]
        assert context["software_probe_count"] > 0
        assert context["load"]["status"] == "not_connected"
        assert context["load"]["active_visits"] is None
        assert len(context["config_digest"]) == 64
        assert context["execution_backend"] == "not_configured"


@pytest.mark.asyncio
async def test_laboratory_answers_context_and_software_requests() -> None:
    component = ConfiguredLaboratoryComponent("mathematics")
    await component.initialize()
    context_reply = await component.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="test:lab-context",
        dest=component.name,
        payload={"kind": "laboratory.context.request"},
    ))
    assert context_reply["ok"] is True
    assert context_reply["context"]["laboratory_ref"] == "laboratory:mathematics"

    software_reply = await component.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="test:lab-software",
        dest=component.name,
        payload={"kind": "laboratory.software.request"},
    ))
    assert software_reply["ok"] is True
    assert software_reply["software"]




@pytest.mark.asyncio
async def test_laboratory_accepts_scheduler_context_revision_update() -> None:
    component = ConfiguredLaboratoryComponent("mathematics")
    await component.initialize()
    reply = await component.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="scheduler.context-impact",
        dest=component.name,
        correlation_id="context-impact-command:test",
        payload={
            "kind": "laboratory.context.update",
            "schema": "missipy.context.impact_laboratory_notification.v1",
            "notification": {
                "schema": "missipy.context.impact_laboratory_notification.v1",
                "notification_ref": "context-impact-notification:test",
                "laboratory_ref": "laboratory:mathematics",
                "task_ref": "specialist-task:one",
                "target_revision_ref": "context-revision:next",
            },
        },
    ))
    assert reply["ok"] is True
    assert reply["accepted"] is True
    assert reply["task_ref"] == "specialist-task:one"
    context = await component.context()
    assert context["pending_context_updates"] == 1


@pytest.mark.asyncio
async def test_laboratory_rejects_context_update_for_another_lab() -> None:
    component = ConfiguredLaboratoryComponent("mathematics")
    await component.initialize()
    reply = await component.on_cell_message(Event(
        EventType.CELL_MESSAGE,
        source="scheduler.context-impact",
        dest=component.name,
        payload={
            "kind": "laboratory.context.update",
            "schema": "missipy.context.impact_laboratory_notification.v1",
            "notification": {
                "schema": "missipy.context.impact_laboratory_notification.v1",
                "laboratory_ref": "laboratory:physics",
                "task_ref": "specialist-task:one",
                "target_revision_ref": "context-revision:next",
                "notification_ref": "context-impact-notification:test",
            },
        },
    ))
    assert reply == {
        "ok": False,
        "error": "context_notification_target_mismatch",
    }

@pytest.mark.asyncio
async def test_missing_laboratory_config_is_reported_without_raising(tmp_path: Path) -> None:
    component = ConfiguredLaboratoryComponent("missing", config_dir=tmp_path)
    await component.initialize()
    context = await component.context()
    assert context["availability"] == "unavailable"
    assert context["config_error"] is not None
    assert context["software"] == []


def test_default_config_directory_contains_exactly_nine_laboratory_profiles() -> None:
    assert {
        path.stem for path in DEFAULT_LABORATORY_CONFIG_DIR.glob("*.ini")
    } == set(EXPECTED_LABORATORY_IDS)
