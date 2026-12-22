from __future__ import annotations

import asyncio
import copy
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

import pytest

from context.postgresql_cell_client_0287 import (
    PostgreSqlCellClient,
    PostgreSqlCellClientError,
)
from contracts.component_hierarchy import ComponentHierarchy, ComponentPlacement
from contracts.data_handle import DataHandle
from contracts.specialist_e5_profile import (
    E5EmbeddingSpace,
    SpecialistE5Profile,
)
from contracts.specialist_memory_space import SpecialistMemorySpace


class _MemoryAuthorityClient(PostgreSqlCellClient):
    """In-memory SQL authority protocol double; no PostgreSQL connection."""

    def __init__(self, owner_specialist_ref: str = "specialist:sdf") -> None:
        self.objects: dict[str, dict[str, object]] = {}
        self.revisions: dict[str, dict[str, object]] = {}
        self._access = _MemoryAuthorityAccess(owner_specialist_ref)

    async def execute(
        self,
        operation: str,
        arguments: Mapping[str, Any],
        *,
        data_handles: tuple[DataHandle, ...] = (),
    ) -> dict[str, Any]:
        _ = data_handles
        if operation == "context.object.put":
            item = copy.deepcopy(dict(arguments))
            object_ref = str(item["object_ref"])
            previous = self.objects.get(object_ref)
            if previous is not None and previous != item:
                raise RuntimeError("immutable object conflict")
            self.objects[object_ref] = item
            return {
                "entity_ref": object_ref,
                "inserted": previous is None,
                "idempotent_replay": previous is not None,
            }
        if operation == "context.revision.put":
            item = copy.deepcopy(dict(arguments))
            revision_ref = str(item["revision_ref"])
            previous = self.revisions.get(revision_ref)
            if previous is not None and previous != item:
                raise RuntimeError("immutable revision conflict")
            self.revisions[revision_ref] = item
            return {
                "entity_ref": revision_ref,
                "inserted": previous is None,
                "idempotent_replay": previous is not None,
            }
        if operation == "context.revision.get":
            revision_ref = str(arguments["revision_ref"])
            return {
                "revision": copy.deepcopy(self.revisions.get(revision_ref))
            }
        if operation == "context.revision.bundle.read":
            revision_ref = str(arguments["revision_ref"])
            revision = self.revisions.get(revision_ref)
            if revision is None:
                raise RuntimeError("unknown revision")
            memberships = revision["memberships"]
            refs = {
                str(item["object_ref"])
                for item in memberships
                if isinstance(item, Mapping)
            }
            return {
                "revision": copy.deepcopy(revision),
                "objects": [
                    copy.deepcopy(self.objects[ref])
                    for ref in sorted(refs)
                    if ref in self.objects
                ],
                "artifacts": [],
                "relations": [],
                "projections": [],
            }
        raise AssertionError(f"unexpected PostgreSQL operation: {operation}")


class _MemoryAuthorityAccess:
    def __init__(self, owner_specialist_ref: str) -> None:
        self.component_ref = "component:sdf-memory-space-writer"
        self.component_hierarchy = ComponentHierarchy(
            placements=(
                ComponentPlacement(
                    component_ref=self.component_ref,
                    parent_component_ref="component:sdf-memory-owner",
                ),
                ComponentPlacement(component_ref="component:sdf-memory-owner"),
            )
        )
        self._owner_specialist_ref = owner_specialist_ref

    def specialist_ref_for(self, component_ref: str) -> str | None:
        if component_ref == "component:sdf-memory-owner":
            return self._owner_specialist_ref
        return None


def _profile() -> SpecialistE5Profile:
    return SpecialistE5Profile(
        profile_ref="specialist-e5-profile:sdf-methods-v1",
        specialist_ref="specialist:sdf",
        instance_ref="e5-instance:sdf-methods-1",
        memory_type="methods",
        embedding_space=E5EmbeddingSpace(
            embedding_space_ref="embedding-space:e5-small-v1",
            model_id="intfloat/multilingual-e5-small",
            model_revision="sha256:model-revision",
            tokenizer_id="intfloat/multilingual-e5-small",
            tokenizer_revision="sha256:tokenizer-revision",
            preprocessing_revision="missipy-e5-preprocess-v1",
            pooling="mean",
            dimension=384,
            normalized=True,
            query_prefix="query:",
            passage_prefix="passage:",
            max_sequence_length=128,
        ),
    )


def _memory_space(profile: SpecialistE5Profile) -> SpecialistMemorySpace:
    return SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:sdf-personal",
        scope="personal",
        profile_refs=(profile.profile_ref,),
        owner_specialist_ref="specialist:sdf",
    )


def test_memory_space_and_e5_profiles_persist_read_back_and_replay() -> None:
    client = _MemoryAuthorityClient()
    profile = _profile()
    space = _memory_space(profile)

    first = asyncio.run(
        client.put_specialist_memory_space(
            space,
            (profile,),
            created_at="2026-12-20T12:00:00Z",
            provenance_refs=(
                "research-work-package:issue-79",
                "evidence:owner-memory-definition",
            ),
        )
    )
    replay = asyncio.run(
        client.put_specialist_memory_space(
            space,
            (profile,),
            created_at="2026-12-20T12:00:00Z",
            provenance_refs=(
                "research-work-package:issue-79",
                "evidence:owner-memory-definition",
            ),
        )
    )
    restored = asyncio.run(
        client.get_specialist_memory_space(space.memory_space_ref)
    )

    assert first == replay
    assert first["validation_status"] == "accepted"
    assert first["idempotent_readback"] is True
    assert restored is not None
    assert restored.memory_space == space
    assert restored.profiles == (profile,)
    assert restored.provenance_refs == (
        "research-work-package:issue-79",
        "evidence:owner-memory-definition",
    )
    assert restored.revision.validation_status == "accepted"
    assert restored.revision.metadata["memory_space_digest"] == (
        restored.memory_space_digest
    )
    assert set(client.objects) == {space.memory_space_ref, profile.profile_ref}
    assert len(client.revisions) == 1


def test_memory_space_write_rejects_a_foreign_specialist_caller() -> None:
    client = _MemoryAuthorityClient(owner_specialist_ref="specialist:other")
    profile = _profile()
    space = _memory_space(profile)

    with pytest.raises(
        PostgreSqlCellClientError,
        match="not a child of its declared owner specialist",
    ):
        asyncio.run(
            client.put_specialist_memory_space(
                space,
                (profile,),
                created_at="2026-12-20T12:00:00Z",
                provenance_refs=("evidence:owner-memory-definition",),
            )
        )

    assert client.objects == {}
    assert client.revisions == {}


def test_memory_space_write_rejects_unverified_scientist_identity_link() -> None:
    client = _MemoryAuthorityClient()
    profile = _profile()
    space = replace(
        _memory_space(profile),
        owner_scientist_ref="research-scientist:sdf",
    )

    with pytest.raises(
        PostgreSqlCellClientError,
        match="separately verified identity binding",
    ):
        asyncio.run(
            client.put_specialist_memory_space(
                space,
                (profile,),
                created_at="2026-12-20T12:00:00Z",
                provenance_refs=("evidence:owner-memory-definition",),
            )
        )

    assert client.objects == {}
    assert client.revisions == {}


def test_memory_space_read_rejects_tampered_sql_object_body() -> None:
    client = _MemoryAuthorityClient()
    profile = _profile()
    space = _memory_space(profile)
    asyncio.run(
        client.put_specialist_memory_space(
            space,
            (profile,),
            created_at="2026-12-20T12:00:00Z",
            provenance_refs=("evidence:owner-memory-definition",),
        )
    )

    client.objects[space.memory_space_ref]["body"] = "{}"

    with pytest.raises(PostgreSqlCellClientError, match="digest invalide"):
        asyncio.run(client.get_specialist_memory_space(space.memory_space_ref))


def test_memory_space_read_rejects_missing_declared_profile() -> None:
    client = _MemoryAuthorityClient()
    profile = _profile()
    space = _memory_space(profile)
    asyncio.run(
        client.put_specialist_memory_space(
            space,
            (profile,),
            created_at="2026-12-20T12:00:00Z",
            provenance_refs=("evidence:owner-memory-definition",),
        )
    )

    del client.objects[profile.profile_ref]

    with pytest.raises(PostgreSqlCellClientError, match="exactement l'espace"):
        asyncio.run(client.get_specialist_memory_space(space.memory_space_ref))


def test_memory_space_definition_cannot_be_replayed_with_changed_provenance() -> None:
    client = _MemoryAuthorityClient()
    profile = _profile()
    space = _memory_space(profile)
    asyncio.run(
        client.put_specialist_memory_space(
            space,
            (profile,),
            created_at="2026-12-20T12:00:00Z",
            provenance_refs=("evidence:owner-memory-definition",),
        )
    )

    with pytest.raises(RuntimeError, match="immutable revision conflict"):
        asyncio.run(
            client.put_specialist_memory_space(
                space,
                (profile,),
                created_at="2026-12-20T12:00:00Z",
                provenance_refs=("evidence:different-owner-definition",),
            )
        )
