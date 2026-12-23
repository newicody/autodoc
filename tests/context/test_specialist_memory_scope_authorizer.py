from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import replace
from typing import cast

from context.context_revision_sql_authority_0287 import (
    CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
    CONTEXT_REVISION_SCHEMA,
    ContextRevision,
    ContextRevisionMembership,
)
from context.postgresql_cell_client_0287 import (
    PostgreSqlCellClient,
    SpecialistMemorySpaceSqlSnapshot,
)
from context.specialist_memory_scope_authorizer import (
    PostgreSqlSpecialistMemoryScopeAuthorizer,
)
from contracts.component_hierarchy import ComponentHierarchy
from contracts.specialist_e5_profile import E5EmbeddingSpace, SpecialistE5Profile
from contracts.specialist_memory_space import SpecialistMemorySpace
from kernel.registry import Registry
from runtime.component import ComponentProxy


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


def _space(profile: SpecialistE5Profile) -> SpecialistMemorySpace:
    return SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:sdf-personal",
        scope="personal",
        profile_refs=(profile.profile_ref,),
        owner_specialist_ref="specialist:sdf",
    )


def _snapshot(
    space: SpecialistMemorySpace,
    profile: SpecialistE5Profile | tuple[SpecialistE5Profile, ...],
) -> SpecialistMemorySpaceSqlSnapshot:
    profiles = (profile,) if isinstance(profile, SpecialistE5Profile) else profile
    encoded = json.dumps(
        space.to_mapping(),
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    digest = "sha256:" + hashlib.sha256(encoded).hexdigest()
    provenance = ("evidence:owner-memory-definition",)
    revision = ContextRevision(
        schema=CONTEXT_REVISION_SCHEMA,
        revision_ref="context-revision:specialist-memory-auth-v1",
        context_ref="context:specialist-memory-auth",
        parent_revision_refs=(),
        memberships=(
            ContextRevisionMembership(
                schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                object_ref=space.memory_space_ref,
                state="active",
            ),
            *(
                ContextRevisionMembership(
                    schema=CONTEXT_REVISION_MEMBERSHIP_SCHEMA,
                    object_ref=item.profile_ref,
                    state="active",
                )
                for item in profiles
            ),
        ),
        validation_status="accepted",
        significance="material",
        evidence_refs=provenance,
        producer_specialist_ref=space.owner_specialist_ref,
        created_at="2026-12-20T12:00:00Z",
        metadata={
            "memory_space_ref": space.memory_space_ref,
            "memory_space_digest": digest,
            "profile_refs": list(space.profile_refs),
            "provenance_refs": list(provenance),
        },
    )
    return SpecialistMemorySpaceSqlSnapshot(
        memory_space=space,
        profiles=tuple(profiles),
        revision=revision,
        memory_space_digest=digest,
        provenance_refs=provenance,
    )


class _Reader:
    def __init__(self, snapshot: SpecialistMemorySpaceSqlSnapshot) -> None:
        self.snapshot = snapshot
        self.reads: list[str] = []

    async def get_specialist_memory_space(
        self,
        memory_space_ref: str,
    ) -> SpecialistMemorySpaceSqlSnapshot | None:
        self.reads.append(memory_space_ref)
        if memory_space_ref != self.snapshot.memory_space.memory_space_ref:
            return None
        return self.snapshot


class _Proxy:
    def __init__(self, name: str, specialist_ref: str | None = None) -> None:
        self.name = name
        self.portable_specialist_ref = specialist_ref


class _CellAccess:
    def __init__(self, registry: Registry, component_ref: str) -> None:
        self.component_ref = component_ref
        self.component_hierarchy: ComponentHierarchy = registry.hierarchy
        self._registry = registry

    def specialist_ref_for(self, component_ref: str) -> str | None:
        try:
            proxy = self._registry.get(component_ref)
        except KeyError:
            return None
        value = proxy.portable_specialist_ref
        return value if isinstance(value, str) else None

    async def request_cell(self, *_args, **_kwargs):
        raise AssertionError("an injected test reader should avoid a SQL transport call")


def _registry() -> Registry:
    registry = Registry()
    owner = _Proxy("component:sdf-specialist", "specialist:sdf")
    owner_child = _Proxy("component:sdf-e5-query")
    foreign = _Proxy("component:other-specialist", "specialist:other")
    foreign_child = _Proxy("component:other-e5-query")
    registry.register(owner.name, cast(ComponentProxy, owner))
    registry.register(
        owner_child.name,
        cast(ComponentProxy, owner_child),
        parent_component_ref=owner.name,
    )
    registry.register(foreign.name, cast(ComponentProxy, foreign))
    registry.register(
        foreign_child.name,
        cast(ComponentProxy, foreign_child),
        parent_component_ref=foreign.name,
    )
    return registry


def _request_values(
    space: SpecialistMemorySpace,
    profile: SpecialistE5Profile,
    *,
    operation: str = "recall",
) -> dict[str, object]:
    return {
        "caller_component_ref": "component:sdf-e5-query",
        "operation": operation,
        "memory_metadata": space.point_metadata_for(profile),
        "memory_access_context": {
            **space.authorization_context_for(profile),
            "member_specialist_refs": tuple(space.member_specialist_refs),
            "access_policy_refs": tuple(space.access_policy_refs),
            "profile_refs": tuple(space.profile_refs),
        },
        "message_metadata": {
            "memory_space_ref": space.memory_space_ref,
            "memory_scope": space.scope,
            "profile_ref": profile.profile_ref,
            "specialist_ref": profile.specialist_ref,
            "embedding_space_ref": profile.embedding_space_ref,
            "data_operation": (
                "e5.specialist_memory.embed"
                if operation == "embed"
                else f"qdrant.specialist_memory.{operation}"
            ),
        },
    }


def test_authorizer_uses_the_existing_postgresql_cell_client_after_binding() -> None:
    authorizer = PostgreSqlSpecialistMemoryScopeAuthorizer()
    access = _CellAccess(
        _registry(),
        "component:qdrant-specialist-memory",
    )

    authorizer.bind_cell_access(access)

    assert isinstance(authorizer._memory_space_reader, PostgreSqlCellClient)
    assert authorizer._memory_space_reader._access is access
    assert authorizer._cell_access is access


def test_owner_specialist_child_is_authorized_from_durable_scope_and_ancestry() -> None:
    profile = _profile()
    space = _space(profile)
    reader = _Reader(_snapshot(space, profile))
    registry = _registry()
    access = _CellAccess(registry, "component:qdrant-specialist-memory")
    authorizer = PostgreSqlSpecialistMemoryScopeAuthorizer(
        memory_space_reader=reader
    )
    authorizer.bind_cell_access(access)

    allowed = asyncio.run(
        authorizer.authorize_memory_scope(**_request_values(space, profile))
    )

    assert allowed is True
    assert reader.reads == [space.memory_space_ref]


def test_owner_specialist_child_is_authorized_to_embed_from_its_e5_component() -> None:
    profile = _profile()
    space = _space(profile)
    reader = _Reader(_snapshot(space, profile))
    authorizer = PostgreSqlSpecialistMemoryScopeAuthorizer(
        memory_space_reader=reader
    )
    authorizer.bind_cell_access(
        _CellAccess(_registry(), "component:specialist-sdf-e5")
    )
    values = _request_values(space, profile, operation="embed")

    allowed = asyncio.run(authorizer.authorize_memory_scope(**values))

    assert allowed is True
    assert values["message_metadata"]["data_operation"] == (
        "e5.specialist_memory.embed"
    )
    assert reader.reads == [space.memory_space_ref]


def test_qdrant_sorted_profile_refs_match_the_sql_memory_space_membership() -> None:
    memory_types = (
        "concepts",
        "methods",
        "evidence",
        "experiences",
        "problems",
        "evaluation",
    )
    template = _profile()
    profiles = tuple(
        replace(
            template,
            profile_ref=f"specialist-e5-profile:sdf-{memory_type}-v1",
            instance_ref=f"e5-instance:sdf-{memory_type}-1",
            memory_type=memory_type,
        )
        for memory_type in memory_types
    )
    space = SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:sdf-six-profiles",
        scope="personal",
        profile_refs=tuple(profile.profile_ref for profile in profiles),
        owner_specialist_ref="specialist:sdf",
    )
    profile = next(item for item in profiles if item.memory_type == "problems")
    reader = _Reader(_snapshot(space, profiles))
    authorizer = PostgreSqlSpecialistMemoryScopeAuthorizer(memory_space_reader=reader)
    authorizer.bind_cell_access(
        _CellAccess(_registry(), "component:qdrant-specialist-memory")
    )
    values = _request_values(space, profile)
    access_context = values["memory_access_context"]
    for key in (
        "member_specialist_refs",
        "access_policy_refs",
        "profile_refs",
    ):
        access_context[key] = tuple(sorted(access_context[key]))

    allowed = asyncio.run(authorizer.authorize_memory_scope(**values))

    assert allowed is True
    assert reader.reads == [space.memory_space_ref]


def test_another_specialist_is_denied_even_with_owner_scope_claims() -> None:
    profile = _profile()
    space = _space(profile)
    reader = _Reader(_snapshot(space, profile))
    registry = _registry()
    access = _CellAccess(registry, "component:qdrant-specialist-memory")
    authorizer = PostgreSqlSpecialistMemoryScopeAuthorizer(
        memory_space_reader=reader
    )
    authorizer.bind_cell_access(access)
    values = _request_values(space, profile)
    values["caller_component_ref"] = "component:other-e5-query"

    allowed = asyncio.run(authorizer.authorize_memory_scope(**values))

    assert allowed is False


def test_personal_memory_authorization_rejects_tampered_scope_claims() -> None:
    profile = _profile()
    space = _space(profile)
    reader = _Reader(_snapshot(space, profile))
    authorizer = PostgreSqlSpecialistMemoryScopeAuthorizer(
        memory_space_reader=reader
    )
    authorizer.bind_cell_access(
        _CellAccess(_registry(), "component:qdrant-specialist-memory")
    )
    values = _request_values(space, profile)
    metadata = dict(values["memory_metadata"])
    metadata["specialist_ref"] = "specialist:other"
    values["memory_metadata"] = metadata

    allowed = asyncio.run(authorizer.authorize_memory_scope(**values))

    assert allowed is False


def test_unverified_scientist_specialist_identity_link_is_denied() -> None:
    profile = _profile()
    space = replace(
        _space(profile),
        owner_scientist_ref="research-scientist:sdf",
    )
    authorizer = PostgreSqlSpecialistMemoryScopeAuthorizer(
        memory_space_reader=_Reader(_snapshot(space, profile))
    )
    authorizer.bind_cell_access(
        _CellAccess(_registry(), "component:qdrant-specialist-memory")
    )

    allowed = asyncio.run(
        authorizer.authorize_memory_scope(**_request_values(space, profile))
    )

    assert allowed is False


def test_personal_memory_authorization_rejects_unexpected_qdrant_operation() -> None:
    profile = _profile()
    space = _space(profile)
    authorizer = PostgreSqlSpecialistMemoryScopeAuthorizer(
        memory_space_reader=_Reader(_snapshot(space, profile))
    )
    authorizer.bind_cell_access(
        _CellAccess(_registry(), "component:qdrant-specialist-memory")
    )
    values = _request_values(space, profile)
    message_metadata = dict(values["message_metadata"])
    message_metadata["data_operation"] = "qdrant.other.operation"
    values["message_metadata"] = message_metadata

    allowed = asyncio.run(authorizer.authorize_memory_scope(**values))

    assert allowed is False


def test_project_and_shared_memory_are_closed_in_minimum_service() -> None:
    profile = _profile()
    project_space = SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:project-research",
        scope="project",
        profile_refs=(profile.profile_ref,),
        project_ref="research-work-package:issue-79",
        member_specialist_refs=("specialist:sdf",),
        access_policy_refs=("access-policy:research-members",),
    )
    reader = _Reader(_snapshot(project_space, profile))
    authorizer = PostgreSqlSpecialistMemoryScopeAuthorizer(
        memory_space_reader=reader
    )
    authorizer.bind_cell_access(
        _CellAccess(_registry(), "component:sdf-e5-query")
    )

    allowed = asyncio.run(
        authorizer.authorize_memory_scope(
            **_request_values(project_space, profile)
        )
    )

    assert allowed is False


def test_authorizer_fails_closed_until_proxy_identity_is_bound() -> None:
    profile = _profile()
    space = _space(profile)
    authorizer = PostgreSqlSpecialistMemoryScopeAuthorizer(
        memory_space_reader=_Reader(_snapshot(space, profile))
    )

    allowed = asyncio.run(
        authorizer.authorize_memory_scope(**_request_values(space, profile))
    )

    assert allowed is False
