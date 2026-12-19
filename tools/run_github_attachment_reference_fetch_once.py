#!/usr/bin/env python3
"""Fetch GitHub issue attachment references into the configured server dataset.

0171 runs after GitHub Actions artifacts have been fetched. It reads an
attachment manifest, resolves each reference, writes raw bytes to the server
 dataset, and emits conversion queue records only for successfully fetched files.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import SplitResult, urlsplit

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from context.application_configuration_0293 import load_application_configuration
from context.github_artifact_server_fetch_config import (
    load_github_artifact_server_fetch_config,
)
from context.github_attachment_reference_fetch import (
    GitHubAttachmentConversionQueueRecord,
    GitHubAttachmentFetchRecord,
    GitHubAttachmentReference,
    GitHubAttachmentReferenceFetchReport,
    build_attachment_raw_dataset_ref,
    extract_attachment_references,
    sha256_bytes,
)


class AttachmentTooLargeError(ValueError):
    """An attachment exceeds the configured per-file byte limit."""


class AttachmentURLPolicyError(ValueError):
    """An attachment URL violates the GitHub download transport policy."""


_ALLOWED_ATTACHMENT_HOSTS = frozenset(
    {
        "github.com",
        "objects.githubusercontent.com",
        "user-images.githubusercontent.com",
        "secured-user-images.githubusercontent.com",
        "private-user-images.githubusercontent.com",
        "github-production-user-asset-6210df.s3.amazonaws.com",
    }
)


class _GitHubAttachmentRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Follow GitHub attachment redirects without forwarding credentials cross-origin."""

    def redirect_request(
        self,
        request: urllib.request.Request,
        fp: Any,
        code: int,
        message: str,
        headers: Any,
        new_url: str,
    ) -> urllib.request.Request | None:
        parsed_target = _parse_attachment_url(new_url)
        redirected = super().redirect_request(
            request, fp, code, message, headers, new_url
        )
        if redirected is None:
            return None
        keep_github_attachment_credentials = (
            _url_origin(request.full_url) == _url_origin(new_url)
            and parsed_target.hostname == "github.com"
            and _is_github_attachment_path(parsed_target.path)
        )
        if not keep_github_attachment_credentials:
            for header_name in ("Authorization", "Proxy-Authorization", "Cookie"):
                redirected.remove_header(header_name)
        return redirected


@dataclass(frozen=True)
class DatasetPaths:
    root: Path
    raw_dir: str
    index_dir: str
    history_dir: str
    conversion_queue_dir: str
    vispy_events_dir: str

    @property
    def raw_path(self) -> Path:
        return self.root / self.raw_dir

    @property
    def index_path(self) -> Path:
        return self.root / self.index_dir

    @property
    def history_path(self) -> Path:
        return self.root / self.history_dir

    @property
    def conversion_queue_path(self) -> Path:
        return self.root / self.conversion_queue_dir

    @property
    def vispy_events_path(self) -> Path:
        return self.root / self.vispy_events_dir


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fetch attachment references from a local GitHub Actions artifact manifest into the server dataset.")
    parser.add_argument(
        "--config-root",
        type=Path,
        default=None,
        help="directory containing the four central INI files",
    )
    parser.add_argument("--artifact-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifact-id", required=True)
    parser.add_argument("--repository", default="")
    parser.add_argument("--attachment-fixture-root", type=Path, default=None)
    parser.add_argument("--allow-network", action="store_true")
    parser.add_argument("--format", choices=("json", "text"), default="text")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(tuple(sys.argv[1:] if argv is None else argv))
    application_configuration = (
        load_application_configuration(args.config_root)
        if args.config_root is not None
        else load_application_configuration()
    )
    repository_root_value = str(
        application_configuration.paths.get("repository_root", "")
    ).strip()
    if not repository_root_value:
        raise ValueError("paths.ini [paths].repository_root is required")
    repository_root = Path(repository_root_value).expanduser()
    if not repository_root.is_absolute():
        repository_root = _REPO_ROOT / repository_root
    repository_root = repository_root.resolve()
    fetch_config = load_github_artifact_server_fetch_config(
        application_configuration.components["github_artifact_server_fetch"],
        application_configuration.paths["github_artifact_server_fetch"],
        config_path=application_configuration.config_root / "components.ini",
    )
    dataset = _load_dataset_paths(
        application_configuration.paths,
        repository_root=repository_root,
    )
    token_env = fetch_config.token_env
    manifest_path = args.manifest or args.artifact_dir / "attachment_manifest.json"
    manifest = _read_json(manifest_path)
    artifact_bundle = _read_optional_json(args.artifact_dir / "artifact_bundle.json")

    repository = args.repository or _repository_from_manifest(manifest, artifact_bundle)
    if repository not in fetch_config.allowed_repositories:
        raise ValueError(
            f"repository is not allowed by components.ini: {repository}"
        )
    origin_frame_id = str(manifest.get("origin_frame_id") or artifact_bundle.get("origin_frame_id") or "")
    ticket_revision_id = str(manifest.get("ticket_revision_id") or artifact_bundle.get("ticket_revision_id") or "")
    references = extract_attachment_references(manifest)

    raw_attachment_root = dataset.raw_path / repository.replace("/", "__") / args.run_id / args.artifact_id / "attachments"
    dataset.index_path.mkdir(parents=True, exist_ok=True)
    dataset.history_path.mkdir(parents=True, exist_ok=True)
    dataset.conversion_queue_path.mkdir(parents=True, exist_ok=True)
    dataset.vispy_events_path.mkdir(parents=True, exist_ok=True)
    raw_attachment_root.mkdir(parents=True, exist_ok=True)

    records: list[GitHubAttachmentFetchRecord] = []
    queue_records: list[GitHubAttachmentConversionQueueRecord] = []
    used_names: set[str] = set()

    for reference in references:
        target_name = _unique_name(reference.filename, used_names)
        target_path = raw_attachment_root / target_name
        raw_ref = build_attachment_raw_dataset_ref(repository, args.run_id, args.artifact_id, target_name)
        content = b""
        digest = ""
        message = ""
        normalized_kind = reference.kind.strip().casefold()
        if normalized_kind not in fetch_config.allowed_attachment_kinds:
            status = "unsupported_kind"
            message = (
                f"attachment kind {normalized_kind!r} is not in "
                "components.ini attachments.allowed_kinds"
            )
        else:
            status = "fetched"
            try:
                content = _resolve_reference_bytes(
                    reference,
                    args.attachment_fixture_root,
                    args.allow_network,
                    token_env=token_env,
                    max_bytes=fetch_config.max_attachment_bytes,
                )
                digest = sha256_bytes(content)
                if reference.expected_sha256 and reference.expected_sha256 != digest:
                    status = "hash_mismatch"
                    message = "expected sha256 does not match fetched bytes"
                else:
                    target_path.write_bytes(content)
            except AttachmentTooLargeError as exc:
                status = "too_large"
                message = str(exc)
            except Exception as exc:  # noqa: BLE001 - report the fetch failure in dataset index.
                status = "failed"
                message = str(exc)
                digest = ""

        record = GitHubAttachmentFetchRecord(
            reference=reference,
            repository=repository,
            run_id=args.run_id,
            artifact_id=args.artifact_id,
            origin_frame_id=origin_frame_id,
            ticket_revision_id=ticket_revision_id,
            raw_dataset_ref=raw_ref,
            local_path=str(target_path),
            sha256=digest,
            byte_count=len(content),
            status=status,
            message=message,
        )
        records.append(record)
        if status == "fetched":
            queue_records.append(
                GitHubAttachmentConversionQueueRecord(
                    raw_dataset_ref=raw_ref,
                    sha256=digest,
                    kind=reference.kind,
                    origin_frame_id=origin_frame_id,
                    ticket_revision_id=ticket_revision_id,
                )
            )

    status = "ok" if len(queue_records) == len(records) else "partial"
    if not records:
        status = "empty"
    vispy_path = dataset.vispy_events_path / f"{args.run_id}-{args.artifact_id}-attachments.json"
    report = GitHubAttachmentReferenceFetchReport(
        repository=repository,
        run_id=args.run_id,
        artifact_id=args.artifact_id,
        origin_frame_id=origin_frame_id,
        ticket_revision_id=ticket_revision_id,
        records=tuple(records),
        queue_records=tuple(queue_records),
        vispy_event_path=str(vispy_path),
        status=status,
    )
    payload = report.to_json_dict()
    _write_json(dataset.index_path / f"{args.run_id}-{args.artifact_id}-attachment-fetch.json", payload)
    _write_json(vispy_path, _vispy_payload(payload))
    _append_jsonl(dataset.history_path / "attachment_fetch_history.jsonl", payload)
    _write_jsonl(dataset.conversion_queue_path / f"{args.run_id}-{args.artifact_id}-attachments.jsonl", [record.to_json_dict() for record in queue_records])

    if args.format == "json":
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"status: {status}")
        print(f"references: {len(records)}")
        print(f"queued: {len(queue_records)}")
        print(f"vispy_event_path: {vispy_path}")
    return 0 if status in {"ok", "empty"} else 2


def _load_dataset_paths(
    paths: Mapping[str, Any],
    *,
    repository_root: Path,
) -> DatasetPaths:
    section = paths.get("github_artifact_server_fetch")
    if not isinstance(section, Mapping):
        raise TypeError(
            "paths.ini [paths.github_artifact_server_fetch] must be a mapping"
        )
    root_value = str(section.get("dataset_root", "")).strip()
    if not root_value:
        raise ValueError(
            "paths.ini [paths.github_artifact_server_fetch] dataset_root is required"
        )
    root = Path(root_value).expanduser()
    if not root.is_absolute():
        root = (repository_root / root).resolve()
    return DatasetPaths(
        root=root,
        raw_dir=str(section.get("raw_dir", "raw")),
        index_dir=str(section.get("index_dir", "index")),
        history_dir=str(section.get("history_dir", "history")),
        conversion_queue_dir=str(section.get("conversion_queue_dir", "conversion_queue")),
        vispy_events_dir=str(section.get("vispy_events_dir", "vispy_events")),
    )

def _resolve_reference_bytes(
    reference: GitHubAttachmentReference,
    fixture_root: Path | None,
    allow_network: bool,
    *,
    token_env: str,
    max_bytes: int,
) -> bytes:
    if fixture_root is not None:
        candidates = [fixture_root / reference.filename]
        if reference.url:
            candidates.append(fixture_root / Path(reference.url.split("?", 1)[0].rstrip("/")).name)
        for candidate in candidates:
            if candidate.exists() and candidate.is_file():
                return _read_limited_file(candidate, max_bytes=max_bytes)
        raise FileNotFoundError(f"fixture attachment not found for {reference.filename}")

    if not allow_network:
        raise RuntimeError("network fetch disabled; use --attachment-fixture-root or --allow-network")

    _parse_attachment_url(reference.url)
    request = urllib.request.Request(
        reference.url,
        headers=_headers(token_env=token_env, url=reference.url),
    )
    opener = urllib.request.build_opener(_GitHubAttachmentRedirectHandler())
    with opener.open(request, timeout=30) as response:
        return _read_limited_stream(
            response,
            max_bytes=max_bytes,
            source=reference.url,
        )


def _read_limited_file(path: Path, *, max_bytes: int) -> bytes:
    size = path.stat().st_size
    if size > max_bytes:
        raise AttachmentTooLargeError(
            f"attachment exceeds max_attachment_bytes={max_bytes}: {path.name} ({size} bytes)"
        )
    with path.open("rb") as handle:
        return _read_limited_stream(handle, max_bytes=max_bytes, source=str(path))


def _read_limited_stream(handle: Any, *, max_bytes: int, source: str) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while total <= max_bytes:
        chunk = handle.read(min(1024 * 1024, max_bytes + 1 - total))
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise AttachmentTooLargeError(
                f"attachment exceeds max_attachment_bytes={max_bytes}: {source}"
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _headers(*, token_env: str, url: str) -> dict[str, str]:
    headers = {"User-Agent": "autodoc-attachment-fetch/0171"}
    parsed_url = _parse_attachment_url(url)
    if parsed_url.hostname == "github.com" and _is_github_attachment_path(
        parsed_url.path
    ):
        token = os.environ.get(token_env, "")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    return headers


def _parse_attachment_url(url: str) -> SplitResult:
    try:
        parsed = urlsplit(url)
        hostname = (parsed.hostname or "").casefold().rstrip(".")
        port = parsed.port
    except ValueError as exc:
        raise AttachmentURLPolicyError("invalid attachment URL") from exc
    if (
        parsed.scheme.casefold() != "https"
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
        or hostname not in _ALLOWED_ATTACHMENT_HOSTS
    ):
        raise AttachmentURLPolicyError(
            "attachment URL must use HTTPS on an approved GitHub attachment host"
        )
    return parsed


def _is_github_attachment_path(path: str) -> bool:
    parts = tuple(part for part in path.split("/") if part)
    return (
        len(parts) >= 3
        and parts[0] == "user-attachments"
        and parts[1] in {"assets", "files"}
    ) or (
        len(parts) >= 4
        and parts[2] in {"assets", "files"}
    )


def _url_origin(url: str) -> tuple[str, str, int]:
    parsed = _parse_attachment_url(url)
    return parsed.scheme.casefold(), (parsed.hostname or "").casefold(), parsed.port or 443


def _repository_from_manifest(manifest: Mapping[str, Any], artifact_bundle: Mapping[str, Any]) -> str:
    for payload in (manifest, artifact_bundle):
        value = payload.get("repository")
        if isinstance(value, str) and value:
            return value
    origin = str(manifest.get("origin_frame_id") or artifact_bundle.get("origin_frame_id") or "")
    marker = "github-frame:"
    if origin.startswith(marker):
        parts = origin.removeprefix(marker).split("/")
        if len(parts) >= 2:
            return f"{parts[0]}/{parts[1]}"
    return "unknown/unknown"


def _unique_name(filename: str, used: set[str]) -> str:
    path = Path(filename)
    stem = path.stem or "attachment"
    suffix = path.suffix
    candidate = path.name
    index = 2
    while candidate in used:
        candidate = f"{stem}-{index}{suffix}"
        index += 1
    used.add(candidate)
    return candidate


def _read_json(path: Path) -> Mapping[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_optional_json(path: Path) -> Mapping[str, Any]:
    if not path.exists():
        return {}
    value = json.loads(path.read_text(encoding="utf-8"))
    return value if isinstance(value, Mapping) else {}


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _append_jsonl(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")


def _write_jsonl(path: Path, payloads: list[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for payload in payloads:
            handle.write(json.dumps(payload, sort_keys=True) + "\n")


def _vispy_payload(report: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "event_kind": "github_attachment_reference_fetch",
        "status": report["status"],
        "repository": report["repository"],
        "run_id": report["run_id"],
        "artifact_id": report["artifact_id"],
        "counts": report["counts"],
        "origin_frame_id": report["origin_frame_id"],
        "ticket_revision_id": report["ticket_revision_id"],
    }


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
