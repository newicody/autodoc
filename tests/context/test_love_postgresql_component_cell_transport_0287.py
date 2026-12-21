from __future__ import annotations

import asyncio
import hashlib
import json
import sqlite3
import threading
import time
from types import SimpleNamespace

import pytest

from context.context_revision_sql_authority_0287 import (
    CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    ContextArtifactDescriptor,
    ContextRevision,
    DbApiContextRevisionAuthorityStore,
)
from context.github_research_love_intermediate_result_persistence_0291 import (
    GitHubResearchLoveIntermediateResultError,
    persist_github_research_love_first_visit_result,
)
from context.laboratory_framework_contract_0273 import (
    LABORATORY_VISIT_RESULT_SCHEMA,
    LaboratoryVisitResult,
)
from context.love_postgresql_authority_binding_0287 import (
    LovePostgreSqlAuthorityBinding,
)
from context.love_postgresql_authority_component_0287 import (
    LovePostgreSqlAuthorityComponent,
)
from context.love_study_contracts_0287 import (
    LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF,
    LOVE_CONCEPT_AFFECT_SPECIALIST_REF,
    LOVE_STUDIES_LABORATORY_REF,
)
from context.postgresql_cell_client_0287 import (
    PostgreSqlCellClient,
    decode_scheduler_handler_close_receipt,
    encode_scheduler_graph,
    encode_scheduler_handler_close_receipt,
    encode_scheduler_snapshot,
)
from context.scheduler_task_launch_sql_authority_0287 import (
    SCHEDULER_TASK_ADMISSION_SQL_SNAPSHOT_SCHEMA,
    SchedulerTaskAdmissionSqlSnapshot,
)
from context.sql_context_store import SqlContextStorePolicy
from contracts.component import Component
from contracts.data_handle import DATA_HANDLE_SCHEMA, DataHandle
from contracts.event import CellMessageResponse, Event, EventType
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.lifecycle import LifecycleManager
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from kernel.scheduler_canonical_continuation import SchedulerDurableGraphSnapshot
from kernel.scheduler_handler_execution import (
    SchedulerHandlerCloseReceipt,
    SchedulerHandlerRecoveryCandidate,
)
from kernel.scheduler_task_admission import SchedulerResourceInventoryItem
from kernel.scheduler_task_graph import SchedulerTaskGraph
from kernel.scheduler_task_model import SchedulerExecutionBoundary, SchedulerTask
from runtime.component import ComponentProxy


def test_provider_closure_receipt_cell_codec_preserves_external_proof() -> None:
    receipt = SchedulerHandlerCloseReceipt(
        attempted=True,
        closed=True,
        provider_ref="provider:local-process",
        execution_boundary=SchedulerExecutionBoundary.LOCAL_PROCESS,
        attempt_ref="scheduler-attempt:codec",
        execution_ref="handler-execution:codec",
        provider_proof_ref="provider-closure:codec",
        provider_proof_digest="sha256:" + "a" * 64,
    )

    encoded = encode_scheduler_handler_close_receipt(receipt)
    decoded = decode_scheduler_handler_close_receipt(encoded)

    assert decoded == receipt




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


class _FakeArtifactContentStore:
    def __init__(self):
        self.content = {}
        self.corrupt_reads = False

    @staticmethod
    def storage_ref_for_digest(content_digest):
        return "cas:sha256:" + content_digest.removeprefix("sha256:")

    def put_chunks(self, chunks, *, content_digest, byte_count):
        raw = b"".join(chunks)
        assert len(raw) == byte_count
        assert "sha256:" + hashlib.sha256(raw).hexdigest() == content_digest
        storage_ref = self.storage_ref_for_digest(content_digest)
        self.content[storage_ref] = raw
        return storage_ref

    def iter_chunks(self, descriptor, *, chunk_size=1024 * 1024):
        raw = self.content[descriptor.storage_ref]
        if self.corrupt_reads and raw:
            raw = bytes((raw[0] ^ 0x01,)) + raw[1:]
        for offset in range(0, len(raw), chunk_size):
            yield raw[offset : offset + chunk_size]


class _DataBlocks:
    def __init__(self, incoming=None):
        self.incoming = incoming or {}
        self.created = {}
        self.released = []

    def read(self, handle_id):
        if handle_id in self.incoming:
            return self.incoming[handle_id]
        return self.created[handle_id]

    def iter_chunks(self, handle_id, *, chunk_size=1024 * 1024):
        raw = self.read(handle_id)
        for offset in range(0, len(raw), chunk_size):
            yield raw[offset : offset + chunk_size]

    def create_from_chunks(self, chunks, *, content_schema, zone):
        raw = b"".join(chunks)
        return self.create(raw, content_schema=content_schema, zone=zone)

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
    binding.artifact_content_store = _FakeArtifactContentStore()
    blocks = _DataBlocks()
    component.bind_data_blocks_access(blocks)
    return component, blocks, store


@pytest.mark.asyncio
async def test_scheduler_claim_client_uses_async_cellular_contract() -> None:
    class _SchedulerCellAccess:
        async def request_cell(
            self,
            destination,
            payload,
            *,
            timeout=5.0,
            metadata=None,
        ):
            self.destination = destination
            self.payload = payload
            self.timeout = timeout
            self.metadata = metadata
            return {
                "ok": True,
                "kind": "postgresql.result",
                "schema": "missipy.postgresql.result-envelope.v1",
                "operation": "scheduler.command.claim_or_resume",
                "result": {"command_ref": "scheduler-command:active"},
            }

    access = _SchedulerCellAccess()
    client = PostgreSqlCellClient(access)
    command_ref = await client.claim_or_resume_active(
        scheduler_ref="scheduler:canonical",
        claimed_at="2026-12-16T18:00:00Z",
    )

    assert command_ref == "scheduler-command:active"
    assert access.destination == "component:love-postgresql-authority"
    assert access.payload["operation"] == "scheduler.command.claim_or_resume"
    assert access.payload["arguments"]["schema"] == (
        "missipy.scheduler.command_claim_or_resume.v1"
    )
    assert access.metadata["operation"] == "scheduler.command.claim_or_resume"


@pytest.mark.asyncio
async def test_postgresql_component_dispatches_scheduler_claim_operation() -> None:
    component, blocks, _store = _component()

    class _CommandStore:
        def claim_or_resume_active(self, *, scheduler_ref, claimed_at):
            assert scheduler_ref == "scheduler:canonical"
            assert claimed_at == "2026-12-16T18:00:00Z"
            return "scheduler-command:active"

    component._binding.scheduler_command_store = _CommandStore()
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:scheduler",
        dest=component.name,
        payload={
            "kind": "postgresql.command",
            "schema": "missipy.postgresql.command.v1",
            "operation": "scheduler.command.claim_or_resume",
            "arguments": {
                "schema": "missipy.scheduler.command_claim_or_resume.v1",
                "scheduler_ref": "scheduler:canonical",
                "claimed_at": "2026-12-16T18:00:00Z",
            },
        },
    )

    response = await component.on_cell_message(event)

    assert response.payload["ok"] is True
    result_handle = response.data_handles[0]
    result = json.loads(blocks.created[result_handle.handle_id])
    assert result == {"command_ref": "scheduler-command:active"}


@pytest.mark.asyncio
async def test_postgresql_component_dispatches_scheduler_command_get() -> None:
    component, blocks, _store = _component()
    expected = {
        "schema": "missipy.github.research_scheduler_command.v1",
        "command_ref": "scheduler-command:reader-test",
    }

    class _CommandStore:
        def get_command(self, command_ref):
            assert command_ref == expected["command_ref"]
            return SimpleNamespace(to_mapping=lambda: expected)

    component._binding.scheduler_command_store = _CommandStore()
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:scheduler",
        dest=component.name,
        payload={
            "kind": "postgresql.command",
            "schema": "missipy.postgresql.command.v1",
            "operation": "scheduler.command.get",
            "arguments": {
                "schema": "missipy.scheduler.command_get.v1",
                "command_ref": expected["command_ref"],
            },
        },
    )

    response = await component.on_cell_message(event)

    result_handle = response.data_handles[0]
    assert json.loads(blocks.created[result_handle.handle_id]) == {
        "command": expected
    }
    assert response.payload["operation"] == "scheduler.command.get"



def _initial_scheduler_graph() -> SchedulerTaskGraph:
    command_ref = "scheduler-command:initial-graph-test"
    task = SchedulerTask.plan(
        task_ref="scheduler-task:initial-graph-test",
        command_ref=command_ref,
        task_kind_ref="task-kind:research",
        capability_ref="capability:research",
        contract_version=1,
        priority=50,
        max_attempts=1,
        created_at="2026-12-16T18:00:00Z",
    )
    return SchedulerTaskGraph.create(
        graph_ref="scheduler-task-graph:initial-graph-test",
        command_ref=command_ref,
        created_at="2026-12-16T18:00:00Z",
        tasks=(task,),
    )


@pytest.mark.asyncio
async def test_scheduler_cell_client_registers_initial_graph_through_cell_operation(
) -> None:
    graph = _initial_scheduler_graph()
    expected_snapshot = SchedulerDurableGraphSnapshot.create(
        command_ref=graph.command_ref,
        scheduler_ref="scheduler:canonical",
        durable_revision=1,
        loaded_at="2026-12-16T18:00:00Z",
        graph=graph,
        source_transaction_ref="scheduler-graph-bootstrap:test",
    )

    class _SchedulerCellAccess:
        async def request_cell(
            self,
            destination,
            payload,
            *,
            timeout=5.0,
            metadata=None,
        ):
            self.destination = destination
            self.payload = payload
            self.timeout = timeout
            self.metadata = metadata
            return {
                "ok": True,
                "kind": "postgresql.result",
                "schema": "missipy.postgresql.result-envelope.v1",
                "operation": "scheduler.continuation.graph.initial.put",
                "result": {"snapshot": encode_scheduler_snapshot(expected_snapshot)},
            }

    access = _SchedulerCellAccess()
    client = PostgreSqlCellClient(access)
    snapshot = await client.put_initial_graph(
        graph=graph,
        scheduler_ref="scheduler:canonical",
        source_transaction_ref="scheduler-graph-bootstrap:test",
    )

    assert snapshot == expected_snapshot
    assert access.destination == "component:love-postgresql-authority"
    assert access.payload["operation"] == "scheduler.continuation.graph.initial.put"
    assert access.payload["arguments"]["schema"] == (
        "missipy.scheduler.continuation_graph_initial_put.v1"
    )
    assert access.payload["arguments"]["graph"] == encode_scheduler_graph(graph)
    assert access.metadata["operation"] == "scheduler.continuation.graph.initial.put"


@pytest.mark.asyncio
async def test_postgresql_component_dispatches_initial_graph_write_to_owned_store(
) -> None:
    component, blocks, _store = _component()
    graph = _initial_scheduler_graph()
    expected_snapshot = SchedulerDurableGraphSnapshot.create(
        command_ref=graph.command_ref,
        scheduler_ref="scheduler:canonical",
        durable_revision=1,
        loaded_at="2026-12-16T18:00:00Z",
        graph=graph,
        source_transaction_ref="scheduler-graph-bootstrap:test",
    )

    class _ContinuationStore:
        def __init__(self) -> None:
            self.calls = []

        def put_initial_graph(self, *, graph, scheduler_ref, source_transaction_ref):
            self.calls.append((graph, scheduler_ref, source_transaction_ref))
            return expected_snapshot

    continuation_store = _ContinuationStore()
    component._binding.scheduler_continuation_store = continuation_store
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:scheduler",
        dest=component.name,
        payload={
            "kind": "postgresql.command",
            "schema": "missipy.postgresql.command.v1",
            "operation": "scheduler.continuation.graph.initial.put",
            "arguments": {
                "schema": "missipy.scheduler.continuation_graph_initial_put.v1",
                "graph": encode_scheduler_graph(graph),
                "scheduler_ref": "scheduler:canonical",
                "source_transaction_ref": "scheduler-graph-bootstrap:test",
            },
        },
    )

    response = await component.on_cell_message(event)

    result_handle = response.data_handles[0]
    result = json.loads(blocks.created[result_handle.handle_id])
    assert result["snapshot"]["graph"]["graph_digest"] == graph.graph_digest
    assert continuation_store.calls == [
        (graph, "scheduler:canonical", "scheduler-graph-bootstrap:test")
    ]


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
async def test_artifact_descriptor_operations_use_typed_sql_store_without_blob_transport() -> None:
    component, blocks, store = _component()
    descriptor = ContextArtifactDescriptor(
        schema=CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
        artifact_ref="artifact:sql-backed-analysis",
        content_schema_ref="missipy.analysis.result.v1",
        content_digest="sha256:" + hashlib.sha256(b"analysis").hexdigest(),
        storage_ref="sql:context-object:analysis",
        media_type="application/json",
        byte_count=len(b"analysis"),
        created_at="2026-12-15T00:00:00Z",
    )

    put_event = Event(
        EventType.CELL_MESSAGE,
        source="component:analysis-persistence",
        dest=component.name,
        payload={
            "kind": "postgresql.command",
            "schema": "missipy.postgresql.command.v1",
            "operation": "context.artifact.descriptor.put",
            "arguments": descriptor.to_mapping(),
        },
    )
    put_response = await component.on_cell_message(put_event)

    assert put_response.payload["ok"] is True
    assert descriptor.artifact_ref in store.artifacts
    # The JSON response envelope itself is memfd-backed; descriptor.put must
    # not add a second, raw artifact-data block.
    assert len(put_response.data_handles) == 1
    put_result_handle = put_response.data_handles[0]
    assert put_result_handle.handle_id == put_response.payload["result_handle_id"]
    assert put_result_handle.content_schema == "missipy.postgresql.result.v1"
    put_result = json.loads(blocks.created[put_result_handle.handle_id])
    assert put_result["entity_ref"] == descriptor.artifact_ref
    assert not blocks.released

    get_event = Event(
        EventType.CELL_MESSAGE,
        source="component:analysis-persistence",
        dest=component.name,
        payload={
            "kind": "postgresql.command",
            "schema": "missipy.postgresql.command.v1",
            "operation": "context.artifact.descriptor.get",
            "arguments": {"artifact_ref": descriptor.artifact_ref},
        },
    )
    get_response = await component.on_cell_message(get_event)

    assert get_response.payload["ok"] is True
    assert len(get_response.data_handles) == 1
    result_handle = get_response.data_handles[0]
    assert result_handle.handle_id == get_response.payload["result_handle_id"]
    assert result_handle.content_schema == "missipy.postgresql.result.v1"
    result = json.loads(blocks.created[result_handle.handle_id])
    assert result["artifact"] == descriptor.to_mapping()
    assert not blocks.released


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
                "storage_ref": "cas:sha256:" + digest.removeprefix("sha256:"),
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
                "storage_ref": "cas:sha256:" + expected.removeprefix("sha256:"),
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


@pytest.mark.asyncio
async def test_artifact_readback_returns_descriptor_and_raw_memfd_block() -> None:
    raw = b"raw artifact readback"
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    component, blocks, store = _component()
    storage_ref = "cas:sha256:" + digest.removeprefix("sha256:")
    descriptor = ContextArtifactDescriptor(
        schema=CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
        artifact_ref="artifact:readback",
        content_schema_ref="missipy.artifact.payload.v1",
        content_digest=digest,
        storage_ref=storage_ref,
        media_type="application/octet-stream",
        byte_count=len(raw),
        created_at="2026-12-15T00:00:00Z",
    )
    store.artifacts[descriptor.artifact_ref] = descriptor
    component.binding.artifact_content_store.content[storage_ref] = raw
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:requester",
        dest=component.name,
        payload={
            "kind": "postgresql.command",
            "schema": "missipy.postgresql.command.v1",
            "operation": "context.artifact.get",
            "arguments": {"artifact_ref": descriptor.artifact_ref},
        },
    )

    response = await component.on_cell_message(event)

    assert len(response.data_handles) == 2
    metadata = json.loads(blocks.created[response.data_handles[0].handle_id])
    raw_handle = response.data_handles[1]
    assert metadata["artifact"]["storage_ref"] == storage_ref
    assert metadata["artifact_data_handle"]["handle_id"] == raw_handle.handle_id
    assert raw_handle.content_schema == descriptor.content_schema_ref
    assert blocks.created[raw_handle.handle_id] == raw



@pytest.mark.asyncio
async def test_running_attempt_scan_client_uses_typed_cellular_contract() -> None:
    candidate = SchedulerHandlerRecoveryCandidate(
        launch_transaction_ref="scheduler-launch-transaction:scan",
        scheduler_ref="scheduler:canonical",
        command_ref="scheduler-command:scan",
        task_ref="scheduler-task:scan",
        attempt_ref="scheduler-attempt:scan",
        reservation_ref="scheduler-reservation:scan",
        provider_ref="provider:scan",
        execution_boundary="local_process",
        attempt_number=1,
        handler_ref="handler:scan",
        capability_ref="capability:scan",
        contract_version=1,
        started_at="2026-12-17T10:00:00Z",
        deadline_at="2026-12-17T10:05:00Z",
        attempt_state="running",
        task_state="running",
        task_state_version=2,
        task_digest="sha256:" + "a" * 64,
        reservation_status="active",
        command_state="running",
        claimed_by="scheduler:canonical",
    )

    class _SchedulerCellAccess:
        async def request_cell(
            self,
            destination,
            payload,
            *,
            timeout=5.0,
            metadata=None,
        ):
            self.destination = destination
            self.payload = payload
            self.metadata = metadata
            return {
                "ok": True,
                "kind": "postgresql.result",
                "schema": "missipy.postgresql.result-envelope.v1",
                "operation": "scheduler.handler_execution.recovery.scan",
                "result": {
                    "schema": "missipy.scheduler.handler_execution_recovery_scan.v1",
                    "candidates": [candidate.to_mapping()],
                },
            }

    access = _SchedulerCellAccess()
    client = PostgreSqlCellClient(access)
    found = await client.scan_running_attempts(
        scheduler_ref="scheduler:canonical",
        limit=4,
    )

    assert found == (candidate,)
    assert access.destination == "component:love-postgresql-authority"
    assert access.payload["operation"] == "scheduler.handler_execution.recovery.scan"
    assert access.payload["arguments"] == {
        "schema": "missipy.scheduler.handler_execution_recovery_scan.v1",
        "scheduler_ref": "scheduler:canonical",
        "limit": 4,
    }
    assert access.metadata["operation"] == "scheduler.handler_execution.recovery.scan"


@pytest.mark.asyncio
async def test_postgresql_component_dispatches_read_only_running_attempt_scan(
) -> None:
    component, blocks, _store = _component()
    candidate = SchedulerHandlerRecoveryCandidate(
        launch_transaction_ref="scheduler-launch-transaction:scan",
        scheduler_ref="scheduler:canonical",
        command_ref="scheduler-command:scan",
        task_ref="scheduler-task:scan",
        attempt_ref="scheduler-attempt:scan",
        reservation_ref="scheduler-reservation:scan",
        provider_ref="provider:scan",
        execution_boundary="local_process",
        attempt_number=1,
        handler_ref="handler:scan",
        capability_ref="capability:scan",
        contract_version=1,
        started_at="2026-12-17T10:00:00Z",
        deadline_at="2026-12-17T10:05:00Z",
        attempt_state="running",
        task_state="running",
        task_state_version=2,
        task_digest="sha256:" + "a" * 64,
        reservation_status="active",
        command_state="running",
        claimed_by="scheduler:canonical",
    )

    class _RecoveryTransaction:
        def scan_running_attempts(self, *, scheduler_ref, command_ref=None, limit):
            assert scheduler_ref == "scheduler:canonical"
            assert command_ref is None
            assert limit == 7
            return (candidate,)

    component.binding.scheduler_handler_execution_transaction = _RecoveryTransaction()
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:scheduler",
        dest=component.name,
        payload={
            "kind": "postgresql.command",
            "schema": "missipy.postgresql.command.v1",
            "operation": "scheduler.handler_execution.recovery.scan",
            "arguments": {
                "schema": "missipy.scheduler.handler_execution_recovery_scan.v1",
                "scheduler_ref": "scheduler:canonical",
                "limit": 7,
            },
        },
    )

    response = await component.on_cell_message(event)

    result_handle = response.data_handles[0]
    result = json.loads(blocks.created[result_handle.handle_id])
    assert result == {
        "schema": "missipy.scheduler.handler_execution_recovery_scan.v1",
        "candidates": [candidate.to_mapping()],
    }
    assert response.payload["operation"] == "scheduler.handler_execution.recovery.scan"


class _CellRequester(Component):
    name = "component:postgresql-cell-requester"

    def __init__(self) -> None:
        self.cell_access = None

    def bind_cell_access(self, access) -> None:
        self.cell_access = access

    async def tick(self):
        while True:
            await asyncio.sleep(60)
            yield Event(EventType.TICK, source=self.name)

    async def context(self):
        return {"status": "ready"}


@pytest.mark.asyncio
async def test_postgresql_artifact_roundtrip_through_real_component_proxies() -> None:
    raw = (b"opaque PostgreSQL artifact payload\x00" * 2048) + b"end"
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    store = _Store()
    binding = LovePostgreSqlAuthorityBinding(
        authority_store=store,  # type: ignore[arg-type]
        shared_adapter_port=object(),  # type: ignore[arg-type]
        receipt=SimpleNamespace(sql_authority_ref="sql-authority:proxy-test"),  # type: ignore[arg-type]
    )
    binding.artifact_content_store = _FakeArtifactContentStore()
    storage_ref = _FakeArtifactContentStore.storage_ref_for_digest(digest)
    descriptor = ContextArtifactDescriptor(
        schema=CONTEXT_ARTIFACT_DESCRIPTOR_SCHEMA,
        artifact_ref="artifact:proxy-roundtrip",
        content_schema_ref="missipy.artifact.payload.v1",
        content_digest=digest,
        storage_ref=storage_ref,
        media_type="application/octet-stream",
        byte_count=len(raw),
        created_at="2026-12-15T00:00:00Z",
    )
    store.artifacts[descriptor.artifact_ref] = descriptor
    binding.artifact_content_store.content[storage_ref] = raw

    registry = Registry()
    bus = EventBus()
    dispatcher = Dispatcher(bus)
    lifecycle = LifecycleManager()
    lifecycle.register_handlers(dispatcher)
    scheduler = Scheduler(
        PriorityQueue(),
        dispatcher,
        bus,
        registry,
        context_interval=60.0,
    )
    requester_component = _CellRequester()
    requester = ComponentProxy(requester_component, scheduler)
    postgres_component = LovePostgreSqlAuthorityComponent(lambda: binding)
    postgres = ComponentProxy(postgres_component, scheduler)
    registry.register(requester.name, requester)
    registry.register(postgres.name, postgres)
    scheduler_task = asyncio.create_task(scheduler.run())

    try:
        await requester.start()
        await postgres.start()
        client = PostgreSqlCellClient(requester_component.cell_access)
        result = await client.execute(
            "context.artifact.get",
            {"artifact_ref": descriptor.artifact_ref},
        )
        handle = result["artifact_data_handle"]
        assert handle["content_schema"] == descriptor.content_schema_ref
        assert handle["size_bytes"] == len(raw)
        assert handle["hash"] == digest
        assert b"".join(client.iter_artifact_chunks(handle["handle_id"])) == raw
        client.release_artifact(handle["handle_id"])
        assert bus._memfd_deliveries == {}
        assert not postgres._owned_data_blocks
        assert not postgres._received_data_blocks
    finally:
        await requester.stop()
        await postgres.stop()
        await scheduler.shutdown()
        await scheduler_task
        bus.close()


def _admission_snapshot() -> SchedulerTaskAdmissionSqlSnapshot:
    return SchedulerTaskAdmissionSqlSnapshot(
        schema=SCHEDULER_TASK_ADMISSION_SQL_SNAPSHOT_SCHEMA,
        command_ref="scheduler-command:admission-cell",
        scheduler_ref="scheduler:canonical",
        budget_ref="scheduler-command-budget:admission-cell",
        max_scheduler_steps=16,
        consumed_scheduler_steps=3,
        max_specialist_visits=4,
        consumed_specialist_visits=1,
        max_wall_time_seconds=1800.0,
        started_at="2026-12-17T18:00:00Z",
        resource_inventory=(
            SchedulerResourceInventoryItem(
                resource_ref="resource:cpu-slot",
                capacity=8,
                reserved=3,
            ),
        ),
    )


@pytest.mark.asyncio
async def test_postgresql_component_dispatches_read_only_admission_inputs() -> None:
    component, blocks, _store = _component()
    expected = _admission_snapshot()

    class _LaunchTransaction:
        def load_task_admission_inputs(self, *, command_ref, scheduler_ref):
            assert command_ref == expected.command_ref
            assert scheduler_ref == expected.scheduler_ref
            return expected

    component._binding.scheduler_task_launch_transaction = _LaunchTransaction()
    event = Event(
        EventType.CELL_MESSAGE,
        source="component:scheduler",
        dest=component.name,
        payload={
            "kind": "postgresql.command",
            "schema": "missipy.postgresql.command.v1",
            "operation": "scheduler.task.admission.inputs.read",
            "arguments": {
                "schema": "missipy.scheduler.task_admission_inputs_read.v1",
                "command_ref": expected.command_ref,
                "scheduler_ref": expected.scheduler_ref,
            },
        },
    )

    response = await component.on_cell_message(event)

    result_handle = response.data_handles[0]
    result = json.loads(blocks.created[result_handle.handle_id])
    assert response.payload["operation"] == "scheduler.task.admission.inputs.read"
    assert result == {"snapshot": expected.to_mapping()}


@pytest.mark.asyncio
async def test_postgresql_cell_client_reads_admission_inputs_through_scheduler_cell(
) -> None:
    expected = _admission_snapshot()

    class _SchedulerCellAccess:
        async def request_cell(
            self,
            destination,
            payload,
            *,
            timeout=5.0,
            metadata=None,
        ):
            self.destination = destination
            self.payload = payload
            self.metadata = metadata
            return {
                "ok": True,
                "kind": "postgresql.result",
                "schema": "missipy.postgresql.result-envelope.v1",
                "operation": "scheduler.task.admission.inputs.read",
                "result": {"snapshot": expected.to_mapping()},
            }

    access = _SchedulerCellAccess()
    client = PostgreSqlCellClient(access)

    snapshot = await client.load_task_admission_inputs(
        command_ref=expected.command_ref,
        scheduler_ref=expected.scheduler_ref,
    )

    assert snapshot == expected
    assert access.destination == "component:love-postgresql-authority"
    assert access.payload["operation"] == "scheduler.task.admission.inputs.read"
    assert access.payload["arguments"] == {
        "schema": "missipy.scheduler.task_admission_inputs_read.v1",
        "command_ref": expected.command_ref,
        "scheduler_ref": expected.scheduler_ref,
    }
    assert access.metadata["service"] == "postgresql"


@pytest.mark.asyncio
async def test_scheduler_b_archives_and_reads_back_first_love_visit_result() -> None:
    base_revision_ref = "context-revision:love-first-result-test-root"
    authority_store = DbApiContextRevisionAuthorityStore(
        sqlite3.connect(":memory:", check_same_thread=False),
        SqlContextStorePolicy(paramstyle="qmark", auto_commit=True),
    )
    authority_store.initialize_schema()
    base_revision = ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref=base_revision_ref,
        context_ref="context:love-first-result-test-root",
        parent_revision_refs=(),
        memberships=(),
        validation_status="accepted",
        significance="material",
        created_at="2026-12-15T00:00:00Z",
    )
    authority_store.put_revision(base_revision)

    binding = LovePostgreSqlAuthorityBinding(
        authority_store=authority_store,  # type: ignore[arg-type]
        shared_adapter_port=object(),  # type: ignore[arg-type]
        receipt=SimpleNamespace(sql_authority_ref="sql-authority:first-result-test"),
    )
    binding.artifact_content_store = _FakeArtifactContentStore()
    component = LovePostgreSqlAuthorityComponent(lambda: binding)

    registry = Registry()
    bus = EventBus()
    dispatcher = Dispatcher(bus)
    lifecycle = LifecycleManager()
    lifecycle.register_handlers(dispatcher)
    scheduler = Scheduler(
        PriorityQueue(),
        dispatcher,
        bus,
        registry,
        context_interval=60.0,
    )
    proxy = ComponentProxy(component, scheduler)
    registry.register(proxy.name, proxy)
    scheduler_task = asyncio.create_task(scheduler.run())

    scheduler_ref = "scheduler:main"
    command_ref = "scheduler-command:love-first-result-test"
    scheduler_task_ref = "scheduler-task:love-first-result-test"
    attempt_ref = "scheduler-attempt:love-first-result-test"
    reservation_ref = "scheduler-reservation:love-first-result-test"
    scheduler_result_ref = "scheduler-task-result:love-first-result-test"
    specialist_task_ref = "specialist-task:love-first-result-test"
    study_ref = "love-study:love-first-result-test"
    work_package_ref = "github-research-work-package:love-first-result-test"
    visit_ref = "laboratory-visit:love-first-result-test"
    specialist_ref = LOVE_CONCEPT_AFFECT_SPECIALIST_REF
    laboratory_ref = LOVE_STUDIES_LABORATORY_REF
    output_contract_ref = LOVE_CONCEPT_AFFECT_ANALYSIS_CONTRACT_REF
    result = LaboratoryVisitResult(
        schema=LABORATORY_VISIT_RESULT_SCHEMA,
        visit_ref=visit_ref,
        laboratory_ref=laboratory_ref,
        specialist_ref=specialist_ref,
        status="completed",
        output_contract_ref=output_contract_ref,
        machine_result={
            "schema": "missipy.love.concept_affect_analysis.v1",
            "analysis_ref": "love-analysis:love-first-result-test",
            "study_ref": study_ref,
            "specialist_ref": specialist_ref,
            "context_revision_ref": base_revision_ref,
            "findings": [],
            "concepts": [],
            "affects": [],
            "uncertainties": [],
            "contradictions": [],
            "limitations": [],
            "recommendations": [],
            "evidence_refs": ["artifact:love-first-result-source"],
            "artifact_refs": [],
            "local_synthesis": None,
            "contribution_kind": "domain_analysis",
        },
        human_representation="Analyse conceptuelle et affective de test.",
        confidence=0.74,
        evidence_refs=("artifact:love-first-result-source",),
    )
    handler_mapping = {
        "schema": "missipy.github.research_love_first_visit_dispatch.v1",
        "valid": True,
        "status": "first-specialist-completed",
        "work_package_ref": work_package_ref,
        "surface": {
            "study": {"study_ref": study_ref},
            "first_task": {
                "task_ref": specialist_task_ref,
                "specialist_ref": specialist_ref,
                "expected_output_contract_ref": output_contract_ref,
            },
            "first_visit": {
                "visit_ref": visit_ref,
                "specialist_ref": specialist_ref,
                "laboratory_ref": laboratory_ref,
                "expected_output_contract_ref": output_contract_ref,
            },
        },
        "scheduler_receipt": {
            "execution": {"result": result.to_mapping()},
        },
    }
    handler_result = SimpleNamespace(to_mapping=lambda: handler_mapping)

    try:
        for _ in range(256):
            if scheduler.running:
                break
            await asyncio.sleep(0)
        assert scheduler.running
        await proxy.start()
        client = PostgreSqlCellClient(scheduler)
        receipt = await persist_github_research_love_first_visit_result(
            client=client,
            handler_result=handler_result,
            scheduler_ref=scheduler_ref,
            command_ref=command_ref,
            scheduler_task_ref=scheduler_task_ref,
            attempt_ref=attempt_ref,
            reservation_ref=reservation_ref,
            scheduler_result_ref=scheduler_result_ref,
            base_revision_ref=base_revision_ref,
            created_at="2026-12-21T00:00:00Z",
        )

        assert receipt.readback_verified is True
        assert receipt.scheduler_task_ref == scheduler_task_ref
        assert receipt.attempt_ref == attempt_ref
        assert receipt.visit_ref == visit_ref
        assert receipt.output_contract_ref == output_contract_ref
        assert receipt.content_digest.startswith("sha256:")
        assert receipt.byte_count > 0
        persisted_revision = authority_store.get_revision(receipt.revision_ref)
        assert persisted_revision is not None
        assert persisted_revision.context_ref == base_revision.context_ref
        assert persisted_revision.parent_revision_refs == (base_revision_ref,)
        persisted_artifact = authority_store.get_artifact(receipt.artifact_ref)
        assert persisted_artifact is not None
        assert persisted_artifact.producer_task_ref == scheduler_task_ref

        replayed = await persist_github_research_love_first_visit_result(
            client=client,
            handler_result=handler_result,
            scheduler_ref=scheduler_ref,
            command_ref=command_ref,
            scheduler_task_ref=scheduler_task_ref,
            attempt_ref=attempt_ref,
            reservation_ref=reservation_ref,
            scheduler_result_ref=scheduler_result_ref,
            base_revision_ref=base_revision_ref,
            created_at="2026-12-21T00:00:00Z",
        )
        assert replayed.artifact_ref == receipt.artifact_ref
        assert replayed.revision_ref == receipt.revision_ref
        assert replayed.content_digest == receipt.content_digest

        binding.artifact_content_store.corrupt_reads = True
        with pytest.raises(GitHubResearchLoveIntermediateResultError):
            await persist_github_research_love_first_visit_result(
                client=client,
                handler_result=handler_result,
                scheduler_ref=scheduler_ref,
                command_ref=command_ref,
                scheduler_task_ref=scheduler_task_ref,
                attempt_ref=attempt_ref,
                reservation_ref=reservation_ref,
                scheduler_result_ref=scheduler_result_ref,
                base_revision_ref=base_revision_ref,
                created_at="2026-12-21T00:00:00Z",
            )
        assert bus._memfd_deliveries == {}
        assert not proxy._owned_data_blocks
        assert not proxy._received_data_blocks
    finally:
        if proxy.state.value not in {"stopped", "created"}:
            await proxy.stop()
        await scheduler.shutdown()
        await scheduler_task
        bus.close()
        authority_store.close()
