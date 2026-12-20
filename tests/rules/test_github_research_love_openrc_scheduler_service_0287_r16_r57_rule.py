from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "src/context/github_research_love_openrc_scheduler_service_0287.py"
RUNTIME = ROOT / "src/context/github_research_love_externally_managed_runtime_0287.py"
COMPOSITION = ROOT / "src/context/github_research_love_externally_managed_installed_composition_0287.py"
SCHEDULER = ROOT / "src/kernel/scheduler.py"
EVENT = ROOT / "src/contracts/event.py"
TOOL = ROOT / "tools/run_github_research_love_openrc_scheduler_0287.py"
OPENRC = ROOT / "templates/openrc/autodoc-github-research-scheduler"
CONF = ROOT / "templates/openrc/conf.d/autodoc-github-research-scheduler"
ARCHITECTURE = ROOT / "doc/history/architecture/GITHUB_RESEARCH_LOVE_SCHEDULER_OWNED_TICK_0287_R16_R61.md"
RULE = ROOT / "doc/history/code-rules/0287_r16_r61_scheduler_owned_love_cycle_rule.md"


def test_r16_r61_locks_scheduler_owned_love_cycle_boundaries() -> None:
    module = MODULE.read_text(encoding="utf-8")
    runtime = RUNTIME.read_text(encoding="utf-8")
    composition = COMPOSITION.read_text(encoding="utf-8")
    scheduler = SCHEDULER.read_text(encoding="utf-8")
    event = EVENT.read_text(encoding="utf-8")
    tool = TOOL.read_text(encoding="utf-8")
    openrc = OPENRC.read_text(encoding="utf-8")
    conf = CONF.read_text(encoding="utf-8")
    combined = (
        ARCHITECTURE.read_text(encoding="utf-8")
        + "\\n"
        + RULE.read_text(encoding="utf-8")
    )

    for token in (
        "OpenRC",
        "Scheduler B",
        "PostgreSQL",
        "Qdrant",
        "ControlFS",
        "SCHEDULER_ROUTE_REQUEST",
        "EventType.TICK",
        "réponse corrélée",
        "PostgreSqlCellClient",
    ):
        assert token in combined

    assert "asyncio.create_task" in module
    assert "self.scheduler.shutdown()" in module
    assert "await scheduler_task" in module
    assert "scheduler.configure_context_interval" in module
    assert "self.runtime.tick_counts" in module
    assert "self.runtime.run_tick" not in module
    assert "SchedulerCanonicalCycleBound" not in module
    assert "await self.runtime.start()" in module
    assert "await self.runtime.stop()" in module
    assert "configure_context_interval" in scheduler
    assert "SCHEDULER_CLOCK_TICK_SCHEMA" in event
    assert "SCHEDULER_CLOCK_TICK_SOURCE" in event
    assert "EventType.TICK in self.dispatcher.handlers" in scheduler
    assert "await self.emit(event)" in scheduler
    assert "result = await reply" in scheduler
    assert "dispatcher.register(EventType.TICK, runtime)" in composition
    assert "async def handle(" in runtime
    assert "event: Event" in runtime
    assert "await self.run_tick(" in runtime
    assert "reply.cancelled()" in runtime
    assert "SchedulerCanonicalBoundedCycle" in runtime
    assert "module:function" in tool
    assert "build_autonomous_scheduler" in tool
    assert '"scheduler": scheduler' in tool
    assert "SIGTERM" in tool
    assert "RETIRED TEMPLATE" in openrc
    assert "do not install or enable this unit" in openrc
    assert "canonical /etc/init.d/autodoc service" in openrc
    assert "RETIRED TEMPLATE" in conf
    assert "do not copy to /etc/conf.d or source from OpenRC" in conf
    assert "Use contrib/openrc/conf.d/autodoc only for system bootstrap values." in conf
    assert "AUTODOC_ENV_FILE" not in conf
    assert "AUTODOC_POSTGRES_PASSWORD=" not in conf

    for forbidden in (
        "threading.Thread",
        "RuntimeManager",
        "LaboratoryManager",
        "jsonlines",
    ):
        assert forbidden not in module
