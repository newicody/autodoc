from __future__ import annotations

from dataclasses import dataclass

from kernel.scheduler_resource_engine import SchedulerResourceEngine


@dataclass(frozen=True)
class Requirement:
    resource_ref: str
    amount: int


@dataclass(frozen=True)
class Profile:
    profile_ref: str
    requirements: tuple[Requirement, ...]


@dataclass(frozen=True)
class Inventory:
    resource_ref: str
    capacity: int
    reserved: int


def test_initial_resource_engine_accepts_declared_available_capacity() -> None:
    result = SchedulerResourceEngine().assess(
        Profile("resource-profile:test", (Requirement("resource:cpu", 2),)),
        (Inventory("resource:cpu", capacity=4, reserved=1),),
    )
    assert result.ready
    assert result.reason == "capacity-available"
    assert result.predictive_score is None


def test_initial_resource_engine_defers_missing_or_exhausted_inventory() -> None:
    engine = SchedulerResourceEngine()
    profile = Profile("resource-profile:test", (Requirement("resource:cpu", 2),))
    missing = engine.assess(profile, ())
    exhausted = engine.assess(
        profile,
        (Inventory("resource:cpu", capacity=2, reserved=1),),
    )
    assert not missing.ready
    assert missing.reason == "inventory-missing"
    assert not exhausted.ready
    assert exhausted.reason == "capacity-exhausted"
