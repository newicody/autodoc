"""Collect Scheduler-owned context and publish a server_context v2 Git artifact."""
from __future__ import annotations

import asyncio
import json
import math
import re
import subprocess
import sys
import tempfile
import uuid
from collections.abc import Awaitable, Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from context.git_exchange_artifact_watcher import (
    GitExchangeCopilotOrientationCandidateContext,
)
from contracts.cell import CellState
from contracts.copilot_orientation_candidate import (
    validate_copilot_orientation_candidate,
)
from contracts.event import Event, EventType, Request
from contracts.server_component_state import ServerComponentStateSnapshot

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _slug(value: str) -> str:
    result = re.sub(r"[^a-zA-Z0-9_.-]+", "-", value).strip("-.").lower()
    return result or "unknown"


def _numeric_mapping(value: object) -> dict[str, int | float]:
    if not isinstance(value, Mapping):
        return {}
    return {
        str(key): item for key, item in value.items()
        if isinstance(key, str) and isinstance(item, (int, float))
        and not isinstance(item, bool)
    }


def _string_tuple(value: object) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        return ()
    return tuple(item.strip() for item in value if isinstance(item, str) and item.strip())


def _hardware_sample_freshness(
    sample: Mapping[str, Any],
    component_context: Mapping[str, Any],
) -> str:
    """Classify a retained sample using the collector's declared sampling interval."""
    observed_at = sample.get("observed_at")
    interval = component_context.get("interval_seconds")
    if (
        not isinstance(observed_at, str)
        or isinstance(interval, bool)
        or not isinstance(interval, (int, float))
        or not math.isfinite(interval)
        or interval <= 0
    ):
        return "unknown"
    try:
        timestamp = datetime.fromisoformat(observed_at)
    except ValueError:
        return "unknown"
    if timestamp.tzinfo is None:
        return "unknown"
    age_seconds = (datetime.now(UTC) - timestamp.astimezone(UTC)).total_seconds()
    if age_seconds < 0:
        return "unknown"
    # Allow one missed sampling interval before classifying the sample stale.
    return "fresh" if age_seconds <= 2 * interval else "stale"


ProcessRunner = Callable[..., subprocess.CompletedProcess[str]]


class GitExchangeServerProcessor:
    """Publish one server_context Git artifact from Scheduler-owned context."""

    def __init__(
        self,
        *,
        scheduler: Any,
        repository: str,
        branch: str,
        work_dir: Path | None = None,
        request_timeout: float = 5.0,
        run_process: ProcessRunner | None = None,
        github_api_json: Callable[[str], Mapping[str, Any]] | None = None,
        publish_server_context: Callable[[Mapping[str, Any], tuple[Mapping[str, Any], ...], int, int], Mapping[str, Any]] | None = None,
        publish_orientation_candidate: Callable[[Mapping[str, Any]], Mapping[str, Any]] | None = None,
    ) -> None:
        self.scheduler = scheduler
        self.repository = repository
        self.branch = branch
        self.work_dir = work_dir
        self.request_timeout = request_timeout
        self.run_process = run_process
        self.github_api_json = github_api_json
        self.publish_server_context = publish_server_context
        self.publish_orientation_candidate = publish_orientation_candidate
        self.observation_errors: list[str] = []
        self._issue_titles: dict[tuple[int, int], str] = {}
        self._issue_title_attempted: set[tuple[int, int]] = set()

    async def _publish_component_state(
        self, status: str, initial: Mapping[str, Any], *, detail: str = "",
    ) -> None:
        """Publish the Git exchange processor's own state through the canonical EventBus."""
        bus = getattr(self.scheduler, "event_bus", None)
        publish = getattr(bus, "publish", None)
        if not callable(publish):
            self.observation_errors.append("canonical EventBus has no publish()")
            return
        component_ref = "component:git-exchange"
        observed_at = _now()
        lifecycle = "running" if status == "running" else (
            "failed" if status == "failed" else "completed"
        )
        state = CellState(
            cell_id="cell:git-exchange",
            component_id=component_ref,
            activity_type="git_exchange",
            observed_at=observed_at,
            activity={
                "status": status,
                "lifecycle_state": lifecycle,
                "cell_lens": {
                    "component_name": "Git Exchange Server",
                    "role": "collecte du contexte des composants et publication Git server_context",
                    "description": "Collecte le contexte Scheduler puis publie un artefact v2 après vérification de filiation",
                    "zone_id": "git-exchange",
                    "zone_label": "Git / intégrations",
                },
                "repository": self.repository,
                "branch": self.branch,
                "issue_number": initial.get("issue_number"),
                "cycle_ordinal": initial.get("cycle_ordinal"),
                "detail": detail,
            },
            load={},
            capabilities=(
                "git.artifact.observe",
                "git.component_context.collect",
                "git.server_context.publish",
            ),
            freshness={"status": "fresh", "observed_at": observed_at},
            provenance={
                "publisher": "git_exchange_server_processor",
                "scheduler_ref": "scheduler:main",
                "observation_only": True,
            },
            source_class="component",
        )
        try:
            await cast(Callable[[Event], Awaitable[None]], publish)(Event(
                EventType.CELL_MESSAGE,
                source=component_ref,
                dest="observer:cell-lens",
                payload=state,
            ))
        except Exception as exc:  # noqa: BLE001 - passive observation must not interrupt the exchange.
            self.observation_errors.append(
                f"Git component state {type(exc).__name__}: {exc}"
            )

    async def _publish_observation(
        self, *, stage: str, initial: Mapping[str, Any],
        source: str, destination: str, detail: str = "",
        component_refs: tuple[str, ...] = (),
    ) -> None:
        """Publish a passive, correlated EventBus observation for Cell Lens.

        OPERATIONAL_REPORT is delivered to EventBus observers only; unlike
        CELL_MESSAGE it is never routed to component inboxes.
        """
        bus = getattr(self.scheduler, "event_bus", None)
        publish = getattr(bus, "publish", None)
        if not callable(publish):
            self.observation_errors.append("canonical EventBus has no publish()")
            return
        issue = int(initial["issue_number"])
        cycle = int(initial["cycle_ordinal"])
        payload = initial.get("payload", {})
        payload = payload if isinstance(payload, Mapping) else {}
        issue_title = str(
            initial.get("issue_title") or initial.get("title")
            or payload.get("issue_title") or payload.get("title") or ""
        ).strip()
        title_key = (issue, cycle)
        if issue_title:
            self._issue_titles[title_key] = issue_title
            self._issue_title_attempted.add(title_key)
        elif title_key in self._issue_titles:
            issue_title = self._issue_titles[title_key]
        elif title_key not in self._issue_title_attempted:
            self._issue_title_attempted.add(title_key)
            if self.github_api_json is not None:
                try:
                    issue_value = await asyncio.to_thread(
                        self.github_api_json,
                        f"repos/{self.repository}/issues/{issue}",
                    )
                    title_value = issue_value.get("title")
                    if isinstance(title_value, str):
                        issue_title = title_value.strip()
                except Exception:  # noqa: BLE001 - passive enrichment must not block exchange.
                    # The title enriches a passive visualization; it must not
                    # affect Scheduler operation or the Git exchange response.
                    issue_title = ""
            self._issue_titles[title_key] = issue_title
        artifact_ref = str(initial.get("artifact_ref") or
                           f"git-artifact:{self.repository}:issue:{issue}:cycle:{cycle}:copilot_initial")
        event = Event(
            type=EventType.OPERATIONAL_REPORT,
            source=source,
            dest=destination,
            payload={
                "schema": "missipy.git_exchange_observation.v1",
                "stage": stage,
                "repository": self.repository,
                "issue_number": issue,
                "cycle_ordinal": cycle,
                "artifact_ref": artifact_ref,
                "issue_title": issue_title,
                "detail": detail,
            },
            correlation_id=artifact_ref,
            metadata={
                "source_class": "git_exchange",
                "stage": stage,
                "repository": self.repository,
                "issue_number": issue,
                "cycle_ordinal": cycle,
                "artifact_ref": artifact_ref,
                "issue_title": issue_title,
                "lifecycle_state": (
                    "failed" if stage.endswith("failed")
                    else "running" if stage.endswith("started")
                    else "completed"
                ),
                "component_refs": list(dict.fromkeys((
                    "component:git-exchange", *component_refs,
                ))),
            },
        )
        try:
            await cast(Callable[[Event], Awaitable[None]], publish)(event)
        except Exception as exc:  # noqa: BLE001 - Cell Lens failures are isolated from exchange work.
            # Cell Lens is passive: an observation failure must not block
            # collection, publication, or Scheduler operation.
            self.observation_errors.append(f"{stage} {type(exc).__name__}: {exc}")

    async def __call__(self, initial: Mapping[str, Any]) -> None:
        if initial.get("repository") != self.repository or initial.get("role") != "copilot_initial":
            raise ValueError("initial artifact identity mismatch")
        await self._publish_component_state("running", initial, detail="Traitement de l'artefact Git en cours")
        try:
            await self._process_initial_artifact(initial)
        except Exception as exc:
            await self._publish_component_state(
                "failed", initial, detail=f"{type(exc).__name__}: {exc}",
            )
            raise
        await self._publish_component_state(
            "ready", initial, detail="Artefact server_context v2 publié dans le dépôt Git.",
        )

    async def _process_initial_artifact(self, initial: Mapping[str, Any]) -> None:
        await self._publish_observation(
            stage="copilot_initial_received",
            initial=initial,
            source="git-exchange.copilot",
            destination="git-exchange.server",
            detail="Initial artifact validated from the Git commit tree.",
        )
        await self._publish_observation(
            stage="context_collection_started",
            initial=initial,
            source="git-exchange.server",
            destination="scheduler:main",
            detail="Requesting current Scheduler and registered component context.",
        )
        snapshots = await self._collect_component_snapshots()
        issue, cycle = int(initial["issue_number"]), int(initial["cycle_ordinal"])
        await self._publish_observation(
            stage="context_collection_completed",
            initial=initial,
            source="scheduler:main",
            destination="git-exchange.server",
            detail=f"Collected {len(snapshots)} component state snapshots.",
            component_refs=tuple(item.component_ref for item in snapshots),
        )

        def write_inputs(directory: Path) -> tuple[Path, Path]:
            snapshot_path = directory / "component-snapshots.json"
            initial_path = directory / "initial-envelope.json"
            snapshot_path.write_text(json.dumps(
                [item.to_mapping() for item in snapshots], ensure_ascii=False,
                sort_keys=True, indent=2,
            ) + "\n", encoding="utf-8")
            initial_path.write_text(json.dumps(
                initial, ensure_ascii=False, sort_keys=True, indent=2,
            ) + "\n", encoding="utf-8")
            return initial_path, snapshot_path

        def publish_issue(directory: Path) -> None:
            if self.publish_server_context is not None:
                receipt = self.publish_server_context(
                    initial,
                    tuple(item.to_mapping() for item in snapshots),
                    issue,
                    cycle,
                )
                required_receipt_fields = (
                    "status", "artifact_ref", "artifact_path", "payload_digest",
                    "root_issue_ref", "source_issue_ref", "result_issue_ref",
                    "server_issue_number", "server_issue_url", "server_issue_marker",
                )
                if (
                    receipt.get("schema") != "missipy.github.server_context_publication.v1"
                    or receipt.get("valid") is not True
                    or any(not receipt.get(field) for field in required_receipt_fields)
                    or isinstance(receipt.get("server_issue_number"), bool)
                    or not isinstance(receipt.get("server_issue_number"), int)
                    or receipt["server_issue_number"] <= 0
                ):
                    raise RuntimeError("server_context LocalProcess returned an invalid publication receipt")
                return
            initial_path, snapshot_path = write_inputs(directory)
            command = [
                sys.executable,
                str(_REPO_ROOT / "tools" / "publish_git_exchange_server_issue.py"),
                "--repository", self.repository,
                "--branch", self.branch,
                "--issue-number", str(issue),
                "--cycle-ordinal", str(cycle),
                "--initial-envelope", str(initial_path),
                "--component-snapshots", str(snapshot_path),
            ]
            if self.run_process is None:
                raise RuntimeError(
                    "server_context cellular publisher is unavailable and no isolated process runner was supplied"
                )
            result = self.run_process(command, cwd=_REPO_ROOT, text=True, capture_output=True, check=False)
            if result.returncode:
                raise RuntimeError("server_context Git publication failed: " + (result.stderr.strip() or result.stdout.strip()))


        async def publish_exchange(directory: Path) -> None:
            await self._publish_observation(
                stage="server_context_publication_started",
                initial=initial,
                source="git-exchange.server",
                destination=f"git:{self.repository}:{self.branch}",
                detail="Verifying direct Issue ancestry, then publishing the root-scoped server_context v2 artifact append-only.",
            )
            try:
                await asyncio.to_thread(publish_issue, directory)
            except Exception as exc:
                await self._publish_observation(
                    stage="server_context_publication_failed",
                    initial=initial,
                    source="git-exchange.server",
                    destination=f"git:{self.repository}:{self.branch}",
                    detail=f"{type(exc).__name__}: {exc}",
                )
                raise
            await self._publish_observation(
                stage="server_context_published",
                initial=initial,
                source="git-exchange.server",
                destination=f"git:{self.repository}:{self.branch}",
                detail="server_context v2 artifact published or replayed idempotently in Git.",
            )


        if self.work_dir is not None:
            run_dir = self.work_dir / f"issue-{issue}-cycle-{cycle}"
            run_dir.mkdir(parents=True, exist_ok=True)
            await publish_exchange(run_dir)
        else:
            with tempfile.TemporaryDirectory(prefix="missipy-exchange-") as raw:
                await publish_exchange(Path(raw))


    async def on_orientation_candidate(
        self, context: GitExchangeCopilotOrientationCandidateContext,
    ) -> None:
        """Verify and publish one untrusted Copilot orientation candidate."""
        candidate = validate_copilot_orientation_candidate(
            context.candidate, repository=self.repository,
        )
        observation = {
            "repository": self.repository,
            "issue_number": int(candidate["issue_number"]),
            "cycle_ordinal": int(candidate["cycle_ordinal"]),
            "artifact_ref": str(candidate["server_context_artifact_ref"]),
            "issue_title": "Copilot orientation candidate",
        }
        await self._publish_component_state(
            "running", observation,
            detail="Vérification live et publication de l'orientation Copilot en cours",
        )
        await self._publish_observation(
            stage="copilot_orientation_candidate_received",
            initial=observation,
            source="git-exchange.copilot",
            destination="git-exchange.server",
            detail=(
                "Non-authoritative orientation candidate received from "
                + context.source_revision
            ),
        )

        def publish_candidate(directory: Path) -> None:
            if self.publish_orientation_candidate is not None:
                receipt = self.publish_orientation_candidate(candidate)
                required_fields = ("status", "artifact_ref", "artifact_path", "payload_digest")
                if (
                    receipt.get("schema") != "missipy.github.copilot_orientation_publication.v1"
                    or receipt.get("valid") is not True
                    or any(not receipt.get(field) for field in required_fields)
                ):
                    raise RuntimeError("Copilot orientation LocalProcess returned an invalid publication receipt")
                return
            candidate_path = directory / "copilot-orientation-candidate.json"
            candidate_path.write_text(
                json.dumps(candidate, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                encoding="utf-8",
            )
            command = [
                sys.executable,
                str(_REPO_ROOT / "tools" / "publish_git_exchange_copilot_orientation.py"),
                "--repository", self.repository,
                "--branch", self.branch,
                "--candidate-envelope", str(candidate_path),
            ]
            if self.run_process is None:
                raise RuntimeError(
                    "Copilot orientation cellular publisher is unavailable and no isolated process runner was supplied"
                )
            result = self.run_process(
                command, cwd=_REPO_ROOT, text=True,
                capture_output=True, check=False,
            )
            if result.returncode:
                raise RuntimeError(
                    "Copilot orientation verification/publication failed: "
                    + (result.stderr.strip() or result.stdout.strip())
                )
            try:
                receipt = json.loads(result.stdout)
            except json.JSONDecodeError as exc:
                raise RuntimeError(
                    "Copilot orientation publisher returned invalid JSON"
                ) from exc
            if not isinstance(receipt, Mapping) or receipt.get("valid") is not True:
                raise RuntimeError(
                    "Copilot orientation publisher did not confirm canonical publication"
                )

        await self._publish_observation(
            stage="copilot_orientation_publication_started",
            initial=observation,
            source="git-exchange.server",
            destination=f"git:{self.repository}:{self.branch}",
            detail=(
                "Reloading the exact server_context, resolving Issue ancestry live, "
                "and rebuilding the canonical v2 envelope."
            ),
        )
        try:
            if self.work_dir is not None:
                run_dir = self.work_dir / (
                    f"orientation-issue-{candidate['issue_number']}-"
                    f"cycle-{candidate['cycle_ordinal']}"
                )
                run_dir.mkdir(parents=True, exist_ok=True)
                await asyncio.to_thread(publish_candidate, run_dir)
            else:
                with tempfile.TemporaryDirectory(
                    prefix="missipy-orientation-candidate-"
                ) as raw:
                    await asyncio.to_thread(publish_candidate, Path(raw))
        except Exception as exc:
            await self._publish_observation(
                stage="copilot_orientation_publication_failed",
                initial=observation,
                source="git-exchange.server",
                destination=f"git:{self.repository}:{self.branch}",
                detail=f"{type(exc).__name__}: {exc}",
            )
            await self._publish_component_state(
                "failed", observation, detail=f"{type(exc).__name__}: {exc}",
            )
            raise
        await self._publish_observation(
            stage="copilot_orientation_published",
            initial=observation,
            source="git-exchange.server",
            destination=f"git:{self.repository}:{self.branch}",
            detail="Canonical copilot_orientation v2 artifact published or replayed.",
        )
        await self._publish_component_state(
            "ready", observation,
            detail="Orientation Copilot v2 publiée après vérification live de filiation.",
        )

    async def _collect_component_snapshots(self) -> tuple[ServerComponentStateSnapshot, ...]:
        """Collect every registered component context through Scheduler admission."""
        observed_at = _now()
        snapshots: list[ServerComponentStateSnapshot] = []
        telemetry = self.scheduler.telemetry.snapshot(self.scheduler.queue.qsize())
        counters = {
            name: getattr(telemetry, name)
            for name in (
                "events_enqueued",
                "events_dequeued",
                "events_dispatched",
                "events_failed",
                "events_denied",
                "context_ticks",
                "max_queue_size",
                "current_queue_size",
                "total_queue_latency_ns",
                "total_dispatch_latency_ns",
            )
        }
        snapshots.append(ServerComponentStateSnapshot(
            component_ref="component:scheduler",
            source_ref="component-state-source:scheduler-runtime",
            observed_at=observed_at,
            status="complete",
            availability="available" if self.scheduler.running else "unavailable",
            freshness="fresh",
            communication_status="connected",
            capabilities=("scheduler.event_processing.telemetry",),
            interfaces=("kernel.scheduler.telemetry.snapshot",),
            usage_statistics=counters,
            available_data=("scheduler.queue_dispatch_counters",),
            assessment=(
                "État du noyau et compteurs observés à la réception de l'artefact ; "
                "ils ne déterminent pas la capacité logique d'admission."
            ),
            coherence_status="coherent",
        ))

        # ContextRequestHandler is already owned by Scheduler. It queries the
        # registered proxies and isolates failures per component; the processor
        # must not interrogate EventBus or component implementations itself.
        loop = asyncio.get_running_loop()
        reply: asyncio.Future[Any] = loop.create_future()
        request = Event(
            type=EventType.CONTEXT_REQUEST,
            source="git-exchange-server",
            dest="context",
            payload={"scope": "registered_components"},
            correlation_id=f"git-exchange-context:{uuid.uuid4().hex}",
            request=Request(reply=reply, timeout=self.request_timeout),
        )
        context_failure: str | None = None
        component_contexts: Mapping[str, Any] = {}
        try:
            await self.scheduler.emit(request)
            response = await asyncio.wait_for(reply, timeout=self.request_timeout)
            if not isinstance(response, Mapping) or response.get("ok") is not True:
                raise RuntimeError("Scheduler returned an invalid component context response")
            returned_contexts = response.get("components")
            if not isinstance(returned_contexts, Mapping):
                raise TypeError("Scheduler component context response must be an object")
            component_contexts = returned_contexts
        except Exception as exc:  # noqa: BLE001
            context_failure = f"Scheduler context request {type(exc).__name__}: {exc}"
            if not reply.done():
                reply.cancel()

        for raw_name, result in sorted(
            component_contexts.items(), key=lambda item: str(item[0])
        ):
            name = str(raw_name)
            component_name = name.removeprefix("component:")
            component_ref = "component:" + _slug(component_name)
            source_ref = "component-state-source:" + _slug(component_name) + "-context"
            if not isinstance(result, Mapping) or result.get("ok") is not True:
                detail = (
                    str(result.get("error", "component context unavailable"))
                    if isinstance(result, Mapping)
                    else context_failure or "component context was not returned by Scheduler"
                )
                snapshots.append(ServerComponentStateSnapshot(
                    component_ref=component_ref,
                    source_ref=source_ref,
                    observed_at=observed_at,
                    status="error",
                    availability="unavailable",
                    freshness="unknown",
                    communication_status="unavailable",
                    assessment="Le composant n'a pas fourni son contexte au Scheduler.",
                    coherence_status="partially_coherent",
                    errors=(detail,),
                ))
                continue

            context = result.get("context")
            if not isinstance(context, Mapping):
                context = {}
            raw = context.get("component", {})
            if not isinstance(raw, Mapping):
                raw = {}
            state = str(context.get("proxy_state", "unknown"))
            availability = raw.get("availability")
            if availability == "declared":
                # A laboratory profile declares intent and capabilities; it
                # does not prove that a provider or execution backend is ready.
                availability = "unknown"
            elif availability not in {"available", "constrained", "unavailable", "unknown"}:
                availability = (
                    "available" if state in {"STARTED", "RUNNING"}
                    else "unavailable" if state in {"ERROR", "STOPPED"}
                    else "unknown"
                )

            # LinuxHardwareCollector keeps its latest sample in component-owned
            # memory. Its context exposes that sample; this path never triggers
            # a second collection from the Git exchange processor.
            sample = raw.get("latest_sample")
            sample = sample if isinstance(sample, Mapping) else {}
            metrics = sample.get("metrics", ())
            metric_values = {
                str(item["metric"]): item["value"]
                for item in metrics
                if isinstance(item, Mapping)
                and isinstance(item.get("metric"), str)
                and isinstance(item.get("value"), (int, float))
                and not isinstance(item.get("value"), bool)
            } if isinstance(metrics, (list, tuple)) else {}
            is_hardware = "latest_sample" in raw or "sample_status" in raw
            if is_hardware:
                sample_status = str(
                    sample.get("status", raw.get("sample_status", "unavailable"))
                )
                status = (
                    sample_status
                    if sample_status in {"complete", "partial", "unavailable", "error"}
                    else "unavailable"
                )
                if sample_status == "partial" and metric_values:
                    availability = "constrained"
                elif sample_status == "complete" and metric_values:
                    availability = "available"
                elif sample_status in {"unavailable", "error"}:
                    availability = "unavailable"
                else:
                    availability = "unknown"
                freshness = _hardware_sample_freshness(sample, raw)
            else:
                status = raw.get("status")
                if status not in {"complete", "partial", "unavailable", "error"}:
                    status = "partial"
                freshness = raw.get("freshness", "unknown")
                if isinstance(freshness, Mapping):
                    freshness = freshness.get("state", "unknown")
                if freshness not in {"fresh", "stale", "unknown"}:
                    freshness = "unknown"

            communication = raw.get("communication_status", "connected")
            if communication not in {"connected", "degraded", "unavailable", "unknown"}:
                communication = "unknown"
            errors = _string_tuple(raw.get("errors"))
            if is_hardware:
                sample_errors = sample.get("errors", ())
                if isinstance(sample_errors, (list, tuple)):
                    errors = tuple(dict.fromkeys((
                        *errors,
                        *(
                            str(item.get("message", item.get("error", "hardware error")))
                            for item in sample_errors
                            if isinstance(item, Mapping)
                        ),
                    )))
            if status == "complete":
                errors = ()
            elif status == "error" and not errors:
                errors = ("component reported an error without detail",)

            statistics = _numeric_mapping(
                context.get("usage_statistics", raw.get("usage_statistics"))
            )
            statistics.update({
                key: value for key, value in metric_values.items() if value >= 0
            })
            for key in ("tracked_processes", "retained_events", "retained_samples",
                        "pending_samples", "metric_count"):
                value = raw.get(key)
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    statistics[f"component.{key}"] = value

            coherence = raw.get("coherence_status", "partially_coherent")
            if coherence not in {"coherent", "partially_coherent", "incoherent"}:
                coherence = "partially_coherent"
            capabilities = _string_tuple(raw.get("capabilities"))
            interfaces = _string_tuple(raw.get("interfaces"))
            if is_hardware:
                observed_capabilities = ["hardware.observe"] if metric_values else []
                for prefix, capability in (
                    ("cpu.", "hardware.cpu_observation"),
                    ("memory.", "hardware.memory_observation"),
                    ("temperature.", "hardware.thermal_observation"),
                ):
                    if any(name.startswith(prefix) for name in metric_values):
                        observed_capabilities.append(capability)
                capabilities = capabilities or tuple(observed_capabilities)
                interfaces = interfaces or (
                    "linux.sysconf",
                    "linux.sysfs",
                    "linux.loadavg",
                )
            available_data = _string_tuple(raw.get("available_data"))
            if is_hardware and not available_data:
                available_data = tuple(metric_values)
            missing_data = _string_tuple(raw.get("missing_data"))
            if is_hardware and not missing_data:
                missing_data = tuple(
                    name
                    for name, alternatives in (
                        ("cpu.utilization", ("cpu.utilization",)),
                        (
                            "memory.utilization",
                            ("memory.utilization", "memory.utilization_estimate"),
                        ),
                    )
                    if not any(metric in metric_values for metric in alternatives)
                )
            snapshots.append(ServerComponentStateSnapshot(
                component_ref=component_ref,
                source_ref=source_ref,
                observed_at=str(sample.get("observed_at", raw.get("observed_at", observed_at))),
                status=status,
                availability=availability,
                freshness=freshness,
                communication_status=communication,
                capabilities=capabilities,
                reservations=_string_tuple(raw.get("reservations")),
                interfaces=interfaces,
                usage_statistics=statistics,
                supported_representations=_string_tuple(raw.get("supported_representations")),
                unsupported_representations=_string_tuple(raw.get("unsupported_representations")),
                available_data=available_data,
                missing_data=missing_data,
                constraints=_string_tuple(raw.get("constraints")),
                report_outline=_string_tuple(raw.get("report_outline")),
                assessment=str(raw.get(
                    "assessment",
                    "Contexte retourné par le Scheduler ; "
                    "les champs non déclarés restent inconnus.",
                )),
                coherence_status=coherence,
                errors=errors,
            ))
        return tuple(snapshots)
