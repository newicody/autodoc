from __future__ import annotations

import json
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping


CELL_STATE_SCHEMA = "missipy.cell_state.v1"


class _FrozenDict(dict[str, Any]):
    """JSON-compatible dictionary that rejects ordinary mutation."""

    def _immutable(self, *_args: object, **_kwargs: object) -> None:
        raise TypeError("nested CellState values are immutable")

    __setitem__ = _immutable
    __delitem__ = _immutable
    clear = _immutable
    pop = _immutable
    popitem = _immutable
    setdefault = _immutable
    update = _immutable
    __ior__ = _immutable


class _FrozenList(list[Any]):
    """JSON-compatible list that rejects ordinary mutation."""

    def _immutable(self, *_args: object, **_kwargs: object) -> None:
        raise TypeError("nested CellState values are immutable")

    __setitem__ = _immutable
    __delitem__ = _immutable
    append = _immutable
    clear = _immutable
    extend = _immutable
    insert = _immutable
    pop = _immutable
    remove = _immutable
    reverse = _immutable
    sort = _immutable
    __iadd__ = _immutable
    __imul__ = _immutable


def _freeze_json_value(value: Any) -> Any:
    if isinstance(value, dict):
        return _FrozenDict(
            {key: _freeze_json_value(item) for key, item in value.items()}
        )
    if isinstance(value, list):
        return _FrozenList(_freeze_json_value(item) for item in value)
    return value


def _thaw_json_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _thaw_json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_thaw_json_value(item) for item in value]
    return value


def _freeze_mapping(name: str, value: Mapping[str, Any]) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise TypeError(f"{name} must be a mapping")
    try:
        copied = json.loads(json.dumps(dict(value), ensure_ascii=False, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must contain JSON-compatible finite values") from exc
    return MappingProxyType(
        {key: _freeze_json_value(item) for key, item in copied.items()}
    )


def _freeze_records(name: str, values: tuple[Mapping[str, Any], ...]) -> tuple[Mapping[str, Any], ...]:
    if not isinstance(values, (tuple, list)):
        raise TypeError(f"{name} must be a sequence of mappings")
    return tuple(_freeze_mapping(f"{name}[{index}]", value) for index, value in enumerate(values))


@dataclass(frozen=True, slots=True)
class CellState:
    """Self-reported, versioned cellular state published by its owning component.

    Load and activity are deliberately descriptive mappings: their units and
    semantics belong to the producer. Unknown values stay absent rather than
    being converted to zero. This contract does not grant execution authority.
    """

    cell_id: str
    component_id: str
    activity_type: str
    observed_at: str
    activity: Mapping[str, Any]
    load: Mapping[str, Any]
    capabilities: tuple[str, ...] = ()
    needs: tuple[str, ...] = ()
    interactions: tuple[Mapping[str, Any], ...] = ()
    freshness: Mapping[str, Any] = field(default_factory=dict)
    provenance: Mapping[str, Any] = field(default_factory=dict)
    task_id: str = ""
    source_class: str = ""
    version: int = 1
    schema: str = CELL_STATE_SCHEMA

    def __post_init__(self) -> None:
        for name in ("cell_id", "component_id", "activity_type", "observed_at"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if self.schema != CELL_STATE_SCHEMA:
            raise ValueError(f"unsupported cell state schema: {self.schema!r}")
        if isinstance(self.version, bool) or not isinstance(self.version, int) or self.version < 1:
            raise ValueError("version must be a positive integer")
        if not isinstance(self.capabilities, (tuple, list)):
            raise TypeError("capabilities must be a sequence of strings")
        if not isinstance(self.needs, (tuple, list)):
            raise TypeError("needs must be a sequence of strings")
        if any(not isinstance(item, str) or not item.strip() for item in self.capabilities):
            raise ValueError("capabilities must contain non-empty strings")
        if any(not isinstance(item, str) or not item.strip() for item in self.needs):
            raise ValueError("needs must contain non-empty strings")
        object.__setattr__(self, "activity", _freeze_mapping("activity", self.activity))
        object.__setattr__(self, "load", _freeze_mapping("load", self.load))
        object.__setattr__(self, "freshness", _freeze_mapping("freshness", self.freshness))
        object.__setattr__(self, "provenance", _freeze_mapping("provenance", self.provenance))
        object.__setattr__(self, "interactions", _freeze_records("interactions", self.interactions))
        object.__setattr__(self, "capabilities", tuple(self.capabilities))
        object.__setattr__(self, "needs", tuple(self.needs))

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "activity": _thaw_json_value(self.activity),
            "activity_type": self.activity_type,
            "capabilities": list(self.capabilities),
            "cell_id": self.cell_id,
            "component_id": self.component_id,
            "freshness": _thaw_json_value(self.freshness),
            "interactions": [_thaw_json_value(item) for item in self.interactions],
            "load": _thaw_json_value(self.load),
            "needs": list(self.needs),
            "observed_at": self.observed_at,
            "provenance": _thaw_json_value(self.provenance),
            "schema": self.schema,
            "source_class": self.source_class,
            "task_id": self.task_id,
            "version": self.version,
        }

    def to_json_line(self) -> str:
        return json.dumps(self.to_json_dict(), ensure_ascii=False, sort_keys=True) + "\n"

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "CellState":
        if not isinstance(value, Mapping):
            raise TypeError("cell state must be a mapping")
        return cls(
            cell_id=value["cell_id"],
            component_id=value["component_id"],
            activity_type=value["activity_type"],
            observed_at=value["observed_at"],
            activity=value.get("activity", {}),
            load=value.get("load", {}),
            capabilities=tuple(value.get("capabilities", ())),
            needs=tuple(value.get("needs", ())),
            interactions=tuple(value.get("interactions", ())),
            freshness=value.get("freshness", {}),
            provenance=value.get("provenance", {}),
            task_id=value.get("task_id", ""),
            source_class=value.get("source_class", ""),
            version=value.get("version", 1),
            schema=value.get("schema", ""),
        )

    @classmethod
    def from_payload(cls, payload: Any) -> "CellState":
        if isinstance(payload, cls):
            return payload
        if not isinstance(payload, Mapping):
            raise TypeError("cell message payload must be a CellState or mapping")
        return cls.from_mapping(payload)
