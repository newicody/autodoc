"""Read-only validation of the historical production-server INI example.

This validator is retained for the phase-0241 documentation example only. It
uses ConfigObj like the application configuration loader, but it is not part
of the Scheduler B startup path and never loads runtime configuration itself.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from contracts.report_io import JsonReportWritePolicy, write_json_report_atomic
from context.prod_server_initial_config_requirements_0240 import (
    production_server_initial_configuration,
)

INI_VALIDATION_VERSION = "0241.r2"


INI_VALIDATION_BOUNDARY: dict[str, bool] = {
    "validation_only": True,
    "configobj_compatible_layout": True,
    "imports_configobj": True,
    "starts_openrc": False,
    "creates_scheduler": False,
    "creates_eventbus": False,
    "writes_postgresql": False,
    "writes_qdrant": False,
    "calls_github_api": False,
    "publishes_github": False,
    "publishes_events": False,
    "requires_non_stdlib": True,
}


@dataclass(frozen=True)
class IniValidationIssue:
    """One validation issue found in a production server INI file."""

    section: str
    key: str
    message: str


@dataclass(frozen=True)
class IniValidationResult:
    """JSON-compatible validation result."""

    version: str
    config_path: str
    valid: bool
    checked_sections: tuple[str, ...]
    issues: tuple[IniValidationIssue, ...]


REQUIRED_SECTION_KEYS: dict[str, tuple[str, ...]] = {
    "server": ("name", "state_dir", "run_dir", "log_dir"),
    "openrc": ("service_name", "command", "configtest"),
    "postgresql.connection": ("host", "port", "database", "user"),
    "qdrant.connection": ("url",),
    "qdrant.collection.autodoc_context_e5_small": (
        "collection",
        "vector_dimension",
        "distance",
        "normalized_vectors",
        "required_payload",
    ),
    "github": ("enabled", "mode", "token_env"),
    "github.repositories": ("allowlist",),
    "github.artifacts": ("scan_once_entrypoint", "project_push_frame_required"),
    "github.publication": ("publish_enabled_by_default", "publication_review_required"),
    "eventbus.attributes": ("required", "optional_redacted"),
}

REQUIRED_COMPONENT_KEYS: tuple[str, ...] = ("factory", "phase", "enabled")


def _section(parser: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    value = parser.get(name)
    return value if isinstance(value, Mapping) else {}


def _split_csv(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        values: Sequence[object] = value.split(",")
    elif isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray)):
        values = value
    else:
        values = ()
    return tuple(str(item).strip() for item in values if str(item).strip())


def _parse_boolean(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().casefold()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    return None


def _parse_integer(value: object, *, fallback: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def load_ini(path: Path) -> Mapping[str, Any]:
    """Load the historical INI example with the application's ConfigObj parser."""
    try:
        from configobj import ConfigObj
    except ImportError as exc:
        raise RuntimeError(
            "ConfigObj is required; install the root requirements.txt"
        ) from exc
    return ConfigObj(
        str(path),
        encoding="utf-8",
        interpolation=False,
        list_values=True,
        file_error=True,
    )


def validate_ini_parser(
    parser: Mapping[str, Any],
    *,
    config_path: Path,
) -> IniValidationResult:
    """Validate a parsed production-server INI mapping."""
    requirements = production_server_initial_configuration()
    issues: list[IniValidationIssue] = []

    for section_name in requirements.ini_sections:
        if not isinstance(parser.get(section_name), Mapping):
            issues.append(
                IniValidationIssue(section_name, "*", "missing required section")
            )

    for section_name, required_keys in REQUIRED_SECTION_KEYS.items():
        section = _section(parser, section_name)
        if not section:
            continue
        for key in required_keys:
            if key not in section:
                issues.append(
                    IniValidationIssue(section_name, key, "missing required key")
                )

    component_sections = tuple(
        section_name
        for section_name in requirements.ini_sections
        if section_name.startswith("component.")
    )
    for section_name in component_sections:
        section = _section(parser, section_name)
        if not section:
            continue
        for key in REQUIRED_COMPONENT_KEYS:
            if key not in section:
                issues.append(
                    IniValidationIssue(section_name, key, "missing component key")
                )

    github = _section(parser, "github")
    if github:
        token_env = str(github.get("token_env", "")).strip()
        mode = str(github.get("mode", "")).strip()
        if token_env != requirements.github_integration.token_env:
            issues.append(
                IniValidationIssue("github", "token_env", "must be GITHUB_TOKEN")
            )
        if mode != requirements.github_integration.mode:
            issues.append(
                IniValidationIssue("github", "mode", "must be artifact_exchange")
            )

    repositories = _section(parser, "github.repositories")
    if repositories:
        allowlist = _split_csv(repositories.get("allowlist", ""))
        if not allowlist:
            issues.append(
                IniValidationIssue(
                    "github.repositories",
                    "allowlist",
                    "must not be empty",
                )
            )

    publication = _section(parser, "github.publication")
    if publication:
        publish_enabled = _parse_boolean(
            publication.get("publish_enabled_by_default", True)
        )
        review_required = _parse_boolean(
            publication.get("publication_review_required", False)
        )
        if publish_enabled is None:
            issues.append(
                IniValidationIssue(
                    "github.publication",
                    "publish_enabled_by_default",
                    "must be boolean",
                )
            )
        elif publish_enabled:
            issues.append(
                IniValidationIssue(
                    "github.publication",
                    "publish_enabled_by_default",
                    "must be false initially",
                )
            )
        if review_required is None:
            issues.append(
                IniValidationIssue(
                    "github.publication",
                    "publication_review_required",
                    "must be boolean",
                )
            )
        elif not review_required:
            issues.append(
                IniValidationIssue(
                    "github.publication",
                    "publication_review_required",
                    "must be true",
                )
            )

    qdrant = _section(
        parser,
        "qdrant.collection.autodoc_context_e5_small",
    )
    if qdrant:
        dimension = _parse_integer(qdrant.get("vector_dimension", 0))
        distance = str(qdrant.get("distance", "")).strip()
        payload = _split_csv(qdrant.get("required_payload", ""))
        if dimension != 384:
            issues.append(
                IniValidationIssue(
                    "qdrant.collection.autodoc_context_e5_small",
                    "vector_dimension",
                    "must be 384",
                )
            )
        if distance != "cosine":
            issues.append(
                IniValidationIssue(
                    "qdrant.collection.autodoc_context_e5_small",
                    "distance",
                    "must be cosine",
                )
            )
        if "sql_ref" not in payload:
            issues.append(
                IniValidationIssue(
                    "qdrant.collection.autodoc_context_e5_small",
                    "required_payload",
                    "must include sql_ref",
                )
            )

    eventbus = _section(parser, "eventbus.attributes")
    if eventbus:
        required = set(_split_csv(eventbus.get("required", "")))
        for name in ("schema_version", "event_type", "trace_id", "component", "phase"):
            if name not in required:
                issues.append(
                    IniValidationIssue(
                        "eventbus.attributes",
                        "required",
                        f"must include {name}",
                    )
                )

    return IniValidationResult(
        version=INI_VALIDATION_VERSION,
        config_path=str(config_path),
        valid=not issues,
        checked_sections=tuple(requirements.ini_sections),
        issues=tuple(issues),
    )


def validate_ini_file(path: Path) -> IniValidationResult:
    """Load and validate a historical production-server INI example."""
    return validate_ini_parser(load_ini(path), config_path=path)


def validation_to_dict(result: IniValidationResult) -> dict[str, Any]:
    """Convert a validation result to JSON-compatible data."""
    return asdict(result)


def write_ini_validation_report(
    *,
    config_path: Path,
    output_path: Path,
) -> dict[str, Any]:
    """Validate an INI example and write a JSON report."""
    result = validate_ini_file(config_path)
    payload = {
        "production_server_ini_validation_written": True,
        "validation": validation_to_dict(result),
        "boundary": dict(INI_VALIDATION_BOUNDARY),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    write_json_report_atomic(JsonReportWritePolicy(path=output_path), payload)
    return payload
