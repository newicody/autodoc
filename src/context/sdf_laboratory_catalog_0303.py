"""Validated cellular inventory of the configured research laboratories."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass

from contracts.event import Event, EventType

SDF_LABORATORY_CATALOG_SCHEMA = "missipy.research.sdf_laboratory_catalog.v1"
SDF_LABORATORY_CATALOG_ENTRY_SCHEMA = (
    "missipy.research.sdf_laboratory_catalog_entry.v1"
)
SDF_LABORATORY_COMPONENT_REFS = (
    "component:laboratory-mechanical-analytical",
    "component:laboratory-physics",
    "component:laboratory-technical-drawing",
    "component:laboratory-mathematics",
    "component:laboratory-rendering-production",
    "component:laboratory-drawing",
    "component:laboratory-video",
    "component:laboratory-schematics",
    "component:laboratory-music",
    "component:laboratory-gare",
)
SDF_CONFIGURED_LABORATORY_CONTEXT_SCHEMA = (
    "missipy.configured_laboratory_context.v1"
)
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_SOFTWARE_PROBE_KINDS = frozenset({"command", "python_module"})


class SDFLaboratoryCatalogError(ValueError):
    """Raised when a cellular laboratory catalogue response is not authoritative."""


def _required_text(name: str, value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SDFLaboratoryCatalogError(f"{name} must be a non-empty string")
    return value


def _nonnegative_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise SDFLaboratoryCatalogError(f"{name} must be a non-negative integer")
    return value


@dataclass(frozen=True, slots=True)
class SDFLaboratorySoftwareProbe:
    """Descriptive software probe; availability is not execution capability."""

    software_ref: str
    probe_kind: str
    target: str
    purpose: str
    available: bool
    resolved_path: str | None

    def __post_init__(self) -> None:
        for name in ("software_ref", "probe_kind", "target", "purpose"):
            _required_text(name, getattr(self, name))
        if self.probe_kind not in _SOFTWARE_PROBE_KINDS:
            raise SDFLaboratoryCatalogError("unsupported software probe kind")
        if not isinstance(self.available, bool):
            raise SDFLaboratoryCatalogError(
                "software probe available must be boolean"
            )
        if self.resolved_path is not None and (
            not isinstance(self.resolved_path, str) or not self.resolved_path
        ):
            raise SDFLaboratoryCatalogError(
                "software probe resolved_path must be non-empty text or None"
            )

    @classmethod
    def from_mapping(cls, raw: Mapping[str, object]) -> SDFLaboratorySoftwareProbe:
        available = raw.get("available")
        resolved_path = raw.get("resolved_path")
        if not isinstance(available, bool):
            raise SDFLaboratoryCatalogError(
                "software probe available must be boolean"
            )
        if resolved_path is not None and not isinstance(resolved_path, str):
            raise SDFLaboratoryCatalogError(
                "software probe resolved_path must be text or None"
            )
        return cls(
            software_ref=_required_text("software_ref", raw.get("software_ref")),
            probe_kind=_required_text("probe_kind", raw.get("probe_kind")),
            target=_required_text("target", raw.get("target")),
            purpose=_required_text("purpose", raw.get("purpose")),
            available=available,
            resolved_path=resolved_path,
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "software_ref": self.software_ref,
            "probe_kind": self.probe_kind,
            "target": self.target,
            "purpose": self.purpose,
            "available": self.available,
            "resolved_path": self.resolved_path,
        }


@dataclass(frozen=True, slots=True)
class SDFLaboratoryCatalogEntry:
    """One identity-checked, read-only catalogue entry returned by a lab cell."""

    component_ref: str
    laboratory_ref: str
    display_name: str
    domain: str
    role: str
    enabled: bool
    availability: str
    capabilities: tuple[str, ...]
    software_probes: tuple[SDFLaboratorySoftwareProbe, ...]
    load_status: str
    load_reason: str | None
    execution_backend: str
    config_digest: str
    observed_at: str
    config_error: str | None

    def __post_init__(self) -> None:
        if self.component_ref not in SDF_LABORATORY_COMPONENT_REFS:
            raise SDFLaboratoryCatalogError(
                "laboratory component is not in the configured catalogue"
            )
        laboratory_id = self.component_ref.removeprefix("component:laboratory-")
        if self.laboratory_ref != f"laboratory:{laboratory_id}":
            raise SDFLaboratoryCatalogError(
                "laboratory component and laboratory refs differ"
            )
        for field_name in (
            "display_name",
            "domain",
            "role",
            "availability",
            "load_status",
            "execution_backend",
            "observed_at",
        ):
            _required_text(field_name, getattr(self, field_name))
        if not isinstance(self.enabled, bool):
            raise SDFLaboratoryCatalogError("enabled must be a boolean")
        if self.availability not in {"declared", "disabled", "unavailable"}:
            raise SDFLaboratoryCatalogError(
                "unknown laboratory availability state"
            )
        if not isinstance(self.capabilities, (tuple, list)):
            raise SDFLaboratoryCatalogError(
                "laboratory capabilities must be a sequence"
            )
        capabilities = tuple(self.capabilities)
        if any(
            not isinstance(item, str) or not item.strip()
            for item in capabilities
        ):
            raise SDFLaboratoryCatalogError(
                "laboratory capabilities must be non-empty strings"
            )
        if len(set(capabilities)) != len(capabilities):
            raise SDFLaboratoryCatalogError(
                "laboratory capabilities must be unique"
            )
        object.__setattr__(self, "capabilities", capabilities)
        probes = tuple(self.software_probes)
        if not all(
            isinstance(item, SDFLaboratorySoftwareProbe) for item in probes
        ):
            raise SDFLaboratoryCatalogError(
                "software_probes must contain typed probe values"
            )
        probe_refs = tuple(item.software_ref for item in probes)
        if len(probe_refs) != len(set(probe_refs)):
            raise SDFLaboratoryCatalogError(
                "software probe refs must be unique within a laboratory"
            )
        object.__setattr__(self, "software_probes", probes)
        if (not self.enabled and self.availability != "disabled") or (
            self.enabled and self.config_error is None
            and self.availability != "declared"
        ) or (self.config_error is not None and self.availability != "unavailable"):
            raise SDFLaboratoryCatalogError(
                "laboratory availability conflicts with its configuration state"
            )
        if self.load_reason is not None and not isinstance(self.load_reason, str):
            raise SDFLaboratoryCatalogError("load_reason must be text or None")
        if self.config_error is not None and not isinstance(self.config_error, str):
            raise SDFLaboratoryCatalogError("config_error must be text or None")
        if not isinstance(self.config_digest, str) or not _SHA256_RE.fullmatch(
            self.config_digest
        ):
            raise SDFLaboratoryCatalogError(
                "config_digest must be a lowercase SHA-256 digest"
            )

    @property
    def software_probe_count(self) -> int:
        return len(self.software_probes)

    @property
    def software_available_count(self) -> int:
        return sum(item.available for item in self.software_probes)

    @classmethod
    def from_cell_response(
        cls,
        component_ref: str,
        response: Event,
        *,
        sdf_component_ref: str,
    ) -> SDFLaboratoryCatalogEntry:
        """Validate one correlated response after ComponentCellAccess decoding."""
        if (
            not isinstance(response, Event)
            or response.type is not EventType.CELL_MESSAGE
            or response.source != component_ref
            or response.dest != sdf_component_ref
            or response.data_handles
        ):
            raise SDFLaboratoryCatalogError(
                "laboratory cell response identity or payload transport is invalid"
            )
        payload = response.payload
        if not isinstance(payload, Mapping) or payload.get("ok") is not True:
            raise SDFLaboratoryCatalogError(
                "laboratory cell did not return a successful context"
            )
        context = payload.get("context")
        if not isinstance(context, Mapping):
            raise SDFLaboratoryCatalogError("laboratory cell context is missing")
        if (
            context.get("schema") != SDF_CONFIGURED_LABORATORY_CONTEXT_SCHEMA
            or context.get("component_ref") != component_ref
            or context.get("execution_authority") != "scheduler"
        ):
            raise SDFLaboratoryCatalogError(
                "laboratory context schema, component or authority differs"
            )
        laboratory_id = component_ref.removeprefix("component:laboratory-")
        if context.get("laboratory_ref") != f"laboratory:{laboratory_id}":
            raise SDFLaboratoryCatalogError(
                "laboratory context ref differs from its component"
            )
        raw_capabilities = context.get("capabilities")
        if not isinstance(raw_capabilities, (list, tuple)):
            raise SDFLaboratoryCatalogError(
                "laboratory capabilities must be a sequence"
            )
        raw_software = context.get("software")
        if not isinstance(raw_software, (list, tuple)):
            raise SDFLaboratoryCatalogError(
                "laboratory software probes must be a sequence"
            )
        probes: list[SDFLaboratorySoftwareProbe] = []
        for raw_probe in raw_software:
            if not isinstance(raw_probe, Mapping):
                raise SDFLaboratoryCatalogError(
                    "laboratory software probe must be a mapping"
                )
            probes.append(SDFLaboratorySoftwareProbe.from_mapping(raw_probe))
        software_probe_count = _nonnegative_int(
            "software_probe_count", context.get("software_probe_count")
        )
        software_available_count = _nonnegative_int(
            "software_available_count", context.get("software_available_count")
        )
        if (
            software_probe_count != len(probes)
            or software_available_count
            != sum(probe.available for probe in probes)
        ):
            raise SDFLaboratoryCatalogError(
                "software probe counts do not match the probe inventory"
            )
        load = context.get("load")
        if not isinstance(load, Mapping):
            raise SDFLaboratoryCatalogError("laboratory load status is missing")
        return cls(
            component_ref=component_ref,
            laboratory_ref=_required_text(
                "laboratory_ref", context.get("laboratory_ref")
            ),
            display_name=_required_text("display_name", context.get("display_name")),
            domain=_required_text("domain", context.get("domain")),
            role=_required_text("role", context.get("role")),
            enabled=context.get("enabled"),  # type: ignore[arg-type]
            availability=_required_text("availability", context.get("availability")),
            capabilities=tuple(raw_capabilities),
            software_probes=tuple(probes),
            load_status=_required_text("load.status", load.get("status")),
            load_reason=load.get("reason"),  # type: ignore[arg-type]
            execution_backend=_required_text(
                "execution_backend", context.get("execution_backend")
            ),
            config_digest=_required_text(
                "config_digest", context.get("config_digest")
            ),
            observed_at=_required_text("observed_at", context.get("observed_at")),
            config_error=context.get("config_error"),  # type: ignore[arg-type]
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": SDF_LABORATORY_CATALOG_ENTRY_SCHEMA,
            "component_ref": self.component_ref,
            "laboratory_ref": self.laboratory_ref,
            "display_name": self.display_name,
            "domain": self.domain,
            "role": self.role,
            "enabled": self.enabled,
            "availability": self.availability,
            "capabilities": list(self.capabilities),
            "software_probes": [
                item.to_mapping() for item in self.software_probes
            ],
            "software_probe_count": self.software_probe_count,
            "software_available_count": self.software_available_count,
            "load_status": self.load_status,
            "load_reason": self.load_reason,
            "execution_backend": self.execution_backend,
            "config_digest": self.config_digest,
            "observed_at": self.observed_at,
            "config_error": self.config_error,
            "execution_eligibility": "not_proven",
        }


@dataclass(frozen=True, slots=True)
class SDFLaboratoryCatalogSnapshot:
    """In-memory work-graph snapshot; not a provider registry or execution grant."""

    invocation_ref: str
    entries: tuple[SDFLaboratoryCatalogEntry, ...]
    failed_component_refs: tuple[str, ...]
    captured_at: str
    digest: str

    def __post_init__(self) -> None:
        _required_text("invocation_ref", self.invocation_ref)
        _required_text("captured_at", self.captured_at)
        entries = tuple(self.entries)
        failures = tuple(self.failed_component_refs)
        if not all(
            isinstance(item, SDFLaboratoryCatalogEntry) for item in entries
        ):
            raise TypeError("entries must contain SDFLaboratoryCatalogEntry values")
        entry_refs = tuple(item.component_ref for item in entries)
        if len(set(entry_refs)) != len(entry_refs):
            raise SDFLaboratoryCatalogError(
                "laboratory catalogue contains duplicate components"
            )
        canonical_entries = tuple(
            item for item in SDF_LABORATORY_COMPONENT_REFS if item in entry_refs
        )
        if canonical_entries != entry_refs:
            raise SDFLaboratoryCatalogError(
                "laboratory catalogue entries are not in canonical order"
            )
        if any(item not in SDF_LABORATORY_COMPONENT_REFS for item in failures):
            raise SDFLaboratoryCatalogError(
                "failed refs contain an unknown laboratory"
            )
        if len(set(failures)) != len(failures) or set(entry_refs).intersection(failures):
            raise SDFLaboratoryCatalogError(
                "laboratory catalogue result has duplicate/conflicting refs"
            )
        if set(entry_refs).union(failures) != set(SDF_LABORATORY_COMPONENT_REFS):
            raise SDFLaboratoryCatalogError(
                "laboratory catalogue result is incomplete or ambiguous"
            )
        object.__setattr__(self, "entries", entries)
        object.__setattr__(self, "failed_component_refs", failures)
        expected_digest = _snapshot_digest(self.invocation_ref, entries, failures)
        if self.digest != expected_digest:
            raise SDFLaboratoryCatalogError(
                "laboratory catalogue digest differs from its content"
            )

    @property
    def complete(self) -> bool:
        return not self.failed_component_refs

    def to_mapping(self) -> dict[str, object]:
        return {
            "schema": SDF_LABORATORY_CATALOG_SCHEMA,
            "invocation_ref": self.invocation_ref,
            "entries": [item.to_mapping() for item in self.entries],
            "failed_component_refs": list(self.failed_component_refs),
            "expected_component_refs": list(SDF_LABORATORY_COMPONENT_REFS),
            "complete": self.complete,
            "captured_at": self.captured_at,
            "digest": self.digest,
        }


def build_sdf_laboratory_catalog_snapshot(
    invocation_ref: str,
    responses: Mapping[str, object],
    *,
    captured_at: str,
    sdf_component_ref: str,
) -> SDFLaboratoryCatalogSnapshot:
    """Aggregate only identity-verified cell replies; failures stay visible."""
    entries: list[SDFLaboratoryCatalogEntry] = []
    failures: list[str] = []
    for component_ref in SDF_LABORATORY_COMPONENT_REFS:
        response = responses.get(component_ref)
        if not isinstance(response, Event):
            failures.append(component_ref)
            continue
        try:
            entries.append(
                SDFLaboratoryCatalogEntry.from_cell_response(
                    component_ref,
                    response,
                    sdf_component_ref=sdf_component_ref,
                )
            )
        except (SDFLaboratoryCatalogError, TypeError, ValueError):
            failures.append(component_ref)
    digest = _snapshot_digest(invocation_ref, tuple(entries), tuple(failures))
    return SDFLaboratoryCatalogSnapshot(
        invocation_ref=invocation_ref,
        entries=tuple(entries),
        failed_component_refs=tuple(failures),
        captured_at=captured_at,
        digest=digest,
    )


def _snapshot_digest(
    invocation_ref: str,
    entries: tuple[SDFLaboratoryCatalogEntry, ...],
    failed_component_refs: tuple[str, ...],
) -> str:
    payload = {
        "schema": SDF_LABORATORY_CATALOG_SCHEMA,
        "invocation_ref": invocation_ref,
        "entries": [item.to_mapping() for item in entries],
        "failed_component_refs": list(failed_component_refs),
    }
    encoded = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


__all__ = (
    "SDF_CONFIGURED_LABORATORY_CONTEXT_SCHEMA",
    "SDF_LABORATORY_CATALOG_ENTRY_SCHEMA",
    "SDF_LABORATORY_CATALOG_SCHEMA",
    "SDF_LABORATORY_COMPONENT_REFS",
    "SDFLaboratoryCatalogEntry",
    "SDFLaboratoryCatalogError",
    "SDFLaboratoryCatalogSnapshot",
    "SDFLaboratorySoftwareProbe",
    "build_sdf_laboratory_catalog_snapshot",
)
