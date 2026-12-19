"""Production server component registry for phase 0242.

The registry is a declarative table built from the validated historical
production-server example. ConfigObj supplies the same mapping shape as the
application configuration loader. This module is not part of Scheduler B
startup and never instantiates components.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from context.prod_server_ini_validation_0241 import load_ini, validate_ini_file
from contracts.report_io import JsonReportWritePolicy, write_json_report_atomic

COMPONENT_REGISTRY_VERSION = "0242.r2"


COMPONENT_REGISTRY_BOUNDARY: dict[str, bool] = {
    "registry_only": True,
    "validates_ini_first": True,
    "imports_factory_modules": False,
    "calls_factories": False,
    "creates_scheduler": False,
    "creates_eventbus": False,
    "starts_openrc": False,
    "starts_threads": False,
    "publishes_events": False,
    "calls_github_api": False,
    "writes_postgresql": False,
    "writes_qdrant": False,
    "requires_non_stdlib": True,
}


FACTORY_REF_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*:[A-Za-z_][A-Za-z0-9_]*$")


COMMAND_COMPONENTS = frozenset(
    {
        "scheduler",
        "sql_context_store",
        "qdrant_projection",
        "github_artifact_exchange",
    }
)
OBSERVATION_COMPONENTS = frozenset({"eventbus", "passive_supervisor_sink"})
DEFAULT_DEPENDENCIES: dict[str, tuple[str, ...]] = {
    "sql_context_store": ("scheduler",),
    "qdrant_projection": ("sql_context_store",),
    "github_artifact_exchange": ("scheduler", "sql_context_store"),
    "passive_supervisor_sink": ("eventbus",),
}


@dataclass(frozen=True)
class ComponentRegistryIssue:
    """One registry issue found while reading component sections."""

    component_id: str
    field: str
    message: str


@dataclass(frozen=True)
class ComponentRegistryEntry:
    """One declarative component registry entry."""

    component_id: str
    factory: str
    phase: str
    enabled: bool
    depends_on: tuple[str, ...]
    command_path: bool
    observation_path: bool


@dataclass(frozen=True)
class ComponentRegistryReport:
    """JSON-compatible component registry report."""

    version: str
    config_path: str
    valid: bool
    ordered_components: tuple[str, ...]
    entries: tuple[ComponentRegistryEntry, ...]
    issues: tuple[ComponentRegistryIssue, ...]


def _split_csv(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        values: Sequence[object] = value.split(",")
    elif isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray)):
        values = value
    else:
        values = ()
    return tuple(str(item).strip() for item in values if str(item).strip())


def _boolean(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().casefold()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    return None


def _component_id_from_section(section: str) -> str:
    return section.removeprefix("component.")


def _component_sections(configuration: Mapping[str, Any]) -> tuple[str, ...]:
    return tuple(
        section
        for section in configuration
        if isinstance(section, str) and section.startswith("component.")
    )


def _entry_from_section(
    configuration: Mapping[str, Any],
    section: str,
) -> tuple[ComponentRegistryEntry | None, tuple[ComponentRegistryIssue, ...]]:
    component_id = _component_id_from_section(section)
    issues: list[ComponentRegistryIssue] = []
    section_values = configuration.get(section)
    if not isinstance(section_values, Mapping):
        return None, (
            ComponentRegistryIssue(
                component_id,
                "section",
                "missing component section",
            ),
        )

    factory = str(section_values.get("factory", "")).strip()
    phase = str(section_values.get("phase", "")).strip()
    enabled = _boolean(section_values.get("enabled", False))
    if enabled is None:
        issues.append(
            ComponentRegistryIssue(
                component_id,
                "enabled",
                "must be a boolean value",
            )
        )
        enabled = False

    depends_on = _split_csv(section_values.get("depends_on", ""))
    if not depends_on:
        depends_on = DEFAULT_DEPENDENCIES.get(component_id, ())

    if not factory:
        issues.append(
            ComponentRegistryIssue(component_id, "factory", "missing factory reference")
        )
    elif not FACTORY_REF_RE.match(factory):
        issues.append(
            ComponentRegistryIssue(
                component_id,
                "factory",
                "must use module:function syntax",
            )
        )

    if not phase:
        issues.append(ComponentRegistryIssue(component_id, "phase", "missing phase"))

    if issues:
        return None, tuple(issues)

    return (
        ComponentRegistryEntry(
            component_id=component_id,
            factory=factory,
            phase=phase,
            enabled=enabled,
            depends_on=depends_on,
            command_path=component_id in COMMAND_COMPONENTS,
            observation_path=component_id in OBSERVATION_COMPONENTS,
        ),
        (),
    )


def dependency_order(
    entries: tuple[ComponentRegistryEntry, ...],
) -> tuple[tuple[str, ...], tuple[ComponentRegistryIssue, ...]]:
    """Return dependency order for enabled entries without instantiating them."""
    enabled_entries = {entry.component_id: entry for entry in entries if entry.enabled}
    issues: list[ComponentRegistryIssue] = []

    for entry in enabled_entries.values():
        for dependency in entry.depends_on:
            if dependency not in enabled_entries:
                issues.append(
                    ComponentRegistryIssue(
                        entry.component_id,
                        "depends_on",
                        f"unknown or disabled dependency {dependency}",
                    )
                )

    ordered: list[str] = []
    remaining = set(enabled_entries)
    while remaining:
        ready = sorted(
            component_id
            for component_id in remaining
            if all(
                dependency in ordered
                for dependency in enabled_entries[component_id].depends_on
            )
        )
        if not ready:
            cycle = ",".join(sorted(remaining))
            issues.append(
                ComponentRegistryIssue("*", "depends_on", f"dependency cycle {cycle}")
            )
            break
        ordered.extend(ready)
        remaining.difference_update(ready)

    return tuple(ordered), tuple(issues)


def build_component_registry(config_path: Path) -> ComponentRegistryReport:
    """Build the declarative component registry from a validated INI example."""
    ini_validation = validate_ini_file(config_path)
    configuration = load_ini(config_path)

    entries: list[ComponentRegistryEntry] = []
    issues: list[ComponentRegistryIssue] = []

    if not ini_validation.valid:
        for issue in ini_validation.issues:
            issues.append(
                ComponentRegistryIssue(issue.section, issue.key, issue.message)
            )

    for section in _component_sections(configuration):
        entry, section_issues = _entry_from_section(configuration, section)
        issues.extend(section_issues)
        if entry is not None:
            entries.append(entry)

    ordered_components, dependency_issues = dependency_order(tuple(entries))
    issues.extend(dependency_issues)

    return ComponentRegistryReport(
        version=COMPONENT_REGISTRY_VERSION,
        config_path=str(config_path),
        valid=not issues,
        ordered_components=ordered_components,
        entries=tuple(entries),
        issues=tuple(issues),
    )


def registry_to_dict(report: ComponentRegistryReport) -> dict[str, Any]:
    """Convert a component registry report to JSON-compatible data."""
    return asdict(report)


def write_component_registry_report(
    *,
    config_path: Path,
    output_path: Path,
) -> dict[str, Any]:
    """Build and write the component registry report."""
    report = build_component_registry(config_path)
    payload = {
        "production_server_component_registry_written": True,
        "registry": registry_to_dict(report),
        "boundary": dict(COMPONENT_REGISTRY_BOUNDARY),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    write_json_report_atomic(JsonReportWritePolicy(path=output_path), payload)
    return payload
