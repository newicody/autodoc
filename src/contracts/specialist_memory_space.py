"""Scoped semantic-memory spaces owned by specialists or shared explicitly.

A memory space is a logical ownership and visibility boundary. E5 profiles
provide its encoding capabilities; their embedding-space identities select
compatible Qdrant projections. PostgreSQL remains the authority for contents,
status, relations and provenance.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, cast

from contracts.specialist_e5_profile import SpecialistE5Profile

SPECIALIST_MEMORY_SPACE_SCHEMA = "missipy.specialist.memory_space.v1"

MemorySpaceScope = Literal["personal", "project", "shared"]

_ALLOWED_SCOPES = frozenset({"personal", "project", "shared"})
_TYPED_REF_RE = re.compile(r"^[a-z][a-z0-9-]*:[^\s].*$")


class SpecialistMemorySpaceContractError(ValueError):
    """Raised when a specialist memory-space boundary is incoherent."""


def _require_ref(name: str, value: object, prefixes: tuple[str, ...]) -> None:
    if (
        not isinstance(value, str)
        or not _TYPED_REF_RE.fullmatch(value)
        or not value.startswith(prefixes)
    ):
        expected = " or ".join(prefixes)
        raise SpecialistMemorySpaceContractError(
            f"{name} must be a typed reference beginning with {expected}"
        )


def _read_refs(name: str, value: object) -> tuple[str, ...]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise SpecialistMemorySpaceContractError(f"{name} must be a sequence")
    if any(not isinstance(item, str) for item in value):
        raise SpecialistMemorySpaceContractError(f"{name} must contain text references")
    return tuple(value)


def _optional_text(name: str, value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise SpecialistMemorySpaceContractError(f"{name} must be text or null")
    return value


def _normalize_refs(
    name: str,
    values: Sequence[str],
    *,
    prefixes: tuple[str, ...],
    required: bool,
) -> tuple[str, ...]:
    refs = tuple(values)
    if required and not refs:
        raise SpecialistMemorySpaceContractError(f"{name} must not be empty")
    for value in refs:
        _require_ref(name, value, prefixes)
    if len(refs) != len(set(refs)):
        raise SpecialistMemorySpaceContractError(f"{name} must be unique")
    return refs


@dataclass(frozen=True, slots=True)
class SpecialistMemorySpace:
    """One logical personal, project, or explicitly shared memory boundary.

    The space does not own model weights, an OpenVINO runtime, a Qdrant
    collection, or a PostgreSQL connection. It groups authorized E5 profiles
    and carries scope metadata. Each profile's exact embedding-space identity
    selects its compatible Qdrant collection independently.
    """

    memory_space_ref: str
    scope: MemorySpaceScope
    profile_refs: tuple[str, ...]
    owner_specialist_ref: str | None = None
    owner_scientist_ref: str | None = None
    project_ref: str | None = None
    member_specialist_refs: tuple[str, ...] = ()
    access_policy_refs: tuple[str, ...] = ()
    schema: str = SPECIALIST_MEMORY_SPACE_SCHEMA

    def __post_init__(self) -> None:
        if self.schema != SPECIALIST_MEMORY_SPACE_SCHEMA:
            raise SpecialistMemorySpaceContractError(
                "unsupported specialist memory-space schema"
            )
        _require_ref(
            "memory_space_ref",
            self.memory_space_ref,
            ("specialist-memory-space:",),
        )
        if self.scope not in _ALLOWED_SCOPES:
            raise SpecialistMemorySpaceContractError(
                "scope must be personal, project, or shared"
            )

        object.__setattr__(
            self,
            "profile_refs",
            _normalize_refs(
                "profile_refs",
                self.profile_refs,
                prefixes=("specialist-e5-profile:",),
                required=True,
            ),
        )
        object.__setattr__(
            self,
            "member_specialist_refs",
            _normalize_refs(
                "member_specialist_refs",
                self.member_specialist_refs,
                prefixes=("specialist:",),
                required=self.scope in {"project", "shared"},
            ),
        )
        object.__setattr__(
            self,
            "access_policy_refs",
            _normalize_refs(
                "access_policy_refs",
                self.access_policy_refs,
                prefixes=("policy:", "access-policy:"),
                required=self.scope in {"project", "shared"},
            ),
        )

        if self.owner_specialist_ref is not None:
            _require_ref(
                "owner_specialist_ref",
                self.owner_specialist_ref,
                ("specialist:",),
            )
        if self.owner_scientist_ref is not None:
            _require_ref(
                "owner_scientist_ref",
                self.owner_scientist_ref,
                ("research-scientist:",),
            )
        if self.project_ref is not None:
            _require_ref(
                "project_ref",
                self.project_ref,
                ("project:", "research-work-package:"),
            )

        if self.scope == "personal":
            if self.owner_specialist_ref is None:
                raise SpecialistMemorySpaceContractError(
                    "personal memory space requires owner_specialist_ref"
                )
            if self.member_specialist_refs or self.access_policy_refs:
                raise SpecialistMemorySpaceContractError(
                    "personal memory space cannot declare shared members or policies"
                )
        elif self.scope == "project":
            if self.owner_specialist_ref is not None:
                raise SpecialistMemorySpaceContractError(
                    "project memory space is not owned by one specialist"
                )
            if self.project_ref is None:
                raise SpecialistMemorySpaceContractError(
                    "project memory space requires project_ref"
                )
        else:
            if self.owner_specialist_ref is not None or self.project_ref is not None:
                raise SpecialistMemorySpaceContractError(
                    "shared memory space cannot declare a personal owner or project"
                )

        if self.scope != "personal" and self.owner_scientist_ref is not None:
            raise SpecialistMemorySpaceContractError(
                "owner_scientist_ref is only valid for a personal memory space"
            )

    def validate_profiles(
        self, profiles: Sequence[SpecialistE5Profile]
    ) -> None:
        """Validate the complete E5 profile set attached to this memory space."""

        items = tuple(profiles)
        if not items or not all(
            isinstance(item, SpecialistE5Profile) for item in items
        ):
            raise SpecialistMemorySpaceContractError(
                "profiles must contain SpecialistE5Profile values"
            )
        refs = tuple(item.profile_ref for item in items)
        if len(refs) != len(set(refs)):
            raise SpecialistMemorySpaceContractError(
                "profile references must be unique"
            )
        if set(refs) != set(self.profile_refs):
            raise SpecialistMemorySpaceContractError(
                "profiles must match the memory-space profile_refs exactly"
            )
        for profile in items:
            self._validate_profile_scope(profile)

    def point_metadata_for(
        self, profile: SpecialistE5Profile
    ) -> dict[str, str]:
        """Build non-authoritative Qdrant payload metadata for one profile point.

        Qdrant filters are a recall optimization, never an authorization
        decision. The caller must still check policy and rehydrate the SQL
        object before returning its content.
        """

        if not isinstance(profile, SpecialistE5Profile):
            raise SpecialistMemorySpaceContractError(
                "profile must be a SpecialistE5Profile"
            )
        self._validate_profile_scope(profile)
        metadata = {
            "memory_space_ref": self.memory_space_ref,
            "memory_scope": self.scope,
            "profile_ref": profile.profile_ref,
            "specialist_ref": profile.specialist_ref,
            "memory_type": profile.memory_type,
            "embedding_space_ref": profile.embedding_space_ref,
        }
        if self.project_ref is not None:
            metadata["project_ref"] = self.project_ref
        if self.owner_scientist_ref is not None:
            metadata["scientist_ref"] = self.owner_scientist_ref
        return metadata

    def _validate_profile_scope(self, profile: SpecialistE5Profile) -> None:
        if profile.profile_ref not in self.profile_refs:
            raise SpecialistMemorySpaceContractError(
                "profile is not attached to this memory space"
            )
        if self.scope == "personal":
            if profile.specialist_ref != self.owner_specialist_ref:
                raise SpecialistMemorySpaceContractError(
                    "personal memory profile must belong to owner_specialist_ref"
                )
        elif profile.specialist_ref not in self.member_specialist_refs:
            raise SpecialistMemorySpaceContractError(
                "shared memory profile must belong to a declared member specialist"
            )

    def recall_filter_items_for(
        self, profile: SpecialistE5Profile
    ) -> tuple[tuple[str, str], ...]:
        """Return exact Qdrant filters shared by points in this memory space."""

        self.point_metadata_for(profile)
        filters = {
            "memory_space_ref": self.memory_space_ref,
            "memory_scope": self.scope,
            "memory_type": profile.memory_type,
            "embedding_space_ref": profile.embedding_space_ref,
        }
        if self.scope == "personal":
            owner = self.owner_specialist_ref
            assert owner is not None
            filters["specialist_ref"] = owner
        elif self.scope == "project":
            project = self.project_ref
            assert project is not None
            filters["project_ref"] = project
        return tuple(sorted(filters.items()))

    def recall_filter_any_items_for(
        self, profile: SpecialistE5Profile
    ) -> tuple[tuple[str, tuple[str, ...]], ...]:
        """Return Qdrant membership filters for all profiles and allowed owners."""

        self.point_metadata_for(profile)
        filters: dict[str, tuple[str, ...]] = {
            "profile_ref": tuple(sorted(self.profile_refs)),
        }
        if self.scope in {"project", "shared"}:
            filters["specialist_ref"] = tuple(
                sorted(self.member_specialist_refs)
            )
        return tuple(sorted(filters.items()))

    def authorization_context_for(
        self, profile: SpecialistE5Profile
    ) -> dict[str, object]:
        """Return logical ownership and policy context for an access verifier.

        This context travels in CELL_MESSAGE metadata, never in the vector
        memfd. Its contents are claims to verify, not an authorization token.
        """

        point_metadata = self.point_metadata_for(profile)
        return {
            "memory_space_ref": self.memory_space_ref,
            "memory_scope": self.scope,
            "owner_specialist_ref": self.owner_specialist_ref,
            "owner_scientist_ref": self.owner_scientist_ref,
            "project_ref": self.project_ref,
            "member_specialist_refs": list(self.member_specialist_refs),
            "access_policy_refs": list(self.access_policy_refs),
            "profile_refs": list(self.profile_refs),
            "profile_ref": profile.profile_ref,
            "specialist_ref": profile.specialist_ref,
            "memory_type": profile.memory_type,
            "embedding_space_ref": profile.embedding_space_ref,
            "point_metadata": point_metadata,
        }

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "memory_space_ref": self.memory_space_ref,
            "scope": self.scope,
            "profile_refs": list(self.profile_refs),
            "owner_specialist_ref": self.owner_specialist_ref,
            "owner_scientist_ref": self.owner_scientist_ref,
            "project_ref": self.project_ref,
            "member_specialist_refs": list(self.member_specialist_refs),
            "access_policy_refs": list(self.access_policy_refs),
        }

    @classmethod
    def from_mapping(
        cls, value: Mapping[str, object]
    ) -> SpecialistMemorySpace:
        if not isinstance(value, Mapping):
            raise SpecialistMemorySpaceContractError(
                "specialist memory space must be a mapping"
            )
        try:
            memory_space_ref = value.get("memory_space_ref")
            scope_value = value.get("scope")
            schema = value.get("schema", SPECIALIST_MEMORY_SPACE_SCHEMA)
            if not isinstance(memory_space_ref, str):
                raise SpecialistMemorySpaceContractError(
                    "memory_space_ref must be text"
                )
            if not isinstance(scope_value, str) or scope_value not in _ALLOWED_SCOPES:
                raise SpecialistMemorySpaceContractError(
                    "unsupported memory-space scope"
                )
            if not isinstance(schema, str):
                raise SpecialistMemorySpaceContractError("schema must be text")
            return cls(
                memory_space_ref=memory_space_ref,
                scope=cast(MemorySpaceScope, scope_value),
                profile_refs=_read_refs("profile_refs", value.get("profile_refs")),
                owner_specialist_ref=_optional_text(
                    "owner_specialist_ref", value.get("owner_specialist_ref")
                ),
                owner_scientist_ref=_optional_text(
                    "owner_scientist_ref", value.get("owner_scientist_ref")
                ),
                project_ref=_optional_text("project_ref", value.get("project_ref")),
                member_specialist_refs=_read_refs(
                    "member_specialist_refs", value.get("member_specialist_refs", ())
                ),
                access_policy_refs=_read_refs(
                    "access_policy_refs", value.get("access_policy_refs", ())
                ),
                schema=schema,
            )
        except (KeyError, TypeError) as exc:
            raise SpecialistMemorySpaceContractError(
                "specialist memory space mapping is incomplete or invalid"
            ) from exc


__all__ = (
    "MemorySpaceScope",
    "SPECIALIST_MEMORY_SPACE_SCHEMA",
    "SpecialistMemorySpace",
    "SpecialistMemorySpaceContractError",
)
