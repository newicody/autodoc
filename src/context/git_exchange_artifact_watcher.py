"""Watch Git for initial requests and untrusted Copilot orientation candidates.

Only the Git artifact index is polled. Component state is never polled here.
The watcher validates transport objects and delegates application processing
through injected callbacks; it has no planning or admission authority.
"""
from __future__ import annotations

import asyncio
import base64
import json
import re
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from contracts.copilot_orientation_candidate import (
    validate_copilot_orientation_candidate,
)
from contracts.git_artifact_exchange import (
    artifact_path,
    artifact_path_v2,
    validate_git_exchange_artifact,
    validate_git_exchange_artifact_v2,
    validate_git_exchange_chain,
)

_INITIAL_PATH = re.compile(
    r"^autodoc/exchanges/issues/(\d+)/cycles/(\d+)/copilot-initial\.json$"
)
_RESPONSE_PATH = re.compile(
    r"^autodoc/exchanges/issues/(\d+)/cycles/(\d+)/server-response\.json$"
)
_REFINED_PATH = re.compile(
    r"^autodoc/exchanges/issues/(\d+)/cycles/(\d+)/copilot-refined\.json$"
)
_SERVER_PLAN_PATH = re.compile(
    r"^autodoc/exchanges/issues/(\d+)/cycles/(\d+)/copilot-server-plan\.json$"
)
_ORIENTATION_CANDIDATE_PATH = re.compile(
    r"^autodoc/exchange-candidates/copilot-orientation/issues/(\d+)/cycles/"
    r"(\d+)/sources/(\d+)/candidate\.json$"
)
_ORIENTATION_PATH = re.compile(
    r"^autodoc/exchanges/issues/(\d+)/cycles/(\d+)/sources/(\d+)/"
    r"copilot-orientation\.json$"
)
_SERVER_CONTEXT_PATH = re.compile(
    r"^autodoc/exchanges/issues/(\d+)/cycles/(\d+)/sources/(\d+)/"
    r"server-context\.json$"
)


class GitExchangeArtifactRejectedError(ValueError):
    """A permanent artifact rejection that must not block later Git entries."""


@dataclass(frozen=True, slots=True)
class GitExchangeServerPlanArtifactContext:
    """Verified exchange provenance for one Copilot server-plan callback."""

    artifact: Mapping[str, Any]
    initial_artifact: Mapping[str, Any]
    source_revision: str

    def __post_init__(self) -> None:
        if not isinstance(self.artifact, Mapping):
            raise TypeError("artifact must be a mapping")
        if not isinstance(self.initial_artifact, Mapping):
            raise TypeError("initial_artifact must be a mapping")
        if (
            not isinstance(self.source_revision, str)
            or not re.fullmatch(r"git-commit:[0-9a-f]{40}", self.source_revision)
        ):
            raise ValueError("source_revision must be a full Git commit reference")
        object.__setattr__(self, "artifact", MappingProxyType(dict(self.artifact)))
        object.__setattr__(
            self,
            "initial_artifact",
            MappingProxyType(dict(self.initial_artifact)),
        )


@dataclass(frozen=True, slots=True)
class GitExchangeCopilotOrientationArtifactContext:
    """Verified canonical orientation and its exact server_context predecessor."""

    artifact: Mapping[str, Any]
    server_context: Mapping[str, Any]
    source_revision: str

    def __post_init__(self) -> None:
        if not isinstance(self.artifact, Mapping):
            raise TypeError("artifact must be a mapping")
        if not isinstance(self.server_context, Mapping):
            raise TypeError("server_context must be a mapping")
        if (
            not isinstance(self.source_revision, str)
            or not re.fullmatch(r"git-commit:[0-9a-f]{40}", self.source_revision)
        ):
            raise ValueError("source_revision must be a full Git commit reference")
        object.__setattr__(self, "artifact", MappingProxyType(dict(self.artifact)))
        object.__setattr__(
            self, "server_context", MappingProxyType(dict(self.server_context))
        )


@dataclass(frozen=True, slots=True)
class GitExchangeCopilotOrientationCandidateContext:
    """Transport provenance for one untrusted Copilot orientation candidate."""

    candidate: Mapping[str, Any]
    source_revision: str

    def __post_init__(self) -> None:
        if not isinstance(self.candidate, Mapping):
            raise TypeError("candidate must be a mapping")
        if (
            not isinstance(self.source_revision, str)
            or not re.fullmatch(r"git-commit:[0-9a-f]{40}", self.source_revision)
        ):
            raise ValueError("source_revision must be a full Git commit reference")
        object.__setattr__(self, "candidate", MappingProxyType(dict(self.candidate)))


class GitExchangeArtifactWatcherError(RuntimeError):
    """The Git exchange artifact index or content could not be read."""


class GitExchangeArtifactWatcher:
    """Poll the append-only Git tree and dispatch pending exchange artifacts."""

    def __init__(
        self,
        *,
        repository: str,
        branch: str,
        on_initial_artifact: Callable[[Mapping[str, Any]], Awaitable[None]],
        on_refined_artifact: Callable[[Mapping[str, Any]], Awaitable[None]] | None = None,
        on_server_plan_artifact: Callable[[Mapping[str, Any]], Awaitable[None]] | None = None,
        on_server_plan_context: (
            Callable[[GitExchangeServerPlanArtifactContext], Awaitable[None]]
            | None
        ) = None,
        on_copilot_orientation_candidate: (
            Callable[[GitExchangeCopilotOrientationCandidateContext], Awaitable[None]]
            | None
        ) = None,
        on_copilot_orientation_artifact: (
            Callable[[GitExchangeCopilotOrientationArtifactContext], Awaitable[None]]
            | None
        ) = None,
        interval_seconds: float = 30.0,
        gh_command: str = "gh",
        run_process: Callable[..., Any] | None = None,
        github_api_json: Callable[[str], Mapping[str, Any]] | None = None,
        on_error: Callable[[Exception], None] | None = None,
        on_scan: Callable[[Mapping[str, Any]], None] | None = None,
    ) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise ValueError("repository must be owner/name")
        if not branch.strip():
            raise ValueError("branch must be non-empty")
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        self.repository = repository
        self.branch = branch
        self.on_initial_artifact = on_initial_artifact
        self.on_refined_artifact = on_refined_artifact
        if on_server_plan_artifact is not None and on_server_plan_context is not None:
            raise ValueError(
                "configure either on_server_plan_artifact or on_server_plan_context"
            )
        self.on_server_plan_artifact = on_server_plan_artifact
        self.on_server_plan_context = on_server_plan_context
        self.on_copilot_orientation_candidate = on_copilot_orientation_candidate
        self.on_copilot_orientation_artifact = on_copilot_orientation_artifact
        self.interval_seconds = interval_seconds
        self.gh_command = gh_command
        self._run_process = run_process
        self._github_api_json = github_api_json
        self._on_error = on_error
        self._on_scan = on_scan
        self._processed: set[str] = set()

    def _gh_json(self, endpoint: str) -> Mapping[str, Any]:
        if self._github_api_json is not None:
            value = self._github_api_json(endpoint)
            if not isinstance(value, Mapping):
                raise GitExchangeArtifactWatcherError("GitHub API response must be an object")
            return value
        if self._run_process is None:
            raise GitExchangeArtifactWatcherError(
                "GitHub API cellular access is unavailable and no isolated process runner was supplied"
            )
        process = self._run_process(
            [self.gh_command, "api", endpoint],
            text=True,
            capture_output=True,
            check=False,
        )
        if process.returncode:
            raise GitExchangeArtifactWatcherError(
                f"GitHub API request failed: {process.stderr.strip()}"
            )
        try:
            value = json.loads(process.stdout)
        except json.JSONDecodeError as exc:
            raise GitExchangeArtifactWatcherError(
                "GitHub API returned invalid JSON"
            ) from exc
        if not isinstance(value, Mapping):
            raise GitExchangeArtifactWatcherError(
                "GitHub API response must be an object"
            )
        return value

    def _tree_snapshot(self) -> tuple[str, set[str]]:
        commit = self._gh_json(f"repos/{self.repository}/commits/{self.branch}")
        commit_sha = commit.get("sha")
        if not isinstance(commit_sha, str) or not commit_sha:
            raise GitExchangeArtifactWatcherError("GitHub branch lookup returned no commit SHA")
        tree_response = self._gh_json(
            f"repos/{self.repository}/git/trees/{commit_sha}?recursive=1"
        )
        if tree_response.get("truncated") is True:
            raise GitExchangeArtifactWatcherError("GitHub artifact tree is truncated")
        tree = tree_response.get("tree")
        if not isinstance(tree, list):
            raise GitExchangeArtifactWatcherError(
                "GitHub Git tree response has no tree array"
            )
        paths = {
            item["path"]
            for item in tree
            if isinstance(item, Mapping)
            and item.get("type") == "blob"
            and isinstance(item.get("path"), str)
        }
        return commit_sha, paths

    def _tree_paths(self) -> set[str]:
        """Return the current branch tree paths (kept as a small test seam)."""
        return self._tree_snapshot()[1]

    def _read_artifact(self, path: str, *, ref: str | None = None) -> dict[str, Any]:
        endpoint = (
            f"repos/{self.repository}/contents/{path}?ref="
            f"{self.branch if ref is None else ref}"
        )
        content = self._gh_json(endpoint)
        if content.get("encoding") != "base64" or not isinstance(
            content.get("content"), str
        ):
            raise GitExchangeArtifactWatcherError(
                "GitHub Contents response is not base64 content"
            )
        try:
            value = json.loads(base64.b64decode(content["content"]).decode("utf-8"))
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise GitExchangeArtifactWatcherError(
                f"artifact {path} is not valid UTF-8 JSON"
            ) from exc
        if not isinstance(value, Mapping):
            raise GitExchangeArtifactWatcherError(
                f"artifact {path} must contain an object"
            )
        artifact = dict(value)
        validate_git_exchange_artifact(artifact)
        initial_match = _INITIAL_PATH.fullmatch(path)
        response_match = _RESPONSE_PATH.fullmatch(path)
        refined_match = _REFINED_PATH.fullmatch(path)
        server_plan_match = _SERVER_PLAN_PATH.fullmatch(path)
        expected_role = (
            "copilot_initial" if initial_match is not None
            else "server_response" if response_match is not None
            else "copilot_refined" if refined_match is not None
            else "copilot_server_plan" if server_plan_match is not None
            else ""
        )
        identity_match = initial_match or response_match or refined_match or server_plan_match
        expected_identity = tuple(map(int, identity_match.groups())) if identity_match else None
        if not expected_role or artifact.get("role") != expected_role:
            raise GitExchangeArtifactWatcherError(f"artifact {path} has an unexpected role")
        if artifact.get("repository") != self.repository:
            raise GitExchangeArtifactWatcherError(f"artifact {path} repository mismatch")
        if expected_identity != (artifact.get("issue_number"), artifact.get("cycle_ordinal")):
            raise GitExchangeArtifactWatcherError(f"artifact {path} issue/cycle identity mismatch")
        return artifact

    def _read_orientation_candidate(
        self, path: str, *, ref: str | None = None,
    ) -> dict[str, Any]:
        endpoint = (
            f"repos/{self.repository}/contents/{path}?ref="
            f"{self.branch if ref is None else ref}"
        )
        content = self._gh_json(endpoint)
        if content.get("encoding") != "base64" or not isinstance(
            content.get("content"), str
        ):
            raise GitExchangeArtifactWatcherError(
                "orientation candidate Contents response is not base64"
            )
        try:
            value = json.loads(base64.b64decode(content["content"]).decode("utf-8"))
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise GitExchangeArtifactWatcherError(
                f"orientation candidate {path} is not valid UTF-8 JSON"
            ) from exc
        if not isinstance(value, Mapping):
            raise GitExchangeArtifactWatcherError(
                f"orientation candidate {path} must contain an object"
            )
        try:
            return validate_copilot_orientation_candidate(
                value, repository=self.repository, expected_path=path,
            )
        except (TypeError, ValueError) as exc:
            raise GitExchangeArtifactRejectedError(
                f"orientation candidate {path} failed permanent schema validation: {exc}"
            ) from exc

    def _read_v2_artifact(
        self, path: str, expected_role: str, *, ref: str | None = None,
    ) -> dict[str, Any]:
        endpoint = (
            f"repos/{self.repository}/contents/{path}?ref="
            f"{self.branch if ref is None else ref}"
        )
        content = self._gh_json(endpoint)
        if content.get("encoding") != "base64" or not isinstance(
            content.get("content"), str
        ):
            raise GitExchangeArtifactWatcherError(
                "GitHub Contents response is not base64 content"
            )
        try:
            value = json.loads(base64.b64decode(content["content"]).decode("utf-8"))
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise GitExchangeArtifactWatcherError(
                f"v2 artifact {path} is not valid UTF-8 JSON"
            ) from exc
        if not isinstance(value, Mapping):
            raise GitExchangeArtifactWatcherError(
                f"v2 artifact {path} must contain an object"
            )
        try:
            artifact = validate_git_exchange_artifact_v2(value)
        except (TypeError, ValueError) as exc:
            raise GitExchangeArtifactWatcherError(
                f"v2 artifact {path} failed validation: {exc}"
            ) from exc
        match = _ORIENTATION_PATH.fullmatch(path)
        if expected_role == "server_context":
            match = _SERVER_CONTEXT_PATH.fullmatch(path)
        if (
            match is None
            or artifact.get("role") != expected_role
            or artifact.get("repository") != self.repository
            or tuple(map(int, match.groups())) != (
                int(str(artifact["root_issue_ref"]).rsplit("/", 1)[-1]),
                artifact.get("cycle_ordinal"),
                int(str(artifact["source_issue_ref"]).rsplit("/", 1)[-1]),
            )
        ):
            raise GitExchangeArtifactWatcherError(
                f"v2 artifact {path} identity does not match its Git path"
            )
        expected_path = artifact_path_v2(
            int(str(artifact["root_issue_ref"]).rsplit("/", 1)[-1]),
            int(artifact["cycle_ordinal"]),
            int(str(artifact["source_issue_ref"]).rsplit("/", 1)[-1]),
            expected_role,
        )
        if artifact.get("artifact_path") != expected_path:
            raise GitExchangeArtifactWatcherError("v2 artifact path is not canonical")
        return artifact

    async def scan_once(self) -> int:
        """Dispatch every currently pending initial artifact exactly once per run."""
        commit_sha, paths = await asyncio.to_thread(self._tree_snapshot)
        candidates: list[tuple[int, int, str, str]] = []
        for path in paths:
            canonical_orientation_match = _ORIENTATION_PATH.fullmatch(path)
            if canonical_orientation_match is not None:
                if self.on_copilot_orientation_artifact is None:
                    raise GitExchangeArtifactWatcherError(
                        "canonical Copilot orientation found but no server intake callback is configured"
                    )
                root_number, cycle_ordinal, issue_number = map(
                    int, canonical_orientation_match.groups()
                )
                if path not in self._processed:
                    candidates.append((
                        issue_number, cycle_ordinal, "orientation", path
                    ))
                continue
            orientation_match = _ORIENTATION_CANDIDATE_PATH.fullmatch(path)
            if orientation_match is not None:
                if self.on_copilot_orientation_candidate is None:
                    raise GitExchangeArtifactWatcherError(
                        "Copilot orientation candidate found but no server callback is configured"
                    )
                _root_number, cycle_ordinal, issue_number = map(
                    int, orientation_match.groups()
                )
                if path not in self._processed:
                    candidates.append((
                        issue_number, cycle_ordinal, "orientation_candidate", path
                    ))
                continue
            initial_match = _INITIAL_PATH.fullmatch(path)
            if initial_match is not None:
                issue_number, cycle_ordinal = map(int, initial_match.groups())
                response_path = artifact_path(issue_number, cycle_ordinal, "server_response")
                refined_path = artifact_path(issue_number, cycle_ordinal, "copilot_refined")
                server_plan_path = artifact_path(issue_number, cycle_ordinal, "copilot_server_plan")
                # New cycles publish a distinct server response Issue under the root.
                # Existing response/refined artifacts identify legacy cycles
                # whose initial callback has already advanced.
                server_context_exists = False
                for candidate_path in paths:
                    context_match = _SERVER_CONTEXT_PATH.fullmatch(candidate_path)
                    if (
                        context_match is not None
                        and int(context_match.group(2)) == cycle_ordinal
                        and int(context_match.group(3)) == issue_number
                    ):
                        server_context_exists = True
                        break
                if (
                    response_path not in paths
                    and refined_path not in paths
                    and server_plan_path not in paths
                    and not server_context_exists
                    and path not in self._processed
                ):
                    candidates.append((issue_number, cycle_ordinal, "initial", path))
                continue
            server_plan_match = _SERVER_PLAN_PATH.fullmatch(path)
            if server_plan_match is not None:
                if (
                    self.on_server_plan_artifact is None
                    and self.on_server_plan_context is None
                ):
                    raise GitExchangeArtifactWatcherError(
                        "Copilot server plan found but no Scheduler intake callback is configured"
                    )
                issue_number, cycle_ordinal = map(int, server_plan_match.groups())
                initial_path = artifact_path(issue_number, cycle_ordinal, "copilot_initial")
                if initial_path in paths and path not in self._processed:
                    candidates.append((issue_number, cycle_ordinal, "server_plan", path))
                continue
            refined_match = _REFINED_PATH.fullmatch(path)
            if refined_match is None or self.on_refined_artifact is None:
                continue
            issue_number, cycle_ordinal = map(int, refined_match.groups())
            initial_path = artifact_path(issue_number, cycle_ordinal, "copilot_initial")
            response_path = artifact_path(issue_number, cycle_ordinal, "server_response")
            if (
                initial_path in paths
                and response_path in paths
                and path not in self._processed
            ):
                candidates.append((issue_number, cycle_ordinal, "refined", path))

        dispatched = 0
        for _issue, _cycle, role, path in sorted(candidates):
            if role == "orientation":
                match = _ORIENTATION_PATH.fullmatch(path)
                if match is None:
                    raise GitExchangeArtifactWatcherError("canonical orientation path is invalid")
                root_number, cycle_ordinal, source_number = map(int, match.groups())
                artifact = await asyncio.to_thread(
                    self._read_v2_artifact, path, "copilot_orientation", ref=commit_sha
                )
                context_path = artifact_path_v2(
                    root_number, cycle_ordinal, source_number, "server_context"
                )
                server_context = await asyncio.to_thread(
                    self._read_v2_artifact, context_path, "server_context", ref=commit_sha
                )
                if (
                    artifact.get("predecessor_ref") != server_context.get("artifact_ref")
                    or artifact.get("predecessor_digest") != server_context.get("payload_digest")
                    or artifact.get("root_issue_ref") != server_context.get("root_issue_ref")
                    or artifact.get("source_issue_ref") != server_context.get("source_issue_ref")
                    or artifact.get("result_issue_ref") != server_context.get("result_issue_ref")
                    or artifact.get("cycle_ordinal") != server_context.get("cycle_ordinal")
                    or artifact.get("lineage_proof") != server_context.get("lineage_proof")
                ):
                    raise GitExchangeArtifactWatcherError(
                        "canonical orientation does not bind its exact server_context"
                    )
                callback = self.on_copilot_orientation_artifact
                if callback is None:
                    raise GitExchangeArtifactWatcherError(
                        "canonical orientation intake callback is not configured"
                    )
                try:
                    await callback(GitExchangeCopilotOrientationArtifactContext(
                        artifact=artifact,
                        server_context=server_context,
                        source_revision=f"git-commit:{commit_sha}",
                    ))
                except GitExchangeArtifactRejectedError as exc:
                    # Immutable, structurally valid but permanently inadmissible
                    # artifacts are quarantined by path. Keep scanning later entries.
                    self._processed.add(path)
                    if self._on_error is not None:
                        self._on_error(exc)
                    continue
                self._processed.add(path)
                dispatched += 1
                continue
            if role == "orientation_candidate":
                try:
                    candidate = await asyncio.to_thread(
                        self._read_orientation_candidate, path, ref=commit_sha
                    )
                    if (
                        candidate.get("issue_number") != _issue
                        or candidate.get("cycle_ordinal") != _cycle
                    ):
                        raise GitExchangeArtifactRejectedError(
                            "orientation candidate identity differs from its Git path"
                        )
                    callback = self.on_copilot_orientation_candidate
                    if callback is None:
                        raise GitExchangeArtifactWatcherError(
                            "Copilot orientation candidate callback is not configured"
                        )
                    await callback(
                        GitExchangeCopilotOrientationCandidateContext(
                            candidate=candidate,
                            source_revision=f"git-commit:{commit_sha}",
                        )
                    )
                except GitExchangeArtifactRejectedError as exc:
                    # Candidate schema/identity failures are permanent for this
                    # immutable Git path; quarantine it and continue scanning.
                    self._processed.add(path)
                    if self._on_error is not None:
                        self._on_error(exc)
                    continue
                self._processed.add(path)
                dispatched += 1
                continue
            artifact = await asyncio.to_thread(self._read_artifact, path, ref=commit_sha)
            if role == "initial":
                await self.on_initial_artifact(artifact)
            elif role == "server_plan":
                if artifact.get("role") != "copilot_server_plan":
                    raise GitExchangeArtifactWatcherError("server plan artifact role mismatch")
                initial_path = artifact_path(_issue, _cycle, "copilot_initial")
                initial = await asyncio.to_thread(self._read_artifact, initial_path, ref=commit_sha)
                if artifact.get("predecessor_digest") != initial.get("payload_digest"):
                    raise GitExchangeArtifactWatcherError("server plan does not bind initial artifact")
                payload = artifact.get("payload")
                if not isinstance(payload, Mapping) or payload.get("cycle_ordinal") != _cycle:
                    raise GitExchangeArtifactWatcherError("server plan cycle identity mismatch")
                if self.on_server_plan_context is not None:
                    await self.on_server_plan_context(
                        GitExchangeServerPlanArtifactContext(
                            artifact=artifact,
                            initial_artifact=initial,
                            source_revision=f"git-commit:{commit_sha}",
                        )
                    )
                else:
                    await self.on_server_plan_artifact(artifact)  # type: ignore[misc]
            else:
                if artifact.get("role") != "copilot_refined":
                    raise GitExchangeArtifactWatcherError("refined artifact role mismatch")
                initial_path = artifact_path(_issue, _cycle, "copilot_initial")
                response_path = artifact_path(_issue, _cycle, "server_response")
                initial = await asyncio.to_thread(self._read_artifact, initial_path, ref=commit_sha)
                response = await asyncio.to_thread(self._read_artifact, response_path, ref=commit_sha)
                validate_git_exchange_chain((initial, response, artifact))
                await self.on_refined_artifact(artifact)  # type: ignore[misc]
            self._processed.add(path)
            dispatched += 1
        if self._on_scan is not None:
            self._on_scan({
                "repository": self.repository,
                "branch": self.branch,
                "commit_sha": commit_sha,
                "tree_path_count": len(paths),
                "candidate_count": len(candidates),
                "dispatched_count": dispatched,
                "pending_initial": sum(1 for item in candidates if item[2] == "initial"),
                "pending_refined": sum(1 for item in candidates if item[2] == "refined"),
                "pending_server_plan": sum(1 for item in candidates if item[2] == "server_plan"),
                "pending_orientation_candidate": sum(
                    1 for item in candidates if item[2] == "orientation_candidate"
                ),
                "pending_orientation": sum(
                    1 for item in candidates if item[2] == "orientation"
                ),
            })
        return dispatched

    async def run(self, stop_event: asyncio.Event) -> None:
        """Stay idle between artifact-index scans; never sample component state."""
        if not isinstance(stop_event, asyncio.Event):
            raise TypeError("stop_event must be asyncio.Event")
        while not stop_event.is_set():
            try:
                await self.scan_once()
            except Exception as exc:  # noqa: BLE001 - report scan failures and keep the watcher alive
                if self._on_error is not None:
                    self._on_error(exc)
            try:
                await asyncio.wait_for(
                    stop_event.wait(), timeout=self.interval_seconds
                )
            except TimeoutError:
                continue
