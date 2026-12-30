"""Strict proposal-only contract for the SDF's first LLM interpretation."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

SDF_INITIAL_ANALYSIS_SCHEMA = "missipy.research.sdf_initial_analysis.v1"


class SDFInitialAnalysisContractError(ValueError):
    """Raised when an LLM initial-analysis payload is not strictly typed."""


def _required_text(name: str, value: object, *, limit: int = 2048) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
    ):
        raise SDFInitialAnalysisContractError(
            f"{name} must be non-empty text of at most {limit} characters"
        )
    return value.strip()


def _text_list(
    name: str,
    value: object,
    *,
    minimum: int = 0,
    maximum: int = 8,
) -> tuple[str, ...]:
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        raise SDFInitialAnalysisContractError(
            f"{name} must contain between {minimum} and {maximum} entries"
        )
    items = tuple(
        _required_text(f"{name}[{index}]", item, limit=1024)
        for index, item in enumerate(value)
    )
    if len(set(items)) != len(items):
        raise SDFInitialAnalysisContractError(f"{name} entries must be unique")
    return items


@dataclass(frozen=True, slots=True)
class SDFInitialAnalysisAxis:
    """One proposed research axis; it grants no execution capability."""

    title: str
    objective: str
    rationale: str

    def __post_init__(self) -> None:
        for name in ("title", "objective", "rationale"):
            object.__setattr__(
                self,
                name,
                _required_text(name, getattr(self, name)),
            )

    def to_mapping(self) -> dict[str, str]:
        return {
            "title": self.title,
            "objective": self.objective,
            "rationale": self.rationale,
        }


@dataclass(frozen=True, slots=True)
class SDFInitialAnalysis:
    """Structured initial interpretation, explicitly limited to a proposal."""

    schema: str
    understanding: str
    orientation_assessment: str
    research_axes: tuple[SDFInitialAnalysisAxis, ...]
    assumptions: tuple[str, ...]
    unknowns: tuple[str, ...]
    questions: tuple[str, ...]
    next_steps: tuple[str, ...]
    resource_needs: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.schema != SDF_INITIAL_ANALYSIS_SCHEMA:
            raise SDFInitialAnalysisContractError(
                "unsupported SDF initial-analysis schema"
            )
        object.__setattr__(
            self,
            "understanding",
            _required_text("understanding", self.understanding, limit=4096),
        )
        object.__setattr__(
            self,
            "orientation_assessment",
            _required_text(
                "orientation_assessment",
                self.orientation_assessment,
                limit=2048,
            ),
        )
        axes = tuple(self.research_axes)
        if not 1 <= len(axes) <= 6 or not all(
            isinstance(axis, SDFInitialAnalysisAxis) for axis in axes
        ):
            raise SDFInitialAnalysisContractError(
                "research_axes must contain between one and six typed axes"
            )
        if len({axis.title for axis in axes}) != len(axes):
            raise SDFInitialAnalysisContractError(
                "research axis titles must be unique"
            )
        object.__setattr__(self, "research_axes", axes)
        for field_name in (
            "assumptions",
            "unknowns",
            "questions",
            "next_steps",
            "resource_needs",
        ):
            minimum = 1 if field_name == "next_steps" else 0
            object.__setattr__(
                self,
                field_name,
                _text_list(
                    field_name,
                    list(getattr(self, field_name)),
                    minimum=minimum,
                ),
            )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "understanding": self.understanding,
            "orientation_assessment": self.orientation_assessment,
            "research_axes": [
                axis.to_mapping() for axis in self.research_axes
            ],
            "assumptions": list(self.assumptions),
            "unknowns": list(self.unknowns),
            "questions": list(self.questions),
            "next_steps": list(self.next_steps),
            "resource_needs": list(self.resource_needs),
        }


def sdf_initial_analysis_from_mapping(
    value: Mapping[str, Any],
) -> SDFInitialAnalysis:
    """Validate an exact JSON object; unknown fields are rejected."""
    expected = frozenset(
        {
            "schema",
            "understanding",
            "orientation_assessment",
            "research_axes",
            "assumptions",
            "unknowns",
            "questions",
            "next_steps",
            "resource_needs",
        }
    )
    if not isinstance(value, Mapping) or set(value) != expected:
        raise SDFInitialAnalysisContractError(
            "SDF initial-analysis mapping has missing or unknown fields"
        )
    raw_axes = value.get("research_axes")
    if not isinstance(raw_axes, list):
        raise SDFInitialAnalysisContractError("research_axes must be a list")
    axes: list[SDFInitialAnalysisAxis] = []
    for index, raw_axis in enumerate(raw_axes):
        if not isinstance(raw_axis, Mapping) or set(raw_axis) != {
            "title",
            "objective",
            "rationale",
        }:
            raise SDFInitialAnalysisContractError(
                f"research_axes[{index}] has missing or unknown fields"
            )
        axes.append(
            SDFInitialAnalysisAxis(
                title=_required_text(
                    f"research_axes[{index}].title", raw_axis.get("title")
                ),
                objective=_required_text(
                    f"research_axes[{index}].objective",
                    raw_axis.get("objective"),
                ),
                rationale=_required_text(
                    f"research_axes[{index}].rationale",
                    raw_axis.get("rationale"),
                ),
            )
        )
    list_values = {
        name: _text_list(
            name,
            value.get(name),
            minimum=1 if name == "next_steps" else 0,
        )
        for name in (
            "assumptions",
            "unknowns",
            "questions",
            "next_steps",
            "resource_needs",
        )
    }
    return SDFInitialAnalysis(
        schema=_required_text("schema", value.get("schema")),
        understanding=_required_text(
            "understanding", value.get("understanding"), limit=4096
        ),
        orientation_assessment=_required_text(
            "orientation_assessment",
            value.get("orientation_assessment"),
            limit=2048,
        ),
        research_axes=tuple(axes),
        **list_values,
    )


def sdf_initial_analysis_from_json(raw_text: str) -> SDFInitialAnalysis:
    """Parse one JSON-only LLM response without stripping or repairing it."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise SDFInitialAnalysisContractError("LLM response must be non-empty text")
    if len(raw_text) > 65536:
        raise SDFInitialAnalysisContractError("LLM response exceeds 65536 characters")
    try:
        value = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise SDFInitialAnalysisContractError(
            "LLM response is not a JSON object"
        ) from exc
    if not isinstance(value, Mapping):
        raise SDFInitialAnalysisContractError("LLM response must be a JSON object")
    return sdf_initial_analysis_from_mapping(value)


__all__ = (
    "SDF_INITIAL_ANALYSIS_SCHEMA",
    "SDFInitialAnalysis",
    "SDFInitialAnalysisAxis",
    "SDFInitialAnalysisContractError",
    "sdf_initial_analysis_from_json",
    "sdf_initial_analysis_from_mapping",
)
