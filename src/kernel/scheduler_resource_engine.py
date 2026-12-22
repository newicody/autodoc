"""Contrôle initial des ressources du Scheduler, sans score prédictif.

Le moteur vérifie uniquement que le profil déclaré est couvert par
l'inventaire courant. Les estimations de réussite pondérées appartiennent à
une étape ultérieure et ne bloquent pas le lancement dans cette version.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol


class ResourceRequirementView(Protocol):
    resource_ref: str
    amount: int


class ResourceProfileView(Protocol):
    profile_ref: str
    requirements: tuple[ResourceRequirementView, ...]


class ResourceInventoryView(Protocol):
    resource_ref: str
    capacity: int
    reserved: int


@dataclass(frozen=True, slots=True)
class SchedulerResourceAssessment:
    profile_ref: str
    ready: bool
    reason: str
    predictive_score: float | None = None

    def __post_init__(self) -> None:
        if not self.profile_ref.startswith("resource-profile:"):
            raise ValueError("profile_ref must be a typed resource-profile reference")
        if self.reason not in {
            "capacity-available",
            "inventory-missing",
            "capacity-exhausted",
        }:
            raise ValueError("unsupported resource assessment reason")
        if self.ready != (self.reason == "capacity-available"):
            raise ValueError("resource assessment status and reason diverge")
        if self.predictive_score is not None:
            raise ValueError("predictive score is not enabled in the initial engine")


class SchedulerResourceEngine:
    """Moteur minimal : inventaire réel, pas de prédiction de réussite."""

    def assess(
        self,
        profile: ResourceProfileView,
        inventory: Iterable[ResourceInventoryView],
    ) -> SchedulerResourceAssessment:
        if not profile.profile_ref.startswith("resource-profile:"):
            raise TypeError("profile must expose a typed resource profile")
        available: dict[str, int] = {}
        for item in inventory:
            if item.resource_ref in available:
                raise ValueError(
                    f"duplicate resource inventory item: {item.resource_ref}"
                )
            if item.capacity < 0 or item.reserved < 0 or item.reserved > item.capacity:
                raise ValueError(
                    f"invalid resource inventory item: {item.resource_ref}"
                )
            available[item.resource_ref] = item.capacity - item.reserved
        for requirement in profile.requirements:
            if requirement.amount <= 0:
                raise ValueError("resource requirement amount must be positive")
            if requirement.resource_ref not in available:
                return SchedulerResourceAssessment(
                    profile_ref=profile.profile_ref,
                    ready=False,
                    reason="inventory-missing",
                )
            if available[requirement.resource_ref] < requirement.amount:
                return SchedulerResourceAssessment(
                    profile_ref=profile.profile_ref,
                    ready=False,
                    reason="capacity-exhausted",
                )
        return SchedulerResourceAssessment(
            profile_ref=profile.profile_ref,
            ready=True,
            reason="capacity-available",
        )
