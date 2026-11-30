from __future__ import annotations

import pytest

from contracts.event import EventType
from contracts.git_artifact_exchange import build_git_exchange_artifact
from context.git_exchange_refined_artifact_receiver import (
    GitExchangeRefinedArtifactReceiver,
)


class SchedulerCapture:
    def __init__(self):
        self.events = []

    async def emit(self, event):
        self.events.append(event)


def _exchange():
    initial = build_git_exchange_artifact(
        repository="newicody/projects", issue_number=17, cycle_ordinal=2,
        role="copilot_initial", payload={"request": "initial"},
        created_at="2026-11-30T12:00:00Z",
    )
    response = build_git_exchange_artifact(
        repository="newicody/projects", issue_number=17, cycle_ordinal=2,
        role="server_response", payload={"state": "ready"},
        created_at="2026-11-30T12:01:00Z",
        predecessor_ref=initial.artifact_ref,
        predecessor_digest=initial.payload_digest,
    )
    refined = build_git_exchange_artifact(
        repository="newicody/projects", issue_number=17, cycle_ordinal=2,
        role="copilot_refined", payload={"request": "refined"},
        created_at="2026-11-30T12:05:00Z",
        predecessor_ref=response.artifact_ref,
        predecessor_digest=response.payload_digest,
    )
    return initial, response, refined


@pytest.mark.asyncio
async def test_receiver_routes_verified_envelope_to_scheduler_without_persistence():
    _initial, _response, refined = _exchange()
    scheduler = SchedulerCapture()
    receiver = GitExchangeRefinedArtifactReceiver(
        repository="newicody/projects", scheduler=scheduler
    )
    await receiver(refined.to_mapping())
    assert len(scheduler.events) == 1
    event = scheduler.events[0]
    assert event.type is EventType.SCHEDULER_ROUTE_REQUEST
    assert event.dest == "scheduler"
    assert event.correlation_id == refined.artifact_ref
    assert event.payload["payload"] == {"request": "refined"}
    assert event.metadata["issue_number"] == 17
    assert event.metadata["cycle_ordinal"] == 2


@pytest.mark.asyncio
async def test_receiver_rejects_non_refined_artifact():
    initial, _response, _refined = _exchange()
    receiver = GitExchangeRefinedArtifactReceiver(
        repository="newicody/projects", scheduler=SchedulerCapture()
    )
    with pytest.raises(ValueError, match="role"):
        await receiver(initial.to_mapping())


@pytest.mark.asyncio
async def test_receiver_rejects_non_utc_timestamp():
    _initial, _response, refined = _exchange()
    envelope = refined.to_mapping()
    envelope["created_at"] = "2026-11-30T12:05:00+01:00"
    receiver = GitExchangeRefinedArtifactReceiver(
        repository="newicody/projects", scheduler=SchedulerCapture()
    )
    with pytest.raises(ValueError):
        await receiver(envelope)
