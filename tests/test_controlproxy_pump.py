from __future__ import annotations

import json
from pathlib import Path

from context.baby_fork_controlfs import (
    build_route_sizing_hints_from_messages,
    write_baby_fork_desired_manifests,
)
from context.baby_fork_runtime_projection import build_baby_fork_runtime_projection
from runtime.controlfs_manifest import RouteManifest, route_manifest_path
from runtime.controlproxy_active_routes import active_manifest_path, active_status_path
from runtime.controlproxy_pump import (
    route_prepare_decision_from_manifest,
    tick_controlproxy,
)


def _report() -> dict:
    return {
        "retrieval": {
            "retrieved_ids": ["baby-silicone-fork", "rounded-stainless-soft-handle"],
            "rejected_ids": ["nasa-antenna"],
        },
        "variant_generator_stub": {
            "generated_variants": [{"variant_id": "variant-1"}, {"variant_id": "variant-2"}]
        },
        "final_context": {
            "context_id": "ctx-baby-fork-001",
            "context_version": 2,
            "selected_variant_id": "variant-1",
        },
    }


def _write_desired(controlfs_root: Path) -> None:
    projection = build_baby_fork_runtime_projection(_report())
    hints = build_route_sizing_hints_from_messages(projection.routes)
    write_baby_fork_desired_manifests(
        controlfs_root,
        context_id="ctx-baby-fork-001",
        sizing_hints=hints,
    )


def _write_active_manifest(controlfs_root: Path, route_id: str) -> None:
    desired = RouteManifest.from_path(route_manifest_path(controlfs_root, route_id))
    path = active_manifest_path(controlfs_root, route_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(desired.to_mapping(), sort_keys=True) + "\n",
        encoding="utf-8",
    )


def test_route_prepare_decision_from_manifest_uses_accepted_sizing(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    _write_desired(controlfs_root)
    manifest = RouteManifest.from_path(
        route_manifest_path(controlfs_root, "baby_fork.retrieval")
    )
    decision = route_prepare_decision_from_manifest(manifest)
    assert decision.status == "ready"
    assert decision.route_handle == "baby_fork.retrieval@g1"
    assert decision.slot_size == manifest.slot_size
    assert decision.slot_count == manifest.slot_count
    assert decision.max_frame_bytes == manifest.max_frame_bytes
    assert decision.required_frame_bytes == manifest.observed_frame_bytes


def test_controlproxy_pump_defers_missing_routes_to_scheduler(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    _write_desired(controlfs_root)
    result = tick_controlproxy(
        controlfs_root=controlfs_root, runtime_root=runtime_root, publish_bus=False
    )
    assert result.materialized_count == 0
    assert result.error_count == 0
    assert result.skipped_count == 3
    assert {item.action for item in result.actions} == {"create"}
    assert {item.status for item in result.actions} == {"skipped"}
    assert not (runtime_root / "routes").exists()
    assert not active_manifest_path(controlfs_root, "baby_fork.retrieval").exists()
    assert not active_status_path(controlfs_root, "baby_fork.retrieval").exists()
    assert all("authorized SCHEDULER_ROUTE_REQUEST" in item.reason for item in result.actions)
    assert result.plan_after == result.plan_before


def test_controlproxy_pump_replay_remains_observational(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    _write_desired(controlfs_root)
    first = tick_controlproxy(
        controlfs_root=controlfs_root, runtime_root=runtime_root, publish_bus=False
    )
    second = tick_controlproxy(
        controlfs_root=controlfs_root, runtime_root=runtime_root, publish_bus=False
    )
    assert first.plan_before == second.plan_before
    assert first.materialized_count == second.materialized_count == 0
    assert second.skipped_count == 3
    assert not (runtime_root / "routes").exists()


def test_controlproxy_pump_does_not_create_file_backed_bus(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    _write_desired(controlfs_root)
    result = tick_controlproxy(
        controlfs_root=controlfs_root, runtime_root=runtime_root, publish_bus=True
    )
    assert result.bus_event_count == 0
    assert result.bus_context_count == 0
    assert not (runtime_root / "event.bus.jsonl").exists()
    assert not (runtime_root / "context.bus.jsonl").exists()


def test_controlproxy_pump_never_issues_or_projects_a_lease(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    _write_desired(controlfs_root)
    tick_controlproxy(controlfs_root=controlfs_root, runtime_root=runtime_root)
    assert not (
        controlfs_root / "active" / "routes" / "baby_fork.retrieval" / "lease.json"
    ).exists()
    assert not active_status_path(controlfs_root, "baby_fork.retrieval").exists()
    assert not (runtime_root / "routes").exists()


def test_controlproxy_pump_defers_update_to_generation_manager(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    _write_desired(controlfs_root)
    _write_active_manifest(controlfs_root, "baby_fork.retrieval")
    manifest_path = route_manifest_path(controlfs_root, "baby_fork.retrieval")
    desired = json.loads(manifest_path.read_text(encoding="utf-8"))
    desired["slot_size"] = 4096
    desired["max_frame_bytes"] = 4096
    manifest_path.write_text(
        json.dumps(desired, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    result = tick_controlproxy(
        controlfs_root=controlfs_root, runtime_root=runtime_root, publish_bus=False
    )
    update = next(item for item in result.actions if item.route_id == "baby_fork.retrieval")
    assert update.action == "update"
    assert update.status == "skipped"
    assert "RouteRuntimeManager" in update.reason
    assert not (runtime_root / "routes").exists()


def test_controlproxy_pump_defers_delete_to_generation_manager(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "runtime"
    _write_desired(controlfs_root)
    _write_active_manifest(controlfs_root, "baby_fork.retrieval")
    route_manifest_path(controlfs_root, "baby_fork.retrieval").unlink()
    result = tick_controlproxy(
        controlfs_root=controlfs_root, runtime_root=runtime_root, publish_bus=False
    )
    deletion = next(item for item in result.actions if item.route_id == "baby_fork.retrieval")
    assert deletion.action == "delete"
    assert deletion.status == "skipped"
    assert "RouteRuntimeManager" in deletion.reason
    assert active_manifest_path(controlfs_root, "baby_fork.retrieval").exists()
    assert not (runtime_root / "routes").exists()
