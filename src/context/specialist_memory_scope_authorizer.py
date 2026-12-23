"""PostgreSQL-backed personal specialist-memory authorization.

The authorizer verifies durable space/profile definitions through the existing
PostgreSqlCellClient and checks the caller against the Scheduler Registry's
validated component hierarchy. Request metadata is treated only as a claim.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from context.postgresql_cell_client_0287 import (
    PostgreSqlCellClient,
    SpecialistMemorySpaceSqlSnapshot,
)
from contracts.component_hierarchy import ComponentHierarchy
from contracts.specialist_e5_profile import SpecialistE5Profile
from contracts.specialist_memory_space import SpecialistMemorySpace


class SpecialistMemorySpaceReader(Protocol):
    """Read verified memory-space definitions from the SQL authority."""

    async def get_specialist_memory_space(
        self,
        memory_space_ref: str,
    ) -> SpecialistMemorySpaceSqlSnapshot | None: ...


class SpecialistMemoryCallerIdentityAccess(Protocol):
    """Read-only identity/topology surface injected by the component proxy."""

    component_ref: str
    component_hierarchy: ComponentHierarchy

    def specialist_ref_for(self, component_ref: str) -> str | None: ...


class PostgreSqlSpecialistMemoryScopeAuthorizer:
    """Authorize personal memory access from SQL state and registered ancestry.

    Project/shared access remains denied in the minimum service. The default
    reader is built over the injected ComponentCellAccess, so every lookup
    traverses the existing EventBus/CELL_MESSAGE PostgreSQL component.
    """

    def __init__(
        self,
        *,
        memory_space_reader: SpecialistMemorySpaceReader | None = None,
    ) -> None:
        if memory_space_reader is not None and not callable(
            getattr(memory_space_reader, "get_specialist_memory_space", None)
        ):
            raise TypeError(
                "memory_space_reader must expose get_specialist_memory_space()"
            )
        self._memory_space_reader = memory_space_reader
        self._cell_access: SpecialistMemoryCallerIdentityAccess | None = None

    def bind_cell_access(self, access: object) -> None:
        """Bind proxy-owned identity access and the existing PostgreSQL client."""
        if self._cell_access is not None:
            raise RuntimeError("specialist-memory identity access is already bound")
        if (
            not isinstance(getattr(access, "component_ref", None), str)
            or not callable(getattr(access, "specialist_ref_for", None))
            or not callable(getattr(access, "request_cell", None))
        ):
            raise TypeError(
                "cell access must expose component identity, hierarchy and request_cell()"
            )
        self._cell_access = access  # type: ignore[assignment]
        if self._memory_space_reader is None:
            self._memory_space_reader = PostgreSqlCellClient(access)  # type: ignore[arg-type]

    async def authorize_memory_scope(
        self,
        *,
        caller_component_ref: str,
        operation: str,
        memory_metadata: Mapping[str, str],
        memory_access_context: Mapping[str, object],
        message_metadata: Mapping[str, object],
    ) -> bool:
        """Verify the durable personal-space definition and the actual caller."""
        access = self._cell_access
        reader = self._memory_space_reader
        if access is None or reader is None:
            return False
        if (
            not isinstance(caller_component_ref, str)
            or operation not in {"recall", "project", "embed"}
            or not isinstance(memory_metadata, Mapping)
            or not isinstance(memory_access_context, Mapping)
            or not isinstance(message_metadata, Mapping)
        ):
            return False

        memory_space_ref = memory_metadata.get("memory_space_ref")
        if not isinstance(memory_space_ref, str):
            return False
        snapshot = await reader.get_specialist_memory_space(memory_space_ref)
        if not isinstance(snapshot, SpecialistMemorySpaceSqlSnapshot):
            return False

        memory_space = snapshot.memory_space
        if (
            not isinstance(memory_space, SpecialistMemorySpace)
            or memory_space.scope != "personal"
            or not isinstance(snapshot.revision.validation_status, str)
            or snapshot.revision.validation_status != "accepted"
            or not snapshot.provenance_refs
            or snapshot.provenance_refs != snapshot.revision.evidence_refs
            or memory_space.owner_specialist_ref is None
            or memory_space.owner_scientist_ref is not None
        ):
            return False

        profiles_by_ref = {
            profile.profile_ref: profile for profile in snapshot.profiles
        }
        profile_ref = memory_metadata.get("profile_ref")
        if not isinstance(profile_ref, str):
            return False
        profile = profiles_by_ref.get(profile_ref)
        if not isinstance(profile, SpecialistE5Profile):
            return False
        memory_space.validate_profiles(snapshot.profiles)
        expected_metadata = memory_space.point_metadata_for(profile)
        expected_context = memory_space.authorization_context_for(profile)
        actual_context = dict(memory_access_context)
        # The Qdrant component canonicalizes reference sequences to tuples
        # while validating the CELL_MESSAGE claims.
        for key in (
            "member_specialist_refs",
            "access_policy_refs",
            "profile_refs",
        ):
            # The Qdrant transport validates and sorts reference sequences.
            # Compare the same canonical set on both sides; list order is not
            # part of a memory-space's ownership or profile membership.
            actual_context[key] = tuple(sorted(actual_context.get(key, ())))
            expected_context[key] = tuple(sorted(expected_context[key]))
        if (
            dict(memory_metadata) != expected_metadata
            or actual_context != expected_context
        ):
            return False

        expected_message_metadata = {
            "memory_space_ref": memory_space.memory_space_ref,
            "memory_scope": memory_space.scope,
            "profile_ref": profile.profile_ref,
            "specialist_ref": profile.specialist_ref,
            "embedding_space_ref": profile.embedding_space_ref,
            "data_operation": (
                "e5.specialist_memory.embed"
                if operation == "embed"
                else f"qdrant.specialist_memory.{operation}"
            ),
        }
        if any(
            message_metadata.get(key) != value
            for key, value in expected_message_metadata.items()
        ):
            return False
        if (
            snapshot.revision.metadata.get("memory_space_ref")
            != memory_space.memory_space_ref
            or snapshot.revision.metadata.get("memory_space_digest")
            != snapshot.memory_space_digest
            or tuple(snapshot.revision.metadata.get("profile_refs", ()))
            != memory_space.profile_refs
        ):
            return False

        try:
            hierarchy = access.component_hierarchy
            if not isinstance(hierarchy, ComponentHierarchy):
                return False
            hierarchy.placement_for(caller_component_ref)
            ancestors = hierarchy.ancestors_of(caller_component_ref)
        except (KeyError, ValueError):
            return False
        ancestry_refs = (
            caller_component_ref,
            *(placement.component_ref for placement in ancestors),
        )
        owner_ref = memory_space.owner_specialist_ref
        return any(
            access.specialist_ref_for(component_ref) == owner_ref
            for component_ref in ancestry_refs
        )


__all__ = (
    "PostgreSqlSpecialistMemoryScopeAuthorizer",
    "SpecialistMemoryCallerIdentityAccess",
    "SpecialistMemorySpaceReader",
)
