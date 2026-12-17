from __future__ import annotations

import asyncio
import json
import os
import re
import signal
import sys
import tempfile
import time
from collections.abc import AsyncGenerator, Mapping
from pathlib import Path, PurePosixPath
from typing import Any

from contracts.component import Component
from contracts.event import Event, EventType
from contracts.local_process import (
    LOCAL_PROCESS_GITHUB_API_READ_OPERATION,
    LOCAL_PROCESS_GITHUB_COPILOT_ORIENTATION_PUBLISH_OPERATION,
    LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION,
    LOCAL_PROCESS_GITHUB_ISSUE_BODY_UPDATE_OPERATION,
    LOCAL_PROCESS_GITHUB_SERVER_CONTEXT_PUBLISH_OPERATION,
    LocalProcessContractError,
    LocalProcessRequest,
)

_MAX_STDOUT_BYTES = 1_048_576
_MAX_STDERR_BYTES = 65_536
_MAX_TIMEOUT_SECONDS = 10.0
_TERMINATE_GRACE_SECONDS = 1.0
_CGROUP_PLACEMENT_TIMEOUT_SECONDS = 2.0
_REPO_ROOT = Path(__file__).resolve().parents[2]
_CGROUP_LAUNCHER = Path(__file__).with_name("local_process_cgroup_launcher.py")


class LocalProcessComponent(Component):
    """Own bounded local subprocesses requested by its declared callers."""

    name = "component:local-process"

    def __init__(
        self,
        *,
        parent_component_ref: str = "component:git-exchange",
        allowed_caller_component_refs: tuple[str, ...] = (),
        repository: str | None = None,
        cgroup_path: str | None = None,
        cgroup_mount_point: str | Path = "/sys/fs/cgroup",
    ) -> None:
        if (
            not isinstance(parent_component_ref, str)
            or not re.fullmatch(r"component:[^\s]+", parent_component_ref)
        ):
            raise ValueError("parent_component_ref must be a typed component reference")
        if not isinstance(allowed_caller_component_refs, tuple):
            raise TypeError("allowed_caller_component_refs must be a tuple")
        callers = tuple(dict.fromkeys((parent_component_ref, *allowed_caller_component_refs)))
        if any(
            not isinstance(caller, str)
            or not re.fullmatch(r"component:[^\s]+", caller)
            or caller == self.name
            for caller in callers
        ):
            raise ValueError("allowed callers must be distinct typed component references")
        if repository is not None and not re.fullmatch(
            r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository
        ):
            raise ValueError("repository must be owner/name")
        if cgroup_path is not None:
            if not isinstance(cgroup_path, str):
                raise TypeError("cgroup_path must be text")
            parsed_cgroup_path = PurePosixPath(cgroup_path)
            if (
                not parsed_cgroup_path.is_absolute()
                or parsed_cgroup_path == PurePosixPath("/")
                or str(parsed_cgroup_path) != cgroup_path
                or ".." in parsed_cgroup_path.parts
                or parsed_cgroup_path.name != "local-process"
            ):
                raise ValueError(
                    "cgroup_path must be a normalized absolute LocalProcess leaf path"
                )
            if not isinstance(cgroup_mount_point, (str, Path)):
                raise TypeError("cgroup_mount_point must be a path")
            mount_point = Path(cgroup_mount_point)
            if (
                not mount_point.is_absolute()
                or ".." in mount_point.parts
                or not mount_point.is_dir()
            ):
                raise ValueError(
                    "cgroup_mount_point must be an existing absolute directory"
                )
            self.cgroup_path: str | None = cgroup_path
            self.cgroup_procs_path: Path | None = (
                mount_point / cgroup_path.lstrip("/") / "cgroup.procs"
            )
        else:
            self.cgroup_path = None
            self.cgroup_procs_path = None

        self.parent_component_ref = parent_component_ref
        self.allowed_caller_component_refs = callers
        self.repository = repository
        self._status = "created"
        self._active_processes: dict[str, asyncio.subprocess.Process] = {}
        self._cgroup_placement_verification_count = 0
        self._completed_count = 0
        self._failed_count = 0
        self._cancelled_count = 0

    async def initialize(self) -> None:
        # No executable is started during component initialization.
        self._status = "ready"

    async def tick(self) -> AsyncGenerator[Event, Any]:
        if False:
            yield Event(EventType.TICK, source=self.name)
        self._status = "running"
        await asyncio.Event().wait()

    async def on_cell_message(self, event: Event) -> dict[str, Any]:
        if event.source not in self.allowed_caller_component_refs:
            raise PermissionError("local-process caller is not allowed")
        if event.metadata.get("caller_component_ref") != event.source:
            raise PermissionError("local-process caller metadata does not match the cell source")
        if (
            not isinstance(event.metadata.get("caller_execution_ref"), str)
            or not event.metadata.get("caller_execution_ref")
        ):
            raise PermissionError("local-process request lacks caller execution metadata")
        if not isinstance(event.correlation_id, str) or not event.correlation_id:
            raise ValueError("local-process requests require a correlation id")
        if not isinstance(event.payload, dict):
            raise TypeError("local-process request payload must be an object")

        request = LocalProcessRequest.from_mapping(event.payload)
        if event.correlation_id in self._active_processes:
            raise ValueError("duplicate active local-process correlation id")

        if event.request is None or event.request.reply is None:
            raise ValueError("local-process requires a cancellable request/reply channel")
        environment = self._github_environment()
        temporary_directory: tempfile.TemporaryDirectory[str] | None = None
        process: asyncio.subprocess.Process | None = None
        stdout_task: asyncio.Task[tuple[bytes, bool]] | None = None
        stderr_task: asyncio.Task[tuple[bytes, bool]] | None = None
        wait_task: asyncio.Task[int] | None = None
        placement_read_fd: int | None = None
        placement_write_fd: int | None = None
        started_at = time.monotonic()
        try:
            if request.operation in (LOCAL_PROCESS_GITHUB_SERVER_CONTEXT_PUBLISH_OPERATION, LOCAL_PROCESS_GITHUB_COPILOT_ORIENTATION_PUBLISH_OPERATION):
                temporary_directory = tempfile.TemporaryDirectory(prefix="missipy-local-process-")
            command = self._build_command(request, temporary_directory.name if temporary_directory else None)
            if self.cgroup_procs_path is not None:
                placement_read_fd, placement_write_fd = os.pipe2(os.O_CLOEXEC)
                os.set_blocking(placement_read_fd, False)
            launch_command = self._build_launch_command(
                command,
                ready_fd=placement_write_fd,
            )
            process = await asyncio.create_subprocess_exec(
                *launch_command,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=environment,
                start_new_session=True,
                cwd=_REPO_ROOT,
                pass_fds=(
                    (placement_write_fd,)
                    if placement_write_fd is not None
                    else ()
                ),
            )
            if placement_write_fd is not None:
                os.close(placement_write_fd)
                placement_write_fd = None
            self._active_processes[event.correlation_id] = process
            stdout_task = asyncio.create_task(
                self._read_bounded(process.stdout, _MAX_STDOUT_BYTES)
            )
            stderr_task = asyncio.create_task(
                self._read_bounded(process.stderr, _MAX_STDERR_BYTES)
            )
            wait_task = asyncio.create_task(process.wait())
            if placement_read_fd is not None:
                ready_fd = placement_read_fd
                placement_read_fd = None
                try:
                    placement_verified = await self._wait_for_cgroup_placement(
                        ready_fd
                    )
                except (OSError, RuntimeError, TimeoutError):
                    placement_verified = False
                if not placement_verified:
                    await self._terminate_process(process)
                    await wait_task
                    output_results = await self._collect_output_readers(
                        stdout_task,
                        stderr_task,
                    )
                    self._failed_count += 1
                    stdout = (
                        output_results[0][0]
                        if output_results is not None else b""
                    )
                    stderr = (
                        output_results[1][0]
                        if output_results is not None else b""
                    )
                    return {
                        "ok": False,
                        "error": "local_process_cgroup_placement_failed",
                        "cgroup_path": self.cgroup_path,
                        "returncode": process.returncode,
                        "process_group_closed": True,
                        "output_streams_closed": output_results is not None,
                        "stdout": stdout.decode("utf-8", errors="replace"),
                        "stderr": stderr.decode("utf-8", errors="replace"),
                    }
                self._cgroup_placement_verification_count += 1
            done, _pending = await asyncio.wait(
                (wait_task, event.request.reply),
                timeout=_MAX_TIMEOUT_SECONDS,
                return_when=asyncio.FIRST_COMPLETED,
            )
            if event.request.reply in done and event.request.reply.cancelled():
                await self._terminate_process(process)
                await self._collect_output_readers(stdout_task, stderr_task)
                await wait_task
                self._cancelled_count += 1
                return {"ok": False, "error": "requester_cancelled", "duration_seconds": time.monotonic() - started_at}
            if wait_task not in done:
                await self._terminate_process(process)
                output_results = await self._collect_output_readers(
                    stdout_task,
                    stderr_task,
                )
                await wait_task
                self._failed_count += 1
                stdout = (
                    output_results[0][0]
                    if output_results is not None else b""
                )
                stderr = (
                    output_results[1][0]
                    if output_results is not None else b""
                )
                return {
                    "ok": False,
                    "error": "local_process_timeout",
                    "timeout_seconds": _MAX_TIMEOUT_SECONDS,
                    "duration_seconds": time.monotonic() - started_at,
                    "returncode": process.returncode,
                    "process_group_closed": True,
                    "output_streams_closed": output_results is not None,
                    "stdout": stdout.decode("utf-8", errors="replace"),
                    "stderr": stderr.decode("utf-8", errors="replace"),
                }
            descendants_remaining = await self._terminate_process(process)
            output_results = await self._collect_output_readers(
                stdout_task,
                stderr_task,
            )
            if output_results is None:
                self._failed_count += 1
                return {
                    "ok": False,
                    "error": "local_process_output_streams_not_closed",
                    "duration_seconds": time.monotonic() - started_at,
                    "returncode": process.returncode,
                    "process_group_closed": True,
                    "stdout": "",
                    "stderr": "",
                }
            stdout_result, stderr_result = output_results
            stdout, stdout_truncated = stdout_result
            stderr, stderr_truncated = stderr_result
            if descendants_remaining:
                self._failed_count += 1
                return {
                    "ok": False,
                    "error": "local_process_descendants_remained_after_leader_exit",
                    "duration_seconds": time.monotonic() - started_at,
                    "returncode": process.returncode,
                    "process_group_closed": True,
                    "stdout": stdout.decode("utf-8", errors="replace"),
                    "stderr": stderr.decode("utf-8", errors="replace"),
                }
            if stdout_truncated or stderr_truncated:
                self._failed_count += 1
                return {
                    "ok": False,
                    "error": "local_process_output_limit_exceeded",
                    "duration_seconds": time.monotonic() - started_at,
                    "stdout_limit_bytes": _MAX_STDOUT_BYTES,
                    "stderr_limit_bytes": _MAX_STDERR_BYTES,
                    "returncode": process.returncode,
                    "stdout": stdout.decode("utf-8", errors="replace"),
                    "stderr": stderr.decode("utf-8", errors="replace"),
                }
            if process.returncode != 0:
                self._failed_count += 1
                return {
                    "ok": False,
                    "error": "github_cli_failed",
                    "duration_seconds": time.monotonic() - started_at,
                    "returncode": process.returncode,
                    "stdout": stdout.decode("utf-8", errors="replace"),
                    "stderr": stderr.decode("utf-8", errors="replace"),
                }
            result = json.loads(stdout.decode("utf-8"))
            if not isinstance(result, Mapping):
                raise TypeError("GitHub API response must be an object")
            self._completed_count += 1
            return {"ok": True, "result": dict(result), "returncode": 0, "duration_seconds": time.monotonic() - started_at, "stdout": stdout.decode("utf-8"), "stderr": stderr.decode("utf-8")}
        except asyncio.CancelledError:
            if process is not None:
                await self._terminate_process(process)
            if stdout_task is not None and stderr_task is not None:
                await self._collect_output_readers(stdout_task, stderr_task)
            if wait_task is not None:
                await asyncio.gather(wait_task, return_exceptions=True)
            self._cancelled_count += 1
            raise
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, TypeError):
            self._failed_count += 1
            raise
        finally:
            for file_descriptor in (placement_read_fd, placement_write_fd):
                if file_descriptor is not None:
                    try:
                        os.close(file_descriptor)
                    except OSError:
                        pass
            self._active_processes.pop(event.correlation_id, None)
            if temporary_directory is not None:
                temporary_directory.cleanup()

    async def finalize(self) -> None:
        processes = tuple(self._active_processes.values())
        if processes:
            await asyncio.gather(
                *(self._terminate_process(process) for process in processes),
                return_exceptions=True,
            )
        self._active_processes.clear()
        self._status = "stopped"

    async def context(self) -> dict[str, Any]:
        return {
            "schema": "missipy.local_process_component_context.v1",
            "component_ref": self.name,
            "parent_component_ref": self.parent_component_ref,
            "allowed_caller_component_refs": self.allowed_caller_component_refs,
            "status": self._status,
            "active_process_count": len(self._active_processes),
            "completed_count": self._completed_count,
            "failed_count": self._failed_count,
            "cancelled_count": self._cancelled_count,
            "capabilities": ("github.graphql", "github.api.read", "github.issue.body.update", "github.server_context.publish", "github.copilot_orientation.publish"),
            "process_started_during_initialize": False,
            "cgroup_placement_configured": self.cgroup_path is not None,
            "cgroup_path": self.cgroup_path,
            "cgroup_placement_verified": (
                self._cgroup_placement_verification_count > 0
            ),
            "cgroup_placement_verification_count": (
                self._cgroup_placement_verification_count
            ),
        }

    def _build_launch_command(
        self,
        command: list[str],
        *,
        ready_fd: int | None,
    ) -> list[str]:
        if self.cgroup_procs_path is None or self.cgroup_path is None:
            if ready_fd is not None:
                raise RuntimeError("unconfigured cgroup launcher received a ready fd")
            return command
        if ready_fd is None:
            raise RuntimeError("configured cgroup launcher requires a ready fd")
        return [
            sys.executable,
            str(_CGROUP_LAUNCHER),
            str(self.cgroup_procs_path),
            self.cgroup_path,
            str(ready_fd),
            *command,
        ]

    @staticmethod
    async def _wait_for_cgroup_placement(
        ready_fd: int,
        *,
        timeout: float = _CGROUP_PLACEMENT_TIMEOUT_SECONDS,
    ) -> bool:
        loop = asyncio.get_running_loop()
        ready: asyncio.Future[bool] = loop.create_future()

        def receive_receipt() -> None:
            if ready.done():
                return
            try:
                payload = os.read(ready_fd, 1)
            except BlockingIOError:
                return
            except OSError as exc:
                ready.set_exception(exc)
            else:
                ready.set_result(payload == b"\\x01")

        try:
            loop.add_reader(ready_fd, receive_receipt)
            return await asyncio.wait_for(ready, timeout=timeout)
        finally:
            loop.remove_reader(ready_fd)
            os.close(ready_fd)

    def _build_command(self, request: LocalProcessRequest, temporary_directory: str | None = None) -> list[str]:
        if request.operation == LOCAL_PROCESS_GITHUB_GRAPHQL_OPERATION:
            command = [
                "gh", "api", "graphql",
                "-H", "GraphQL-Features: sub_issues",
                "-f", "query=" + request.query,
            ]
            for key, value in request.variables.items():
                if value is not None:
                    command.extend(("-F", f"{key}={self._format_scalar(value)}"))
            return command
        if request.operation == LOCAL_PROCESS_GITHUB_API_READ_OPERATION:
            if self.repository is None:
                raise LocalProcessContractError(
                    "GitHub REST reads require a configured repository"
                )
            expected_prefix = f"repos/{self.repository}/"
            if (
                request.endpoint is None
                or not request.endpoint.startswith(expected_prefix)
            ):
                raise PermissionError(
                    "GitHub REST endpoint is outside the configured repository"
                )
            return ["gh", "api", request.endpoint]
        if request.operation == LOCAL_PROCESS_GITHUB_ISSUE_BODY_UPDATE_OPERATION:
            if self.repository is None:
                raise LocalProcessContractError("GitHub Issue updates require a configured repository")
            if request.issue_number is None or request.body is None:
                raise LocalProcessContractError("GitHub Issue update fields are incomplete")
            return ["gh", "api", "--method", "PATCH", f"repos/{self.repository}/issues/{request.issue_number}", "-f", "body=" + request.body]
        if request.operation == LOCAL_PROCESS_GITHUB_SERVER_CONTEXT_PUBLISH_OPERATION:
            if self.repository is None or temporary_directory is None:
                raise LocalProcessContractError("server_context publication requires repository and temporary input storage")
            initial_path = Path(temporary_directory) / "initial-envelope.json"
            snapshots_path = Path(temporary_directory) / "component-snapshots.json"
            initial_path.write_text(json.dumps(dict(request.initial_envelope or {}), ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
            snapshots_path.write_text(json.dumps([dict(item) for item in request.component_snapshots], ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
            return [
                sys.executable,
                str(_REPO_ROOT / "tools" / "publish_git_exchange_server_issue.py"),
                "--repository", self.repository,
                "--branch", str(request.branch),
                "--issue-number", str(request.issue_number),
                "--cycle-ordinal", str(request.issue_cycle_ordinal),
                "--initial-envelope", str(initial_path),
                "--component-snapshots", str(snapshots_path),
            ]
        if request.operation == LOCAL_PROCESS_GITHUB_COPILOT_ORIENTATION_PUBLISH_OPERATION:
            if self.repository is None or temporary_directory is None:
                raise LocalProcessContractError("Copilot orientation publication requires repository and temporary input storage")
            candidate_path = Path(temporary_directory) / "copilot-orientation-candidate.json"
            candidate_path.write_text(
                json.dumps(dict(request.candidate_envelope or {}), ensure_ascii=False, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            return [
                sys.executable,
                str(_REPO_ROOT / "tools" / "publish_git_exchange_copilot_orientation.py"),
                "--repository", self.repository,
                "--branch", str(request.branch),
                "--candidate-envelope", str(candidate_path),
            ]
        raise LocalProcessContractError("unsupported local-process operation")

    @staticmethod
    def _format_scalar(value: str | float | bool) -> str:
        if isinstance(value, bool):
            return "true" if value else "false"
        return str(value)

    @staticmethod
    def _github_environment() -> dict[str, str]:
        allowed = (
            "PATH",
            "HOME",
            "XDG_CONFIG_HOME",
            "GH_CONFIG_DIR",
            "GH_HOST",
            "GH_TOKEN",
            "GITHUB_TOKEN",
        )
        return {
            key: os.environ[key]
            for key in allowed
            if key in os.environ
        }

    @staticmethod
    async def _read_bounded(
        stream: asyncio.StreamReader | None,
        limit: int,
    ) -> tuple[bytes, bool]:
        if stream is None:
            return b"", False
        chunks: list[bytes] = []
        retained = 0
        exceeded = False
        while chunk := await stream.read(65_536):
            remaining = max(0, limit - retained)
            if remaining:
                kept = chunk[:remaining]
                chunks.append(kept)
                retained += len(kept)
            if len(chunk) > remaining:
                exceeded = True
        return b"".join(chunks), exceeded

    @staticmethod
    async def _collect_output_readers(
        stdout_task: asyncio.Task[tuple[bytes, bool]],
        stderr_task: asyncio.Task[tuple[bytes, bool]],
    ) -> tuple[tuple[bytes, bool], tuple[bytes, bool]] | None:
        """Collect both pipes with a bound, even if a detached child holds one open."""
        try:
            return await asyncio.wait_for(
                asyncio.gather(stdout_task, stderr_task),
                timeout=_TERMINATE_GRACE_SECONDS,
            )
        except TimeoutError:
            for task in (stdout_task, stderr_task):
                if not task.done():
                    task.cancel()
            await asyncio.gather(
                stdout_task,
                stderr_task,
                return_exceptions=True,
            )
            return None

    @staticmethod
    def _process_group_exists(process_group_id: int) -> bool:
        try:
            os.killpg(process_group_id, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True

    @staticmethod
    async def _wait_for_process_group_exit(
        process_group_id: int,
        timeout: float,
    ) -> bool:
        """Wait only for the process group owned by this LocalProcess request."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while LocalProcessComponent._process_group_exists(process_group_id):
            remaining = deadline - loop.time()
            if remaining <= 0:
                return False
            await asyncio.sleep(min(0.01, remaining))
        return True

    @staticmethod
    async def _terminate_process(process: asyncio.subprocess.Process) -> bool:
        """Close the whole owned process group and verify that it disappeared.

        Returns whether the group still existed after its leader had exited.
        A true result lets the caller classify an otherwise successful command
        as having left descendants behind. This is not a durable crash proof
        and does not cover descendants that escaped the original process group.
        """
        process_group_id = process.pid
        group_was_present = LocalProcessComponent._process_group_exists(
            process_group_id
        )
        if group_was_present:
            try:
                os.killpg(process_group_id, signal.SIGTERM)
            except ProcessLookupError:
                pass

        if process.returncode is None:
            try:
                await asyncio.wait_for(
                    process.wait(),
                    timeout=_TERMINATE_GRACE_SECONDS,
                )
            except TimeoutError:
                pass

        group_exited = await LocalProcessComponent._wait_for_process_group_exit(
            process_group_id,
            _TERMINATE_GRACE_SECONDS,
        )
        if not group_exited:
            try:
                os.killpg(process_group_id, signal.SIGKILL)
            except ProcessLookupError:
                pass
            if process.returncode is None:
                try:
                    await asyncio.wait_for(
                        process.wait(),
                        timeout=_TERMINATE_GRACE_SECONDS,
                    )
                except TimeoutError as exc:
                    raise RuntimeError(
                        "LocalProcess leader did not exit after SIGKILL"
                    ) from exc
            group_exited = await LocalProcessComponent._wait_for_process_group_exit(
                process_group_id,
                _TERMINATE_GRACE_SECONDS,
            )
        if not group_exited:
            raise RuntimeError(
                "LocalProcess process group remained alive after SIGKILL"
            )
        if process.returncode is None:
            try:
                await asyncio.wait_for(
                    process.wait(),
                    timeout=_TERMINATE_GRACE_SECONDS,
                )
            except TimeoutError as exc:
                raise RuntimeError(
                    "LocalProcess leader could not be reaped"
                ) from exc
        return group_was_present


__all__ = ("LocalProcessComponent",)
