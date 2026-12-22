from __future__ import annotations

from dataclasses import replace

import pytest

from contracts.specialist_e5_profile import (
    E5EmbeddingSpace,
    E5MemoryType,
    SpecialistE5Profile,
)
from contracts.specialist_memory_space import (
    SpecialistMemorySpace,
    SpecialistMemorySpaceContractError,
)


def _embedding_space(ref: str = "embedding-space:e5-small-v1") -> E5EmbeddingSpace:
    return E5EmbeddingSpace(
        embedding_space_ref=ref,
        model_id="intfloat/multilingual-e5-small",
        model_revision="sha256:model-revision-1",
        tokenizer_id="intfloat/multilingual-e5-small",
        tokenizer_revision="sha256:tokenizer-revision-1",
        preprocessing_revision="missipy-e5-preprocess-v1",
        pooling="mean",
        dimension=384,
        normalized=True,
        query_prefix="query:",
        passage_prefix="passage:",
        max_sequence_length=128,
    )


def _profile(
    *,
    profile_ref: str = "specialist-e5-profile:sdf-methods-v1",
    specialist_ref: str = "specialist:sdf",
    instance_ref: str = "e5-instance:sdf-methods-1",
    memory_type: E5MemoryType = "methods",
    embedding_space: E5EmbeddingSpace | None = None,
) -> SpecialistE5Profile:
    return SpecialistE5Profile(
        profile_ref=profile_ref,
        specialist_ref=specialist_ref,
        instance_ref=instance_ref,
        memory_type=memory_type,
        embedding_space=embedding_space or _embedding_space(),
    )


def test_personal_memory_space_binds_profiles_to_one_specialist() -> None:
    profile = _profile()
    space = SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:sdf-personal",
        scope="personal",
        profile_refs=(profile.profile_ref,),
        owner_specialist_ref="specialist:sdf",
        owner_scientist_ref="research-scientist:sdf",
    )

    space.validate_profiles((profile,))

    assert space.point_metadata_for(profile) == {
        "memory_space_ref": "specialist-memory-space:sdf-personal",
        "memory_scope": "personal",
        "profile_ref": "specialist-e5-profile:sdf-methods-v1",
        "specialist_ref": "specialist:sdf",
        "memory_type": "methods",
        "embedding_space_ref": "embedding-space:e5-small-v1",
        "scientist_ref": "research-scientist:sdf",
    }


def test_memory_space_authorization_context_preserves_owner_and_policy_scope() -> None:
    personal_profile = _profile()
    personal = SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:sdf-personal",
        scope="personal",
        profile_refs=(personal_profile.profile_ref,),
        owner_specialist_ref="specialist:sdf",
        owner_scientist_ref="research-scientist:sdf",
    )
    personal_context = personal.authorization_context_for(personal_profile)

    assert personal_context["owner_specialist_ref"] == "specialist:sdf"
    assert personal_context["owner_scientist_ref"] == "research-scientist:sdf"
    assert personal_context["member_specialist_refs"] == []
    assert personal_context["access_policy_refs"] == []
    assert personal_context["profile_refs"] == [
        "specialist-e5-profile:sdf-methods-v1"
    ]

    project_profile = _profile()
    project = SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:project-research",
        scope="project",
        profile_refs=(project_profile.profile_ref,),
        project_ref="research-work-package:issue-79",
        member_specialist_refs=("specialist:sdf", "specialist:mechanics"),
        access_policy_refs=("access-policy:research-members",),
    )
    project_context = project.authorization_context_for(project_profile)

    assert project_context["project_ref"] == "research-work-package:issue-79"
    assert project_context["member_specialist_refs"] == [
        "specialist:sdf",
        "specialist:mechanics",
    ]
    assert project_context["access_policy_refs"] == [
        "access-policy:research-members"
    ]


def test_personal_memory_space_provides_exact_qdrant_recall_filters() -> None:
    profile = _profile()
    space = SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:sdf-personal",
        scope="personal",
        profile_refs=(profile.profile_ref,),
        owner_specialist_ref="specialist:sdf",
    )

    assert dict(space.recall_filter_items_for(profile)) == {
        "embedding_space_ref": "embedding-space:e5-small-v1",
        "memory_scope": "personal",
        "memory_space_ref": "specialist-memory-space:sdf-personal",
        "memory_type": "methods",
        "specialist_ref": "specialist:sdf",
    }
    assert dict(space.recall_filter_any_items_for(profile)) == {
        "profile_ref": ("specialist-e5-profile:sdf-methods-v1",)
    }


def test_project_recall_filters_include_all_declared_members() -> None:
    profile = _profile()
    space = SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:project-research",
        scope="project",
        profile_refs=(
            "specialist-e5-profile:sdf-methods-v1",
            "specialist-e5-profile:mechanics-methods-v1",
        ),
        project_ref="research-work-package:issue-79",
        member_specialist_refs=("specialist:sdf", "specialist:mechanics"),
        access_policy_refs=("access-policy:research-members",),
    )

    assert dict(space.recall_filter_items_for(profile)) == {
        "embedding_space_ref": "embedding-space:e5-small-v1",
        "memory_scope": "project",
        "memory_space_ref": "specialist-memory-space:project-research",
        "memory_type": "methods",
        "project_ref": "research-work-package:issue-79",
    }
    assert dict(space.recall_filter_any_items_for(profile)) == {
        "profile_ref": (
            "specialist-e5-profile:mechanics-methods-v1",
            "specialist-e5-profile:sdf-methods-v1",
        ),
        "specialist_ref": ("specialist:mechanics", "specialist:sdf"),
    }


def test_personal_memory_space_rejects_another_specialists_profile() -> None:
    profile = _profile()
    foreign = _profile(
        profile_ref="specialist-e5-profile:other-methods-v1",
        specialist_ref="specialist:other",
        instance_ref="e5-instance:other-methods-1",
    )
    space = SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:sdf-personal",
        scope="personal",
        profile_refs=(profile.profile_ref,),
        owner_specialist_ref="specialist:sdf",
    )

    with pytest.raises(
        SpecialistMemorySpaceContractError,
        match="personal memory profile",
    ):
        space.point_metadata_for(foreign)

    with pytest.raises(
        SpecialistMemorySpaceContractError,
        match="profile_refs exactly",
    ):
        space.validate_profiles((profile, foreign))


def test_project_memory_space_requires_project_members_and_policy() -> None:
    profile = _profile()
    space = SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:project-research",
        scope="project",
        profile_refs=(profile.profile_ref,),
        project_ref="research-work-package:issue-79",
        member_specialist_refs=("specialist:sdf", "specialist:mechanics"),
        access_policy_refs=("access-policy:research-members",),
    )

    space.validate_profiles((profile,))

    metadata = space.point_metadata_for(profile)
    assert metadata["memory_scope"] == "project"
    assert metadata["project_ref"] == "research-work-package:issue-79"


def test_project_memory_space_rejects_profile_from_non_member() -> None:
    profile = _profile(specialist_ref="specialist:external")
    space = SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:project-research",
        scope="project",
        profile_refs=(profile.profile_ref,),
        project_ref="research-work-package:issue-79",
        member_specialist_refs=("specialist:sdf",),
        access_policy_refs=("access-policy:research-members",),
    )

    with pytest.raises(
        SpecialistMemorySpaceContractError,
        match="declared member specialist",
    ):
        space.validate_profiles((profile,))


def test_shared_memory_space_is_not_owned_by_one_specialist_or_project() -> None:
    first = _profile()
    second = _profile(
        profile_ref="specialist-e5-profile:mechanics-evidence-v1",
        specialist_ref="specialist:mechanics",
        instance_ref="e5-instance:mechanics-evidence-1",
        memory_type="evidence",
        embedding_space=replace(
            _embedding_space("embedding-space:e5-domain-v2"),
            model_revision="sha256:model-revision-2",
        ),
    )
    space = SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:shared-science",
        scope="shared",
        profile_refs=(first.profile_ref, second.profile_ref),
        member_specialist_refs=("specialist:sdf", "specialist:mechanics"),
        access_policy_refs=("access-policy:shared-science",),
    )

    space.validate_profiles((first, second))

    assert (
        space.point_metadata_for(first)["embedding_space_ref"]
        != space.point_metadata_for(second)["embedding_space_ref"]
    )
    assert dict(space.recall_filter_any_items_for(first)) == {
        "profile_ref": (
            "specialist-e5-profile:mechanics-evidence-v1",
            "specialist-e5-profile:sdf-methods-v1",
        ),
        "specialist_ref": ("specialist:mechanics", "specialist:sdf"),
    }
    assert dict(space.recall_filter_items_for(first))["embedding_space_ref"] == (
        "embedding-space:e5-small-v1"
    )


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        (
            {
                "scope": "personal",
                "owner_specialist_ref": None,
            },
            "requires owner_specialist_ref",
        ),
        (
            {
                "scope": "project",
                "project_ref": None,
                "member_specialist_refs": ("specialist:sdf",),
                "access_policy_refs": ("access-policy:project",),
            },
            "requires project_ref",
        ),
        (
            {
                "scope": "project",
                "project_ref": "project:one",
                "member_specialist_refs": (),
                "access_policy_refs": ("access-policy:project",),
            },
            "member_specialist_refs must not be empty",
        ),
        (
            {
                "scope": "shared",
                "member_specialist_refs": ("specialist:sdf",),
                "access_policy_refs": (),
            },
            "access_policy_refs must not be empty",
        ),
    ],
)
def test_memory_space_rejects_incomplete_scope(
    kwargs: dict[str, object], message: str
) -> None:
    values: dict[str, object] = {
        "memory_space_ref": "specialist-memory-space:test",
        "scope": "personal",
        "profile_refs": ("specialist-e5-profile:sdf-methods-v1",),
        "owner_specialist_ref": "specialist:sdf",
    }
    values.update(kwargs)

    with pytest.raises(SpecialistMemorySpaceContractError, match=message):
        SpecialistMemorySpace(**values)


def test_memory_space_round_trips_mapping() -> None:
    space = SpecialistMemorySpace(
        memory_space_ref="specialist-memory-space:sdf-personal",
        scope="personal",
        profile_refs=("specialist-e5-profile:sdf-methods-v1",),
        owner_specialist_ref="specialist:sdf",
        owner_scientist_ref="research-scientist:sdf",
    )

    assert SpecialistMemorySpace.from_mapping(space.to_mapping()) == space


def test_memory_space_rejects_duplicate_or_untyped_references() -> None:
    with pytest.raises(SpecialistMemorySpaceContractError, match="must be unique"):
        SpecialistMemorySpace(
            memory_space_ref="specialist-memory-space:test",
            scope="personal",
            profile_refs=(
                "specialist-e5-profile:sdf-methods-v1",
                "specialist-e5-profile:sdf-methods-v1",
            ),
            owner_specialist_ref="specialist:sdf",
        )

    with pytest.raises(SpecialistMemorySpaceContractError, match="typed reference"):
        SpecialistMemorySpace(
            memory_space_ref="memory-sdf",
            scope="personal",
            profile_refs=("specialist-e5-profile:sdf-methods-v1",),
            owner_specialist_ref="specialist:sdf",
        )
