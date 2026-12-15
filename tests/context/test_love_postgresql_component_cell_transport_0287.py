from __future__ import annotations

import asyncio
import hashlib
import json
import time
import threading
from types import SimpleNamespace

import pytest

from context.context_revision_sql_authority_0287 import (
    CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
)
from context.love_postgresql_authority_binding_0287 import (
    LovePostgreSqlAuthorityBinding,
)
from context.love_postgresql_authority_component_0287 import (
    LovePostgreSqlAuthorityComponent,
)
from contracts.data_handle import DATA_HANDLE_SCHEMA, DataHandle
from contracts.event import CellMessageResponse, Event, EventType


class _Store:
    def __init__(self) -> None:
        self.artifacts = {}

    def put_artifact(self, item):
        self.artifacts[item.artifact_ref] = item
        return SimpleNamespace(to_mapping=lambda: {
            "entity_kind": "artifact_descriptor",
            "entity_ref": item.artifact_ref,
            "inserted": True,
            "idempotent_replay": False,
        })

    def get_artifact(self, artifact_ref):
        return self.artifacts.get(artifact_ref)


class _DataBlocks:
    def __init__(self, incoming=None):
        self.incoming = incoming or {}
        self.created = {}
        self.released = []

    def read(self, handle_id):
        return self.incoming[handle_id]

    def release(self, handle_id):
        self.released.append(handle_id)

    def create(self, data, *, content_schema, zone):
        import uuid

        handle_id = "block:" + uuid.uuid4().hex
        digest = "sha256:" + hashlib.sha256(data).hexdigest()
        handle = DataHandle(
            schema=DATA_HANDLE_SCHEMA,
            handle_id=handle_id,
            storage="memfd",
            uri="memfd://" + handle_id,
            content_schema=content_schema,
            size_bytes=len(data),
            hash=digest,
            producer="component:love-postgresql-authority",
            zone=zone,
            created_at="2026-12-15T00:00:00Z",
        )
        self.created[handle_id] = bytes(data)
        return handle


def _component():
    store = _Store()
    binding = LovePostgreSqlAuthorityBinding(
        authority_store=store,  # type: ignore[arg-type]
        shared_adapter_port=object(),  # type: ignore[arg-type]
        receipt=SimpleNamespace(sql_authority_ref="sql-authority:test"),  # type: ignore[arg-type]
    )
    component = LovePostgreSqlAuthorityComponent(lambda: binding)
    component._binding = binding
    blocks = _DataBlocks()
    component.bind_data_blocks_access(blocks)
    return component, blocks, store


@pytest.mark.asyncio
async def test_postgresql_cell_command_returns_result_in_memfd() -> None:
    component, blocks, _store = _component()
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:requester",
        dest=component.name,
        payload={
            "kind": "postgresql.command",
            "schema": "missipy.postgresql.command.v1",
            "operation": "context.artifact.get",
            "arguments": {"artifact_ref": "artifact:missing"},
        },
    )

    response = await component.on_cell_message(event)

    assert isinstance(response, CellMessageResponse)
    assert response.payload["kind"] == "postgresql.result"
    assert len(response.data_handles) == 1
    handle = response.data_handles[0]
    assert handle.content_schema == "missipy.postgresql.result.v1"
    assert json.loads(blocks.created[handle.handle_id]) == {"artifact": None}


@pytest.mark.asyncio
async def test_artifact_registration_verifies_memfd_bytes_before_sql_write() -> None:
    raw = b"durable artifact bytes"
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    component, blocks, store = _component()
    blocks.incoming["block:input"] = raw
    input_handle = DataHandle(
        schema=DATA_HANDLE_SCHEMA,
        handle_id="block:input",
        storage="memfd",
        uri="memfd://block:input",
        content_schema="missipy.artifact.payload.v1",
        size_bytes=len(raw),
        hash=digest,
        producer="component:artifact-producer",
        zone="artifact",
        created_at="2026-12-15T00:00:00Z",
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:artifact-producer",
        dest=component.name,
        payload={
            "kind": "postgresql.command",
            "schema": "missipy.postgresql.command.v1",
            "operation": "context.artifact.put",
            "arguments": {
                "schema": CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
                "artifact_ref": "artifact:sample",
                "content_schema_ref": "missipy.artifact.payload.v1",
                "content_digest": digest,
                "storage_ref": "object-store:sha256-sample",
                "media_type": "application/octet-stream",
                "byte_count": len(raw),
                "created_at": "2026-12-15T00:00:00Z",
                "input_handle_id": "block:input",
            },
        },
        data_handles=(input_handle,),
    )

    response = await component.on_cell_message(event)

    assert response.payload["ok"] is True
    assert "artifact:sample" in store.artifacts
    assert blocks.released == ["block:input"]


@pytest.mark.asyncio
async def test_artifact_registration_rejects_digest_mismatch() -> None:
    raw = b"untrusted bytes"
    expected = "sha256:" + hashlib.sha256(b"different").hexdigest()
    component, blocks, store = _component()
    blocks.incoming["block:input"] = raw
    input_handle = DataHandle(
        schema=DATA_HANDLE_SCHEMA,
        handle_id="block:input",
        storage="memfd",
        uri="memfd://block:input",
        content_schema="missipy.artifact.payload.v1",
        size_bytes=len(raw),
        hash="sha256:" + hashlib.sha256(raw).hexdigest(),
        producer="component:artifact-producer",
        zone="artifact",
        created_at="2026-12-15T00:00:00Z",
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:artifact-producer",
        dest=component.name,
        payload={
            "kind": "postgresql.command",
            "schema": "missipy.postgresql.command.v1",
            "operation": "context.artifact.put",
            "arguments": {
                "schema": CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
                "artifact_ref": "artifact:invalid",
                "content_schema_ref": "missipy.artifact.payload.v1",
                "content_digest": expected,
                "storage_ref": "object-store:sha256-invalid",
                "media_type": "application/octet-stream",
                "byte_count": len(raw),
                "created_at": "2026-12-15T00:00:00Z",
                "input_handle_id": "block:input",
            },
        },
        data_handles=(input_handle,),
    )

    with pytest.raises(ValueError, match="digest"):
        await component.on_cell_message(event)

    assert "artifact:invalid" not in store.artifacts
    assert blocks.released == ["block:input"]



@pytest.mark.asyncio
async def test_postgresql_db_api_work_does_not_block_the_event_loop(monkeypatch) -> None:
    component, _blocks, _store = _component()
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:requester",
        dest=component.name,
        payload={
            "kind": "postgresql.command",
            "schema": "missipy.postgresql.command.v1",
            "operation": "context.artifact.get",
            "arguments": {"artifact_ref": "artifact:slow"},
        },
    )
    heartbeat = False
    loop = asyncio.get_running_loop()

    def mark_heartbeat() -> None:
        nonlocal heartbeat
        heartbeat = True

    def slow_operation(_operation, _arguments, _event):
        time.sleep(0.05)
        return {"artifact": None}

    monkeypatch.setattr(component, "_execute_operation", slow_operation)
    loop.call_later(0.01, mark_heartbeat)

    await component.on_cell_message(event)

    assert heartbeat

@pytest.mark.asyncio
async def test_cancelled_request_keeps_input_block_until_sql_worker_stops(
    monkeypatch,
) -> None:
    component, blocks, _store = _component()
    raw = b"worker-owned input"
    blocks.incoming["block:input"] = raw
    input_handle = DataHandle(
        schema=DATA_HANDLE_SCHEMA,
        handle_id="block:input",
        storage="memfd",
        uri="memfd://block:input",
        content_schema="missipy.request.payload.v1",
        size_bytes=len(raw),
        hash="sha256:" + hashlib.sha256(raw).hexdigest(),
        producer="component:requester",
        zone="request",
        created_at="2026-12-15T00:00:00Z",
    )
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:requester",
        dest=component.name,
        payload={
            "kind": "postgresql.command",
            "schema": "missipy.postgresql.command.v1",
            "operation": "context.artifact.put",
            "arguments": {},
        },
        data_handles=(input_handle,),
    )
    worker_started = threading.Event()
    allow_worker_to_finish = threading.Event()

    def slow_operation(_operation, _arguments, _event):
        assert blocks.read("block:input") == raw
        worker_started.set()
        if not allow_worker_to_finish.wait(timeout=2):
            raise TimeoutError("test did not release the SQL worker")
        assert blocks.read("block:input") == raw
        return {}

    monkeypatch.setattr(component, "_execute_operation", slow_operation)
    request = asyncio.create_task(component.on_cell_message(event))
    assert await asyncio.to_thread(worker_started.wait, 1)

    request.cancel()
    await asyncio.sleep(0.02)

    assert not request.done()
    assert blocks.released == []

    allow_worker_to_finish.set()
    with pytest.raises(asyncio.CancelledError):
        await request

    assert blocks.released == ["block:input"]
\n