from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

E5_EMBEDDING_SPACE_SCHEMA = "missipy.inference.e5_embedding_space.v1"
SPECIALIST_E5_PROFILE_SCHEMA = "missipy.specialist.e5_profile.v1"
SPECIALIST_E5_PROFILE_SET_SCHEMA = "missipy.specialist.e5_profile_set.v1"

E5MemoryType = Literal[
    "concepts",
    "methods",
    "evidence",
    "experiences",
    "problems",
    "evaluation",
]
E5Pooling = Literal["mean", "cls", "model"]
E5DistanceMetric = Literal["cosine", "dot", "euclid"]
_ALLOWED_MEMORY_TYPES = frozenset(
    {"concepts", "methods", "evidence", "experiences", "problems", "evaluation"}
)
_ALLOWED_POOLING = frozenset({"mean", "cls", "model"})
_ALLOWED_DISTANCE_METRICS = frozenset({"cosine", "dot", "euclid"})
_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")


class SpecialistE5ProfileContractError(ValueError):
    """Raised when a specialist E5 profile or embedding-space contract is invalid."""


def _require_text(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise SpecialistE5ProfileContractError(f"{name} must not be empty")


def _require_ref(name: str, value: str, prefix: str) -> None:
    if (
        not isinstance(value, str)
        or not _TYPED_REF_RE.fullmatch(value)
        or not value.startswith(prefix)
    ):
        raise SpecialistE5ProfileContractError(
            f"{name} must be a typed {prefix} reference"
        )


@dataclass(frozen=True, slots=True)
class E5EmbeddingSpace:
    """Immutable identity of the complete vector space produced by one E5 pipeline.

    Matching dimensions alone never establish compatibility. Every field below
    participates in the compatibility identity; revisions must identify
    immutable model, tokenizer and preprocessing artifacts.
    """

    embedding_space_ref: str
    model_id: str
    model_revision: str
    tokenizer_id: str
    tokenizer_revision: str
    preprocessing_revision: str
    pooling: E5Pooling
    dimension: int
    normalized: bool
    query_prefix: str
    passage_prefix: str
    max_sequence_length: int
    distance_metric: E5DistanceMetric = "cosine"
    schema: str = E5_EMBEDDING_SPACE_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != E5_EMBEDDING_SPACE_SCHEMA:
            raise SpecialistE5ProfileContractError("unsupported embedding-space schema")
        _require_ref(
            "embedding_space_ref", self.embedding_space_ref, "embedding-space:"
        )
        for name in (
            "model_id",
            "model_revision",
            "tokenizer_id",
            "tokenizer_revision",
            "preprocessing_revision",
            "query_prefix",
            "passage_prefix",
        ):
            _require_text(name, getattr(self, name))
        if self.pooling not in _ALLOWED_POOLING:
            raise SpecialistE5ProfileContractError("unsupported E5 pooling strategy")
        if self.distance_metric not in _ALLOWED_DISTANCE_METRICS:
            raise SpecialistE5ProfileContractError("unsupported vector distance metric")
        if (
            isinstance(self.dimension, bool)
            or not isinstance(self.dimension, int)
            or self.dimension <= 0
        ):
            raise SpecialistE5ProfileContractError(
                "dimension must be a positive integer"
            )
        if (
            isinstance(self.max_sequence_length, bool)
            or not isinstance(self.max_sequence_length, int)
            or self.max_sequence_length <= 0
        ):
            raise SpecialistE5ProfileContractError(
                "max_sequence_length must be a positive integer"
            )
        if not isinstance(self.normalized, bool):
            raise SpecialistE5ProfileContractError("normalized must be a boolean")

    @property
    def compatibility_signature(self) -> tuple[object, ...]:
        """Return every setting that determines vector-space compatibility."""

        return (
            self.model_id,
            self.model_revision,
            self.tokenizer_id,
            self.tokenizer_revision,
            self.preprocessing_revision,
            self.pooling,
            self.dimension,
            self.normalized,
            self.query_prefix,
            self.passage_prefix,
            self.max_sequence_length,
            self.distance_metric,
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "embedding_space_ref": self.embedding_space_ref,
            "model_id": self.model_id,
            "model_revision": self.model_revision,
            "tokenizer_id": self.tokenizer_id,
            "tokenizer_revision": self.tokenizer_revision,
            "preprocessing_revision": self.preprocessing_revision,
            "pooling": self.pooling,
            "dimension": self.dimension,
            "normalized": self.normalized,
            "query_prefix": self.query_prefix,
            "passage_prefix": self.passage_prefix,
            "max_sequence_length": self.max_sequence_length,
            "distance_metric": self.distance_metric,
        }


@dataclass(frozen=True, slots=True)
class SpecialistE5Profile:
    """One specialist-owned E5 instance assigned to one semantic memory role."""

    profile_ref: str
    specialist_ref: str
    instance_ref: str
    memory_type: E5MemoryType
    embedding_space: E5EmbeddingSpace
    profile_version: str = "1"
    schema: str = SPECIALIST_E5_PROFILE_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != SPECIALIST_E5_PROFILE_SCHEMA:
            raise SpecialistE5ProfileContractError(
                "unsupported specialist E5 profile schema"
            )
        _require_ref("profile_ref", self.profile_ref, "specialist-e5-profile:")
        _require_ref("specialist_ref", self.specialist_ref, "specialist:")
        _require_ref("instance_ref", self.instance_ref, "e5-instance:")
        _require_text("profile_version", self.profile_version)
        if self.memory_type not in _ALLOWED_MEMORY_TYPES:
            raise SpecialistE5ProfileContractError("unsupported E5 memory type")
        if not isinstance(self.embedding_space, E5EmbeddingSpace):
            raise SpecialistE5ProfileContractError(
                "embedding_space must be an E5EmbeddingSpace"
            )

    @property
    def embedding_space_ref(self) -> str:
        return self.embedding_space.embedding_space_ref

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "profile_ref": self.profile_ref,
            "specialist_ref": self.specialist_ref,
            "instance_ref": self.instance_ref,
            "memory_type": self.memory_type,
            "profile_version": self.profile_version,
            "embedding_space": self.embedding_space.to_mapping(),
        }


@dataclass(frozen=True, slots=True)
class SpecialistE5ProfileSet:
    """Explicit collection of independent E5 profiles owned by one specialist."""

    specialist_ref: str
    profiles: tuple[SpecialistE5Profile, ...]
    schema: str = SPECIALIST_E5_PROFILE_SET_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != SPECIALIST_E5_PROFILE_SET_SCHEMA:
            raise SpecialistE5ProfileContractError(
                "unsupported specialist E5 profile-set schema"
            )
        _require_ref("specialist_ref", self.specialist_ref, "specialist:")
        profiles = tuple(self.profiles)
        if not profiles:
            raise SpecialistE5ProfileContractError("profiles must not be empty")
        if not all(isinstance(item, SpecialistE5Profile) for item in profiles):
            raise SpecialistE5ProfileContractError(
                "profiles must contain SpecialistE5Profile values"
            )
        if any(item.specialist_ref != self.specialist_ref for item in profiles):
            raise SpecialistE5ProfileContractError(
                "all profiles must belong to the profile-set specialist"
            )
        profile_refs = tuple(item.profile_ref for item in profiles)
        if len(profile_refs) != len(set(profile_refs)):
            raise SpecialistE5ProfileContractError("profile references must be unique")
        instance_refs = tuple(item.instance_ref for item in profiles)
        if len(instance_refs) != len(set(instance_refs)):
            raise SpecialistE5ProfileContractError(
                "E5 instance references must be unique"
            )
        object.__setattr__(self, "profiles", profiles)

    def profiles_for(
        self, memory_type: E5MemoryType
    ) -> tuple[SpecialistE5Profile, ...]:
        """Return the specialist's profiles for one memory role in declaration order."""

        if memory_type not in _ALLOWED_MEMORY_TYPES:
            raise SpecialistE5ProfileContractError("unsupported E5 memory type")
        return tuple(
            profile for profile in self.profiles if profile.memory_type == memory_type
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "specialist_ref": self.specialist_ref,
            "profile_count": len(self.profiles),
            "profiles": [profile.to_mapping() for profile in self.profiles],
        }


def embedding_spaces_compatible(
    left: E5EmbeddingSpace, right: E5EmbeddingSpace
) -> bool:
    """Return whether two profiles can safely share a vector index space."""

    return (
        isinstance(left, E5EmbeddingSpace)
        and isinstance(right, E5EmbeddingSpace)
        and left.embedding_space_ref == right.embedding_space_ref
        and left.compatibility_signature == right.compatibility_signature
    )


__all__ = (
    "E5DistanceMetric",
    "E5EmbeddingSpace",
    "E5MemoryType",
    "E5Pooling",
    "SPECIALIST_E5_PROFILE_SCHEMA",
    "SPECIALIST_E5_PROFILE_SET_SCHEMA",
    "SpecialistE5Profile",
    "SpecialistE5ProfileContractError",
    "SpecialistE5ProfileSet",
    "embedding_spaces_compatible",
)
