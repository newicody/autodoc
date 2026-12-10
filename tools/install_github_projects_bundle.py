#!/usr/bin/env python3
"""Install the manifest-managed GitHub Projects bundle into a target repository.

The installer is intentionally interactive: it previews all managed paths and
requires an explicit confirmation before writing. Unknown files are untouched;
retired paths are reported but never deleted.
"""

from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Protocol
from urllib.parse import quote

_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_BUNDLE = _ROOT / "templates" / "github" / "projects-repository"
_DEFAULT_MANIFEST = _DEFAULT_BUNDLE / "projects_bundle_manifest.json"
_DEFAULT_TOKEN_ENV = "AUTODOC_BUNDLE_INSTALL_TOKEN"
_SCHEMA = "missipy.projects_bundle_manifest.v1"


class BundleInstallError(RuntimeError):
    """Raised when the manifest or remote operation is unsafe."""


class ContentsTransport(Protocol):
    def get(self, repository: str, path: str) -> tuple[str, str] | None: ...
    def put(self, repository: str, path: str, content: bytes, sha: str | None, message: str) -> str: ...


@dataclass(frozen=True, slots=True)
class Entry:
    source_path: str
    destination_path: str
    role: str


@dataclass(frozen=True, slots=True)
class PlannedFile:
    entry: Entry
    content: bytes
    source_digest: str
    remote_sha: str | None
    status: str


def _safe_relative_path(value: object, *, label: str) -> str:
    text = str(value or "").strip()
    path = PurePosixPath(text)
    if not text or path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        raise BundleInstallError(f"unsafe {label}: {text!r}")
    if "\\" in text:
        raise BundleInstallError(f"unsafe {label}: {text!r}")
    return path.as_posix()


def load_manifest(path: Path) -> tuple[str, tuple[Entry, ...], tuple[str, ...]]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BundleInstallError(f"cannot read bundle manifest: {exc}") from exc
    if not isinstance(value, dict) or value.get("schema") != _SCHEMA:
        raise BundleInstallError("unexpected Projects bundle manifest schema")
    repository = str(value.get("destination_repository") or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise BundleInstallError("manifest destination_repository is invalid")
    raw_entries = value.get("entries")
    if not isinstance(raw_entries, list) or not raw_entries:
        raise BundleInstallError("manifest entries must be a non-empty array")
    entries: list[Entry] = []
    destinations: set[str] = set()
    for item in raw_entries:
        if not isinstance(item, dict) or item.get("state") != "active":
            continue
        source = _safe_relative_path(item.get("source_path"), label="source_path")
        destination = _safe_relative_path(item.get("destination_path"), label="destination_path")
        if destination in destinations:
            raise BundleInstallError(f"duplicate destination path: {destination}")
        destinations.add(destination)
        entries.append(Entry(source, destination, str(item.get("role") or "managed-file")))
    if not entries:
        raise BundleInstallError("manifest contains no active files")
    retired_value = value.get("retired_entries", [])
    retired: list[str] = []
    if isinstance(retired_value, list):
        for item in retired_value:
            if isinstance(item, dict):
                retired.append(_safe_relative_path(item.get("destination_path"), label="retired destination"))
    return repository, tuple(entries), tuple(retired)


def _source_bytes(root: Path, relative: str) -> bytes:
    candidate = (root / relative).resolve()
    resolved_root = root.resolve()
    if candidate != resolved_root and resolved_root not in candidate.parents:
        raise BundleInstallError(f"source path escapes bundle root: {relative}")
    if not candidate.is_file():
        raise BundleInstallError(f"manifest source file is missing: {relative}")
    return candidate.read_bytes()


def build_plan(
    *,
    source_root: Path,
    entries: tuple[Entry, ...],
    repository: str,
    transport: ContentsTransport,
) -> tuple[PlannedFile, ...]:
    plan: list[PlannedFile] = []
    for entry in entries:
        content = _source_bytes(source_root, entry.source_path)
        remote = transport.get(repository, entry.destination_path)
        digest = hashlib.sha256(content).hexdigest()
        if remote is None:
            status, remote_sha = "create", None
        else:
            remote_content, remote_sha = remote
            status = "unchanged" if hashlib.sha256(remote_content.encode("utf-8")).hexdigest() == digest else "conflict"
        plan.append(PlannedFile(entry, content, digest, remote_sha, status))
    return tuple(plan)


def apply_plan(
    *,
    plan: tuple[PlannedFile, ...],
    repository: str,
    transport: ContentsTransport,
    replace_different: bool = False,
) -> tuple[str, ...]:
    conflicts = [item.entry.destination_path for item in plan if item.status == "conflict"]
    if conflicts and not replace_different:
        raise BundleInstallError(
            "existing files differ from the source; no files were written. "
            "Review the differences and rerun with explicit replacement approval: "
            + ", ".join(conflicts)
        )
    commits: list[str] = []
    for item in plan:
        if item.status == "unchanged":
            continue
        if item.status == "conflict" and not replace_different:
            continue
        commit = transport.put(
            repository,
            item.entry.destination_path,
            item.content,
            item.remote_sha,
            f"chore(autodoc): install Projects bundle {item.entry.destination_path}",
        )
        commits.append(commit)
    return tuple(commits)


class GhContentsTransport:
    def __init__(self, *, token: str, command: str = "gh") -> None:
        if not token.strip():
            raise BundleInstallError("GitHub token is empty")
        self._token = token
        self._command = command

    def _run(self, arguments: list[str], payload: dict[str, Any] | None = None) -> Any:
        env = dict(os.environ)
        env["GH_TOKEN"] = self._token
        completed = subprocess.run(
            [self._command, *arguments, *(["--input", "-"] if payload is not None else [])],
            input=None if payload is None else json.dumps(payload, ensure_ascii=False),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            check=False,
        )
        if completed.returncode != 0:
            detail = completed.stderr.strip() or "unknown GitHub CLI failure"
            if "HTTP 404" in detail or "Not Found" in detail:
                raise FileNotFoundError(detail)
            raise BundleInstallError(f"GitHub CLI failed: {detail}")
        if not completed.stdout.strip():
            return None
        try:
            return json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            raise BundleInstallError("GitHub CLI returned invalid JSON") from exc

    @staticmethod
    def _endpoint(repository: str, path: str) -> str:
        return f"repos/{repository}/contents/{quote(path, safe='/')}"

    def get(self, repository: str, path: str) -> tuple[str, str] | None:
        try:
            payload = self._run(["api", "-H", "Accept: application/vnd.github+json", self._endpoint(repository, path)])
        except FileNotFoundError:
            return None
        if not isinstance(payload, dict) or payload.get("type") != "file":
            raise BundleInstallError(f"remote path is not a regular file: {path}")
        encoded = str(payload.get("content") or "").replace("\n", "").strip()
        try:
            content = base64.b64decode(encoded, validate=True).decode("utf-8")
        except (ValueError, UnicodeDecodeError) as exc:
            raise BundleInstallError(f"remote file is not valid UTF-8: {path}") from exc
        sha = str(payload.get("sha") or "").strip()
        if not sha:
            raise BundleInstallError(f"remote file has no blob SHA: {path}")
        return content, sha

    def put(self, repository: str, path: str, content: bytes, sha: str | None, message: str) -> str:
        payload: dict[str, Any] = {
            "message": message,
            "content": base64.b64encode(content).decode("ascii"),
        }
        if sha:
            payload["sha"] = sha
        result = self._run(
            ["api", "--method", "PUT", "-H", "Accept: application/vnd.github+json", self._endpoint(repository, path)],
            payload,
        )
        commit = result.get("commit") if isinstance(result, dict) else None
        commit_sha = str(commit.get("sha") or "").strip() if isinstance(commit, dict) else ""
        if not commit_sha:
            raise BundleInstallError(f"GitHub did not return a commit SHA for {path}")
        return commit_sha


def _print_plan(plan: tuple[PlannedFile, ...], retired: tuple[str, ...]) -> None:
    labels = {"create": "À CRÉER", "unchanged": "IDENTIQUE", "conflict": "DIFFÉRENT"}
    for item in plan:
        print(f"{labels[item.status]:10} {item.entry.destination_path}")
    print(
        "Résumé : "
        f"{sum(x.status == 'create' for x in plan)} à créer, "
        f"{sum(x.status == 'unchanged' for x in plan)} identiques, "
        f"{sum(x.status == 'conflict' for x in plan)} différents."
    )
    if retired:
        print("Chemins retirés (signalés uniquement, aucune suppression) :")
        for path in retired:
            print(f"  - {path}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Installer le bundle Projects depuis le manifeste Autodoc.")
    parser.add_argument("--repository", help="Dépôt cible owner/name (défaut : manifeste).")
    parser.add_argument("--manifest", type=Path, default=_DEFAULT_MANIFEST)
    parser.add_argument("--source-root", type=Path, default=_DEFAULT_BUNDLE)
    parser.add_argument("--token-env", default=_DEFAULT_TOKEN_ENV)
    parser.add_argument("--gh-command", default="gh")
    parser.add_argument("--dry-run", action="store_true", help="Afficher le plan sans demander d'application.")
    parser.add_argument("--replace-different", action="store_true", help="Autoriser le remplacement après confirmation explicite.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(sys.argv[1:] if argv is None else argv)
    try:
        default_repository, entries, retired = load_manifest(args.manifest)
        repository = (args.repository or input(f"Dépôt cible [{default_repository}] : ").strip() or default_repository).strip()
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise BundleInstallError("target repository must use owner/name form")
        token = os.environ.get(args.token_env, "").strip()
        if not token:
            token = getpass.getpass(
                f"Jeton GitHub ({args.token_env}, Contents read/write sur {repository}) : "
            ).strip()
        transport = GhContentsTransport(token=token, command=args.gh_command)
        plan = build_plan(
            source_root=args.source_root,
            entries=entries,
            repository=repository,
            transport=transport,
        )
        _print_plan(plan, retired)
        if args.dry_run:
            print("Mode dry-run : aucune modification distante.")
            return 0
        conflicts = [item for item in plan if item.status == "conflict"]
        if conflicts and not args.replace_different:
            print("Aucune modification effectuée : des fichiers distants diffèrent. Revoir puis relancer avec --replace-different.", file=sys.stderr)
            return 2
        if conflicts:
            print("Les fichiers différents seront remplacés après validation explicite.")
        confirmation = input(f"Taper INSTALLER pour appliquer le plan sur {repository} : ").strip()
        if confirmation != "INSTALLER":
            print("Installation annulée ; aucune modification distante.")
            return 0
        commits = apply_plan(
            plan=plan,
            repository=repository,
            transport=transport,
            replace_different=args.replace_different,
        )
        print(f"Installation terminée : {len(commits)} fichier(s) modifié(s).")
        for sha in commits:
            print(f"commit: {sha}")
        return 0
    except (BundleInstallError, OSError, ValueError) as exc:
        print(f"installation error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
