from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/runtime/controlproxy_scheduler_adapter.py"
ARCHITECTURE = (
    ROOT / 'doc' / 'history' / 'architecture' / 'CONTROLPROXY_SCHEDULER_ADAPTER_0287_R16_R43.md'
)
CURRENT_ARCHITECTURE = (
    ROOT / "doc" / "architecture" / "CONTROLPROXY_ROUTE_GENERATION_SCHEDULER_BINDING.md"
)
RULE = (
    ROOT / 'doc' / 'history' / 'code-rules' / '0287_r16_r43_controlproxy_scheduler_adapter_rule.md'
)


def test_r16_r43_adapter_uses_the_canonical_generation_runtime() -> None:
    text = SOURCE.read_text(encoding="utf-8")

    required = (
        "controlfs_root must be provided by the loaded application paths",
        "prepare_dev_shm_route_runtime_root",
        "ensure_desired_scheduler_route_manifest",
        "RouteRuntimeManager.from_roots",
        "manager.materialize_generation",
        "manager.switch_generation",
        "manager.reconcile_draining_generation",
        "acquire_route_generation_lease",
        "route_generation_lease_path",
        "_prepare_request_and_decision_from_request",
    )
    for phrase in required:
        assert phrase in text

    forbidden = (
        "Scheduler(",
        "Dispatcher(",
        "PriorityQueue(",
        "EventBus(",
        "Thread(",
        "Process(",
        ".jsonl",
        "_handle_scheduler_route_request",
        "tick_controlproxy(",
        "prepare_route_for_scheduler(",
        "psycopg",
        "qdrant",
    )
    for phrase in forbidden:
        assert phrase not in text


def test_canonical_scheduler_binds_the_controlproxy_route_handler() -> None:
    source = (
        ROOT / "src/context/autonomous_scheduler_openrc_service_0289.py"
    ).read_text(encoding="utf-8")
    assert "ControlProxySchedulerRouteRequestHandler(" in source
    assert "route_request_handler=partial(" in source
    assert "scheduler.bind_route_request_handler(" in source
    assert CURRENT_ARCHITECTURE.is_file()


def test_r16_r43_documents_json_boundary_and_single_scheduler() -> None:
    architecture = ARCHITECTURE.read_text(encoding="utf-8")
    rule = RULE.read_text(encoding="utf-8")
    current_architecture = CURRENT_ARCHITECTURE.read_text(encoding="utf-8")
    combined = architecture + "\n" + rule + "\n" + current_architecture

    assert "Scheduler canonique unique" in combined
    assert "PostgreSQL" in combined
    assert "ControlFS" in combined
    assert "/dev/shm" in combined
    assert "JSON" in combined
    assert "file JSONL" in combined
    assert "OpenRC" in combined
