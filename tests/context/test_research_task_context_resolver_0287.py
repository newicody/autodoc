from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

import pytest

from context.research_task_context_resolver_0287 import (
    LaboratoryContextReference,
    ResearchTaskContextResolutionError,
    _canonical_digest,
    _record_refs,
)


def test_canonical_digest_is_stable_across_mapping_order() -> None:
    left = {"alpha": 1, "beta": {"x": 2, "y": 3}}
    right = {"beta": {"y": 3, "x": 2}, "alpha": 1}
    assert _canonical_digest(left) == _canonical_digest(right)
    assert _canonical_digest(left) == hashlib.sha256(
        json.dumps(
            left, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
    ).hexdigest()


def test_laboratory_reference_preserves_non_ready_availability() -> None:
    laboratory = LaboratoryContextReference(
        laboratory_ref="laboratory:test",
        context_digest="a" * 64,
        observed_at="2026-12-15T10:00:00Z",
        availability="unknown",
    )
    assert laboratory.availability == "unknown"


def test_record_reference_selection_rejects_unknown_record_type() -> None:
    @dataclass(frozen=True)
    class UnknownRecord:
        pass

    @dataclass(frozen=True)
    class History:
        records: tuple[object, ...]

    with pytest.raises(ResearchTaskContextResolutionError):
        _record_refs(History(records=(UnknownRecord(),)))  # type: ignore[arg-type]
