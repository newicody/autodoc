from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

import pytest

from context.sdf_intake_invocation_persistence_0301 import (
    SDFIntakeInvocationPersistenceError,
    load_sdf_intake_invocation_cellular,
    load_sdf_intake_invocation_status_cellular,
    persist_sdf_intake_invocation_cellular,
    persist_sdf_intake_invocation_status_cellular,
)
from context.sdf_research_specialist_component_0301 import (
    SDFResearchSpecialistComponent,
)
from contracts.event import Event, EventType
from contracts.poubelle_intake import POUBELLE_COMPONENT_REF
from contracts.sdf_intake_invocation_0301 import (
    SDFIntakeInvocationContractError,
    build_sdf_intake_invocation_request,
    sdf_intake_invocation_request_from_mapping,
)

STAMP = "2026-12-20T10:00:00Z"


def _request():
    return build_sdf_intake_invocation_request(
        intake_ref="github-research-intake:root",
        intake_revision_ref="context-revision:github-research-intake-root",
        work_package_ref="research-work-package:root",
        authoritative_request_ref="github-request:issue-42",
        authoritative_request_digest="a" * 64,
        source_proposal_ref="copilot-proposal:orientation",
        subject_artifact_ref="artifact:github-subject-root",
        scientist_ref="research-scientist:sdf",
        created_at=STAMP,
    )


class _CellClient:
    supports_artifact_streams = True

    def __init__(self) -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}
        self.calls: list[str] = []
        self.parent_revision = {
            "schema": "missipy.context.revision.v1",
            "revision_ref": "context-revision:github-research-intake-root",
            "context_ref": "context:love-root",
            "parent_revision_refs": ["context-revision:love-base"],
            "memberships": [],
            "validation_status": "accepted",
            "significance": "material",
            "evidence_refs": ["artifact:github-subject-root"],
            "producer_task_ref": None,
            "producer_specialist_ref": None,
            "producer_laboratory_ref": None,
            "created_at": STAMP,
            "metadata": {
                "intake_ref": "github-research-intake:root",
                "work_package_ref": "research-work-package:root",
            },
        }

    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        *,
        data_handles: tuple[Any, ...] = (),
    ) -> dict[str, Any]:
        del data_handles
        self.calls.append(operation)
        if operation == "context.revision.get":
            revision_ref = str(arguments["revision_ref"])
            if revision_ref == self.parent_revision["revision_ref"]:
                return {"revision": self.parent_revision}
            return {"revision": self.revisions.get(revision_ref)}
        if operation == "context.object.get":
            return {"object": self.objects.get(str(arguments["object_ref"]))}
        if operation == "context.object.put":
            item = dict(arguments)
            object_ref = str(item["object_ref"])
            old = self.objects.get(object_ref)
            if old is not None and old != item:
                raise RuntimeError("immutable object conflict")
            self.objects[object_ref] = item
            return {"entity_ref": object_ref}
        if operation == "context.revision.put":
            item = dict(arguments)
            revision_ref = str(item["revision_ref"])
            old = self.revisions.get(revision_ref)
            if old is not None and old != item:
                raise RuntimeError("immutable revision conflict")
            self.revisions[revision_ref] = item
            return {"entity_ref": revision_ref}
        if operation == "context.revision.list":
            context_ref = str(arguments["context_ref"])
            return {
                "revisions": [
                    item for item in self.revisions.values()
                    if item.get("context_ref") == context_ref
                ]
            }
        if operation == "context.revision.bundle.read":
            revision_ref = str(arguments["revision_ref"])
            revision = self.revisions.get(revision_ref)
            if revision is None:
                return {"revision": None, "objects": [], "artifacts": []}
            memberships = revision.get("memberships", [])
            refs = {
                item["object_ref"]
                for item in memberships
                if isinstance(item, Mapping)
            }
            return {
                "revision": revision,
                "objects": [
                    item for key, item in self.objects.items() if key in refs
                ],
                "artifacts": [],
                "relations": [],
                "projections": [],
            }
        raise AssertionError(f"unexpected PostgreSQL operation: {operation}")


def test_invocation_request_identity_is_deterministic_and_strict() -> None:
    request = _request()
    assert request == _request()
    assert request.invocation_ref.startswith("sdf-intake-invocation:")
    assert request.revision_ref.startswith("context-revision:")
    assert sdf_intake_invocation_request_from_mapping(request.to_mapping()) == request
    forged = {
        **request.to_mapping(),
        "scheduler_command_ref": "scheduler-command:must-not-exist",
    }
    with pytest.raises(SDFIntakeInvocationContractError, match="unknown fields"):
        sdf_intake_invocation_request_from_mapping(forged)


def test_invocation_is_persisted_read_back_and_replayed_idempotently() -> None:
    client = _CellClient()
    request = _request()

    first = asyncio.run(persist_sdf_intake_invocation_cellular(client, request))
    second = asyncio.run(persist_sdf_intake_invocation_cellular(client, request))
    restored = asyncio.run(
        load_sdf_intake_invocation_cellular(client, request.invocation_ref)
    )

    assert first.readback_verified is True
    assert first.replayed is False
    assert second.readback_verified is True
    assert second.replayed is True
    assert restored == request
    assert len(client.objects) == 1
    assert len(client.revisions) == 1
    assert client.revisions[request.revision_ref]["parent_revision_refs"] == [
        request.intake_revision_ref
    ]
    assert client.objects[request.object_ref]["metadata"][
        "copilot_proposal_is_authority"
    ] is False


def test_blocked_and_started_statuses_are_append_only_and_replay_safe() -> None:
    client = _CellClient()
    request = _request()
    asyncio.run(persist_sdf_intake_invocation_cellular(client, request))

    blocked = asyncio.run(
        persist_sdf_intake_invocation_status_cellular(
            client,
            request,
            status="blocked",
            reason="sdf_analysis_not_connected",
            observed_at=STAMP,
        )
    )
    blocked_replay = asyncio.run(
        persist_sdf_intake_invocation_status_cellular(
            client,
            request,
            status="blocked",
            reason="sdf_analysis_not_connected",
            observed_at=STAMP,
        )
    )
    started = asyncio.run(
        persist_sdf_intake_invocation_status_cellular(
            client,
            request,
            status="started",
            reason=None,
            observed_at="2026-12-20T10:01:00Z",
        )
    )

    assert blocked.status == "blocked"
    assert blocked.sequence == 2
    assert blocked.readback_verified is True
    assert blocked_replay.replayed is True
    assert blocked_replay.revision_ref == blocked.revision_ref
    assert started.status == "started"
    assert started.sequence == 3
    assert len(client.revisions) == 3
    status_revisions = sorted(
        (
            item for item in client.revisions.values()
            if item.get("context_ref") == request.context_ref
        ),
        key=lambda item: item["metadata"]["sequence"],
    )
    assert [item["metadata"]["state"] for item in status_revisions] == [
        "requested",
        "blocked",
        "started",
    ]


def test_invocation_refuses_unaccepted_or_mismatched_intake_revision() -> None:
    client = _CellClient()
    request = _request()
    client.parent_revision = {
        **client.parent_revision,
        "validation_status": "proposed",
    }

    with pytest.raises(
        SDFIntakeInvocationPersistenceError,
        match="accepted intake revision",
    ):
        asyncio.run(persist_sdf_intake_invocation_cellular(client, request))

    assert not client.objects
    assert not client.revisions
    assert client.calls == ["context.revision.get"]

class _SDFDataBlocks:
    def create(self, *_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("invocation validation must run before data-block creation")

    def read(self, *_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("invocation validation must run before data-block reads")

    def release(self, *_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("invocation validation must run before data-block release")

    def iter_chunks(self, *_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("invocation validation must run before data access")


class _SDFCellAccess:
    data_blocks = _SDFDataBlocks()

    async def request_cell(self, *_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("invocation validation must run before cellular I/O")


def test_sdf_requires_authoritative_issue_before_cellular_access() -> None:
    component = SDFResearchSpecialistComponent()
    component.bind_cell_access(_SDFCellAccess())
    request = _request()
    event = Event(
        type=EventType.CELL_MESSAGE,
        source=POUBELLE_COMPONENT_REF,
        dest=component.name,
        payload={
            "kind": "sdf.intake.invoke",
            "schema": "missipy.research.sdf_intake_invocation_command.v2",
            "invocation_ref": request.invocation_ref,
            "request": request.to_mapping(),
        },
        correlation_id=request.invocation_ref,
        metadata={
            "operation": "sdf.intake.invoke",
            "invocation_ref": request.invocation_ref,
            "intake_ref": request.intake_ref,
            "work_package_ref": request.work_package_ref,
            "authoritative_request_digest": request.authoritative_request_digest,
            "scheduler_authorization_granted": False,
        },
    )

    with pytest.raises(
        TypeError,
        match="transformed authoritative Issue",
    ):
        asyncio.run(component.on_cell_message(event))



def test_latest_invocation_status_is_read_back_without_state_regression() -> None:
    client = _CellClient()
    request = _request()
    asyncio.run(persist_sdf_intake_invocation_cellular(client, request))

    requested = asyncio.run(
        load_sdf_intake_invocation_status_cellular(client, request)
    )
    assert requested.status == "requested"
    assert requested.sequence == 1
    assert requested.readback_verified is True

    started = asyncio.run(
        persist_sdf_intake_invocation_status_cellular(
            client,
            request,
            status="started",
            reason=None,
            observed_at="2026-12-20T10:01:00Z",
        )
    )
    restored_started = asyncio.run(
        load_sdf_intake_invocation_status_cellular(client, request)
    )
    assert restored_started.status == "started"
    assert restored_started.revision_ref == started.revision_ref
    assert restored_started.sequence == started.sequence
    assert restored_started.readback_verified is True
    assert restored_started.replayed is True

    completed = asyncio.run(
        persist_sdf_intake_invocation_status_cellular(
            client,
            request,
            status="completed",
            reason=None,
            observed_at="2026-12-20T10:02:00Z",
        )
    )
    restored_completed = asyncio.run(
        load_sdf_intake_invocation_status_cellular(client, request)
    )
    assert restored_completed.status == "completed"
    assert restored_completed.revision_ref == completed.revision_ref
    assert restored_completed.readback_verified is True
    assert restored_completed.replayed is True

def test_invocation_metadata_can_be_rehydrated_through_scheduler_cell_client() -> None:
    client = _CellClient()
    request = _request()
    asyncio.run(persist_sdf_intake_invocation_cellular(client, request))

    # Scheduler.request_cell exposes decoded JSON records, not component-owned
    # artifact streams. The invocation loader reads only its SQL metadata bundle.
    client.supports_artifact_streams = False
    restored = asyncio.run(
        load_sdf_intake_invocation_cellular(client, request.invocation_ref)
    )

    assert restored == request
