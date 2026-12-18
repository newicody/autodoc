from __future__ import annotations

import json
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace

import pytest

import runtime.controlproxy_scheduler_adapter as adapter
from runtime import route_generation_lifecycle
from runtime.controlfs_manifest import (
    RouteManifest,
    route_manifest_path,
)
from runtime.controlproxy_prepare import RoutePrepareDecision
from runtime.controlproxy_route_lease import (
    load_route_generation_lease,
    route_generation_lease_path,
)
from runtime.controlproxy_scheduler_adapter import (
    ControlProxySchedulerAdapterError,
    ensure_desired_scheduler_route_manifest,
    handle_scheduler_route_request,
)
from runtime.route_generation_lifecycle import (
    mark_route_generation_closed,
    release_route_generation_consumer,
)
from runtime.route_generation_process_identity import (
    RouteGenerationConsumerProcessIdentity,
)
from runtime.route_generation_table import load_route_generation_table
from runtime.route_runtime_manager import (
    RouteRuntimeManager,
    RouteRuntimeManagerResult,
)
from runtime.scheduler_route_adapter import scheduler_route_request_mapping


def _request(
    *,
    task_id: str = "task:github-research:abc",
    requested_at: str = "2026-07-20T04:00:00Z",
) -> dict[str, object]:
    return scheduler_route_request_mapping(
        request_id="request:scheduler-candidate-github-research-abc",
        route_id="github-research-laboratory-abc",
        task_id=task_id,
        holder="scheduler",
        scope="route.write",
        policy_decision_id="policy-decision:github-research-auto:abc",
        ttl_seconds=300,
        activate=True,
        requested_at=requested_at,
    )

_TEST_CONTROLFS_ROOT_ENV = "AUTODOC_CONTROLFS_ROOT"


@pytest.fixture(autouse=True)
def _test_only_legacy_controlfs_root_binding(monkeypatch: pytest.MonkeyPatch) -> None:
    original = adapter._explicit_controlfs_root

    def resolve(value: str | Path | None = None) -> Path:
        if value is None:
            value = os.environ.get(_TEST_CONTROLFS_ROOT_ENV, "")
        return original(value or None)

    monkeypatch.setattr(adapter, "_explicit_controlfs_root", resolve)



def test_handler_requires_explicit_controlfs_root(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(
        ControlProxySchedulerAdapterError,
        match="controlfs_root",
    ):
        handle_scheduler_route_request(_request())


def test_handler_binds_controlfs_and_dev_shm_to_generation_runtime(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "routes-runtime"
    monkeypatch.setattr(
        adapter,
        "prepare_dev_shm_route_runtime_root",
        lambda: SimpleNamespace(runtime_root=str(runtime_root)),
    )

    result = handle_scheduler_route_request(
        _request(),
        controlfs_root=controlfs_root,
    )

    assert result.status == "ready"
    assert result.route_handle == "github-research-laboratory-abc@g1"
    assert result.lease_state == "active"
    assert result.bus_event_count == 0
    assert result.bus_context_count == 0
    assert Path(result.ring_path).exists()
    assert Path(result.mmap_status_path).exists()
    assert Path(result.active_status_path).exists()
    assert Path(result.lease_path).exists()
    assert "/generations/g1/" in result.lease_path

    manifest = RouteManifest.from_path(
        route_manifest_path(controlfs_root, "github-research-laboratory-abc")
    )
    assert manifest.task_id == "task:github-research:abc"
    assert manifest.zone == "scheduler"
    assert manifest.transport == "mmap.fixed_slot"
    assert manifest.sizing_source == "scheduler.route_request.refs_only"





def test_scheduler_route_replay_fails_closed_when_committed_ring_is_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "routes-runtime"
    monkeypatch.setenv(_TEST_CONTROLFS_ROOT_ENV, str(controlfs_root))
    monkeypatch.setattr(
        adapter,
        "prepare_dev_shm_route_runtime_root",
        lambda: SimpleNamespace(runtime_root=str(runtime_root)),
    )

    request = _request()
    first = handle_scheduler_route_request(request)
    ring_path = Path(first.ring_path)
    assert ring_path.is_file()
    ring_path.unlink()

    table_before = load_route_generation_table(
        controlfs_root,
        str(request["route_id"]),
    )
    with pytest.raises(
        ControlProxySchedulerAdapterError,
        match="committed route generation runtime artifact is missing or unsafe",
    ):
        handle_scheduler_route_request(request)

    table_after = load_route_generation_table(
        controlfs_root,
        str(request["route_id"]),
    )
    assert table_after == table_before
    assert table_after.active_generation == 1
    assert table_after.next_generation == 2
    assert not ring_path.exists()


def test_scheduler_route_generation_replay_reuses_its_generation_lease(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "routes-runtime"
    monkeypatch.setenv(_TEST_CONTROLFS_ROOT_ENV, str(controlfs_root))
    monkeypatch.setattr(
        adapter,
        "prepare_dev_shm_route_runtime_root",
        lambda: SimpleNamespace(runtime_root=str(runtime_root)),
    )

    first = handle_scheduler_route_request(_request())
    replay = handle_scheduler_route_request(_request())

    assert first.route_handle == replay.route_handle
    assert first.lease_id == replay.lease_id
    assert first.reused_existing_lease is False
    assert replay.reused_existing_lease is True
    assert replay.lease_state == "active"





def test_scheduler_route_switches_generations_and_drains_the_previous_lease(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "routes-runtime"
    monkeypatch.setenv(_TEST_CONTROLFS_ROOT_ENV, str(controlfs_root))
    monkeypatch.setattr(
        adapter,
        "prepare_dev_shm_route_runtime_root",
        lambda: SimpleNamespace(runtime_root=str(runtime_root)),
    )

    first_request = _request()
    first_reply = handle_scheduler_route_request(first_request)
    assert first_reply.route_handle.endswith("@g1")
    assert first_reply.lease_state == "active"
    manager = RouteRuntimeManager.from_roots(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
    )
    manager.acquire_consumer(
        route_id=str(first_request["route_id"]),
        generation=1,
        consumer_id="component:scheduler-route-reader",
    )

    larger_request = dict(first_request)
    larger_request["request_id"] = "request:" + ("x" * 9000)
    larger_request["requested_at"] = "2026-12-17T00:02:00Z"
    second_reply = handle_scheduler_route_request(larger_request)

    route_id = str(first_request["route_id"])
    table = load_route_generation_table(controlfs_root, route_id)
    assert second_reply.route_handle == f"{route_id}@g2"
    assert second_reply.lease_state == "active"
    assert table.active_generation == 2
    assert [record.state for record in table.generations] == ["draining", "active"]
    assert load_route_generation_lease(controlfs_root, route_id, 1).state == "draining"
    assert load_route_generation_lease(controlfs_root, route_id, 2).state == "active"

    # A replay of the superseded request must not roll the desired manifest back.
    with pytest.raises(
        adapter.ControlProxySchedulerAdapterError,
        match="older or already allocated request",
    ):
        handle_scheduler_route_request(first_request)

    desired = RouteManifest.from_path(
        route_manifest_path(controlfs_root, route_id)
    )
    assert desired.slot_size == table.generations[1].slot_size






def test_scheduler_route_switch_retires_unreferenced_previous_generation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "routes-runtime"
    monkeypatch.setenv(_TEST_CONTROLFS_ROOT_ENV, str(controlfs_root))
    monkeypatch.setattr(
        adapter,
        "prepare_dev_shm_route_runtime_root",
        lambda: SimpleNamespace(runtime_root=str(runtime_root)),
    )
    first_request = _request()
    first_reply = handle_scheduler_route_request(first_request)
    first_table = load_route_generation_table(
        controlfs_root,
        str(first_request["route_id"]),
    )
    first_runtime_dir = Path(first_table.generations[0].runtime_route_dir)

    larger_request = dict(first_request)
    larger_request["request_id"] = "request:" + ("u" * 9000)
    larger_request["requested_at"] = "2026-12-17T00:05:00Z"
    second_reply = handle_scheduler_route_request(larger_request)

    route_id = str(first_request["route_id"])
    table = load_route_generation_table(controlfs_root, route_id)
    assert first_reply.route_handle.endswith("@g1")
    assert second_reply.route_handle.endswith("@g2")
    assert table.active_generation == 2
    assert [record.state for record in table.generations] == ["closed", "active"]
    assert load_route_generation_lease(controlfs_root, route_id, 1).state == "closed"
    assert load_route_generation_lease(controlfs_root, route_id, 2).state == "active"
    assert not first_runtime_dir.exists()


def test_scheduler_route_replay_repairs_a_lease_left_leased_after_switch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "routes-runtime"
    monkeypatch.setenv(_TEST_CONTROLFS_ROOT_ENV, str(controlfs_root))
    monkeypatch.setattr(
        adapter,
        "prepare_dev_shm_route_runtime_root",
        lambda: SimpleNamespace(runtime_root=str(runtime_root)),
    )

    first_request = _request()
    handle_scheduler_route_request(first_request)
    manager = RouteRuntimeManager.from_roots(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
    )
    manager.acquire_consumer(
        route_id=str(first_request["route_id"]),
        generation=1,
        consumer_id="component:scheduler-route-reader",
    )
    larger_request = dict(first_request)
    larger_request["request_id"] = "request:" + ("y" * 9000)
    larger_request["requested_at"] = "2026-12-17T00:03:00Z"
    handle_scheduler_route_request(larger_request)

    # Model interruption after the generation table switched but before the
    # former generation's lease file reached the draining state.
    old_lease_path = route_generation_lease_path(
        controlfs_root,
        str(first_request["route_id"]),
        1,
    )
    old_lease = json.loads(old_lease_path.read_text(encoding="utf-8"))
    old_lease["state"] = "leased"
    old_lease_path.write_text(
        json.dumps(old_lease, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    replay = handle_scheduler_route_request(larger_request)

    assert replay.route_handle.endswith("@g2")
    assert load_route_generation_lease(
        controlfs_root,
        str(first_request["route_id"]),
        1,
    ).state == "draining"




def test_scheduler_route_reconciles_a_closed_generation_with_a_stale_lease_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "routes-runtime"
    monkeypatch.setenv(_TEST_CONTROLFS_ROOT_ENV, str(controlfs_root))
    monkeypatch.setattr(
        adapter,
        "prepare_dev_shm_route_runtime_root",
        lambda: SimpleNamespace(runtime_root=str(runtime_root)),
    )
    first_request = _request()
    handle_scheduler_route_request(first_request)
    manager = RouteRuntimeManager.from_roots(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
    )
    manager.acquire_consumer(
        route_id=str(first_request["route_id"]),
        generation=1,
        consumer_id="component:closed-lease-recovery",
    )
    larger_request = dict(first_request)
    larger_request["request_id"] = "request:" + ("z" * 9000)
    larger_request["requested_at"] = "2026-12-17T00:04:00Z"
    handle_scheduler_route_request(larger_request)

    route_id = str(first_request["route_id"])
    table_before_close = load_route_generation_table(controlfs_root, route_id)
    old_runtime_dir = Path(table_before_close.generations[0].runtime_route_dir)
    release_route_generation_consumer(
        controlfs_root=controlfs_root,
        route_id=route_id,
        generation=1,
        consumer_id="component:closed-lease-recovery",
    )
    mark_route_generation_closed(
        controlfs_root=controlfs_root,
        route_id=route_id,
        generation=1,
    )
    assert old_runtime_dir.exists()

    # Simulate interruption after the generation table closed but before the
    # generation-scoped lease and mmap directory were finalized.
    old_lease_path = route_generation_lease_path(
        controlfs_root,
        route_id,
        1,
    )
    old_lease = json.loads(old_lease_path.read_text(encoding="utf-8"))
    old_lease["state"] = "active"
    old_lease_path.write_text(
        json.dumps(old_lease, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    replay = handle_scheduler_route_request(larger_request)

    assert replay.route_handle.endswith("@g2")
    assert load_route_generation_lease(
        controlfs_root,
        route_id,
        1,
    ).state == "closed"
    assert not old_runtime_dir.exists()

def test_desired_manifest_replay_is_idempotent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    first = ensure_desired_scheduler_route_manifest(
        controlfs_root=controlfs_root,
        request=_request(),
    )

    def refuse_rewrite(path: Path, manifest: RouteManifest) -> None:
        raise AssertionError("replay must not rewrite the manifest")

    monkeypatch.setattr(adapter, "_write_manifest_create_only", refuse_rewrite)
    second = ensure_desired_scheduler_route_manifest(
        controlfs_root=controlfs_root,
        request=_request(),
    )

    assert second == first


def test_replay_with_new_request_timestamp_preserves_first_manifest(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    first = ensure_desired_scheduler_route_manifest(
        controlfs_root=controlfs_root,
        request=_request(requested_at="2026-07-20T04:00:00Z"),
    )

    def refuse_rewrite(path: Path, manifest: RouteManifest) -> None:
        raise AssertionError("timestamp-only replay must not rewrite the manifest")

    monkeypatch.setattr(adapter, "_write_manifest_create_only", refuse_rewrite)
    replay = ensure_desired_scheduler_route_manifest(
        controlfs_root=controlfs_root,
        request=_request(requested_at="2026-07-20T05:30:00Z"),
    )

    assert replay == first
    assert replay.created_at == "2026-07-20T04:00:00Z"


def test_replay_with_changed_ttl_still_fails_closed(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    request = _request()
    ensure_desired_scheduler_route_manifest(
        controlfs_root=controlfs_root,
        request=request,
    )
    changed = dict(request)
    changed["ttl_seconds"] = 600

    with pytest.raises(
        ControlProxySchedulerAdapterError,
        match="conflicts with authorized request: ttl_seconds",
    ):
        ensure_desired_scheduler_route_manifest(
            controlfs_root=controlfs_root,
            request=changed,
        )


def test_conflicting_existing_manifest_fails_closed(tmp_path: Path) -> None:
    controlfs_root = tmp_path / "controlfs"
    original = ensure_desired_scheduler_route_manifest(
        controlfs_root=controlfs_root,
        request=_request(),
    )
    path = route_manifest_path(controlfs_root, original.route_id)
    raw = original.to_mapping()
    raw["task_id"] = "task:github-research:other"
    path.write_text(
        __import__("json").dumps(raw, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(
        ControlProxySchedulerAdapterError,
        match="conflicts with authorized request",
    ):
        ensure_desired_scheduler_route_manifest(
            controlfs_root=controlfs_root,
            request=_request(),
        )


def test_relative_controlfs_root_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(
        ControlProxySchedulerAdapterError,
        match="absolute path",
    ):
        ensure_desired_scheduler_route_manifest(
            controlfs_root=Path("relative-controlfs"),
            request=_request(),
        )


def test_different_scheduler_request_fails_closed_while_candidate_is_pending(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "routes-runtime"
    monkeypatch.setenv(_TEST_CONTROLFS_ROOT_ENV, str(controlfs_root))
    monkeypatch.setattr(
        adapter,
        "prepare_dev_shm_route_runtime_root",
        lambda: SimpleNamespace(runtime_root=str(runtime_root)),
    )

    pending_request = _request()
    pending_request["activate"] = False
    first = handle_scheduler_route_request(pending_request)
    replay = handle_scheduler_route_request(pending_request)

    assert first.route_handle.endswith("@g1")
    assert replay.route_handle == first.route_handle
    assert replay.reused_existing_lease is True
    assert first.lease_state == "leased"
    assert replay.lease_state == "leased"

    different_request = dict(pending_request)
    original_request_id = str(pending_request["request_id"])
    prefix = "request:"
    different_request["request_id"] = prefix + (
        "q" * (len(original_request_id) - len(prefix))
    )

    with pytest.raises(
        adapter.ControlProxySchedulerAdapterError,
        match="a different route generation candidate is awaiting activation",
    ):
        handle_scheduler_route_request(different_request)

    table = load_route_generation_table(
        controlfs_root,
        str(pending_request["route_id"]),
    )
    assert table.active_generation is None
    assert table.next_generation == 2
    assert [record.state for record in table.generations] == ["candidate"]
    assert load_route_generation_lease(
        controlfs_root,
        str(pending_request["route_id"]),
        1,
    ).state == "leased"


def test_concurrent_identical_scheduler_replays_converge_on_one_generation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "routes-runtime"
    monkeypatch.setenv(_TEST_CONTROLFS_ROOT_ENV, str(controlfs_root))
    monkeypatch.setattr(
        adapter,
        "prepare_dev_shm_route_runtime_root",
        lambda: SimpleNamespace(runtime_root=str(runtime_root)),
    )

    first_request = _request()
    handle_scheduler_route_request(first_request)
    larger_request = dict(first_request)
    larger_request["request_id"] = "request:" + ("c" * 9000)
    larger_request["requested_at"] = "2026-12-17T00:10:00Z"

    materialize_barrier = Barrier(2)
    original_materialize = RouteRuntimeManager.materialize_generation

    def synchronize_materialization(
        self: RouteRuntimeManager,
        decision: RoutePrepareDecision,
        *,
        blocking: bool | None = None,
    ) -> RouteRuntimeManagerResult:
        if getattr(decision, "next_generation", None) == 2:
            materialize_barrier.wait(timeout=5)
        return original_materialize(self, decision, blocking=blocking)

    monkeypatch.setattr(
        RouteRuntimeManager,
        "materialize_generation",
        synchronize_materialization,
    )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(handle_scheduler_route_request, larger_request)
            for _ in range(2)
        ]
        replies = [future.result(timeout=10) for future in futures]

    route_id = str(first_request["route_id"])
    table = load_route_generation_table(controlfs_root, route_id)
    assert [reply.route_handle for reply in replies] == [
        f"{route_id}@g2",
        f"{route_id}@g2",
    ]
    assert table.active_generation == 2
    assert table.next_generation == 3
    assert [record.generation for record in table.generations] == [1, 2]
    assert [record.state for record in table.generations] == ["closed", "active"]
    assert load_route_generation_lease(controlfs_root, route_id, 2).state == "active"
    assert sorted(reply.reused_existing_lease for reply in replies) == [False, True]


def test_successive_route_rotations_preserve_each_generations_consumers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "routes-runtime"
    monkeypatch.setenv(_TEST_CONTROLFS_ROOT_ENV, str(controlfs_root))
    monkeypatch.setattr(
        adapter,
        "prepare_dev_shm_route_runtime_root",
        lambda: SimpleNamespace(runtime_root=str(runtime_root)),
    )
    first_request = _request()
    first_reply = handle_scheduler_route_request(first_request)
    route_id = str(first_request["route_id"])
    manager = RouteRuntimeManager.from_roots(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
    )
    manager.acquire_consumer(
        route_id=route_id,
        generation=1,
        consumer_id="component:g1-reader",
    )
    first_table = load_route_generation_table(controlfs_root, route_id)
    first_runtime_dir = Path(first_table.generations[0].runtime_route_dir)

    second_request = dict(first_request)
    second_request["request_id"] = "request:" + ("x" * 9000)
    second_request["requested_at"] = "2026-12-17T00:11:00Z"
    second_reply = handle_scheduler_route_request(second_request)
    manager.acquire_consumer(
        route_id=route_id,
        generation=2,
        consumer_id="component:g2-reader",
    )
    second_table = load_route_generation_table(controlfs_root, route_id)
    second_runtime_dir = Path(second_table.generations[1].runtime_route_dir)

    third_request = dict(first_request)
    third_request["request_id"] = "request:" + ("z" * 20000)
    third_request["requested_at"] = "2026-12-17T00:12:00Z"
    third_reply = handle_scheduler_route_request(third_request)

    table = load_route_generation_table(controlfs_root, route_id)
    assert first_reply.route_handle == f"{route_id}@g1"
    assert second_reply.route_handle == f"{route_id}@g2"
    assert third_reply.route_handle == f"{route_id}@g3"
    assert table.active_generation == 3
    assert table.next_generation == 4
    assert [record.state for record in table.generations] == [
        "draining",
        "draining",
        "active",
    ]
    assert [
        load_route_generation_lease(controlfs_root, route_id, generation).state
        for generation in (1, 2, 3)
    ] == ["draining", "draining", "active"]

    with pytest.raises(
        adapter.ControlProxySchedulerAdapterError,
        match="older or already allocated request",
    ):
        handle_scheduler_route_request(second_request)

    manager.release_consumer(
        route_id=route_id,
        generation=1,
        consumer_id="component:g1-reader",
    )
    table_after_g1 = load_route_generation_table(controlfs_root, route_id)
    assert [record.state for record in table_after_g1.generations] == [
        "closed",
        "draining",
        "active",
    ]
    assert not first_runtime_dir.exists()
    assert second_runtime_dir.exists()

    manager.release_consumer(
        route_id=route_id,
        generation=2,
        consumer_id="component:g2-reader",
    )
    final_table = load_route_generation_table(controlfs_root, route_id)
    assert [record.state for record in final_table.generations] == [
        "closed",
        "closed",
        "active",
    ]
    assert final_table.active_generation == 3
    assert not first_runtime_dir.exists()
    assert not second_runtime_dir.exists()
    assert load_route_generation_lease(controlfs_root, route_id, 1).state == "closed"
    assert load_route_generation_lease(controlfs_root, route_id, 2).state == "closed"
    replay = handle_scheduler_route_request(third_request)
    assert replay.route_handle == third_reply.route_handle
    assert replay.reused_existing_lease is True
    assert replay.lease_state == "active"



def test_scheduler_replaces_a_missing_tmpfs_ring_after_proving_all_consumers_gone(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "routes-runtime"
    monkeypatch.setenv(_TEST_CONTROLFS_ROOT_ENV, str(controlfs_root))
    monkeypatch.setattr(
        adapter,
        "prepare_dev_shm_route_runtime_root",
        lambda: SimpleNamespace(runtime_root=str(runtime_root)),
    )

    first_request = _request()
    first_reply = handle_scheduler_route_request(first_request)
    manager = RouteRuntimeManager.from_roots(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
    )
    identity = RouteGenerationConsumerProcessIdentity(
        consumer_id="component:reader-after-host-reboot",
        boot_id="boot-before",
        pid=123,
        start_time_ticks=456,
    )
    manager.acquire_consumer(
        route_id=str(first_request["route_id"]),
        generation=1,
        consumer_id=identity.consumer_id,
        process_identity=identity,
    )
    first_record = load_route_generation_table(
        controlfs_root,
        str(first_request["route_id"]),
    ).generations[0]
    shutil.rmtree(first_record.runtime_route_dir)
    monkeypatch.setattr(
        route_generation_lifecycle,
        "route_generation_process_identity_is_alive",
        lambda _identity: False,
    )

    replacement_request = dict(first_request)
    replacement_request["request_id"] = (
        "request:scheduler-candidate-github-research-def"
    )
    replacement_request["requested_at"] = "2026-12-17T00:10:00Z"
    assert len(str(replacement_request["request_id"])) == len(
        str(first_request["request_id"])
    )

    replacement_reply = handle_scheduler_route_request(replacement_request)

    table = load_route_generation_table(
        controlfs_root,
        str(first_request["route_id"]),
    )
    assert first_reply.route_handle.endswith("@g1")
    assert replacement_reply.route_handle.endswith("@g2")
    assert table.active_generation == 2
    assert [record.state for record in table.generations] == ["closed", "active"]
    assert table.generations[0].active_consumers == ()
    assert replacement_reply.lease_state == "active"
    assert Path(table.generations[1].ring_path).is_file()
    assert load_route_generation_lease(
        controlfs_root,
        str(first_request["route_id"]),
        1,
    ).state == "closed"
    assert load_route_generation_lease(
        controlfs_root,
        str(first_request["route_id"]),
        2,
    ).state == "active"


def test_exact_scheduler_replay_never_recreates_a_missing_committed_generation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "routes-runtime"
    monkeypatch.setenv(_TEST_CONTROLFS_ROOT_ENV, str(controlfs_root))
    monkeypatch.setattr(
        adapter,
        "prepare_dev_shm_route_runtime_root",
        lambda: SimpleNamespace(runtime_root=str(runtime_root)),
    )

    request = _request()
    first = handle_scheduler_route_request(request)
    manager = RouteRuntimeManager.from_roots(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
    )
    identity = RouteGenerationConsumerProcessIdentity(
        consumer_id="component:reader-before-reboot",
        boot_id="boot-before",
        pid=123,
        start_time_ticks=456,
    )
    manager.acquire_consumer(
        route_id=str(request["route_id"]),
        generation=1,
        consumer_id=identity.consumer_id,
        process_identity=identity,
    )
    first_record = load_route_generation_table(
        controlfs_root,
        str(request["route_id"]),
    ).generations[0]
    shutil.rmtree(first_record.runtime_route_dir)
    monkeypatch.setattr(
        route_generation_lifecycle,
        "route_generation_process_identity_is_alive",
        lambda _identity: False,
    )

    with pytest.raises(
        ControlProxySchedulerAdapterError,
        match="committed route generation runtime artifact is missing or unsafe",
    ):
        handle_scheduler_route_request(request)

    table = load_route_generation_table(
        controlfs_root,
        str(request["route_id"]),
    )
    assert first.route_handle.endswith("@g1")
    assert table.active_generation == 1
    assert table.next_generation == 2
    assert table.generations[0].active_consumers == ()
    assert not Path(first.ring_path).exists()
    assert not (runtime_root / "routes" / f"{request['route_id']}@g2").exists()


def test_scheduler_does_not_replace_missing_tmpfs_ring_with_unverified_consumers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controlfs_root = tmp_path / "controlfs"
    runtime_root = tmp_path / "routes-runtime"
    monkeypatch.setenv(_TEST_CONTROLFS_ROOT_ENV, str(controlfs_root))
    monkeypatch.setattr(
        adapter,
        "prepare_dev_shm_route_runtime_root",
        lambda: SimpleNamespace(runtime_root=str(runtime_root)),
    )

    first_request = _request()
    handle_scheduler_route_request(first_request)
    manager = RouteRuntimeManager.from_roots(
        controlfs_root=controlfs_root,
        runtime_root=runtime_root,
    )
    manager.acquire_consumer(
        route_id=str(first_request["route_id"]),
        generation=1,
        consumer_id="component:legacy-reader-without-proof",
    )
    first_record = load_route_generation_table(
        controlfs_root,
        str(first_request["route_id"]),
    ).generations[0]
    shutil.rmtree(first_record.runtime_route_dir)

    desired_before = RouteManifest.from_path(
        route_manifest_path(
            controlfs_root,
            str(first_request["route_id"]),
        )
    ).to_mapping()
    replacement_request = dict(first_request)
    replacement_request["request_id"] = "request:" + ("x" * 9000)
    replacement_request["requested_at"] = "2026-12-17T00:11:00Z"

    with pytest.raises(
        adapter.ControlProxySchedulerAdapterError,
        match="missing committed route ring cannot be replaced while consumer references remain",
    ):
        handle_scheduler_route_request(replacement_request)

    table = load_route_generation_table(
        controlfs_root,
        str(first_request["route_id"]),
    )
    assert table.active_generation == 1
    assert table.next_generation == 2
    assert table.generations[0].active_consumers == (
        "component:legacy-reader-without-proof",
    )
    desired_after = RouteManifest.from_path(
        route_manifest_path(
            controlfs_root,
            str(first_request["route_id"]),
        )
    ).to_mapping()
    assert desired_after == desired_before
    assert not (runtime_root / "routes" / f"{first_request['route_id']}@g2").exists()
