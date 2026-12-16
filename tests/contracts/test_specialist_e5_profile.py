from __future__ import annotations

from dataclasses import replace
from typing import cast

import pytest

from contracts.specialist_e5_profile import (
    E5EmbeddingSpace,
    E5MemoryType,
    SpecialistE5Profile,
    SpecialistE5ProfileContractError,
    SpecialistE5ProfileSet,
    embedding_spaces_compatible,
)


def make_space(*, ref: str = "embedding-space:e5-small-v1") -> E5EmbeddingSpace:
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


def make_profile(
    *,
    profile_ref: str = "specialist-e5-profile:love-concepts-v1",
    specialist_ref: str = "specialist:love-concept-and-affect-analyst",
    instance_ref: str = "e5-instance:love-concepts-1",
    memory_type: str = "concepts",
) -> SpecialistE5Profile:
    return SpecialistE5Profile(
        profile_ref=profile_ref,
        specialist_ref=specialist_ref,
        instance_ref=instance_ref,
        memory_type=cast(E5MemoryType, memory_type),
        embedding_space=make_space(),
    )


def test_embedding_space_identity_includes_full_pipeline_not_only_dimension() -> None:
    original = make_space()
    same = make_space()
    different_model = replace(original, model_revision="sha256:model-revision-2")
    different_tokenizer = replace(
        original, tokenizer_revision="sha256:tokenizer-revision-2"
    )
    different_preprocessing = replace(
        original, preprocessing_revision="missipy-e5-preprocess-v2"
    )
    different_prefix = replace(original, query_prefix="query-v2:")
    different_dimension = replace(original, dimension=768)
    different_pooling = replace(original, pooling="cls")
    different_distance = replace(original, distance_metric="dot")

    assert embedding_spaces_compatible(original, same)
    assert not embedding_spaces_compatible(original, different_model)
    assert not embedding_spaces_compatible(original, different_tokenizer)
    assert not embedding_spaces_compatible(original, different_preprocessing)
    assert not embedding_spaces_compatible(original, different_prefix)
    assert not embedding_spaces_compatible(original, different_dimension)
    assert not embedding_spaces_compatible(original, different_pooling)
    assert not embedding_spaces_compatible(original, different_distance)


def test_same_embedding_space_can_be_used_by_independent_specialist_instances() -> None:
    left = make_profile()
    right = make_profile(
        profile_ref="specialist-e5-profile:love-methods-v1",
        instance_ref="e5-instance:love-methods-1",
        memory_type="methods",
    )

    assert left.specialist_ref == right.specialist_ref
    assert left.instance_ref != right.instance_ref
    assert embedding_spaces_compatible(left.embedding_space, right.embedding_space)


def test_independent_specialists_can_use_compatible_spaces_without_sharing_instances() -> None:
    concepts = make_profile()
    relations = make_profile(
        profile_ref="specialist-e5-profile:love-relations-v1",
        specialist_ref="specialist:love-relational-dynamics-analyst",
        instance_ref="e5-instance:love-relations-1",
        memory_type="concepts",
    )

    assert concepts.specialist_ref != relations.specialist_ref
    assert concepts.instance_ref != relations.instance_ref
    assert embedding_spaces_compatible(
        concepts.embedding_space, relations.embedding_space
    )


def test_profile_set_keeps_multiple_profiles_for_one_specialist() -> None:
    profiles = SpecialistE5ProfileSet(
        specialist_ref="specialist:love-concept-and-affect-analyst",
        profiles=(
            make_profile(),
            make_profile(
                profile_ref="specialist-e5-profile:love-methods-v1",
                instance_ref="e5-instance:love-methods-1",
                memory_type="methods",
            ),
        ),
    )

    assert len(profiles.profiles) == 2
    assert profiles.profiles_for("concepts")[0].memory_type == "concepts"
    assert profiles.profiles_for("methods")[0].memory_type == "methods"
    assert profiles.to_mapping()["profile_count"] == 2


def test_profile_set_rejects_profile_owned_by_another_specialist() -> None:
    foreign = make_profile(
        profile_ref="specialist-e5-profile:other-concepts-v1",
        specialist_ref="specialist:love-relational-dynamics-analyst",
        instance_ref="e5-instance:other-concepts-1",
    )

    with pytest.raises(SpecialistE5ProfileContractError, match="must belong"):
        SpecialistE5ProfileSet(
            specialist_ref="specialist:love-concept-and-affect-analyst",
            profiles=(foreign,),
        )


def test_profile_set_rejects_duplicate_profile_or_instance_identity() -> None:
    profile = make_profile()
    duplicate_profile = replace(profile, instance_ref="e5-instance:love-concepts-2")
    with pytest.raises(SpecialistE5ProfileContractError, match="profile references"):
        SpecialistE5ProfileSet(
            specialist_ref=profile.specialist_ref,
            profiles=(profile, duplicate_profile),
        )

    duplicate_instance = replace(
        profile,
        profile_ref="specialist-e5-profile:love-concepts-v2",
    )
    with pytest.raises(SpecialistE5ProfileContractError, match="instance references"):
        SpecialistE5ProfileSet(
            specialist_ref=profile.specialist_ref,
            profiles=(profile, duplicate_instance),
        )


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("dimension", 0, "dimension"),
        ("max_sequence_length", 0, "max_sequence_length"),
        ("pooling", "sum", "pooling"),
        ("distance_metric", "manhattan", "distance metric"),
        ("normalized", "yes", "normalized"),
    ],
)
def test_embedding_space_rejects_invalid_vector_contract(
    field: str, value: object, message: str
) -> None:
    with pytest.raises(SpecialistE5ProfileContractError, match=message):
        replace(make_space(), **{field: value})


def test_profile_rejects_invalid_owner_and_memory_role() -> None:
    with pytest.raises(SpecialistE5ProfileContractError, match="specialist_ref"):
        make_profile(specialist_ref="laboratory:love")

    with pytest.raises(SpecialistE5ProfileContractError, match="memory type"):
        make_profile(memory_type="unknown")


def test_profile_mapping_retains_provenance_identity() -> None:
    mapping = make_profile().to_mapping()

    assert mapping["schema"] == "missipy.specialist.e5_profile.v1"
    assert mapping["specialist_ref"] == "specialist:love-concept-and-affect-analyst"
    assert mapping["instance_ref"] == "e5-instance:love-concepts-1"
    assert mapping["embedding_space"]["dimension"] == 384
