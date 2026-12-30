from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

from context.configured_laboratory_component_0289 import EXPECTED_LABORATORY_IDS
from context.sdf_laboratory_catalog_0303 import (
    SDF_LABORATORY_COMPONENT_REFS,
    build_sdf_laboratory_catalog_snapshot,
)
from context.sdf_research_specialist_component_0301 import (
    SDFResearchSpecialistComponent,
)
from contracts.event import Event, EventType

SDF_COMPONENT_REF = "component:sdf-research-specialist"
STAMP = "2026-12-21T12:00:00+00:00"
INVOCATION_REF = "sdf-intake-invocation:test"


def _context(component_ref: str) -> dict[str, object]:
    laboratory_id = component_ref.removeprefix("component:laboratory-")
    return {
        "schema": "missipy.configured_laboratory_context.v1",
        "component_ref": component_ref,
        "laboratory_ref": f"laboratory:{laboratory_id}",
        "display_name": laboratory_id.replace("-", " ").title(),
        "domain": laboratory_id,
        "role": "configured research laboratory",
        "enabled": True,
        "availability": "declared",
        "capabilities": [f"{laboratory_id}.declared-capability"],
        "software": [
            {
                "software_ref": f"software:{laboratory_id}",
                "probe_kind": "command",
                "target": "example-tool",
                "purpose": "probe only",
                "available": True,
                "resolved_path": "/usr/bin/example-tool",
            }
        ],
        "software_probe_count": 1,
        "software_available_count": 1,
        "load": {
            "status": "not_connected",
            "active_visits": None,
            "queued_visits": None,
            "reason": "laboratory visit execution is not yet bound to a provider",
        },
        "config_digest": "a" * 64,
        "observed_at": STAMP,
        "config_error": None,
        "execution_backend": "not_configured",
        "execution_authority": "scheduler",
    }


def _response(
    component_ref: str,
    *,
    sdf_component_ref: str = SDF_COMPONENT_REF,
    context: Mapping[str, object] | None = None,
) -> Event:
    return Event(
        EventType.CELL_MESSAGE,
        source=component_ref,
        dest=sdf_component_ref,
        payload={
            "ok": True,
            "context": (
                dict(context) if context is not None else _context(component_ref)
            ),
        },
    )


class _DataBlocks:
    def __init__(self) -> None:
        self.released: list[str] = []

    def create(
        self,
        data: bytes,
        *,
        content_schema: str,
        zone: str,
        handle_id: str | None = None,
    ) -> Any:
        del data, content_schema, zone, handle_id
        raise AssertionError("catalogue discovery must not invoke E5 embedding")

    def read(self, handle_id: str) -> bytes:
        raise AssertionError(f"catalogue discovery must not read E5 block {handle_id}")

    @staticmethod
    def iter_chunks(handle_id: str):
        raise KeyError(handle_id)

    def release(self, handle_id: str) -> None:
        self.released.append(handle_id)


class _CellAccess:
    component_ref = SDF_COMPONENT_REF
    data_blocks = _DataBlocks()

    def __init__(
        self,
        *,
        failing_ref: str | None = None,
        binary_ref: str | None = None,
    ) -> None:
        self.failing_ref = failing_ref
        self.binary_ref = binary_ref
        self.requests: list[tuple[str, dict[str, object]]] = []
        self.data_blocks = _DataBlocks()

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float = 5.0,
        metadata: dict[str, object] | None = None,
        data_handles: tuple[Any, ...] = (),
    ) -> Event:
        del timeout, metadata, data_handles
        self.requests.append((destination, dict(payload)))
        if destination == self.failing_ref:
            raise TimeoutError("laboratory context request timed out")
        response = _response(destination)
        if destination == self.binary_ref:
            from contracts.data_handle import DATA_HANDLE_SCHEMA, DataHandle

            handle = DataHandle(
                schema=DATA_HANDLE_SCHEMA,
                handle_id="unexpected:block",
                storage="memfd",
                uri="memfd://unexpected",
                content_schema="missipy.test.unexpected.v1",
                size_bytes=1,
                hash="0" * 64,
                producer=destination,
                zone="component",
                created_at="2026-12-21T12:00:00Z",
            )
            response = Event(
                EventType.CELL_MESSAGE,
                source=destination,
                dest=SDF_COMPONENT_REF,
                payload=response.payload,
                data_handles=(handle,),
            )
        return response


def test_laboratory_component_refs_match_the_canonical_ten_lab_catalogue() -> None:
    assert tuple(
        ref.removeprefix("component:laboratory-")
        for ref in SDF_LABORATORY_COMPONENT_REFS
    ) == EXPECTED_LABORATORY_IDS


def test_catalogue_snapshot_keeps_declared_labs_distinct_from_providers() -> None:
    responses = {
        component_ref: _response(component_ref)
        for component_ref in SDF_LABORATORY_COMPONENT_REFS
    }
    snapshot = build_sdf_laboratory_catalog_snapshot(
        INVOCATION_REF,
        responses,
        captured_at=STAMP,
        sdf_component_ref=SDF_COMPONENT_REF,
    )

    assert snapshot.complete is True
    assert len(snapshot.entries) == len(EXPECTED_LABORATORY_IDS)
    assert snapshot.failed_component_refs == ()
    assert all(item.availability == "declared" for item in snapshot.entries)
    assert all(item.load_status == "not_connected" for item in snapshot.entries)
    assert all(item.execution_backend == "not_configured" for item in snapshot.entries)
    assert all(
        item.software_probe_count == 1 for item in snapshot.entries
    )
    assert all(
        item.software_probes[0].target == "example-tool"
        for item in snapshot.entries
    )
    assert all(
        item.to_mapping()["execution_eligibility"] == "not_proven"
        for item in snapshot.entries
    )


def test_catalogue_snapshot_rejects_mismatched_laboratory_identity() -> None:
    responses = {
        component_ref: _response(component_ref)
        for component_ref in SDF_LABORATORY_COMPONENT_REFS
    }
    first = SDF_LABORATORY_COMPONENT_REFS[0]
    forged = _context(first)
    forged["laboratory_ref"] = "laboratory:physics"
    responses[first] = _response(first, context=forged)

    snapshot = build_sdf_laboratory_catalog_snapshot(
        INVOCATION_REF,
        responses,
        captured_at=STAMP,
        sdf_component_ref=SDF_COMPONENT_REF,
    )

    assert snapshot.complete is False
    assert snapshot.failed_component_refs == (first,)
    assert len(snapshot.entries) == len(EXPECTED_LABORATORY_IDS) - 1


def test_sdf_discovers_laboratories_only_through_cell_messages() -> None:
    component = SDFResearchSpecialistComponent()
    access = _CellAccess()
    component.bind_cell_access(access)

    snapshot = asyncio.run(
        component.discover_laboratory_catalog(
            invocation_ref=INVOCATION_REF,
            captured_at=STAMP,
        )
    )

    assert snapshot.complete is True
    assert tuple(item[0] for item in access.requests) == SDF_LABORATORY_COMPONENT_REFS
    assert all(
        payload == {"kind": "laboratory.context.request"}
        for _, payload in access.requests
    )
    context = asyncio.run(component.context())
    catalogue = context["laboratory_catalog"]
    assert isinstance(catalogue, Mapping)
    assert catalogue["digest"] == snapshot.digest


def test_sdf_releases_unexpected_binary_blocks_and_marks_lab_failed() -> None:
    component = SDFResearchSpecialistComponent()
    binary_ref = SDF_LABORATORY_COMPONENT_REFS[2]
    access = _CellAccess(binary_ref=binary_ref)
    component.bind_cell_access(access)

    snapshot = asyncio.run(
        component.discover_laboratory_catalog(
            invocation_ref=INVOCATION_REF,
            captured_at=STAMP,
        )
    )

    assert snapshot.complete is False
    assert snapshot.failed_component_refs == (binary_ref,)
    assert access.data_blocks.released == ["unexpected:block"]


def test_sdf_catalogue_discovery_preserves_failures_without_claiming_readiness() -> None:
    component = SDFResearchSpecialistComponent()
    failing_ref = SDF_LABORATORY_COMPONENT_REFS[4]
    access = _CellAccess(failing_ref=failing_ref)
    component.bind_cell_access(access)

    snapshot = asyncio.run(
        component.discover_laboratory_catalog(
            invocation_ref=INVOCATION_REF,
            captured_at=STAMP,
        )
    )

    assert snapshot.complete is False
    assert snapshot.failed_component_refs == (failing_ref,)
    assert all(
        item.to_mapping()["execution_eligibility"] == "not_proven"
        for item in snapshot.entries
    )
