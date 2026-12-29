from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

import context.sdf_research_specialist_component_0301 as sdf_module
from context.sdf_research_specialist_component_0301 import (
    SDFResearchSpecialistComponent,
)
from context.specialist_e5_component import (
    SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_KIND,
    SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_SCHEMA,
    SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_KIND,
    SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_SCHEMA,
    SPECIALIST_SDF_E5_COMPONENT_REF,
)
from contracts.event import Event, EventType
from contracts.specialist_e5_profile import SpecialistE5Profile
from contracts.specialist_memory_space import SpecialistMemorySpace

_RUNTIME_IDENTITY = {
    "model_id": "intfloat/multilingual-e5-small",
    "model_revision": "sha256:84a035b57d3cce4d726e1fa00ba16228c0c53eb2691f05a51c717703f1390d51",
    "tokenizer_id": "intfloat/multilingual-e5-small",
    "tokenizer_revision": "sha256:0c10249bc03774342609a9a0a42821cc12b19866501b3cc056bf13777d7c2587",
    "preprocessing_revision": "missipy-e5-preprocess-v1",
    "pooling": "mean",
    "dimension": 384,
    "normalized": True,
    "query_prefix": "query:",
    "passage_prefix": "passage:",
    "max_sequence_length": 128,
    "distance_metric": "cosine",
}


class _DataBlocks:
    def create(self, *_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("memory provisioning does not allocate data blocks")

    def read(self, *_args: Any, **_kwargs: Any) -> bytes:
        raise AssertionError("memory provisioning does not read data blocks")

    def release(self, *_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("memory provisioning does not release data blocks")

    def iter_chunks(self, *_args: Any, **_kwargs: Any) -> Any:
        return iter(())


class _CellAccess:
    component_ref = "component:sdf-research-specialist"
    data_blocks = _DataBlocks()

    def __init__(self) -> None:
        self.identity_requests = 0

    async def request_cell(
        self,
        destination: str,
        payload: dict[str, object],
        *,
        timeout: float,
        metadata: dict[str, object],
    ) -> Event:
        assert destination == SPECIALIST_SDF_E5_COMPONENT_REF
        assert payload == {
            "kind": SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_KIND,
            "schema": SPECIALIST_E5_RUNTIME_IDENTITY_COMMAND_SCHEMA,
            "operation": "runtime_identity",
        }
        assert timeout == sdf_module.SDF_E5_RUNTIME_IDENTITY_TIMEOUT_SECONDS
        assert metadata["request_purpose"] == "specialist_memory_profile_provisioning"
        assert metadata["data_operation"] == "e5.specialist_memory.runtime_identity"
        self.identity_requests += 1
        return Event(
            type=EventType.CELL_MESSAGE,
            source=SPECIALIST_SDF_E5_COMPONENT_REF,
            dest=self.component_ref,
            payload={
                "kind": SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_KIND,
                "schema": SPECIALIST_E5_RUNTIME_IDENTITY_RESULT_SCHEMA,
                "specialist_ref": "specialist:sdf",
                "runtime_identity": dict(_RUNTIME_IDENTITY),
                "cloud_fallback": False,
            },
        )

    def specialist_ref_for(self, _component_ref: str) -> str | None:
        return "specialist:sdf"


class _PostgreSqlCellClient:
    store: _MemoryStore

    def __init__(self, _access: object) -> None:
        pass

    async def get_specialist_memory_space(self, memory_space_ref: str) -> Any | None:
        return self.store.snapshots.get(memory_space_ref)

    async def put_specialist_memory_space(
        self,
        memory_space: SpecialistMemorySpace,
        profiles: tuple[SpecialistE5Profile, ...],
        *,
        created_at: str,
        provenance_refs: tuple[str, ...],
    ) -> dict[str, object]:
        self.store.put_calls += 1
        self.store.created_at = created_at
        self.store.provenance_refs = provenance_refs
        snapshot = SimpleNamespace(
            memory_space=memory_space,
            profiles=tuple(profiles),
            revision=SimpleNamespace(
                revision_ref="context-revision:sdf-personal-memory-v1",
                validation_status="accepted",
            ),
            provenance_refs=tuple(provenance_refs),
        )
        self.store.snapshots[memory_space.memory_space_ref] = snapshot
        return {
            "memory_space_ref": memory_space.memory_space_ref,
            "revision_ref": snapshot.revision.revision_ref,
            "profile_refs": list(memory_space.profile_refs),
            "provenance_refs": list(provenance_refs),
            "validation_status": "accepted",
            "idempotent_readback": True,
        }


class _MemoryStore:
    def __init__(self) -> None:
        self.snapshots: dict[str, Any] = {}
        self.put_calls = 0
        self.created_at: str | None = None
        self.provenance_refs: tuple[str, ...] = ()


@pytest.mark.asyncio
async def test_sdf_provisions_versioned_personal_memory_and_replays_idempotently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _MemoryStore()
    monkeypatch.setattr(
        sdf_module,
        "PostgreSqlCellClient",
        lambda access: _set_store_and_build_client(store, access),
    )
    component = SDFResearchSpecialistComponent()
    cell_access = _CellAccess()
    component.bind_cell_access(cell_access)

    provenance = (
        "context-revision:sdf-intake-v1",
        "github-request:sdf-human-request-v1",
        "artifact:sdf-subject-v1",
        "research-work-package:sdf-work-package-v1",
        "proposal:sdf-proposal-v1",
    )
    first = await component.provision_personal_memory_space(
        provenance_refs=provenance,
        created_at="2026-12-22T21:00:00Z",
    )

    assert first["created"] is True
    assert first["validation_status"] == "accepted"
    assert first["profile_count"] == 6
    memory_space_ref = first["memory_space_ref"]
    assert isinstance(memory_space_ref, str)
    assert memory_space_ref.startswith("specialist-memory-space:sdf-personal-e5-")
    assert store.put_calls == 1
    assert store.provenance_refs == provenance
    assert store.created_at == "2026-12-22T21:00:00Z"

    snapshot = next(iter(store.snapshots.values()))
    assert snapshot.memory_space.scope == "personal"
    assert snapshot.memory_space.owner_specialist_ref == "specialist:sdf"
    assert tuple(profile.memory_type for profile in snapshot.profiles) == (
        "concepts",
        "methods",
        "evidence",
        "experiences",
        "problems",
        "evaluation",
    )
    assert all(
        profile.specialist_ref == "specialist:sdf"
        and profile.embedding_space.model_revision
        == _RUNTIME_IDENTITY["model_revision"]
        and profile.embedding_space.tokenizer_revision
        == _RUNTIME_IDENTITY["tokenizer_revision"]
        for profile in snapshot.profiles
    )
    assert len({
        profile.embedding_space.embedding_space_ref
        for profile in snapshot.profiles
    }) == 1
    assert len({profile.instance_ref for profile in snapshot.profiles}) == 6

    second = await component.provision_personal_memory_space(
        provenance_refs=("context-revision:sdf-intake-v2",),
        created_at="2026-12-22T22:00:00Z",
    )
    assert second["created"] is False
    assert second["revision_ref"] == first["revision_ref"]
    assert store.put_calls == 1
    assert cell_access.identity_requests == 2


def _set_store_and_build_client(
    store: _MemoryStore,
    access: object,
) -> _PostgreSqlCellClient:
    _PostgreSqlCellClient.store = store
    return _PostgreSqlCellClient(access)
