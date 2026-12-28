from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

import context.git_exchange_server_processor as processor_module
from context.git_exchange_server_processor import GitExchangeServerProcessor


class _Queue:
    def qsize(self):
        return 2


class _Telemetry:
    def snapshot(self, _size):
        return SimpleNamespace(
            events_enqueued=3, events_dequeued=2, events_dispatched=2,
            events_failed=0, events_denied=0, context_ticks=1,
            max_queue_size=2, current_queue_size=2,
            total_queue_latency_ns=10, total_dispatch_latency_ns=20,
        )


class _ComponentProxy:
    def __init__(self, name, context):
        self.name = name
        self._context = context
        self.state = "RUNNING"

    async def context(self):
        return {
            "proxy_state": self.state,
            "component": self._context,
            "usage_statistics": {},
        }


class _CellAccess:
    component_ref = "component:git-exchange"

    def __init__(self, registry=None, bus=None):
        defaults = {
            "component:git-exchange": _ComponentProxy(
                "component:git-exchange",
                {
                    "status": "complete",
                    "availability": "available",
                    "capabilities": ["git.artifact.poll"],
                },
            )
        }
        defaults.update(registry or {})
        self.registry = _Registry(defaults)
        self.event_bus = bus or _Bus({"ok": True, "context": {}})
        self.events = []

    async def emit_event(self, event):
        self.events.append(event)
        components = {}
        for name, proxy in self.registry.all().items():
            components[name] = {"ok": True, "context": await proxy.context()}
        event.request.reply.set_result({
            "ok": True,
            "correlation_id": event.correlation_id,
            "components": components,
        })

    async def publish_observation(self, event):
        await self.event_bus.publish(event)


class _Registry:
    def __init__(self, values=None):
        self.values = values or {}

    def all(self):
        return self.values.copy()

    def get(self, name):
        return self.values[name]


class _Bus:
    def __init__(self, payload):
        self.payload = payload
        self.requests = []
        self.events = []

    async def publish(self, event):
        self.events.append(event)

    async def request(self, **kwargs):
        self.requests.append(kwargs)
        return SimpleNamespace(payload=self.payload)


def _cell_access(registry=None, bus=None):
    return _CellAccess(registry=registry, bus=bus)


def _initial():
    return {
        "repository": "newicody/projects",
        "role": "copilot_initial",
        "issue_number": 12,
        "cycle_ordinal": 2,
        "issue_title": "Cell Lens issue title",
    }


@pytest.mark.asyncio
async def test_collects_registered_component_contexts_only_when_processor_is_called():
    hardware_proxy = _ComponentProxy(
        "linux-hardware",
        {
            "host_ref": "host:test",
            "source_ref": "hardware-source:linux-procfs-v1",
            "sample_status": "complete",
            "interval_seconds": 30.0,
            "latest_sample": {
                "status": "complete",
                "observed_at": "2026-11-30T12:00:00Z",
                "metrics": [{"metric": "memory.used", "value": 1024}],
                "errors": [],
            },
        },
    )
    cell_access = _cell_access({"linux-hardware": hardware_proxy})
    processor = GitExchangeServerProcessor(
        cell_access=cell_access, repository="newicody/projects", branch="main"
    )
    snapshots = await processor._collect_component_snapshots()
    assert [item.component_ref for item in snapshots] == [
        "component:git-exchange", "component:linux-hardware"
    ]
    assert snapshots[1].usage_statistics["memory.used"] == 1024
    assert snapshots[1].freshness == "stale"
    assert cell_access.events[0].type.name == "CONTEXT_REQUEST"
    assert cell_access.events[0].dest == "context"


@pytest.mark.asyncio
async def test_hardware_sample_freshness_uses_declared_sampling_interval():
    observed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    hardware_proxy = _ComponentProxy(
        "linux-hardware",
        {
            "sample_status": "complete",
            "interval_seconds": 30.0,
            "latest_sample": {
                "status": "complete",
                "observed_at": observed_at,
                "metrics": [{"metric": "memory.used", "value": 1024}],
                "errors": [],
            },
        },
    )
    processor = GitExchangeServerProcessor(
        cell_access=_cell_access({"linux-hardware": hardware_proxy}),
        repository="newicody/projects",
        branch="main",
    )

    snapshots = await processor._collect_component_snapshots()

    assert snapshots[-1].freshness == "fresh"
    assert snapshots[-1].availability == "available"


@pytest.mark.asyncio
async def test_partial_hardware_sample_reports_constrained_availability():
    observed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    hardware_proxy = _ComponentProxy(
        "linux-hardware",
        {
            "sample_status": "partial",
            "interval_seconds": 30.0,
            "latest_sample": {
                "status": "partial",
                "observed_at": observed_at,
                "metrics": [{"metric": "memory.used", "value": 1024}],
                "errors": [{"message": "CPU measurement unavailable"}],
            },
        },
    )
    processor = GitExchangeServerProcessor(
        cell_access=_cell_access({"linux-hardware": hardware_proxy}),
        repository="newicody/projects",
        branch="main",
    )

    snapshots = await processor._collect_component_snapshots()

    assert snapshots[-1].availability == "constrained"
    assert snapshots[-1].status == "partial"
    assert snapshots[-1].freshness == "fresh"
    assert snapshots[-1].errors == ("CPU measurement unavailable",)


@pytest.mark.asyncio
async def test_hardware_snapshot_reports_observed_capabilities_and_interfaces():
    observed_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    hardware_proxy = _ComponentProxy(
        "linux-hardware",
        {
            "sample_status": "complete",
            "interval_seconds": 30.0,
            "latest_sample": {
                "status": "complete",
                "observed_at": observed_at,
                "metrics": [
                    {"metric": "cpu.load_1m", "value": 0.75},
                    {"metric": "memory.utilization_estimate", "value": 42.0},
                ],
                "errors": [],
            },
        },
    )
    processor = GitExchangeServerProcessor(
        cell_access=_cell_access({"linux-hardware": hardware_proxy}),
        repository="newicody/projects",
        branch="main",
    )

    snapshots = await processor._collect_component_snapshots()
    hardware = snapshots[-1]

    assert hardware.capabilities == (
        "hardware.observe",
        "hardware.cpu_observation",
        "hardware.memory_observation",
    )
    assert hardware.interfaces == ("linux.sysconf", "linux.sysfs", "linux.loadavg")
    assert hardware.available_data == ("cpu.load_1m", "memory.utilization_estimate")
    assert hardware.missing_data == ("cpu.utilization",)


@pytest.mark.asyncio
async def test_uncollected_hardware_sample_remains_unknown():
    hardware_proxy = _ComponentProxy(
        "linux-hardware",
        {
            "sample_status": "not_collected",
            "latest_sample": None,
        },
    )
    processor = GitExchangeServerProcessor(
        cell_access=_cell_access({"linux-hardware": hardware_proxy}),
        repository="newicody/projects",
        branch="main",
    )

    snapshots = await processor._collect_component_snapshots()
    hardware = snapshots[-1]
    assert hardware.status == "unavailable"
    assert hardware.availability == "unknown"
    assert hardware.freshness == "unknown"


@pytest.mark.asyncio
async def test_queries_registered_components_through_scheduler_context_request():
    proxy = _ComponentProxy(
        "openvino-runtime",
        {"capabilities": ["embedding.e5.384"]},
    )
    cell_access = _cell_access({"openvino-runtime": proxy})
    processor = GitExchangeServerProcessor(
        cell_access=cell_access,
        repository="newicody/projects", branch="main",
    )
    snapshots = await processor._collect_component_snapshots()
    component = snapshots[-1]
    assert component.component_ref == "component:openvino-runtime"
    assert component.capabilities == ("embedding.e5.384",)
    assert component.freshness == "unknown"
    assert cell_access.events[0].type.name == "CONTEXT_REQUEST"
    assert cell_access.events[0].request.timeout == processor.request_timeout
    assert cell_access.event_bus.requests == []


@pytest.mark.asyncio
async def test_declared_laboratory_is_not_promoted_to_available():
    laboratory_proxy = _ComponentProxy(
        "laboratory-mathematics",
        {
            "availability": "declared",
            "capabilities": ["mathematics.symbolic", "mathematics.optimization"],
            "execution_backend": "not_configured",
            "execution_authority": "scheduler",
            "software_probe_count": 4,
            "software_available_count": 1,
            "load": {
                "status": "not_connected",
                "active_visits": None,
                "queued_visits": None,
            },
        },
    )
    processor = GitExchangeServerProcessor(
        cell_access=_cell_access({"laboratory-mathematics": laboratory_proxy}),
        repository="newicody/projects",
        branch="main",
    )

    snapshots = await processor._collect_component_snapshots()
    laboratory = snapshots[-1]

    assert laboratory.availability == "unknown"
    assert laboratory.status == "partial"
    assert laboratory.capabilities == (
        "mathematics.symbolic",
        "mathematics.optimization",
    )


@pytest.mark.asyncio
async def test_publishes_server_context_only_after_processor_is_invoked(tmp_path: Path):
    calls = []

    def run_process(
        command: list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        calls.append((command, kwargs))
        return subprocess.CompletedProcess(
            args=command, returncode=0, stdout="published", stderr=""
        )

    processor = GitExchangeServerProcessor(
        cell_access=_cell_access(), repository="newicody/projects", branch="main",
        work_dir=tmp_path, run_process=run_process,
    )
    assert calls == []
    await processor(_initial())
    assert len(calls) == 1
    issue_command = calls[0][0]
    assert "publish_git_exchange_server_issue.py" in issue_command[1]
    assert "--component-snapshots" in issue_command
    assert "--branch" in issue_command
    assert issue_command[issue_command.index("--branch") + 1] == "main"
    snapshot_path = Path(issue_command[issue_command.index("--component-snapshots") + 1])
    payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
    assert payload[0]["component_ref"] == "component:git-exchange"
    assert "--initial-envelope" in issue_command
    initial_path = Path(issue_command[issue_command.index("--initial-envelope") + 1])
    published_initial = json.loads(initial_path.read_text(encoding="utf-8"))
    assert published_initial["issue_number"] == 12
    assert issue_command[issue_command.index("--issue-number") + 1] == "12"
    assert issue_command[issue_command.index("--cycle-ordinal") + 1] == "2"


@pytest.mark.asyncio
async def test_server_context_publication_failure_is_reported_as_failed(
    tmp_path: Path,
):
    bus = _Bus({"ok": True, "context": {}})
    calls = []

    def run_process(
        command: list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return subprocess.CompletedProcess(
            args=command, returncode=1, stdout="", stderr="Git push denied"
        )

    processor = GitExchangeServerProcessor(
        cell_access=_cell_access(bus=bus),
        repository="newicody/projects",
        branch="main",
        work_dir=tmp_path,
        run_process=run_process,
    )

    with pytest.raises(RuntimeError, match="server_context Git publication failed"):
        await processor(_initial())

    assert len(calls) == 1
    assert "publish_git_exchange_server_issue.py" in calls[0][1]
    stages = [
        event.metadata["stage"]
        for event in bus.events
        if event.type.name == "OPERATIONAL_REPORT"
    ]
    assert "server_context_publication_failed" in stages
    failed_event = next(
        event for event in bus.events
        if event.type.name == "OPERATIONAL_REPORT"
        and event.metadata["stage"] == "server_context_publication_failed"
    )
    assert failed_event.metadata["lifecycle_state"] == "failed"


@pytest.mark.asyncio
async def test_emits_correlated_exchange_lifecycle_on_canonical_event_bus(tmp_path: Path):
    bus = _Bus({"ok": True, "context": {}})
    calls = []

    def run_process(
        command: list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return subprocess.CompletedProcess(
            args=command, returncode=0, stdout="published", stderr=""
        )

    hardware_proxy = _ComponentProxy(
        "linux-hardware",
        {
            "sample_status": "complete",
            "latest_sample": {
                "status": "complete",
                "observed_at": "2026-11-30T12:00:00Z",
                "metrics": [{"metric": "memory.used", "value": 1024}],
                "errors": [],
            },
        },
    )
    processor = GitExchangeServerProcessor(
        cell_access=_cell_access({"linux-hardware": hardware_proxy}, bus=bus),
        repository="newicody/projects",
        branch="main",
        work_dir=tmp_path,
        run_process=run_process,
    )
    await processor(_initial())

    cell_events = [event for event in bus.events if event.type.name == "CELL_MESSAGE"]
    report_events = [event for event in bus.events if event.type.name == "OPERATIONAL_REPORT"]
    assert len(cell_events) == 2
    assert [event.payload.activity["status"] for event in cell_events] == ["running", "ready"]
    assert all(event.source == event.payload.component_id for event in cell_events)
    assert all(event.dest == "observer:cell-lens" for event in cell_events)
    assert len(report_events) == 5
    stages = [event.metadata["stage"] for event in report_events]
    assert stages == [
        "copilot_initial_received", "context_collection_started",
        "context_collection_completed", "server_context_publication_started",
        "server_context_published",
    ]
    assert len({event.correlation_id for event in report_events}) == 1
    assert all(event.correlation_id for event in report_events)
    assert all(event.metadata["issue_number"] == 12 for event in report_events)
    assert all(event.metadata["cycle_ordinal"] == 2 for event in report_events)
    assert all(event.metadata["issue_title"] == "Cell Lens issue title" for event in report_events)
    assert report_events[2].metadata["component_refs"] == [
        "component:git-exchange", "component:linux-hardware"
    ]
    assert report_events[1].metadata["lifecycle_state"] == "running"
    assert report_events[-1].metadata["lifecycle_state"] == "completed"
    assert processor.observation_errors == []


@pytest.mark.asyncio
async def test_observation_failure_does_not_block_server_context_publication(tmp_path: Path):
    class _BrokenObserverBus(_Bus):
        async def publish(self, event):
            raise RuntimeError("observer unavailable")

    calls = []

    def run_process(
        command: list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        return subprocess.CompletedProcess(
            args=command, returncode=0, stdout="published", stderr=""
        )

    processor = GitExchangeServerProcessor(
        cell_access=_cell_access(bus=_BrokenObserverBus({"ok": True, "context": {}})),
        repository="newicody/projects", branch="main", work_dir=tmp_path,
        run_process=run_process,
    )
    await processor(_initial())
    assert len(calls) == 1
    assert processor.observation_errors
    assert all("observer unavailable" in item for item in processor.observation_errors)


@pytest.mark.asyncio
async def test_server_context_publication_uses_cellular_publisher_when_configured(tmp_path: Path):
    publications = []

    def publish(initial, snapshots, issue_number, cycle_ordinal):
        publications.append((initial, snapshots, issue_number, cycle_ordinal))
        return {
            "schema": "missipy.github.server_context_publication.v1",
            "valid": True,
            "status": "created",
            "artifact_ref": "artifact:server-context-test",
            "artifact_path": "autodoc/exchanges/server_context.json",
            "payload_digest": "a" * 64,
            "root_issue_ref": "issue:root",
            "source_issue_ref": "issue:source",
            "result_issue_ref": "issue:result",
            "server_issue_number": 13,
            "server_issue_url": "https://github.com/newicody/projects/issues/13",
            "server_issue_marker": "marker:test",
        }

    def forbidden_runner(*_args, **_kwargs):
        raise AssertionError("runtime publication must use LocalProcess")

    processor = GitExchangeServerProcessor(
        cell_access=_cell_access(), repository="newicody/projects", branch="main",
        work_dir=tmp_path, run_process=forbidden_runner,
        publish_server_context=publish,
    )
    await processor(_initial())
    assert len(publications) == 1
    initial, snapshots, issue_number, cycle_ordinal = publications[0]
    assert initial["issue_number"] == 12
    assert snapshots[0]["component_ref"] == "component:git-exchange"
    assert issue_number == 12
    assert cycle_ordinal == 2

@pytest.mark.asyncio
async def test_orientation_publication_uses_cellular_publisher_when_configured(monkeypatch):
    candidate = {
        "issue_number": 12,
        "cycle_ordinal": 2,
        "server_context_artifact_ref": "artifact:server-context",
        "orientation": {"summary": "research"},
    }
    publications = []

    def publish(value):
        publications.append(value)
        return {
            "schema": "missipy.github.copilot_orientation_publication.v1",
            "valid": True,
            "status": "created",
            "artifact_ref": "artifact:orientation",
            "artifact_path": "autodoc/exchanges/copilot_orientation.json",
            "payload_digest": "b" * 64,
        }

    def forbidden_runner(*_args, **_kwargs):
        raise AssertionError("runtime publication must use LocalProcess")

    monkeypatch.setattr(
        processor_module,
        "validate_copilot_orientation_candidate",
        lambda *_args, **_kwargs: candidate,
    )
    processor = GitExchangeServerProcessor(
        cell_access=_cell_access(), repository="newicody/projects", branch="main",
        run_process=forbidden_runner,
        publish_orientation_candidate=publish,
    )
    await processor.on_orientation_candidate(
        SimpleNamespace(candidate=candidate, source_revision="revision:test")
    )
    assert publications == [candidate]
