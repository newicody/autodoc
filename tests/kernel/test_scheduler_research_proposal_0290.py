from __future__ import annotations

import asyncio

import pytest

from contracts.event import Event, EventType, Request
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler


def _proposal() -> dict[str, object]:
    return {
        "schema": "missipy.scheduler.research_proposal.v1",
        "artifact_ref": "git-artifact:newicody/projects:autodoc/exchanges/issues/42/cycles/1/sources/42/copilot-orientation.json",
        "payload_digest": "a" * 64,
        "repository": "newicody/projects",
        "role": "copilot_orientation",
        "root_issue_ref": "github-frame:newicody/projects/issues/41",
        "source_issue_ref": "github-frame:newicody/projects/issues/42",
        "result_issue_ref": "github-frame:newicody/projects/issues/108",
        "cycle_ordinal": 1,
        "source_revision": "git-commit:" + "b" * 40,
        "created_at": "2026-12-17T10:00:00Z",
        "durable_project_ref": "research-project:" + "c" * 64,
        "durable_snapshot_ref": "research-project-snapshot:" + "d" * 64,
        "durable_revision_ref": "context-revision:" + "e" * 64,
        "proposal_only": True,
        "execution_authorized": False,
        "approval_state": "proposed",
    }


def _scheduler() -> Scheduler:
    bus = EventBus()
    return Scheduler(
        queue=PriorityQueue(),
        dispatcher=Dispatcher(bus),
        event_bus=bus,
        registry=Registry(),
        cellular_producers_enabled=False,
    )


@pytest.mark.asyncio
async def test_scheduler_records_sql_backed_proposal_without_admission_or_execution():
    scheduler = _scheduler()
    payload = _proposal()
    reply = asyncio.get_running_loop().create_future()
    event = Event(
        type=EventType.SCHEDULER_RESEARCH_PROPOSAL,
        source="git-exchange.copilot-orientation",
        dest="scheduler",
        payload=payload,
        correlation_id=str(payload["artifact_ref"]),
        request=Request(reply=reply),
        metadata={
            "schema": payload["schema"],
            "artifact_ref": payload["artifact_ref"],
            "payload_digest": payload["payload_digest"],
            "repository": payload["repository"],
            "role": payload["role"],
            "proposal_only": True,
            "execution_authorized": False,
            "durable_project_ref": payload["durable_project_ref"],
            "durable_snapshot_ref": payload["durable_snapshot_ref"],
            "durable_revision_ref": payload["durable_revision_ref"],
        },
    )
    task = asyncio.create_task(scheduler.run())
    try:
        for _ in range(100):
            if scheduler.running:
                break
            await asyncio.sleep(0)
        await scheduler.emit(event)
        receipt = await asyncio.wait_for(reply, timeout=1)
        assert receipt["status"] == "recorded"
        assert receipt["scheduler_admission_performed"] is False
        assert receipt["specialist_execution_started"] is False
        assert scheduler.received_research_proposals[str(payload["artifact_ref"])] == payload
        assert scheduler.received_route_requests == {}
        assert scheduler.queue.qsize() == 0
    finally:
        if scheduler.running:
            await scheduler.shutdown()
        await asyncio.wait_for(task, timeout=1)


@pytest.mark.asyncio
async def test_scheduler_replays_same_proposal_idempotently():
    scheduler = _scheduler()
    payload = _proposal()
    handler = scheduler.dispatcher.handlers[EventType.SCHEDULER_RESEARCH_PROPOSAL]
    event = Event(
        type=EventType.SCHEDULER_RESEARCH_PROPOSAL,
        source="git-exchange.copilot-orientation",
        dest="scheduler",
        payload=payload,
        correlation_id=str(payload["artifact_ref"]),
        metadata={
            "schema": payload["schema"],
            "artifact_ref": payload["artifact_ref"],
            "payload_digest": payload["payload_digest"],
            "repository": payload["repository"],
            "role": payload["role"],
            "proposal_only": True,
            "execution_authorized": False,
            "durable_project_ref": payload["durable_project_ref"],
            "durable_snapshot_ref": payload["durable_snapshot_ref"],
            "durable_revision_ref": payload["durable_revision_ref"],
        },
    )
    first = await handler.handle(event)
    second = await handler.handle(event)
    assert first["status"] == "recorded"
    assert second["status"] == "replay"
    assert len(scheduler.received_research_proposals) == 1


@pytest.mark.asyncio
async def test_scheduler_rejects_conflicting_replay_and_untrusted_authority_flags():
    scheduler = _scheduler()
    payload = _proposal()
    handler = scheduler.dispatcher.handlers[EventType.SCHEDULER_RESEARCH_PROPOSAL]
    metadata = {
        "schema": payload["schema"],
        "artifact_ref": payload["artifact_ref"],
        "payload_digest": payload["payload_digest"],
        "repository": payload["repository"],
        "role": payload["role"],
        "proposal_only": True,
        "execution_authorized": False,
        "durable_project_ref": payload["durable_project_ref"],
        "durable_snapshot_ref": payload["durable_snapshot_ref"],
        "durable_revision_ref": payload["durable_revision_ref"],
    }
    event = Event(
        type=EventType.SCHEDULER_RESEARCH_PROPOSAL,
        source="git-exchange.copilot-orientation",
        dest="scheduler",
        payload=payload,
        correlation_id=str(payload["artifact_ref"]),
        metadata=metadata,
    )
    await handler.handle(event)
    conflicting = {**payload, "payload_digest": "f" * 64}
    conflicting_event = Event(
        type=EventType.SCHEDULER_RESEARCH_PROPOSAL,
        source="git-exchange.copilot-orientation",
        dest="scheduler",
        payload=conflicting,
        correlation_id=str(conflicting["artifact_ref"]),
        metadata={**metadata, "payload_digest": conflicting["payload_digest"]},
    )
    with pytest.raises(ValueError, match="conflicts"):
        await handler.handle(conflicting_event)

    unauthorized = {**payload, "execution_authorized": True}
    unauthorized_event = Event(
        type=EventType.SCHEDULER_RESEARCH_PROPOSAL,
        source="git-exchange.copilot-orientation",
        dest="scheduler",
        payload=unauthorized,
        correlation_id=str(unauthorized["artifact_ref"]),
        metadata={**metadata, "execution_authorized": True},
    )
    with pytest.raises(ValueError, match="non-authoritative"):
        await handler.handle(unauthorized_event)
