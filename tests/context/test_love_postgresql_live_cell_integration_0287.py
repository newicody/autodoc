"""Opt-in live PostgreSQL cellular integration test.

Set AUTODOC_RUN_POSTGRESQL_INTEGRATION=1 to use the protected installed
runtime configuration and the locally running PostgreSQL service. The test
writes and reads one deterministic, idempotent CAS artifact through the real
component-proxy/memfd path.
"""
from __future__ import annotations

import asyncio
import hashlib
import os

import pytest

from context.love_manual_runtime_configuration_0287 import (
    load_manual_installed_runtime_settings,
)
from context.love_postgresql_authority_binding_0287 import (
    open_love_postgresql_authority,
)
from context.love_postgresql_authority_component_0287 import (
    LovePostgreSqlAuthorityComponent,
)
from context.postgresql_cell_client_0287 import PostgreSqlCellClient
from contracts.component import Component
from contracts.event import Event, EventType
from kernel.dispatcher import Dispatcher
from kernel.event_bus import EventBus
from kernel.lifecycle import LifecycleManager
from kernel.queue import PriorityQueue
from kernel.registry import Registry
from kernel.scheduler import Scheduler
from runtime.component import ComponentProxy

pytestmark = pytest.mark.skipif(
    os.environ.get("AUTODOC_RUN_POSTGRESQL_INTEGRATION") != "1",
    reason="set AUTODOC_RUN_POSTGRESQL_INTEGRATION=1 for the live PostgreSQL test",
)


class _LiveCellRequester(Component):
    name = "component:postgresql-live-integration-requester"

    def __init__(self) -> None:
        self.cell_access = None

    def bind_cell_access(self, access) -> None:
        self.cell_access = access

    async def context(self) -> dict[str, object]:
        return {"status": "ready"}

    async def tick(self):
        while True:
            await asyncio.sleep(60)
            yield Event(EventType.TICK, source=self.name)


@pytest.mark.asyncio
async def test_live_postgresql_read_and_cas_memfd_roundtrip() -> None:
    settings = load_manual_installed_runtime_settings()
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
    requester_component = _LiveCellRequester()
    requester = ComponentProxy(requester_component, scheduler)
    postgres_component = LovePostgreSqlAuthorityComponent(
        lambda: open_love_postgresql_authority(settings)
    )
    postgres = ComponentProxy(postgres_component, scheduler)
    registry.register(requester.name, requester)
    registry.register(postgres.name, postgres)
    scheduler_task = asyncio.create_task(scheduler.run())

    try:
        await requester.start()
        await postgres.start()
        client = PostgreSqlCellClient(requester_component.cell_access)

        revision_result = await client.execute(
            "context.revision.get",
            {"revision_ref": settings.base_revision_ref},
        )
        revision = revision_result.get("revision")
        assert isinstance(revision, dict)
        assert revision.get("revision_ref") == settings.base_revision_ref

        bundle = await client.execute(
            "context.revision.bundle.read",
            {"revision_ref": settings.base_revision_ref},
        )
        assert isinstance(bundle, dict)
        assert bundle

        # A fixed identity plus fixed bytes makes reruns safe: the SQL
        # descriptor write is idempotent and the CAS object is content-addressed.
        artifact_bytes = (
            b"Autodoc live PostgreSQL/CAS integration payload v1\n"
            b"Transport: EventBus JSON envelope + raw memfd block\n"
        )
        artifact_digest = "sha256:" + hashlib.sha256(artifact_bytes).hexdigest()
        artifact_ref = "artifact:postgresql-live-cas-integration-v1"
        content_schema = "missipy.integration.artifact_payload.v1"
        input_handle = requester_component.cell_access.data_blocks.create(
            artifact_bytes,
            content_schema=content_schema,
            zone="postgresql-integration-input",
        )
        try:
            put_result = await client.execute(
                "context.artifact.put",
                {
                    "schema": "missipy.context.artifact_descriptor.v1",
                    "artifact_ref": artifact_ref,
                    "content_schema_ref": content_schema,
                    "content_digest": artifact_digest,
                    "storage_ref": "cas:" + artifact_digest,
                    "media_type": "application/octet-stream",
                    "byte_count": len(artifact_bytes),
                    "created_at": "2026-12-15T00:00:00Z",
                    "metadata": {
                        "purpose": "live-postgresql-cas-integration",
                        "test_version": 1,
                    },
                    "input_handle_id": input_handle.handle_id,
                },
                data_handles=(input_handle,),
            )
            assert put_result.get("entity_ref") == artifact_ref
        finally:
            requester_component.cell_access.data_blocks.release(
                input_handle.handle_id
            )

        artifact_result = await client.execute(
            "context.artifact.get",
            {"artifact_ref": artifact_ref},
        )
        artifact = artifact_result.get("artifact")
        assert isinstance(artifact, dict)
        handle = artifact_result["artifact_data_handle"]
        try:
            chunks = client.iter_artifact_chunks(handle["handle_id"])
            digest = hashlib.sha256()
            byte_count = 0
            recovered = bytearray()
            for chunk in chunks:
                digest.update(chunk)
                byte_count += len(chunk)
                recovered.extend(chunk)
            assert bytes(recovered) == artifact_bytes
            assert byte_count == artifact["byte_count"] == len(artifact_bytes)
            assert "sha256:" + digest.hexdigest() == artifact["content_digest"]
            assert artifact["artifact_ref"] == artifact_ref
        finally:
            client.release_artifact(handle["handle_id"])
    finally:
        await requester.stop()
        await postgres.stop()
        await scheduler.shutdown()
        await scheduler_task
        bus.close()
