from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROADMAP = ROOT / "doc/ROADMAP.md"
ADAPTABILITY = ROOT / "doc/SCHEDULER_ADAPTABILITY_CONTRACT.md"
ARCH = ROOT / "doc/architecture/SCHEDULER_OPERATIONAL_CONTEXT_EVENTBUS_BOUNDARY.md"
RULE = ROOT / "doc/history/code-rules/0291_scheduler_operational_context_eventbus_boundary_rule.md"
EVENT_BUS = ROOT / "src/kernel/event_bus.py"
SCHEDULER = ROOT / "src/kernel/scheduler.py"
CELL_STATE = ROOT / "src/contracts/cell.py"
KERNEL_TELEMETRY = ROOT / "src/observability/kernel_telemetry.py"
HARDWARE = ROOT / "src/observability/linux_hardware_collector.py"
CYCLE = ROOT / "src/kernel/scheduler_canonical_continuation.py"
CONTINUATION = ROOT / "src/context/github_research_love_postgresql_continuation_store_0287.py"
ADMISSION_READER = ROOT / "src/context/github_research_love_postgresql_ready_task_admission_reader_0287.py"
POSTGRES_COMPONENT = ROOT / "src/context/love_postgresql_authority_component_0287.py"
POSTGRES_CLIENT = ROOT / "src/context/postgresql_cell_client_0287.py"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def normalize(value: str) -> str:
    return " ".join(value.split())


def test_operational_context_boundary_is_documented_consistently() -> None:
    roadmap = normalize(read(ROADMAP))
    adaptability = normalize(read(ADAPTABILITY))
    architecture = normalize(read(ARCH))
    rule = normalize(read(RULE))

    for marker in (
        "contexte opérationnel courant appartient au composant",
        "sans interroger PostgreSQL pour découvrir à chaque cycle",
        "get_command()",
        "load_snapshot()",
        "load_task_admission_inputs()",
        "commit_launch()",
        "commit_outcome()",
        "vue mémoire",
    ):
        assert marker in architecture
    assert "les changements significatifs" in roadmap
    assert "la connexion DB-API" in adaptability
    assert "lecture répétée de l'état courant" in adaptability
    assert "Ne pas utiliser PostgreSQL pour découvrir à chaque tick" in rule


def test_eventbus_supports_existing_directed_and_broadcast_cell_messages() -> None:
    event_bus = read(EVENT_BUS)
    proxy = read(ROOT / "src/runtime/component_proxy_base.py")

    assert '_BROADCAST_DESTINATIONS = frozenset({"*", "all", "broadcast"})' in event_bus
    assert "if event.dest in _BROADCAST_DESTINATIONS:" in event_bus
    assert "subscribe_component" in proxy
    assert "async def request_cell(" in proxy
    assert "async def emit_event(" in proxy


def test_current_cell_state_publication_is_observation_only() -> None:
    scheduler = read(SCHEDULER)
    cell_state = read(CELL_STATE)
    kernel = read(KERNEL_TELEMETRY)
    hardware = read(HARDWARE)

    assert 'dest="observer:cell-lens"' in scheduler
    assert "Self-reported, versioned cellular state published by its owning component." in cell_state
    assert "never publish status or event batches" in kernel
    assert "publication is request-driven" in hardware
    assert "event batches" in kernel


def test_documentation_does_not_claim_automatic_telemetry_broadcasts() -> None:
    roadmap = read(ROADMAP)
    assert "ne publie pas automatiquement ses états ou ses lots" in roadmap
    assert "ne diffuse pas automatiquement un état de CellState" in roadmap
    assert "publication autonome sur EventBus reste à raccorder" in roadmap


def test_scheduler_cycle_snapshot_reloads_are_the_documented_reduction_target() -> None:
    cycle = read(CYCLE)
    continuation = read(CONTINUATION)
    admission_reader = read(ADMISSION_READER)

    assert cycle.count("self._store.load_snapshot(") >= 2
    assert "self._store.commit_promotion(" in cycle
    assert "result = self.load_snapshot(" in continuation
    assert "await self._postgresql_client.load_task_admission_inputs(" in admission_reader


def test_durable_operations_remain_explicitly_cellular_and_atomic() -> None:
    component = read(POSTGRES_COMPONENT)
    client = read(POSTGRES_CLIENT)
    for operation in (
        "scheduler.command.get",
        "scheduler.command.claim_or_resume",
        "scheduler.continuation.snapshot.load",
        "scheduler.continuation.promotion.commit",
        "scheduler.task.admission.inputs.read",
        "scheduler.task.launch.commit",
        "scheduler.handler_execution.recovery.scan",
        "scheduler.handler_execution.commit",
    ):
        assert operation in component
    for method in (
        "async def get_command(",
        "async def claim_or_resume_active(",
        "async def load_snapshot(",
        "async def commit_promotion(",
        "async def load_task_admission_inputs(",
        "async def commit_launch(",
        "async def scan_running_attempts(",
        "async def commit_outcome(",
    ):
        assert method in client
    assert "asyncio.to_thread(self._execute_operation" in component
