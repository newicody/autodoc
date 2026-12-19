"""Manual installed runtime configuration for the live r15 closed loop.

This module is a pure configuration boundary. It loads PostgreSQL credentials
from the central ConfigObj mapping and resolves no network client, opens no
database and constructs no Scheduler. An optional Qdrant API key is referenced
by environment-variable name and is never returned by public mappings.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any
from urllib.parse import urlparse

MANUAL_RUNTIME_CONFIGURATION_SCHEMA = (
    "missipy.love.manual_installed_runtime_configuration.v1"
)


class ManualRuntimeConfigurationError(ValueError):
    """Raised when the local runtime configuration is incomplete or unsafe."""


def _section(payload: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    value = payload.get(name)
    return value if isinstance(value, Mapping) else {}


def _resolve_configured_model_path(
    value: object,
    paths: Mapping[str, Any],
) -> str:
    """Resolve relative model paths from the configured repository root."""
    raw_value = str(value).strip()
    if not raw_value:
        return ""
    configured = Path(raw_value).expanduser()
    if configured.is_absolute():
        return str(configured)
    repository_root_value = str(paths.get("repository_root", ".")).strip() or "."
    repository_root = Path(repository_root_value).expanduser()
    if not repository_root.is_absolute():
        repository_root = Path(__file__).resolve().parents[2] / repository_root
    return str((repository_root / configured).resolve())


def _required(
    payload: Mapping[str, Any],
    section: str,
    option: str,
) -> str:
    value = str(_section(payload, section).get(option, "")).strip()
    if not value:
        raise ManualRuntimeConfigurationError(
            f"missing [{section}] {option} in config/love_installed_runtime.ini"
        )
    return value


def _positive_int(
    payload: Mapping[str, Any],
    section: str,
    option: str,
    *,
    fallback: int,
) -> int:
    try:
        value = int(_section(payload, section).get(option, fallback))
    except (TypeError, ValueError) as exc:
        raise ManualRuntimeConfigurationError(
            f"[{section}] {option} must be an integer"
        ) from exc
    if value <= 0:
        raise ManualRuntimeConfigurationError(
            f"[{section}] {option} must be positive"
        )
    return value


def _positive_float(
    payload: Mapping[str, Any],
    section: str,
    option: str,
    *,
    fallback: float,
) -> float:
    try:
        value = float(_section(payload, section).get(option, fallback))
    except (TypeError, ValueError) as exc:
        raise ManualRuntimeConfigurationError(
            f"[{section}] {option} must be numeric"
        ) from exc
    if value <= 0:
        raise ManualRuntimeConfigurationError(
            f"[{section}] {option} must be positive"
        )
    return value


def _validate_language_model_contract(model: Mapping[str, Any]) -> None:
    """Reject catalogue values that this installed E5/Qdrant path cannot honor."""
    expected = {
        "task": "embedding",
        "tokenizer": "transformers.multilingual-e5-small",
        "normalized": "true",
        "pooling": "mean",
        "qdrant_distance": "cosine",
    }
    for option, required in expected.items():
        actual = str(model.get(option, "")).strip().casefold()
        if actual != required:
            raise ManualRuntimeConfigurationError(
                f"language model {option} must be {required!r} for the installed E5 path"
            )

    raw_devices = model.get("candidate_devices", ())
    if isinstance(raw_devices, str):
        devices = tuple(
            item.strip().upper()
            for item in raw_devices.replace(";", ",").split(",")
            if item.strip()
        )
    elif isinstance(raw_devices, (list, tuple)):
        devices = tuple(str(item).strip().upper() for item in raw_devices if str(item).strip())
    else:
        devices = ()
    selected_device = str(model.get("device", "")).strip().upper()
    if not devices or selected_device not in devices:
        raise ManualRuntimeConfigurationError(
            "language model device must be included in candidate_devices"
        )


def _require_loopback_host(name: str, host: str) -> None:
    normalized = host.strip().casefold().strip("[]")
    if normalized not in {"127.0.0.1", "localhost", "::1"}:
        raise ManualRuntimeConfigurationError(
            f"{name} must remain loopback for this installed prototype"
        )


@dataclass(frozen=True, slots=True)
class PostgreSqlRuntimeSettings:
    host: str
    port: int
    database: str
    user: str
    password: str
    sslmode: str
    schema_name: str
    connect_timeout_seconds: int = 5

    def __post_init__(self) -> None:
        _require_loopback_host("postgresql host", self.host)
        for name, value in {
            "database": self.database,
            "user": self.user,
            "sslmode": self.sslmode,
            "schema": self.schema_name,
        }.items():
            if not value.strip():
                raise ManualRuntimeConfigurationError(
                    f"postgresql {name} must be non-empty"
                )
        if self.port <= 0 or self.connect_timeout_seconds <= 0:
            raise ManualRuntimeConfigurationError(
                "postgresql port and timeout must be positive"
            )

    def to_public_mapping(self) -> Mapping[str, Any]:
        return MappingProxyType(
            {
                "host": self.host,
                "port": self.port,
                "database": self.database,
                "user": self.user,
                "password_configured": bool(self.password),
                "secret_value_serialized": False,
                "sslmode": self.sslmode,
                "schema": self.schema_name,
                "connect_timeout_seconds": self.connect_timeout_seconds,
            }
        )


@dataclass(frozen=True, slots=True)
class QdrantRuntimeSettings:
    url: str
    grpc_port: int
    api_key_env: str
    collection: str
    vector_name: str
    dimension: int
    distance: str
    timeout_seconds: float = 5.0
    physical_collection: str = ""
    collection_alias: str = ""
    dense_vector_name: str = "dense_e5_v1"
    sparse_vector_name: str = "sparse_lexical_v1"
    named_vectors_enabled: bool = False

    def __post_init__(self) -> None:
        parsed = urlparse(self.url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ManualRuntimeConfigurationError("qdrant url must be HTTP(S)")
        _require_loopback_host("qdrant host", parsed.hostname)
        if self.grpc_port <= 0 or self.timeout_seconds <= 0:
            raise ManualRuntimeConfigurationError(
                "qdrant grpc_port and timeout must be positive"
            )
        collection = self.collection.strip()
        if not collection:
            raise ManualRuntimeConfigurationError(
                "qdrant collection or alias must be non-empty"
            )
        object.__setattr__(
            self,
            "physical_collection",
            self.physical_collection.strip() or collection,
        )
        object.__setattr__(
            self,
            "collection_alias",
            self.collection_alias.strip() or collection,
        )
        object.__setattr__(
            self,
            "dense_vector_name",
            self.dense_vector_name.strip()
            or self.vector_name.strip()
            or "dense_e5_v1",
        )
        object.__setattr__(
            self,
            "sparse_vector_name",
            self.sparse_vector_name.strip() or "sparse_lexical_v1",
        )
        for name in ("collection", "physical_collection", "collection_alias"):
            if not getattr(self, name).strip():
                raise ManualRuntimeConfigurationError(
                    f"qdrant {name} must be non-empty"
                )
        if not isinstance(self.named_vectors_enabled, bool):
            raise ManualRuntimeConfigurationError(
                "qdrant named_vectors_enabled must be boolean"
            )
        if self.named_vectors_enabled:
            if not self.dense_vector_name.strip() or not self.sparse_vector_name.strip():
                raise ManualRuntimeConfigurationError(
                    "qdrant named dense and sparse vector names are required"
                )
            if self.dense_vector_name == self.sparse_vector_name:
                raise ManualRuntimeConfigurationError(
                    "qdrant dense and sparse vector names must differ"
                )
            if self.vector_name and self.vector_name != self.dense_vector_name:
                raise ManualRuntimeConfigurationError(
                    "legacy qdrant vector_name must be empty or match dense_vector_name"
                )
        if self.dimension != 384:
            raise ManualRuntimeConfigurationError(
                "qdrant collection must use E5 dimension 384"
            )
        if self.distance.casefold() != "cosine":
            raise ManualRuntimeConfigurationError(
                "qdrant collection must use Cosine distance"
            )

    def to_public_mapping(
        self,
        *,
        environment: Mapping[str, str] | None = None,
    ) -> Mapping[str, Any]:
        source = environment if environment is not None else {}
        return MappingProxyType(
            {
                "url": self.url.rstrip("/"),
                "grpc_port": self.grpc_port,
                "api_key_env": self.api_key_env,
                "api_key_loaded": bool(
                    self.api_key_env and source.get(self.api_key_env, "")
                ),
                "secret_value_serialized": False,
                "collection": self.collection,
                "physical_collection": self.physical_collection,
                "collection_alias": self.collection_alias,
                "vector_name": self.vector_name,
                "dense_vector_name": self.dense_vector_name,
                "sparse_vector_name": self.sparse_vector_name,
                "named_vectors_enabled": self.named_vectors_enabled,
                "dimension": self.dimension,
                "distance": "Cosine",
                "timeout_seconds": self.timeout_seconds,
            }
        )


@dataclass(frozen=True, slots=True)
class OpenVINORuntimeSettings:
    model_dir: str
    model_xml: str
    device: str
    dimension: int
    query_prefix: str
    passage_prefix: str

    def __post_init__(self) -> None:
        if self.dimension != 384:
            raise ManualRuntimeConfigurationError(
                "OpenVINO E5 configuration must use dimension 384"
            )
        for name, value in {
            "model_dir": self.model_dir,
            "model_xml": self.model_xml,
            "device": self.device,
            "query_prefix": self.query_prefix,
            "passage_prefix": self.passage_prefix,
        }.items():
            if not value.strip():
                raise ManualRuntimeConfigurationError(
                    f"openvino {name} must be non-empty"
                )
        if self.query_prefix.strip().casefold() != "query:":
            raise ManualRuntimeConfigurationError(
                "OpenVINO E5 query_prefix must be query:"
            )
        if self.passage_prefix.strip().casefold() != "passage:":
            raise ManualRuntimeConfigurationError(
                "OpenVINO E5 passage_prefix must be passage:"
            )

    def to_public_mapping(self) -> Mapping[str, Any]:
        return MappingProxyType(
            {
                "model_dir": self.model_dir,
                "model_xml": self.model_xml,
                "device": self.device,
                "dimension": self.dimension,
                "query_prefix": self.query_prefix,
                "passage_prefix": self.passage_prefix,
            }
        )


@dataclass(frozen=True, slots=True)
class ManualInstalledRuntimeSettings:
    schema: str
    config_path: str
    runtime_ref: str
    scheduler_ref: str
    scheduler_lifecycle: str
    sql_authority_ref: str
    projection_backend_ref: str
    embedding_backend_ref: str
    retrieval_backend_ref: str
    model_ref: str
    model_revision: str
    base_revision_ref: str
    postgresql: PostgreSqlRuntimeSettings
    qdrant: QdrantRuntimeSettings
    openvino: OpenVINORuntimeSettings

    def __post_init__(self) -> None:
        if self.schema != MANUAL_RUNTIME_CONFIGURATION_SCHEMA:
            raise ManualRuntimeConfigurationError(
                "unsupported manual installed runtime configuration schema"
            )
        if self.scheduler_lifecycle not in {
            "externally-managed",
            "tool-bounded",
        }:
            raise ManualRuntimeConfigurationError(
                "scheduler lifecycle must be externally-managed or tool-bounded"
            )
        required = {
            "runtime_ref": self.runtime_ref,
            "scheduler_ref": self.scheduler_ref,
            "sql_authority_ref": self.sql_authority_ref,
            "projection_backend_ref": self.projection_backend_ref,
            "embedding_backend_ref": self.embedding_backend_ref,
            "retrieval_backend_ref": self.retrieval_backend_ref,
            "model_ref": self.model_ref,
            "model_revision": self.model_revision,
            "base_revision_ref": self.base_revision_ref,
        }
        for name, value in required.items():
            if not value.strip():
                raise ManualRuntimeConfigurationError(f"{name} must be non-empty")

    def to_public_mapping(
        self,
        *,
        environment: Mapping[str, str] | None = None,
    ) -> Mapping[str, Any]:
        return MappingProxyType(
            {
                "schema": self.schema,
                "config_path": self.config_path,
                "runtime_ref": self.runtime_ref,
                "scheduler_ref": self.scheduler_ref,
                "scheduler_lifecycle": self.scheduler_lifecycle,
                "sql_authority_ref": self.sql_authority_ref,
                "projection_backend_ref": self.projection_backend_ref,
                "embedding_backend_ref": self.embedding_backend_ref,
                "retrieval_backend_ref": self.retrieval_backend_ref,
                "model_ref": self.model_ref,
                "model_revision": self.model_revision,
                "base_revision_ref": self.base_revision_ref,
                "postgresql": dict(self.postgresql.to_public_mapping()),
                "qdrant": dict(
                    self.qdrant.to_public_mapping(environment=environment)
                ),
                "openvino": dict(self.openvino.to_public_mapping()),
            }
        )


def load_manual_installed_runtime_settings(
    configuration: Mapping[str, Any],
    paths: Mapping[str, Any],
    *,
    language_model: Mapping[str, Any] | None = None,
    config_path: str | Path = "config/love_installed_runtime.ini",
) -> ManualInstalledRuntimeSettings:
    """Build runtime settings from the loaded ConfigObj mappings.

    The selected model catalogue entry is authoritative for inference
    characteristics; love_installed_runtime.ini retains runtime/backend identities only.
    """
    runtime = _section(configuration, "love_installed_runtime")
    model_settings = language_model or {}
    model_dimension = (
        _positive_int({"model": model_settings}, "model", "dimension", fallback=384)
        if language_model is not None
        else _positive_int(runtime, "openvino", "dimension", fallback=384)
    )
    model_ref = _required(runtime, "embedding", "model_ref")
    if language_model is not None:
        configured_model_ref = str(model_settings.get("ref", "")).strip()
        if configured_model_ref != model_ref:
            raise ManualRuntimeConfigurationError(
                "selected language model ref differs from love runtime model_ref"
            )
        if str(model_settings.get("backend", "")).strip().casefold() != "openvino":
            raise ManualRuntimeConfigurationError(
                "installed multilingual E5 model backend must be openvino"
            )
        _validate_language_model_contract(model_settings)
    manual_schema = str(
        _section(runtime, "manual_runtime").get(
            "schema", MANUAL_RUNTIME_CONFIGURATION_SCHEMA
        )
    ).strip()
    path_settings = _section(paths, "love_installed_runtime")

    postgresql = PostgreSqlRuntimeSettings(
        host=_required(runtime, "postgresql", "host"),
        port=_positive_int(runtime, "postgresql", "port", fallback=5432),
        database=_required(runtime, "postgresql", "database"),
        user=_required(runtime, "postgresql", "user"),
        password=str(_section(runtime, "postgresql").get("password", "")).strip(),
        sslmode=str(_section(runtime, "postgresql").get("sslmode", "disable")).strip(),
        schema_name=_required(runtime, "postgresql", "schema"),
        connect_timeout_seconds=_positive_int(
            runtime, "postgresql", "connect_timeout_seconds", fallback=5
        ),
    )
    qdrant_section = _section(runtime, "qdrant")
    qdrant_dimension = _positive_int(
        runtime,
        "qdrant",
        "dimension",
        fallback=model_dimension,
    )
    if qdrant_dimension != model_dimension:
        raise ManualRuntimeConfigurationError(
            "qdrant collection must use E5 dimension 384"
        )
    collection = _required(runtime, "qdrant", "collection")
    vector_name = str(qdrant_section.get("vector_name", "")).strip()
    has_dense_name = bool(str(qdrant_section.get("dense_vector_name", "")).strip())
    has_sparse_name = bool(str(qdrant_section.get("sparse_vector_name", "")).strip())
    if has_dense_name != has_sparse_name:
        raise ManualRuntimeConfigurationError(
            "qdrant dense_vector_name and sparse_vector_name must be configured together"
        )
    named_vectors_enabled = _boolean(
        qdrant_section.get("named_vectors_enabled", has_dense_name)
    )
    dense_vector_name = str(
        qdrant_section.get("dense_vector_name", vector_name or "dense_e5_v1")
    ).strip()
    sparse_vector_name = str(
        qdrant_section.get("sparse_vector_name", "sparse_lexical_v1")
    ).strip()
    qdrant = QdrantRuntimeSettings(
        url=_required(runtime, "qdrant", "url").rstrip("/"),
        grpc_port=_positive_int(runtime, "qdrant", "grpc_port", fallback=6334),
        api_key_env=str(qdrant_section.get("api_key_env", "")).strip(),
        collection=collection,
        physical_collection=str(
            qdrant_section.get("physical_collection", collection)
        ).strip(),
        collection_alias=str(
            qdrant_section.get("collection_alias", collection)
        ).strip(),
        vector_name=vector_name,
        dense_vector_name=dense_vector_name,
        sparse_vector_name=sparse_vector_name,
        named_vectors_enabled=named_vectors_enabled,
        dimension=model_dimension,
        distance=str(qdrant_section.get("distance", "Cosine")).strip(),
        timeout_seconds=_positive_float(
            runtime, "qdrant", "timeout_seconds", fallback=5.0
        ),
    )
    openvino = OpenVINORuntimeSettings(
        model_dir=_resolve_configured_model_path(
            path_settings.get("openvino_model_dir", ""),
            paths,
        ),
        model_xml=_resolve_configured_model_path(
            path_settings.get("openvino_model_xml", ""),
            paths,
        ),
        device=str(
            model_settings.get(
                "device",
                _section(runtime, "openvino").get("device", "CPU"),
            )
        ).strip(),
        dimension=model_dimension,
        query_prefix=str(
            model_settings.get(
                "query_prefix",
                _section(runtime, "openvino").get("query_prefix", "query:"),
            )
        ).strip(),
        passage_prefix=str(
            model_settings.get(
                "passage_prefix",
                _section(runtime, "openvino").get("passage_prefix", "passage:"),
            )
        ).strip(),
    )

    return ManualInstalledRuntimeSettings(
        schema=manual_schema,
        config_path=str(Path(config_path)),
        runtime_ref=_required(runtime, "runtime", "runtime_ref"),
        scheduler_ref=_required(runtime, "scheduler", "scheduler_ref"),
        scheduler_lifecycle=str(
            _section(runtime, "scheduler").get("lifecycle", "externally-managed")
        ).strip(),
        sql_authority_ref=_required(runtime, "sql", "authority_ref"),
        projection_backend_ref=_required(runtime, "projection", "backend_ref"),
        embedding_backend_ref=_required(runtime, "embedding", "backend_ref"),
        retrieval_backend_ref=_required(runtime, "qdrant", "backend_ref"),
        model_ref=_required(runtime, "embedding", "model_ref"),
        model_revision=_required(runtime, "embedding", "model_revision"),
        base_revision_ref=_required(runtime, "sql", "base_revision_ref"),
        postgresql=postgresql,
        qdrant=qdrant,
        openvino=openvino,
    )


def _boolean(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().casefold() in {"1", "true", "yes", "on"}


__all__ = (
    "MANUAL_RUNTIME_CONFIGURATION_SCHEMA",
    "ManualInstalledRuntimeSettings",
    "ManualRuntimeConfigurationError",
    "OpenVINORuntimeSettings",
    "PostgreSqlRuntimeSettings",
    "QdrantRuntimeSettings",
    "load_manual_installed_runtime_settings",
)
